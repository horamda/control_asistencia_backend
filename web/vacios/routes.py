from uuid import uuid4
import unicodedata
import json

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from mysql.connector import IntegrityError

from repositories import vacios_repository as repo
from routes.vacios_routes import private_photo
from services import vacios_service as service
from web.auth.decorators import can_access_module, permission_required
from web.carga.carga_routes import scope

vacios_web_bp = Blueprint('vacios_web', __name__, url_prefix='/clasificacion-vacios')


@vacios_web_bp.before_request
def unit_preference():
    if 'unidad_kpi' in request.args:
        session['cv_unidad_kpi'] = service.units.unit(request.args['unidad_kpi'])


@vacios_web_bp.app_context_processor
def unit_context():
    selected = session.get('cv_unidad_kpi', 'pallets')
    factor = 50 if selected == 'cajones' else 1
    def display(value, unit=None):
        scale = factor if unit is None else (50 if unit == 'cajones' else 1)
        return f'{float(value) * scale:,.2f}'.rstrip('0').rstrip('.').replace(',', '') if value is not None else '—'
    def rate(pallets, seconds):
        return display(float(pallets) * 3600 / seconds) if seconds else '—'
    return dict(cv_unit=selected, cv_factor=factor, cv_quantity=display, cv_rate=rate)


@vacios_web_bp.get('/tipos-envase')
@permission_required('clasificacion_vacios', 'ver')
def container_types():
    company, _ = scope()
    with repo.transaction(read_only=True) as c:
        types = service.catalogo.catalog(c, company)
        history = repo.all_rows(c, '''SELECT ev.*,t.nombre FROM cv_tipos_eventos ev
            JOIN cv_tipos t ON t.id=ev.tipo_id WHERE t.empresa_id=%s ORDER BY ev.id DESC LIMIT 50''', (company,))
    for event in history:
        data = json.loads(event['datos'])
        event['detalle'] = data.get('motivo') or (' → '.join(filter(None, [data.get('anterior'), data.get('nombre')])) +
            (': ' + data['descripcion'] if data.get('descripcion') else ''))
    return render_template('vacios/types.html', empresa_id=company, types=types, history=history)


@vacios_web_bp.post('/tipos-envase')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'crear')
def create_container_type():
    company, _ = scope()
    service.catalogo.save(company, session['user_id'], request.form)
    flash('Tipo de envase creado. Ya está disponible para asignar.', 'success')
    return redirect(url_for('vacios_web.container_types', empresa_id=company))


@vacios_web_bp.post('/tipos-envase/<int:type_id>/editar')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def edit_container_type(type_id):
    company, _ = scope()
    service.catalogo.save(company, session['user_id'], request.form, type_id)
    flash('Tipo actualizado. Las asignaciones anteriores conservan su nombre original.', 'success')
    return redirect(url_for('vacios_web.container_types', empresa_id=company))


@vacios_web_bp.post('/tipos-envase/<int:type_id>/estado')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def state_container_type(type_id):
    company, _ = scope()
    service.catalogo.set_active(company, session['user_id'], type_id, request.form)
    flash('Tipo reactivado.' if request.form['activo']=='1' else 'Tipo anulado: no se podrá asignar en nuevos registros.', 'success')
    return redirect(url_for('vacios_web.container_types', empresa_id=company))


@vacios_web_bp.post('/asignaciones/<int:task_id>/editar')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def edit_assignment(task_id):
    company, _ = scope()
    service.edit_assignment(company, session['user_id'], task_id, request.form)
    flash('Asignación actualizada. El cambio quedó registrado en el historial.', 'success')
    return redirect(url_for('vacios_web.detail', task_id=task_id, empresa_id=company))


def default_warehouse_employee(employee):
    def normalized(value):
        return ' '.join(''.join(char for char in unicodedata.normalize('NFKD', value or '')
                               if not unicodedata.combining(char)).casefold().split())
    return (normalized(employee.get('sector_nombre')) == 'almacen'
            and normalized(employee.get('puesto_nombre')).split(' (')[0] == 'operario interno')


@vacios_web_bp.before_request
def upload_limits():
    request.max_content_length = 27 * 1024 * 1024
    request.max_form_parts = 250


@vacios_web_bp.errorhandler(413)
def too_large(error):
    return render_template('vacios/error.html', message='Máximo 5 fotos de 5 MiB cada una; 27 MiB por envío.'), 413


@vacios_web_bp.errorhandler(service.VaciosError)
def invalid(error):
    return render_template('vacios/error.html', message=str(error)), error.status


@vacios_web_bp.errorhandler(IntegrityError)
def conflict(error):
    return render_template('vacios/error.html', message='El registro ya existe o cambió. Vuelva a cargar la página.'), 409


@vacios_web_bp.get('/')
@permission_required('clasificacion_vacios', 'ver')
def index():
    empresa_id, empresas = scope()
    today = service.now_local().date()
    desde = service.date_field(request.args.get('desde', str(today)))
    hasta = service.date_field(request.args.get('hasta', str(today)))
    if desde > hasta or (hasta - desde).days > 366:
        raise service.VaciosError('Seleccione un período de hasta 366 días, con Desde anterior a Hasta.')
    filters = {k: request.args.get(k, '').strip() for k in ('tipo','estado','q')}
    for key in ('sucursal_id','empleado_id'):
        filters[key] = service.integer(request.args[key], key, 1) if request.args.get(key) else None
    if filters['estado'] and filters['estado'] not in ('pendiente','en_curso','pausada','finalizada','aprobada','cancelada'):
        raise service.VaciosError('Estado inválido.')
    rows, dashboard = service.dashboard(empresa_id, desde, hasta, filters=filters)
    with repo.transaction(read_only=True) as c:
        types = service.catalogo.catalog(c, empresa_id)
        branches = repo.all_rows(c,'SELECT id,nombre FROM sucursales WHERE empresa_id=%s ORDER BY nombre',(empresa_id,))
        employees = repo.all_rows(c,'SELECT id,CONCAT(apellido, \' \', nombre) nombre FROM empleados WHERE empresa_id=%s ORDER BY TRIM(apellido),TRIM(nombre)',(empresa_id,))
        objetivo_general = service.kpi_service.configuration(c, empresa_id, desde.year, hasta.year)
        balances = repo.all_rows(c,"""SELECT p.id,p.fecha,p.sucursal_id,b.tipo,b.pallets_disponibles,
            COALESCE(SUM(CASE WHEN t.estado<>'cancelada' THEN t.pallets_asignados ELSE 0 END),0) asignados
            FROM cv_planes p JOIN cv_plan_tipos b ON b.plan_id=p.id
            LEFT JOIN cv_tareas t ON t.plan_id=p.id AND t.tipo=b.tipo
            WHERE p.empresa_id=%s AND p.fecha BETWEEN %s AND %s
            GROUP BY p.id,p.fecha,p.sucursal_id,b.tipo,b.pallets_disponibles ORDER BY p.fecha DESC,p.id DESC,b.tipo""",(empresa_id,desde,hasta))
    balances = [b for b in balances if (not filters['sucursal_id'] or b['sucursal_id']==filters['sucursal_id']) and (not filters['tipo'] or b['tipo']==filters['tipo'])]
    type_names = {t['codigo']:t['nombre'] for t in types}
    for row in rows:
        row['tipo_etiqueta'] = row.get('tipo_nombre') or type_names.get(row['tipo'],row['tipo'])
    kpi_general = service.kpi_service.apply_targets(rows, dashboard, objetivo_general)
    page_count = max(1, (len(rows)+49)//50)
    page = min(service.integer(request.args.get('page',1),'Página',1), page_count)
    query = request.args.to_dict()
    query.pop('page',None)
    previous_page = url_for('vacios_web.index',page=page-1,**query) if page>1 else None
    next_page = url_for('vacios_web.index',page=page+1,**query) if page<page_count else None
    return render_template('vacios/index.html', empresa_id=empresa_id, empresas=empresas, rows=rows,
        assignment_rows=rows[(page-1)*50:page*50],page=page,page_count=page_count,previous_page=previous_page,next_page=next_page,
        dashboard=dashboard, dashboard_tipos=service.type_dashboard(dashboard), plans=[], balances=balances,
        types=types, type_names=type_names, branches=branches, employees=employees, filters=filters,
        desde=desde, hasta=hasta, kpi_general=kpi_general, objetivo_general=objetivo_general)



@vacios_web_bp.route('/planificar', methods=['GET', 'POST'])
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'crear')
def plan():
    empresa_id, empresas = scope()
    if request.method == 'POST':
        assignments = []
        for key, value in request.form.items():
            if key.startswith('cantidad_') and value not in ('', '0'):
                parts = key.removeprefix('cantidad_').rsplit('_', 1)
                if len(parts) != 2:
                    raise service.VaciosError('Recargue el planificador: ahora se asignan pallets por tipo.')
                assignments.append((parts[0], value, parts[1]))
        plan_id = service.create_plan(empresa_id, session['user_id'], request.form, assignments)
        flash(f'Plan #{plan_id}: {len(assignments)} asignaciones creadas con registros individuales.', 'success')
        return redirect(url_for('vacios_web.index', empresa_id=empresa_id,
                                desde=request.form['fecha'], hasta=request.form['fecha']))
    with repo.transaction(read_only=True) as c:
        types = service.catalogo.catalog(c, empresa_id, active_only=True)
        branches = repo.all_rows(c, 'SELECT id, nombre FROM sucursales WHERE empresa_id=%s AND activa=1 ORDER BY nombre', (empresa_id,))
        employees = repo.all_rows(c, '''SELECT e.id, e.nombre, e.apellido, e.sucursal_id, s.nombre sucursal_nombre,
            se.nombre sector_nombre, p.nombre puesto_nombre
            FROM empleados e JOIN sucursales s ON s.id=e.sucursal_id
            LEFT JOIN sectores se ON se.id=e.sector_id AND se.empresa_id=e.empresa_id
            LEFT JOIN puestos p ON p.id=e.puesto_id AND p.empresa_id=e.empresa_id
            WHERE e.empresa_id=%s AND e.activo=1
            ORDER BY TRIM(e.apellido), TRIM(e.nombre), e.id''', (empresa_id,))
    for employee in employees:
        employee['predeterminado'] = default_warehouse_employee(employee)
    return render_template('vacios/plan.html', types=types, empresa_id=empresa_id, branches=branches, employees=employees, today=service.now_local().date())


@vacios_web_bp.get('/asignaciones/<int:task_id>')
@permission_required('clasificacion_vacios', 'ver')
def detail(task_id):
    empresa_id, _ = scope()
    task = service.get_detail(task_id, empresa_id)
    with repo.transaction(read_only=True) as c:
        types = service.catalogo.catalog(c, empresa_id)
        employees = repo.all_rows(c, 'SELECT id,CONCAT(apellido, \' \', nombre) nombre FROM empleados WHERE empresa_id=%s AND sucursal_id=%s AND activo=1 ORDER BY TRIM(apellido),TRIM(nombre)', (empresa_id,task['sucursal_id']))
        reasons = repo.all_rows(c, 'SELECT id, nombre, requiere_observacion FROM cv_motivos WHERE empresa_id=%s AND activo=1 ORDER BY nombre', (empresa_id,))
    return render_template('vacios/detail.html', empresa_id=empresa_id, task=task, types=types, type_names={t['codigo']:t['nombre'] for t in types}, employees=employees,
        reasons=reasons, new_uuid=lambda: str(uuid4()))


@vacios_web_bp.post('/asignaciones/<int:task_id>/operar/<action>')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def operate(task_id, action):
    if action == 'reportar':
        raise service.VaciosError('Los faltantes, fotos y observaciones los registra el operario desde FichaYA.', 403)
    empresa_id, _ = scope()
    task = service.get_detail(task_id, empresa_id)
    data = request.form.to_dict()
    data.pop('csrf_token', None)
    data.pop('empresa_id', None)
    service.command(empresa_id, task['empleado_id'], task_id, action, data,
                    request.files.getlist('fotos'), web_actor_id=session['user_id'])
    flash('Operación registrada.', 'success')
    return redirect(url_for('vacios_web.detail', task_id=task_id, empresa_id=empresa_id))


@vacios_web_bp.post('/asignaciones/<int:task_id>/revisar')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'aprobar')
def review(task_id):
    empresa_id, _ = scope()
    service.review(empresa_id, session['user_id'], task_id, request.form.to_dict())
    flash('Revisión guardada.', 'success')
    return redirect(url_for('vacios_web.detail', task_id=task_id, empresa_id=empresa_id))


@vacios_web_bp.post('/asignaciones/<int:task_id>/anular')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def cancel(task_id):
    empresa_id, _ = scope()
    service.cancel(empresa_id, session['user_id'], task_id, request.form,
                   allow_approved=can_access_module(session['user_id'], 'clasificacion_vacios', 'aprobar'))
    flash('Asignación anulada. No suma pallets ni horas al KPI. Se conserva su historial.', 'success')
    return redirect(url_for('vacios_web.detail', task_id=task_id, empresa_id=empresa_id))


@vacios_web_bp.post('/aprobar-seleccionadas')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'aprobar')
def approve_selected():
    empresa_id, _ = scope()
    desde = service.date_field(request.form.get('desde'))
    hasta = service.date_field(request.form.get('hasta'))
    if desde > hasta or (hasta - desde).days > 366:
        raise service.VaciosError('Seleccione un período válido de hasta 366 días.')
    try:
        count = service.approve_batch(empresa_id, session['user_id'], request.form.getlist('asignaciones'))
    except service.VaciosError as exc:
        flash(f'No se aprobó ninguna asignación: {exc}', 'error')
    else:
        flash(f'{count} asignaciones aprobadas con su producción y tiempos.', 'success')
    return redirect(url_for('vacios_web.index', empresa_id=empresa_id, desde=desde, hasta=hasta, _anchor='cv-approvals'))


@vacios_web_bp.get('/motivos')
@permission_required('clasificacion_vacios', 'ver')
def reasons():
    empresa_id, _ = scope()
    with repo.transaction(read_only=True) as c:
        rows = repo.all_rows(c, 'SELECT * FROM cv_motivos WHERE empresa_id=%s ORDER BY nombre', (empresa_id,))
    selected_id = request.args.get('motivo_id', type=int)
    selected = next((row for row in rows if row['id'] == selected_id), None) if selected_id and request.args.get('nuevo') != '1' else None
    return render_template('vacios/reasons.html', empresa_id=empresa_id, rows=rows, selected=selected)


@vacios_web_bp.post('/motivos')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'crear')
def create_reason():
    empresa_id, _ = scope()
    data = request.form.to_dict()
    data.pop('id', None)
    service.save_reason(empresa_id, data)
    flash('Motivo creado.', 'success')
    return redirect(url_for('vacios_web.reasons', empresa_id=empresa_id))


@vacios_web_bp.post('/motivos/<int:reason_id>')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def edit_reason(reason_id):
    empresa_id, _ = scope()
    data = request.form.to_dict()
    data['id'] = reason_id
    service.save_reason(empresa_id, data)
    flash('Motivo actualizado.', 'success')
    return redirect(url_for('vacios_web.reasons', empresa_id=empresa_id))


@vacios_web_bp.get('/fotos/<int:photo_id>')
@permission_required('clasificacion_vacios', 'ver')
def photo(photo_id):
    empresa_id, _ = scope()
    return private_photo(repo.photo(photo_id, empresa_id))


@vacios_web_bp.get('/objetivos')
@permission_required('clasificacion_vacios', 'ver')
def objectives():
    empresa_id, _ = scope()
    with repo.transaction(read_only=True) as c:
        rows = service.tramos.objectives(c, empresa_id)
        catalog_types = {t['codigo']:t for t in service.catalogo.catalog(c, empresa_id)}
        year = service.integer(request.args.get('anio', service.now_local().year), 'Año', 2000, 2200)
        general = service.kpi_service.configuration(c, empresa_id, year, year)
        candidates = repo.all_rows(c, "SELECT id,nombre,unidad FROM kpis_definicion WHERE empresa_id=%s AND activo=1 AND tipo_acumulacion='promedio' ORDER BY nombre", (empresa_id,))
        candidates = [k for k in candidates if (k['unidad'] or '').lower().replace(' ', '') in service.kpi_service.RATE_UNITS]
        history = repo.all_rows(c, 'SELECT * FROM cv_objetivos WHERE empresa_id=%s ORDER BY id DESC LIMIT 100', (empresa_id,))
    for row in rows:
        row.update(id=row['tipo'], nombre=catalog_types.get(row['tipo'],{}).get('nombre',row['tipo'].capitalize()), version=row['id'] or '', activo=int(row['pallets_hora'] is not None))
        row['valor_entrada'] = row['pallets_hora'] * (50 if session.get('cv_unidad_kpi') == 'cajones' else 1) if row['pallets_hora'] is not None else None
    return render_template('vacios/objectives.html', empresa_id=empresa_id, rows=rows, history=history, general=general, candidates=candidates, year=year)


@vacios_web_bp.post('/objetivos/<kind>')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def save_objective(kind):
    empresa_id, _ = scope()
    data = request.form.to_dict()
    data['tipo'] = kind
    if 'valor_entrada' in data:
        data['pallets_hora'] = data['valor_entrada']
    service.tramos.save_objective(empresa_id, session['user_id'], data)
    flash('Objetivo guardado. Se aplicará a las asignaciones que se inicien a partir de ahora.', 'success')
    return redirect(url_for('vacios_web.objectives', empresa_id=empresa_id))


@vacios_web_bp.post('/configuracion-kpi')
@permission_required('clasificacion_vacios', 'ver')
@permission_required('clasificacion_vacios', 'editar')
def link_kpi():
    empresa_id, _ = scope()
    service.kpi_service.save_link(empresa_id, session['user_id'], request.form)
    flash('KPI vinculado. Los objetivos se administran en KPIs por sector y año.', 'success')
    return redirect(url_for('vacios_web.objectives', empresa_id=empresa_id))
