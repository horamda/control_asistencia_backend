"""Planificación diaria, cronómetro persistente y evidencia de clasificación."""
import hashlib
import json
from collections import defaultdict
from uuid import UUID

from repositories import vacios_repository as repo
from services.carga_service import CargaError, date_field, now_local, prepare_photos, text_field
from services.actividad_operativa_service import ensure_free

VaciosError = CargaError
TIPOS = ('propios', 'competencia', 'mixtos')


def integer(value, label, minimum=0, maximum=1000000):
    try:
        if isinstance(value, bool):
            raise ValueError()
        result = int(str(value))
        if not minimum <= result <= maximum:
            raise ValueError()
        return result
    except (ValueError, TypeError):
        raise VaciosError(f'{label}: ingrese un entero entre {minimum} y {maximum}.')


def metrics(task, pauses, now=None):
    now = now or now_local()
    end = task.get('fin') or now
    total = max(0, (end - task['inicio']).total_seconds()) if task.get('inicio') else 0
    paused = sum(max(0, (min(p.get('fin') or end, end) - p['inicio']).total_seconds()) for p in pauses)
    effective = max(0, total - paused)
    actual = task.get('cajones_reales')
    return {'segundos_totales': round(total, 3), 'segundos_pausa': round(paused, 3),
            'segundos_efectivos': round(effective, 3),
            'pallets_reales': actual / 50 if actual is not None else None,
            'cumplimiento_pct': round(actual / (task['pallets_asignados'] * 50) * 100, 2) if actual is not None and task['estado'] != 'cancelada' else None,
            'pallets_hora': round(actual / 50 * 3600 / effective, 2) if actual is not None and effective > 0 and task['estado'] != 'cancelada' else None}


def get_detail(task_id, empresa_id, empleado_id=None):
    with repo.transaction(read_only=True) as c:
        task = repo.detail(c, task_id, empresa_id, empleado_id)
        if not task:
            raise VaciosError('Asignación no encontrada.', 404)
        plan = repo.one(c, 'SELECT * FROM cv_planes WHERE id=%s', (task['plan_id'],))
        task.update({key: plan[key] for key in ('fecha', 'sucursal_id', 'procedencia')})
        task['pausas'] = repo.all_rows(c, 'SELECT * FROM cv_pausas WHERE tarea_id=%s ORDER BY id', (task_id,))
        task['reportes'] = repo.all_rows(c, 'SELECT * FROM cv_reportes WHERE tarea_id=%s ORDER BY id', (task_id,))
        photos = repo.all_rows(c, '''SELECT f.id, f.reporte_id FROM cv_fotos f JOIN cv_reportes r ON r.id=f.reporte_id
            WHERE r.tarea_id=%s ORDER BY f.id''', (task_id,))
        for report in task['reportes']:
            report['fotos'] = [{'id': p['id'], 'url': f"/api/v1/mobile/vacios/fotos/{p['id']}"} for p in photos if p['reporte_id'] == report['id']]
        if empleado_id is None:
            task['eventos'] = repo.all_rows(c, 'SELECT * FROM cv_eventos WHERE tarea_id=%s ORDER BY id', (task_id,))
    task['metricas'] = metrics(task, task['pausas'])
    task['fecha_servidor'] = now_local()
    return task


def create_plan(empresa_id, actor_id, data, assignments):
    fecha = date_field(data.get('fecha'))
    branch = integer(data.get('sucursal_id'), 'Sucursal', 1)
    available = integer(data.get('pallets_disponibles'), 'Pallets disponibles', 1)
    # El origen y las evidencias se identifican durante la ejecución, desde mobile.
    origin = ''
    if not assignments or len(assignments) > 200:
        raise VaciosError('Seleccione entre 1 y 200 operarios.')
    rows = [(integer(eid, 'Operario', 1), integer(qty, 'Pallets asignados', 1)) for eid, qty in assignments]
    if len({eid for eid, _ in rows}) != len(rows) or sum(q for _, q in rows) > available:
        raise VaciosError('No repita operarios ni asigne más pallets que los disponibles.')
    with repo.transaction() as c:
        if not repo.one(c, 'SELECT id FROM sucursales WHERE id=%s AND empresa_id=%s AND activa=1', (branch, empresa_id)):
            raise VaciosError('Sucursal inválida.')
        employees = []
        for eid, qty in rows:
            employee = repo.one(c, 'SELECT * FROM empleados WHERE id=%s AND empresa_id=%s AND sucursal_id=%s AND activo=1', (eid, empresa_id, branch))
            if not employee:
                raise VaciosError('Todos los operarios deben estar activos y pertenecer a la sucursal.')
            employees.append((employee, qty))
        plan_id = repo.insert(c, 'cv_planes', dict(empresa_id=empresa_id, sucursal_id=branch, fecha=fecha,
            pallets_disponibles=available, procedencia=origin, creado_por=actor_id, creado_at=now_local()))
        for employee, qty in employees:
            task_id = repo.insert(c, 'cv_tareas', dict(plan_id=plan_id, empresa_id=empresa_id, empleado_id=employee['id'],
                empleado_nombre=f"{employee['apellido']} {employee['nombre']}", pallets_asignados=qty))
            audit(c, task_id, 'web', actor_id, 'asignar', {'pallets': qty})
    return plan_id


def audit(c, task_id, actor_type, actor_id, action, data, envio_id=None, digest=None):
    repo.insert(c, 'cv_eventos', dict(tarea_id=task_id, actor_tipo=actor_type, actor_id=actor_id, accion=action,
        datos=json.dumps(data, ensure_ascii=False, sort_keys=True), creado_at=now_local(), envio_id=envio_id, envio_hash=digest))


def command(empresa_id, empleado_id, task_id, action, data, files=(), *, web_actor_id=None):
    if action not in ('iniciar', 'pausar', 'reanudar', 'finalizar', 'reportar'):
        raise VaciosError('Acción desconocida.', 404)
    try:
        envio_id = str(UUID(str(data.get('envio_id'))))
    except (ValueError, TypeError, AttributeError):
        raise VaciosError('envio_id debe ser un UUID; consérvelo al reintentar.')
    revision = integer(data.get('revision'), 'Revisión')
    photos = prepare_photos(files)
    if photos and action != 'reportar':
        raise VaciosError('Adjunte fotos mediante reportar.')
    payload = dict(data)
    if len(json.dumps(payload).encode()) > 16000:
        raise VaciosError('Los campos de texto del envío exceden el límite.')
    digest = hashlib.sha256(json.dumps([action, payload, [p['sha256'] for p in photos]], sort_keys=True).encode()).hexdigest()
    with repo.transaction() as c:
        # Serializa también inicios de tareas distintas del mismo empleado.
        employee = repo.one(c, 'SELECT id FROM empleados WHERE id=%s AND empresa_id=%s AND activo=1 FOR UPDATE', (empleado_id, empresa_id))
        if not employee:
            raise VaciosError('Empleado no habilitado.', 403)
        task = repo.detail(c, task_id, empresa_id, empleado_id, lock=True)
        if not task:
            raise VaciosError('Asignación no encontrada.', 404)
        previous = repo.one(c, 'SELECT envio_hash FROM cv_eventos WHERE tarea_id=%s AND envio_id=%s', (task_id, envio_id))
        if previous:
            if previous['envio_hash'] != digest:
                raise VaciosError('El envio_id ya fue utilizado con otros datos.', 409)
            return False
        if task['revision'] != revision:
            raise VaciosError('La asignación cambió. Actualice el detalle antes de continuar.', 409)
        state, now = task['estado'], now_local()
        if action == 'iniciar':
            if state != 'pendiente':
                raise VaciosError('Solo se puede iniciar una tarea pendiente.', 409)
            plan = repo.one(c, 'SELECT fecha FROM cv_planes WHERE id=%s', (task['plan_id'],))
            if plan['fecha'] > now.date():
                raise VaciosError('No puede iniciar una asignación de una fecha futura.')
            ensure_free(c, empresa_id, empleado_id)
            kind = data.get('tipo_envases') if web_actor_id is None else None
            if web_actor_id is None and kind not in TIPOS:
                raise VaciosError('Indique tipo_envases: propios, competencia o mixtos.')
            c.execute("UPDATE cv_tareas SET estado='en_curso', inicio=%s, tipo=%s WHERE id=%s", (now, kind, task_id))
        elif action == 'pausar':
            if state != 'en_curso':
                raise VaciosError('Solo puede pausar una tarea en curso.', 409)
            reason_id = integer(data.get('motivo_id'), 'Motivo', 1)
            reason = repo.one(c, 'SELECT * FROM cv_motivos WHERE id=%s AND empresa_id=%s AND activo=1', (reason_id, empresa_id))
            if not reason:
                raise VaciosError('Motivo inválido o inactivo.')
            note = text_field(data, 'observacion', 2000, required=bool(reason['requiere_observacion']))
            repo.insert(c, 'cv_pausas', dict(tarea_id=task_id, motivo_id=reason_id, motivo_nombre=reason['nombre'], observacion=note, inicio=now))
            c.execute("UPDATE cv_tareas SET estado='pausada' WHERE id=%s", (task_id,))
        elif action == 'reanudar':
            if state != 'pausada':
                raise VaciosError('La tarea no está pausada.', 409)
            c.execute('UPDATE cv_pausas SET fin=%s WHERE tarea_id=%s AND fin IS NULL', (now, task_id))
            c.execute("UPDATE cv_tareas SET estado='en_curso' WHERE id=%s", (task_id,))
        elif action == 'finalizar':
            if state not in ('en_curso', 'pausada'):
                raise VaciosError('Solo puede finalizar una tarea activa.', 409)
            kind = data.get('tipo_envases', task.get('tipo')) if web_actor_id is None else task.get('tipo')
            if kind not in TIPOS:
                raise VaciosError('El operario debe informar el tipo de envases desde FichaYA antes de cerrar.')
            pallets = integer(data.get('pallets_completos'), 'Pallets completos')
            extra = integer(data.get('cajones_adicionales'), 'Cajones adicionales', 0, 49)
            actual = pallets * 50 + extra
            note = text_field(data, 'observacion', 2000, required=actual != task['pallets_asignados'] * 50)
            c.execute('UPDATE cv_pausas SET fin=%s WHERE tarea_id=%s AND fin IS NULL', (now, task_id))
            c.execute("UPDATE cv_tareas SET estado='finalizada', fin=%s, cajones_reales=%s, observacion_cierre=%s, tipo=%s WHERE id=%s", (now, actual, note, kind, task_id))
        else:
            if state not in ('en_curso', 'pausada', 'finalizada'):
                raise VaciosError('Puede reportar desde el inicio hasta la aprobación.', 409)
            kind = data.get('tipo')
            if kind not in ('faltante', 'observacion'):
                raise VaciosError('Tipo de reporte inválido.')
            note = text_field(data, 'descripcion', 2000)
            amount, unit = None, None
            if kind == 'faltante':
                if not photos:
                    raise VaciosError('Un faltante requiere al menos una foto.')
                amount = integer(data.get('cantidad'), 'Cantidad faltante', 1)
                unit = data.get('unidad')
                if unit not in ('envases', 'cajones'):
                    raise VaciosError('Indique envases o cajones.')
            report_id = repo.insert(c, 'cv_reportes', dict(tarea_id=task_id, tipo=kind, descripcion=note,
                cantidad=amount, unidad=unit, camion=text_field(data, 'camion', 120, False),
                cliente=text_field(data, 'cliente', 200, False), referencia=text_field(data, 'referencia', 120, False), creado_at=now))
            for photo in photos:
                repo.insert(c, 'cv_fotos', dict(reporte_id=report_id, contenido=photo['contenido']))
        c.execute('UPDATE cv_tareas SET revision=revision+1 WHERE id=%s', (task_id,))
        audit(c, task_id, 'web' if web_actor_id is not None else 'empleado',
              web_actor_id if web_actor_id is not None else empleado_id, action, payload, envio_id, digest)
    return True


def save_reason(empresa_id, data):
    name = text_field(data, 'nombre', 100)
    required = integer(data.get('requiere_observacion', 0), 'Observación obligatoria', 0, 1)
    active = integer(data.get('activo', 1), 'Activo', 0, 1)
    with repo.transaction() as c:
        if data.get('id'):
            rid = integer(data['id'], 'Motivo', 1)
            if not repo.one(c, 'SELECT id FROM cv_motivos WHERE id=%s AND empresa_id=%s FOR UPDATE', (rid, empresa_id)):
                raise VaciosError('Motivo no encontrado.', 404)
            c.execute('UPDATE cv_motivos SET nombre=%s, requiere_observacion=%s, activo=%s WHERE id=%s', (name, required, active, rid))
        else:
            repo.insert(c, 'cv_motivos', dict(empresa_id=empresa_id, nombre=name, requiere_observacion=required, activo=active))


def cancel(empresa_id, actor_id, task_id, data):
    reason = text_field(data, 'motivo', 2000)
    revision = integer(data.get('revision'), 'Revisión')
    with repo.transaction() as c:
        task = repo.detail(c, task_id, empresa_id, lock=True)
        if not task:
            raise VaciosError('Asignación no encontrada.', 404)
        if task['revision'] != revision:
            raise VaciosError('La asignación cambió. Recargue antes de anular.', 409)
        if task['estado'] not in ('pendiente', 'en_curso', 'pausada', 'finalizada'):
            raise VaciosError('No puede anular una asignación aprobada o ya anulada.', 409)
        now = now_local()
        c.execute('UPDATE cv_pausas SET fin=%s WHERE tarea_id=%s AND fin IS NULL', (now, task_id))
        c.execute("""UPDATE cv_tareas SET estado='cancelada',motivo_anulacion=%s,anulada_at=%s,anulada_por=%s,
            fin=COALESCE(fin,CASE WHEN inicio IS NOT NULL THEN %s ELSE NULL END),revision=revision+1 WHERE id=%s""",
            (reason, now, actor_id, now, task_id))
        audit(c, task_id, 'web', actor_id, 'anular', {'motivo': reason, 'estado_anterior': task['estado']})
        from services.push_service import encolar
        encolar(c, empresa_id, [task['empleado_id']], 'vacios_asignacion', 'Asignación anulada',
                f'Clasificación de {task["pallets_asignados"]} pallets: asignación anulada. Consultá el motivo en el detalle.',
                {'asignacion_id': task_id, 'ruta': f'/vacios/{task_id}', 'accion': 'cancelada'},
                f'cv:{task_id}:{revision + 1}:cancelada')


def review(empresa_id, actor_id, task_id, data):
    revision = integer(data.get('revision'), 'Revisión')
    with repo.transaction() as c:
        task = repo.detail(c, task_id, empresa_id, lock=True)
        if not task:
            raise VaciosError('Asignación no encontrada.', 404)
        if task['revision'] != revision:
            raise VaciosError('El registro cambió. Recargue el detalle.', 409)
        if data.get('reporte_id'):
            rid = integer(data['reporte_id'], 'Reporte', 1)
            status = data.get('estado')
            if status not in ('confirmado', 'descartado'):
                raise VaciosError('Estado inválido.')
            note = text_field(data, 'resolucion', 2000)
            if not repo.one(c, "SELECT id FROM cv_reportes WHERE id=%s AND tarea_id=%s AND tipo='faltante'", (rid, task_id)):
                raise VaciosError('Faltante no encontrado.', 404)
            c.execute('UPDATE cv_reportes SET estado=%s, resolucion=%s WHERE id=%s', (status, note, rid))
        else:
            if task['estado'] != 'finalizada':
                raise VaciosError('Solo se aprueban tareas finalizadas.', 409)
            c.execute("UPDATE cv_tareas SET estado='aprobada' WHERE id=%s", (task_id,))
        c.execute('UPDATE cv_tareas SET revision=revision+1 WHERE id=%s', (task_id,))
        audit(c, task_id, 'web', actor_id, 'revisar', {k: v for k, v in data.items() if k != 'csrf_token'})


def dashboard(empresa_id, desde, hasta):
    with repo.transaction(read_only=True) as c:
        rows = repo.tasks(c, empresa_id, desde=desde, hasta=hasta)
        pauses = repo.all_rows(c, '''SELECT x.* FROM cv_pausas x JOIN cv_tareas t ON t.id=x.tarea_id
            JOIN cv_planes p ON p.id=t.plan_id WHERE t.empresa_id=%s AND p.fecha BETWEEN %s AND %s''', (empresa_id, desde, hasta))
    by_task = defaultdict(list)
    for pause in pauses:
        by_task[pause['tarea_id']].append(pause)
    groups = {}
    for task in rows:
        task['metricas'] = metrics(task, by_task[task['id']])
        if task['estado'] == 'cancelada':
            continue
        key = (task['empleado_id'], task['tipo'])
        group = groups.setdefault(key, dict(nombre=task['empleado_nombre'], tipo=task['tipo'], asignados=0,
            aprobados=0, cajones=0, segundos=0, pausas=0, pendientes_revision=0))
        group['asignados'] += task['pallets_asignados']
        group['pendientes_revision'] += task['estado'] == 'finalizada'
        if task['estado'] == 'aprobada':
            group['aprobados'] += task['pallets_asignados']
            group['cajones'] += task['cajones_reales']
            group['segundos'] += task['metricas']['segundos_efectivos']
            group['pausas'] += task['metricas']['segundos_pausa']
    for group in groups.values():
        group['pallets'] = group['cajones'] / 50
        group['pallets_hora'] = round(group['pallets'] * 3600 / group['segundos'], 2) if group['segundos'] else None
        group['cumplimiento'] = round(group['pallets'] / group['aprobados'] * 100, 1) if group['aprobados'] else None
    return rows, list(groups.values())
