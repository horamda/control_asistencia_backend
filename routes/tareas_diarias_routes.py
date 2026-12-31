from datetime import timedelta
from flask import Blueprint, jsonify, request
from mysql.connector import IntegrityError

from repositories import tareas_diarias_repository as repo
from routes.carga_routes import employee, serialize
from routes.vacios_routes import private_photo
from services import tareas_diarias_service as service
from utils.jwt_guard import mobile_auth_required

tareas_mobile_bp = Blueprint('tareas_mobile', __name__, url_prefix='/api/v1/mobile/tareas')


@tareas_mobile_bp.before_request
def limits():
    request.max_content_length = 27 * 1024 * 1024
    request.max_form_parts = 40


@tareas_mobile_bp.errorhandler(service.Error)
def invalid(error):
    return jsonify(error=str(error)), error.status


@tareas_mobile_bp.errorhandler(IntegrityError)
def conflict(error):
    return jsonify(error='Conflicto de actualización. Recargue el detalle.'), 409


@tareas_mobile_bp.errorhandler(413)
def too_large(error):
    return jsonify(error='Máximo 5 fotos de 5 MiB por envío.'), 413


@tareas_mobile_bp.get('/config')
@mobile_auth_required
def config():
    emp = employee()
    with repo.transaction(read_only=True) as c:
        allowed = bool(repo.one(c, 'SELECT id FROM td_asignaciones WHERE empresa_id=%s AND empleado_id=%s LIMIT 1', (emp['empresa_id'], emp['id'])))
        reasons = repo.all_rows(c, 'SELECT id,nombre,requiere_observacion FROM cv_motivos WHERE empresa_id=%s AND activo=1 ORDER BY nombre', (emp['empresa_id'],))
    return jsonify(serialize(dict(habilitado=allowed, motivos_pausa=reasons, max_fotos=5, max_foto_bytes=5242880,
                                  fecha_servidor=service.now_local(), zona_horaria='America/Argentina/Buenos_Aires')))


@tareas_mobile_bp.get('/asignaciones')
@mobile_auth_required
def assignments():
    emp = employee()
    page = service.integer(request.args.get('page', 1), 'Página', 1)
    where, args = ['empresa_id=%s', 'empleado_id=%s'], [emp['empresa_id'], emp['id']]
    for name, op in [('desde', '>='), ('hasta', '<=')]:
        if request.args.get(name):
            where.append(f'fecha{op}%s')
            args.append(service.date_field(request.args[name]))
    clause = ' AND '.join(where)
    with repo.transaction(read_only=True) as c:
        total = repo.one(c, f'SELECT COUNT(*) n FROM td_asignaciones WHERE {clause}', tuple(args))['n']
        rows = repo.all_rows(c, f'''SELECT id,empleado_id,tarea_nombre,fecha,lugar,cantidad,unidad,prioridad,estado,
            visto_at,inicio,fin,revision,foto_requerida,resultado,motivo_anulacion,anulada_at,anulada_por,hora_programada FROM td_asignaciones WHERE {clause}
            ORDER BY fecha DESC,hora_programada IS NULL,hora_programada,id DESC LIMIT 30 OFFSET %s''', (*args, (page - 1) * 30))
        active = repo.one(c, "SELECT id FROM td_asignaciones WHERE empresa_id=%s AND empleado_id=%s AND estado IN ('en_curso','pausada')", (emp['empresa_id'], emp['id']))
        bottles = repo.one(c, "SELECT id FROM cv_tareas WHERE empresa_id=%s AND empleado_id=%s AND estado IN ('en_curso','pausada')", (emp['empresa_id'], emp['id']))
    for row in rows:
        row.update(service.schedule_metadata(row))
    return jsonify(serialize(dict(items=rows, total=total, page=page, per_page=30,
        activa_id=active['id'] if active else None, vacios_activa_id=bottles['id'] if bottles else None, fecha_servidor=service.now_local())))


@tareas_mobile_bp.get('/asignaciones/<int:task_id>')
@mobile_auth_required
def detail(task_id):
    emp = employee()
    return jsonify(serialize(service.detail(task_id, emp['empresa_id'], emp['id'])))


@tareas_mobile_bp.get('/bandeja')
@mobile_auth_required
def inbox():
    """Una bandeja, conservando identidad compuesta: modulo + id."""
    emp = employee()
    page = service.integer(request.args.get('page', 1), 'Página', 1)
    module = request.args.get('modulo')
    view = request.args.get('vista')
    status = request.args.get('estado')
    closed = ('finalizada', 'aprobada', 'cancelada')
    if module not in (None, 'tareas', 'vacios') or view not in (None, 'pendientes', 'historial'):
        raise service.Error('Bandeja inválida.')
    if status and (view != 'historial' or status not in closed):
        raise service.Error('Estado inválido.')
    today = service.now_local().date()
    dates = ''
    args = (emp['empresa_id'], emp['id'])
    if not view or 'desde' in request.args or 'hasta' in request.args:
        start = service.date_field(request.args.get('desde', str(today - timedelta(days=30))))
        end = service.date_field(request.args.get('hasta', str(today + timedelta(days=14))))
        if start > end or (end - start).days > 366:
            raise service.Error('Rango de fechas inválido.')
        dates = ' AND fecha BETWEEN %s AND %s'
        args += (start, end)
    tasks = '''SELECT id,'tareas' modulo,tarea_nombre titulo,fecha,estado,revision,hora_programada,
        NULL tipo_envases,NULL modo_registro,NULL pallets_asignados,NULL unidad_asignacion FROM td_asignaciones
        WHERE empresa_id=%s AND empleado_id=%s''' + dates
    empties = '''SELECT t.id,'vacios' modulo,CONCAT('Clasificación de ',IF(t.unidad_asignacion='cajones',ROUND(t.pallets_asignados*50),t.pallets_asignados),' ',t.unidad_asignacion, CASE WHEN t.modo_registro='por_tipo' THEN CONCAT(' - ',COALESCE(t.tipo_nombre,t.tipo)) ELSE '' END) titulo,
        p.fecha,t.estado,t.revision,NULL hora_programada,t.tipo tipo_envases,t.modo_registro,t.pallets_asignados,t.unidad_asignacion FROM cv_tareas t JOIN cv_planes p ON p.id=t.plan_id
        WHERE t.empresa_id=%s AND t.empleado_id=%s''' + dates.replace('fecha', 'p.fecha')
    sql = tasks if module == 'tareas' else empties if module == 'vacios' else tasks + ' UNION ALL ' + empties
    if not module:
        args *= 2
    source = ' FROM (' + sql + ') bandeja'
    order = 'fecha DESC,hora_programada IS NULL,hora_programada,modulo,id DESC'
    counts = {}
    with repo.transaction(read_only=True) as c:
        if view:
            done = "estado IN ('finalizada','aprobada','cancelada')"
            # Hoy y seis días más, sin ocultar atrasadas ni trabajo iniciado.
            horizon = today + timedelta(days=7)
            visible = "(fecha < %s OR estado IN ('en_curso','pausada'))"
            totals = repo.one(c, 'SELECT COUNT(*) n, SUM(' + done + ') completadas' +
                              source + ' WHERE ' + done + ' OR ' + visible, (*args, horizon))
            history = int(totals['completadas'] or 0)
            counts = dict(historial=history, pendientes=int(totals['n']) - history)
            total = counts[view]
            if view == 'pendientes':
                source += ' WHERE NOT (' + done + ') AND ' + visible
                args += (horizon,)
                order = "CASE estado WHEN 'en_curso' THEN 0 WHEN 'pausada' THEN 1 ELSE 2 END, fecha, hora_programada IS NULL, hora_programada, modulo, id"
            elif status:
                order = 'fecha DESC, hora_programada DESC, modulo, id DESC'
                source += ' WHERE estado=%s'
                args += (status,)
                total = repo.one(c, 'SELECT COUNT(*) n' + source, args)['n']
            else:
                order = 'fecha DESC, hora_programada DESC, modulo, id DESC'
                source += ' WHERE ' + done
        else:
            total = repo.one(c, 'SELECT COUNT(*) n' + source, args)['n']
        rows = repo.all_rows(c, 'SELECT *' + source + ' ORDER BY ' + order + ' LIMIT 30 OFFSET %s', (*args, (page - 1) * 30))
        active = repo.all_rows(c, """SELECT id,'tareas' modulo FROM td_asignaciones WHERE empresa_id=%s AND empleado_id=%s
            AND estado IN ('en_curso','pausada') UNION ALL SELECT id,'vacios' modulo FROM cv_tareas WHERE empresa_id=%s
            AND empleado_id=%s AND estado IN ('en_curso','pausada')""", (emp['empresa_id'], emp['id'], emp['empresa_id'], emp['id']))
    for row in rows:
        row['tipo_fijado'] = row.get('modo_registro') == 'por_tipo'
        if row.get('pallets_asignados') is not None:
            row['pallets_asignados'] = float(row['pallets_asignados'])
            row['cajones_asignados'] = round(row['pallets_asignados'] * 50)
            row['cantidad_asignada'] = row['cajones_asignados'] if row.get('unidad_asignacion') == 'cajones' else row['pallets_asignados']
        row.update(service.schedule_metadata(row))
        row['url'] = f"/api/v1/mobile/{row['modulo']}/asignaciones/{row['id']}"
    return jsonify(serialize(dict(items=rows, conteos=counts, total=total, page=page, per_page=30, activa=active[0] if active else None,
                                  fecha_servidor=service.now_local())))


@tareas_mobile_bp.post('/asignaciones/<int:task_id>/<action>')
@mobile_auth_required
def command(task_id, action):
    emp = employee()
    data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(data, dict):
        raise service.Error('Envíe un objeto JSON o multipart.')
    changed = service.command(emp['empresa_id'], emp['id'], task_id, action, data, request.files.getlist('fotos'))
    return jsonify(serialize(dict(repetido=not changed, asignacion=service.detail(task_id, emp['empresa_id'], emp['id']))))


@tareas_mobile_bp.get('/fotos/<int:photo_id>')
@mobile_auth_required
def photo(photo_id):
    emp = employee()
    return private_photo(repo.photo(photo_id, emp['empresa_id'], emp['id']))
