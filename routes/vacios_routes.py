from io import BytesIO

from flask import Blueprint, jsonify, request, send_file
from mysql.connector import IntegrityError

from repositories import vacios_repository as repo
from routes.carga_routes import employee, serialize
from services import vacios_service as service
from utils.jwt_guard import mobile_auth_required

vacios_mobile_bp = Blueprint('vacios_mobile', __name__, url_prefix='/api/v1/mobile/vacios')


@vacios_mobile_bp.before_request
def limits():
    request.max_content_length = 27 * 1024 * 1024
    request.max_form_parts = 30


@vacios_mobile_bp.errorhandler(service.VaciosError)
def invalid(error):
    return jsonify(error=str(error)), error.status


@vacios_mobile_bp.errorhandler(IntegrityError)
def conflict(error):
    return jsonify(error='La operación entró en conflicto. Actualice el detalle.'), 409


@vacios_mobile_bp.errorhandler(413)
def too_large(error):
    return jsonify(error='Máximo 5 fotos de 5 MiB cada una; 27 MiB por envío.'), 413


@vacios_mobile_bp.get('/config')
@mobile_auth_required
def config():
    emp = employee()
    with repo.transaction(read_only=True) as c:
        available = bool(repo.one(c, 'SELECT id FROM cv_tareas WHERE empresa_id=%s AND empleado_id=%s LIMIT 1', (emp['empresa_id'], emp['id'])))
        reasons = repo.all_rows(c, 'SELECT id, nombre, requiere_observacion FROM cv_motivos WHERE empresa_id=%s AND activo=1 ORDER BY nombre', (emp['empresa_id'],))
        objectives = service.tramos.objectives(c, emp['empresa_id'])
        types = service.catalogo.catalog(c, emp['empresa_id'], active_only=True)
        general = service.kpi_service.configuration(c, emp['empresa_id'], service.now_local().year, service.now_local().year)
    return jsonify(serialize(dict(habilitado=available, cajones_por_pallet=50, tipos=[t['codigo'] for t in types if t['codigo'] in service.TIPOS],
        tipos_catalogo=[dict(codigo=t['codigo'], nombre=t['nombre']) for t in types],
        unidades_carga=['pallets', 'cajones'], unidades_kpi=['pallets/h', 'cajones/h'], version_contrato='1.66.0', planificacion_por_tipo=True, registro_por_tramos=True, objetivos=objectives, objetivo_general=general,
        motivos_pausa=reasons, max_fotos=5, max_foto_bytes=5 * 1024 * 1024,
        fecha_servidor=service.now_local(), zona_horaria='America/Argentina/Buenos_Aires')))


@vacios_mobile_bp.get('/asignaciones')
@mobile_auth_required
def assignments():
    emp = employee()
    page = service.integer(request.args.get('page', 1), 'Página', 1)
    with repo.transaction(read_only=True) as c:
        rows = repo.tasks(c, emp['empresa_id'], emp['id'], page=page)
        total = repo.one(c, 'SELECT COUNT(*) total FROM cv_tareas WHERE empresa_id=%s AND empleado_id=%s', (emp['empresa_id'], emp['id']))['total']
        active = repo.one(c, "SELECT id FROM cv_tareas WHERE empresa_id=%s AND empleado_id=%s AND estado IN ('en_curso','pausada')", (emp['empresa_id'], emp['id']))
    for row in rows:
        row['tipo_fijado'] = row['modo_registro'] == 'por_tipo'
        row.pop('empleado_activo', None)
        row.pop('objetivos_snapshot', None)
    return jsonify(serialize(dict(items=rows, total=total, page=page,
        per_page=30, activa_id=active['id'] if active else None, fecha_servidor=service.now_local())))


@vacios_mobile_bp.get('/asignaciones/<int:task_id>')
@mobile_auth_required
def detail(task_id):
    emp = employee()
    return jsonify(serialize(service.get_detail(task_id, emp['empresa_id'], emp['id'])))


@vacios_mobile_bp.post('/asignaciones/<int:task_id>/<action>')
@mobile_auth_required
def command(task_id, action):
    emp = employee()
    data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(data, dict):
        raise service.VaciosError('Envíe un objeto JSON o formulario multipart.')
    changed = service.command(emp['empresa_id'], emp['id'], task_id, action, data, request.files.getlist('fotos'))
    return jsonify(serialize(dict(repetido=not changed, asignacion=service.get_detail(task_id, emp['empresa_id'], emp['id']))))


def private_photo(photo):
    if not photo:
        raise service.VaciosError('Foto no encontrada.', 404)
    response = send_file(BytesIO(bytes(photo['contenido'])), mimetype='image/jpeg', max_age=0)
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@vacios_mobile_bp.get('/fotos/<int:photo_id>')
@mobile_auth_required
def photo(photo_id):
    emp = employee()
    return private_photo(repo.photo(photo_id, emp['empresa_id'], emp['id']))
