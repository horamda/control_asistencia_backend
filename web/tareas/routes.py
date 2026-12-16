import json
from collections import defaultdict
from datetime import timedelta

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from mysql.connector import IntegrityError

from repositories import tareas_diarias_repository as repo
from routes.vacios_routes import private_photo
from routes.carga_routes import serialize
from services import tareas_diarias_service as service
from web.auth.decorators import permission_required, can_access_module
from web.carga.carga_routes import scope

tareas_web_bp = Blueprint('tareas_web', __name__, url_prefix='/tareas-diarias')


@tareas_web_bp.errorhandler(service.Error)
def invalid(error):
    return render_template('tareas/error.html', message=str(error)), error.status


@tareas_web_bp.errorhandler(IntegrityError)
def conflict(error):
    return render_template('tareas/error.html', message='El nombre ya existe o el registro cambió. Recargue la pantalla.'), 409


def catalogs(company):
    with repo.transaction(read_only=True) as c:
        branches = repo.all_rows(c, 'SELECT id,nombre FROM sucursales WHERE empresa_id=%s AND activa=1 ORDER BY nombre', (company,))
        employees = repo.all_rows(c, '''SELECT e.id,e.sucursal_id,CONCAT(e.apellido,' ',e.nombre) nombre,
            s.nombre sector,p.nombre puesto FROM empleados e LEFT JOIN sectores s ON s.id=e.sector_id
            LEFT JOIN puestos p ON p.id=e.puesto_id WHERE e.empresa_id=%s AND e.activo=1 ORDER BY e.apellido,e.nombre''', (company,))
        tasks = repo.all_rows(c, 'SELECT * FROM td_catalogo WHERE empresa_id=%s ORDER BY nombre', (company,))
    return branches, employees, tasks


@tareas_web_bp.get('/')
@permission_required('tareas_diarias', 'ver')
def index():
    company, companies = scope()
    today = service.now_local().date()
    start = service.date_field(request.args.get('desde', str(today - timedelta(days=7))))
    end = service.date_field(request.args.get('hasta', str(today + timedelta(days=7))))
    if start > end or (end - start).days > 92:
        raise service.Error('Seleccione un período de hasta 93 días.')
    branch = request.args.get('sucursal_id', type=int)
    with repo.transaction(read_only=True) as c:
        extra = ' AND a.sucursal_id=%s' if branch else ''
        args = (company, start, end, branch) if branch else (company, start, end)
        rows = repo.all_rows(c, '''SELECT a.*,s.nombre sucursal_nombre FROM td_asignaciones a JOIN sucursales s ON s.id=a.sucursal_id
            WHERE a.empresa_id=%s AND a.fecha BETWEEN %s AND %s''' + extra + ' ORDER BY a.fecha DESC,a.hora_programada IS NULL,a.hora_programada,a.id DESC', args)
        pauses = repo.all_rows(c, '''SELECT p.* FROM td_pausas p JOIN td_asignaciones a ON a.id=p.asignacion_id
            WHERE a.empresa_id=%s AND a.fecha BETWEEN %s AND %s''' + extra, args)
        branches = repo.all_rows(c, 'SELECT id,nombre FROM sucursales WHERE empresa_id=%s ORDER BY nombre', (company,))
    by_task = defaultdict(list)
    for pause in pauses:
        by_task[pause['asignacion_id']].append(pause)
    groups = {}
    counts = defaultdict(int)
    for task in rows:
        task.update(service.schedule_metadata(task))
        counts['atrasadas'] += task['atrasada']
        counts[task['estado']] += 1
        if task['estado'] == 'cancelada':
            continue
        group = groups.setdefault((task['empleado_id'], task['catalogo_id']), dict(nombre=task['empleado_nombre'],
            tarea=task['tarea_nombre'], asignadas=0, completadas=0, segundos=0, pendientes=0))
        group['asignadas'] += 1
        if task['estado'] == 'aprobada' and task['resultado'] == 'completa':
            group['completadas'] += 1
            group['segundos'] += service.metrics(task, by_task[task['id']])['segundos_efectivos']
        group['pendientes'] += task['estado'] == 'finalizada'
    return render_template('tareas/index.html', empresa_id=company, empresas=companies, rows=rows, groups=groups.values(),
        counts=counts, branches=branches, branch=branch, desde=start, hasta=end)


@tareas_web_bp.route('/planificador', methods=['GET', 'POST'])
@permission_required('tareas_diarias', 'ver')
@permission_required('tareas_diarias', 'crear')
def planner():
    company, companies = scope()
    branches, employees, tasks = catalogs(company)
    branch = service.integer(request.values.get('sucursal_id') or (branches[0]['id'] if branches else None), 'Sucursal', 1)
    if branch not in {s['id'] for s in branches}:
        raise service.Error('Sucursal inválida.')
    week = service.monday(request.values.get('semana', str(service.now_local().date())))
    if request.method == 'POST':
        if request.form.get('motivo_anulacion', '').strip() and not can_access_module(session['user_id'], 'tareas_diarias', 'editar'):
            raise service.Error('No tiene permiso para anular asignaciones.', 403)
        try:
            rows = json.loads(request.form.get('filas', ''))
        except (ValueError, TypeError):
            raise service.Error('No se pudo leer la grilla. Recargue el planificador.')
        service.save_week(company, session['user_id'], branch, week, request.form.get('revision'), rows,
                          request.form.get('repetir') == '1', cancellation_reason=request.form.get('motivo_anulacion', ''))
        flash('Semana guardada. Cada día y horario tiene su asignación individual.', 'success')
        return redirect(url_for('tareas_web.planner', empresa_id=company, sucursal_id=branch, semana=week))
    detail = service.week_detail(company, branch, week)
    if request.args.get('copiar') == 'anterior':
        if detail['plan']:
            raise service.Error('La semana ya existe. No se reemplaza al copiar; edítela desde la grilla.')
        detail['filas'] = service.copy_rows(company, branch, week - timedelta(days=7), week)
    task_by_id = {t['id']: t for t in tasks}
    for item in tasks + detail['filas']:
        item['horarios'] = service.parse_hours(item.get('horarios'))
        config = item if item.get('frecuencia') else task_by_id[item['catalogo_id']]
        item['dias_habilitados'] = service.period_days(week, config['frecuencia'], config['dia_mes'], config['fecha_referencia'])
        item['periodicidad_descripcion'] = service.period_description(config)
    payload = dict(filas=detail['filas'], empleados=[e for e in employees if e['sucursal_id'] == branch], tareas=tasks,
                   semana=str(week), hoy=str(service.now_local().date()), empresa_id=company,
                   detalle_base=url_for('tareas_web.index').rstrip('/') + '/asignaciones')
    return render_template('tareas/planner.html', empresa_id=company, empresas=companies, branches=branches, branch=branch,
        week=week, previous=week-timedelta(days=7), following=week+timedelta(days=7), days=[week+timedelta(days=d) for d in range(7)],
        day_names=service.DIAS, data=serialize(payload), plan=detail['plan'], revision=detail['revision'], history=detail['historial'])


@tareas_web_bp.get('/catalogo')
@permission_required('tareas_diarias', 'ver')
def catalog():
    company, _ = scope()
    with repo.transaction(read_only=True) as c:
        rows = repo.all_rows(c, 'SELECT * FROM td_catalogo WHERE empresa_id=%s ORDER BY nombre', (company,))
    selected_id = request.args.get('tarea_id', type=int)
    for item in rows:
        item['horarios'] = service.parse_hours(item.get('horarios'))
        item['periodicidad_descripcion'] = service.period_description(item)
    rows = serialize(rows)
    selected = next((r for r in rows if r['id'] == selected_id), None) if selected_id else None
    return render_template('tareas/catalog.html', empresa_id=company, rows=rows, selected=selected, frecuencias=service.FRECUENCIAS)


@tareas_web_bp.post('/catalogo')
@permission_required('tareas_diarias', 'ver')
@permission_required('tareas_diarias', 'crear')
def create_catalog():
    company, _ = scope()
    service.save_catalog(company, session['user_id'], request.form)
    flash('Tarea creada.', 'success')
    return redirect(url_for('tareas_web.catalog', empresa_id=company))


@tareas_web_bp.post('/catalogo/<int:task_id>')
@permission_required('tareas_diarias', 'ver')
@permission_required('tareas_diarias', 'editar')
def edit_catalog(task_id):
    company, _ = scope()
    service.save_catalog(company, session['user_id'], request.form, task_id)
    flash('Tarea actualizada. Las asignaciones existentes conservan sus instrucciones.', 'success')
    return redirect(url_for('tareas_web.catalog', empresa_id=company))


@tareas_web_bp.get('/asignaciones/<int:task_id>')
@permission_required('tareas_diarias', 'ver')
def detail(task_id):
    company, _ = scope()
    return render_template('tareas/detail.html', empresa_id=company, task=service.detail(task_id, company))


@tareas_web_bp.post('/asignaciones/<int:task_id>/anular')
@permission_required('tareas_diarias', 'ver')
@permission_required('tareas_diarias', 'editar')
def cancel(task_id):
    company, _ = scope()
    service.cancel(company, session['user_id'], task_id, request.form)
    flash('Asignación anulada. Se conservaron sus tiempos y evidencias.', 'success')
    return redirect(url_for('tareas_web.detail', task_id=task_id, empresa_id=company))


@tareas_web_bp.post('/asignaciones/<int:task_id>/revisar')
@permission_required('tareas_diarias', 'ver')
@permission_required('tareas_diarias', 'aprobar')
def review(task_id):
    company, _ = scope()
    service.review(company, session['user_id'], task_id, request.form)
    return redirect(url_for('tareas_web.detail', empresa_id=company, task_id=task_id))


@tareas_web_bp.get('/fotos/<int:photo_id>')
@permission_required('tareas_diarias', 'ver')
def photo(photo_id):
    company, _ = scope()
    return private_photo(repo.photo(photo_id, company))
