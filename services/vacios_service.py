"""Planificación diaria, cronómetro persistente y evidencia de clasificación."""
import hashlib
import json
from collections import defaultdict
from uuid import UUID

from repositories import vacios_repository as repo
from services.carga_service import CargaError, date_field, now_local, prepare_photos, text_field
from services.actividad_operativa_service import ensure_free
from services import vacios_tramos_service as tramos
from services import vacios_catalogo_service as catalogo
from services import vacios_unidades as units
from services import vacios_kpi_service as kpi_service
from services.vacios_kpi_service import productivity_kpi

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
            'cajones_hora': round(actual * 3600 / effective, 2) if actual is not None and effective > 0 and task['estado'] != 'cancelada' else None,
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
        task['objetivo_general'] = kpi_service.configuration(c, empresa_id, task['fecha'].year, task['fecha'].year)
        task['tramos'] = repo.all_rows(c, 'SELECT * FROM cv_tramos WHERE tarea_id=%s ORDER BY id', (task_id,))
        task['reportes'] = repo.all_rows(c, 'SELECT * FROM cv_reportes WHERE tarea_id=%s ORDER BY id', (task_id,))
        photos = repo.all_rows(c, '''SELECT f.id, f.reporte_id FROM cv_fotos f JOIN cv_reportes r ON r.id=f.reporte_id
            WHERE r.tarea_id=%s ORDER BY f.id''', (task_id,))
        for report in task['reportes']:
            report['fotos'] = [{'id': p['id'], 'url': f"/api/v1/mobile/vacios/fotos/{p['id']}"} for p in photos if p['reporte_id'] == report['id']]
        if empleado_id is None:
            task['eventos'] = repo.all_rows(c, 'SELECT * FROM cv_eventos WHERE tarea_id=%s ORDER BY id', (task_id,))
    now = now_local()
    task['metricas'] = metrics(task, task['pausas'], now)
    task['desglose'] = tramos.breakdown(task, task['tramos'], task['pausas'], now)
    for segment in task['tramos']:
        segment.pop('tarea_abierta', None)
    task['tipo_fijado'] = task['modo_registro'] == 'por_tipo'
    task['tramo_activo_id'] = next((s['id'] for s in task['tramos'] if s['fin'] is None), None)
    task['objetivos'] = json.loads(task.pop('objetivos_snapshot', None) or '[]')
    used_types = {s['tipo'] for s in task['tramos']}
    complete_targets = task['modo_registro'] in ('tramos', 'por_tipo') and bool(used_types) and all(r['objetivo_pallets_hora'] for r in task['desglose'] if r['tipo'] in used_types)
    expected = sum(r['segundos_esperados'] or 0 for r in task['desglose']) if complete_targets and task['estado'] != 'cancelada' else None
    task['metricas']['segundos_esperados'] = expected
    effective = task['metricas']['segundos_efectivos']
    task['metricas']['rendimiento_pct'] = expected / effective * 100 if expected is not None and effective else None
    task['metricas']['desvio_segundos'] = effective - expected if expected is not None else None
    task['kpi_productividad'] = productivity_kpi(task['metricas']['pallets_reales'] or 0, effective, task['objetivo_general']['objetivos'][0]['pallets_hora'])
    if task['estado'] not in ('finalizada', 'aprobada'):
        task['kpi_productividad'] = productivity_kpi(0, 0, task['objetivo_general']['objetivos'][0]['pallets_hora'])
    task['fecha_servidor'] = now
    return task


def create_plan(empresa_id, actor_id, data, assignments):
    fecha = date_field(data.get('fecha'))
    branch = integer(data.get('sucursal_id'), 'Sucursal', 1)
    # Capture the catalog under the same company lock as deactivation and editing.
    with repo.transaction() as c:
        repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (empresa_id,))
        kinds = {r['codigo']: r for r in catalogo.catalog(c, empresa_id, active_only=True)}
        return _create_plan(c, empresa_id, actor_id, data, assignments, fecha, branch, kinds)


def _create_plan(c, empresa_id, actor_id, data, assignments, fecha, branch, kinds):
    selected_unit = units.unit(data.get('unidad_carga', 'pallets'))
    available_by_type = {kind: units.pallets(data.get('pallets_' + kind, 0), selected_unit) for kind in kinds}
    for key,value in data.items():
        if key.startswith('pallets_') and key != 'pallets_disponibles' and key[8:] not in kinds and str(value) not in ('', '0', 'None'):
            raise VaciosError('Un tipo fue anulado o no existe. Recargue la planificación.', 409)
    available = sum(available_by_type.values())
    if available < 0.02:
        raise VaciosError('Informe al menos un cajón disponible en algún tipo.')
    origin = ''
    if not assignments or len(assignments) > 600:
        raise VaciosError('Seleccione entre 1 y 600 asignaciones por tipo.')
    rows = []
    totals = dict.fromkeys(kinds, 0)
    for item in assignments:
        if not isinstance(item, (list, tuple)) or len(item) != 3 or item[2] not in kinds:
            raise VaciosError('Cada asignación requiere operario, cantidad y tipo de envases.')
        eid, qty, kind = integer(item[0], 'Operario', 1), units.pallets(item[1], selected_unit, minimum=1), item[2]
        rows.append((eid, qty, kind))
        totals[kind] += qty
    if len({(eid, kind) for eid, _, kind in rows}) != len(rows):
        raise VaciosError('No repita el mismo operario y tipo dentro de un plan.')
    if len({eid for eid, _, _ in rows}) > 200:
        raise VaciosError('Seleccione hasta 200 operarios.')
    if any(round(totals[kind] * 50) > round(available_by_type[kind] * 50) for kind in kinds):
        raise VaciosError('No asigne más cantidad que la disponible de cada tipo.')
    if not repo.one(c, 'SELECT id FROM sucursales WHERE id=%s AND empresa_id=%s AND activa=1', (branch, empresa_id)):
        raise VaciosError('Sucursal inválida.')
    employees = []
    for eid, qty, kind in rows:
        employee = repo.one(c, 'SELECT * FROM empleados WHERE id=%s AND empresa_id=%s AND sucursal_id=%s AND activo=1', (eid, empresa_id, branch))
        if not employee:
            raise VaciosError('Todos los operarios deben estar activos y pertenecer a la sucursal.')
        employees.append((employee, qty, kind))
    plan_id = repo.insert(c, 'cv_planes', dict(empresa_id=empresa_id, sucursal_id=branch, fecha=fecha,
        pallets_disponibles=available, unidad_carga=selected_unit, procedencia=origin, creado_por=actor_id, creado_at=now_local(),
        **{'pallets_' + kind: available_by_type.get(kind, 0) for kind in TIPOS}))
    for kind, qty in available_by_type.items():
        repo.insert(c, 'cv_plan_tipos', dict(plan_id=plan_id, tipo=kind, pallets_disponibles=qty))
    for employee, qty, kind in employees:
        task_id = repo.insert(c, 'cv_tareas', dict(plan_id=plan_id, empresa_id=empresa_id, empleado_id=employee['id'],
            empleado_nombre=f"{employee['apellido']} {employee['nombre']}", pallets_asignados=qty, unidad_asignacion=selected_unit, tipo=kind, tipo_nombre=kinds[kind]['nombre'], modo_registro='por_tipo'))
        audit(c, task_id, 'web', actor_id, 'asignar', {'pallets': qty, 'cantidad': round(qty * 50) if selected_unit == 'cajones' else qty, 'unidad': selected_unit, 'tipo_envases': kind})
    from services.operaciones_avisos_service import resumen_plan
    resumen_plan(c, empresa_id, 'vacios', plan_id, 0, [(e['id'], 'asignada') for e, _, _ in employees])
    return plan_id


def audit(c, task_id, actor_type, actor_id, action, data, envio_id=None, digest=None):
    repo.insert(c, 'cv_eventos', dict(tarea_id=task_id, actor_tipo=actor_type, actor_id=actor_id, accion=action,
        datos=json.dumps(data, ensure_ascii=False, sort_keys=True), creado_at=now_local(), envio_id=envio_id, envio_hash=digest))


def edit_assignment(company, actor, task_id, data):
    revision = integer(data.get('revision'), 'Revisión')
    employee_id = integer(data.get('empleado_id'), 'Operario', 1)
    selected_unit = units.unit(data.get('unidad_asignacion', 'pallets'))
    qty = units.pallets(data.get('cantidad_asignada', data.get('pallets_asignados')), selected_unit, minimum=1)
    reason = text_field(data, 'motivo', 1000)
    with repo.transaction() as c:
        repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (company,))
        task = repo.detail(c, task_id, company, lock=True)
        if not task:
            raise VaciosError('Asignación no encontrada.', 404)
        if task['revision'] != revision or task['estado'] != 'pendiente' or task['inicio'] is not None or task['modo_registro'] != 'por_tipo':
            raise VaciosError('Solo se corrigen asignaciones por tipo sin iniciar. Recargue el detalle.', 409)
        kind = catalogo.require_type(c, company, data.get('tipo'))
        plan = repo.one(c, 'SELECT * FROM cv_planes WHERE id=%s FOR UPDATE', (task['plan_id'],))
        employee = repo.one(c, 'SELECT * FROM empleados WHERE id=%s AND empresa_id=%s AND sucursal_id=%s AND activo=1',
            (employee_id, company, plan['sucursal_id']))
        if not employee:
            raise VaciosError('El operario debe estar activo y pertenecer a la sucursal del plan.')
        budget = repo.one(c, 'SELECT pallets_disponibles FROM cv_plan_tipos WHERE plan_id=%s AND tipo=%s', (task['plan_id'], kind['codigo']))
        assigned = repo.one(c, "SELECT COALESCE(SUM(pallets_asignados),0) cantidad FROM cv_tareas WHERE plan_id=%s AND tipo=%s AND estado<>'cancelada' AND id<>%s",
            (task['plan_id'], kind['codigo'], task_id))['cantidad']
        if not budget or round((assigned + qty) * 50) > round(budget['pallets_disponibles'] * 50):
            raise VaciosError('La cantidad supera el saldo disponible de ese tipo en el plan.')
        if repo.one(c, 'SELECT id FROM cv_tareas WHERE plan_id=%s AND empleado_id=%s AND tipo=%s AND id<>%s',
            (task['plan_id'], employee_id, kind['codigo'], task_id)):
            raise VaciosError('Ese operario ya tiene una asignación de ese tipo en este plan.', 409)
        c.execute('''UPDATE cv_tareas SET empleado_id=%s,empleado_nombre=%s,pallets_asignados=%s,
            tipo=%s,tipo_nombre=%s,unidad_asignacion=%s,revision=revision+1 WHERE id=%s''',
            (employee_id, f"{employee['apellido']} {employee['nombre']}", qty, kind['codigo'], kind['nombre'], selected_unit, task_id))
        audit(c, task_id, 'web', actor, 'editar_asignacion', dict(motivo=reason,
            anterior={k: task[k] for k in ('empleado_id','tipo','pallets_asignados','unidad_asignacion')},
            nuevo=dict(empleado_id=employee_id, tipo=kind['codigo'], pallets_asignados=qty, unidad_asignacion=selected_unit)))
        from services.push_service import encolar
        for eid in sorted({employee_id, task['empleado_id']}):
            encolar(c, company, [eid], 'vacios_asignacion', 'Asignación actualizada',
                'Se actualizó una asignación de clasificación. Consultá tus tareas.',
                {'asignacion_id': task_id, 'ruta': f'/vacios/{task_id}'}, f'cv:{task_id}:{revision+1}:editar')


def command(empresa_id, empleado_id, task_id, action, data, files=(), *, web_actor_id=None):
    if action not in ('iniciar', 'pausar', 'reanudar', 'finalizar', 'reportar', 'cambiar_tipo'):
        raise VaciosError('Acción desconocida.', 404)
    if web_actor_id is not None and action in ('iniciar', 'cambiar_tipo', 'reportar'):
        raise VaciosError('El operario registra la ejecución, cantidades y evidencias desde FichaYA.', 403)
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
        repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (empresa_id,))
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
        planned_type = task['modo_registro'] == 'por_tipo'
        if planned_type and data.get('tipo_envases') not in (None, task['tipo']):
            raise VaciosError('El tipo fue asignado por el supervisor y no se puede modificar.', 409)
        if planned_type and action == 'cambiar_tipo':
            raise VaciosError('Cada tipo tiene su propia asignación. Finalice esta y abra la correspondiente.', 409)
        segment = repo.one(c, 'SELECT * FROM cv_tramos WHERE tarea_id=%s AND fin IS NULL FOR UPDATE', (task_id,))
        if action == 'iniciar':
            if state != 'pendiente':
                raise VaciosError('Solo se puede iniciar una tarea pendiente.', 409)
            plan = repo.one(c, 'SELECT fecha FROM cv_planes WHERE id=%s', (task['plan_id'],))
            if plan['fecha'] > now.date():
                raise VaciosError('No puede iniciar una asignación de una fecha futura.')
            ensure_free(c, empresa_id, empleado_id)
            kind = task['tipo'] if planned_type else data.get('tipo_envases')
            if not planned_type:
                if not kind:
                    raise VaciosError('Indique tipo_envases antes de iniciar.')
                catalogo.require_type(c, empresa_id, kind)
            c.execute("UPDATE cv_tareas SET estado='en_curso', inicio=%s, tipo=%s WHERE id=%s", (now, kind, task_id))
            repo.one(c, 'SELECT id FROM empresas WHERE id=%s FOR UPDATE', (empresa_id,))
            snapshot = tramos.objectives(c, empresa_id)
            c.execute("UPDATE cv_tareas SET modo_registro=%s, tipo=%s, objetivos_snapshot=%s WHERE id=%s",
                      ('por_tipo' if planned_type else 'tramos', kind if planned_type else None, json.dumps(snapshot), task_id))
            repo.insert(c, 'cv_tramos', dict(tarea_id=task_id, tipo=kind, inicio=now))
        elif action == 'cambiar_tipo':
            if state != 'en_curso' or not segment:
                raise VaciosError('Cambie de tipo con un tramo en curso y sin pausa.', 409)
            kind = data.get('tipo_envases')
            catalogo.require_type(c, empresa_id, kind)
            close_segment(c, segment, now, data)
            repo.insert(c, 'cv_tramos', dict(tarea_id=task_id, tipo=kind, inicio=now))
        elif action == 'pausar':
            if state != 'en_curso':
                raise VaciosError('Solo puede pausar una tarea en curso.', 409)
            reason_id = integer(data.get('motivo_id'), 'Motivo', 1)
            reason = repo.one(c, 'SELECT * FROM cv_motivos WHERE id=%s AND empresa_id=%s AND activo=1', (reason_id, empresa_id))
            if not reason:
                raise VaciosError('Motivo inválido o inactivo.')
            note = text_field(data, 'observacion', 2000, required=bool(reason['requiere_observacion']))
            repo.insert(c, 'cv_pausas', dict(tarea_id=task_id, tramo_id=segment['id'] if segment else None, motivo_id=reason_id, motivo_nombre=reason['nombre'], observacion=note, inicio=now))
            c.execute("UPDATE cv_tareas SET estado='pausada' WHERE id=%s", (task_id,))
        elif action == 'reanudar':
            if state != 'pausada':
                raise VaciosError('La tarea no está pausada.', 409)
            c.execute('UPDATE cv_pausas SET fin=%s WHERE tarea_id=%s AND fin IS NULL', (now, task_id))
            c.execute("UPDATE cv_tareas SET estado='en_curso' WHERE id=%s", (task_id,))
        elif action == 'finalizar':
            if state not in ('en_curso', 'pausada'):
                raise VaciosError('Solo puede finalizar una tarea activa.', 409)
            if task['modo_registro'] in ('tramos', 'por_tipo'):
                if web_actor_id is not None and not planned_type:
                    raise VaciosError('El operario confirma el desglose desde FichaYA.', 403)
                if not segment:
                    raise VaciosError('No hay tramo activo.', 409)
                closing = dict(data)
                if planned_type:
                    closing['observacion_tramo'] = data.get('observacion_tramo') or data.get('observacion', '')
                close_segment(c, segment, now, closing)
                sums = {k: 0 for k in TIPOS}
                for s in repo.all_rows(c, 'SELECT tipo,cajones_reales FROM cv_tramos WHERE tarea_id=%s', (task_id,)):
                    sums[s['tipo']] = sums.get(s['tipo'], 0) + s['cajones_reales']
                submitted = data.get('desglose')
                if planned_type and submitted is None:
                    submitted = sums
                if not isinstance(submitted, dict) or set(submitted) != set(sums):
                    raise VaciosError('Confirme el desglose de cantidades por tipo de envase.')
                if {k: integer(submitted.get(k, 0), k, maximum=2000000000) for k in sums} != sums:
                    raise VaciosError('El desglose no coincide con las cantidades de los tramos.')
                actual = sum(sums.values())
                if actual > 2000000000:
                    raise VaciosError('La cantidad total excede el límite.')
                kind = task['tipo'] if planned_type else None
            else:
                kind = data.get('tipo_envases', task.get('tipo')) if web_actor_id is None else task.get('tipo')
                catalogo.require_type(c, empresa_id, kind, active=False)
                actual = quantity(data)
            note = text_field(data, 'observacion', 2000, required=actual != round(task['pallets_asignados'] * 50))
            c.execute('UPDATE cv_pausas SET fin=%s WHERE tarea_id=%s AND fin IS NULL', (now, task_id))
            c.execute("UPDATE cv_tareas SET estado='finalizada', fin=%s, cajones_reales=%s, observacion_cierre=%s, tipo=%s WHERE id=%s", (now, actual, note, kind, task_id))
        else:
            if state not in ('en_curso', 'pausada', 'finalizada'):
                raise VaciosError('Puede reportar desde el inicio hasta la aprobación.', 409)
            kind = data.get('tipo')
            if kind not in ('faltante', 'observacion'):
                raise VaciosError('Tipo de reporte inválido.')
            note = text_field(data, 'descripcion', 2000)
            report_segment = None
            if task['modo_registro'] in ('tramos', 'por_tipo'):
                report_segment = data.get('tramo_id')
                if planned_type and report_segment is None:
                    report_segment = repo.one(c, 'SELECT id FROM cv_tramos WHERE tarea_id=%s ORDER BY id LIMIT 1', (task_id,))['id']
                report_segment = integer(report_segment, 'Tramo', 1, 9223372036854775807)
                if not repo.one(c, 'SELECT id FROM cv_tramos WHERE id=%s AND tarea_id=%s', (report_segment, task_id)):
                    raise VaciosError('Tramo ajeno a la asignación.', 404)
            amount, unit = None, None
            if kind == 'faltante':
                if not photos:
                    raise VaciosError('Un faltante requiere al menos una foto.')
                amount = integer(data.get('cantidad'), 'Cantidad faltante', 1)
                unit = data.get('unidad')
                if unit not in ('envases', 'cajones'):
                    raise VaciosError('Indique envases o cajones.')
            report_id = repo.insert(c, 'cv_reportes', dict(tarea_id=task_id, tramo_id=report_segment, tipo=kind, descripcion=note,
                cantidad=amount, unidad=unit, camion=text_field(data, 'camion', 120, False),
                cliente=text_field(data, 'cliente', 200, False), referencia=text_field(data, 'referencia', 120, False), creado_at=now))
            for photo in photos:
                repo.insert(c, 'cv_fotos', dict(reporte_id=report_id, contenido=photo['contenido']))
        c.execute('UPDATE cv_tareas SET revision=revision+1 WHERE id=%s', (task_id,))
        audit(c, task_id, 'web' if web_actor_id is not None else 'empleado',
              web_actor_id if web_actor_id is not None else empleado_id, action, payload, envio_id, digest)
    return True


def quantity(data):
    if 'cantidad' in data or 'unidad_carga' in data:
        if 'pallets_completos' in data or 'cajones_adicionales' in data:
            raise VaciosError('Envíe cantidad y unidad, o pallets completos y cajones adicionales, sin mezclar formatos.')
        return units.boxes(data.get('cantidad'), units.unit(data.get('unidad_carga')))
    return integer(data.get('pallets_completos'), 'Pallets completos') * 50 + integer(data.get('cajones_adicionales'), 'Cajones adicionales', 0, 49)


def close_segment(c, segment, now, data):
    actual = quantity(data)
    note = text_field(data, 'observacion_tramo', 2000, required=actual == 0)
    c.execute('UPDATE cv_tramos SET fin=%s,cajones_reales=%s,observacion=%s WHERE id=%s', (now, actual, note, segment['id']))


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


def cancel(empresa_id, actor_id, task_id, data, *, allow_approved=False):
    reason = text_field(data, 'motivo', 2000)
    revision = integer(data.get('revision'), 'Revisión')
    with repo.transaction() as c:
        task = repo.detail(c, task_id, empresa_id, lock=True)
        if not task:
            raise VaciosError('Asignación no encontrada.', 404)
        if task['revision'] != revision:
            raise VaciosError('La asignación cambió. Recargue antes de anular.', 409)
        if task['estado'] == 'aprobada' and not allow_approved:
            raise VaciosError('Para anular una tarea aprobada necesita permiso de aprobación.', 403)
        if task['estado'] not in ('pendiente', 'en_curso', 'pausada', 'finalizada', 'aprobada'):
            raise VaciosError('La asignación ya está anulada.', 409)
        now = now_local()
        c.execute('UPDATE cv_pausas SET fin=%s WHERE tarea_id=%s AND fin IS NULL', (now, task_id))
        c.execute('UPDATE cv_tramos SET fin=%s WHERE tarea_id=%s AND fin IS NULL', (now, task_id))
        c.execute("""UPDATE cv_tareas SET estado='cancelada',motivo_anulacion=%s,anulada_at=%s,anulada_por=%s,
            fin=COALESCE(fin,CASE WHEN inicio IS NOT NULL THEN %s ELSE NULL END),revision=revision+1 WHERE id=%s""",
            (reason, now, actor_id, now, task_id))
        audit(c, task_id, 'web', actor_id, 'anular', {'motivo': reason, 'estado_anterior': task['estado']})
        from services.push_service import encolar
        encolar(c, empresa_id, [task['empleado_id']], 'vacios_asignacion', 'Asignación anulada',
                f'Clasificación de {task["pallets_asignados"]} pallets: asignación anulada. Consultá el motivo en el detalle.',
                {'asignacion_id': task_id, 'ruta': f'/vacios/{task_id}', 'accion': 'cancelada'},
                f'cv:{task_id}:{revision + 1}:cancelada')


def _approve(c, empresa_id, actor_id, task, revision):
    if task['revision'] != revision:
        raise VaciosError(f"La asignación #{task['id']} cambió. Recargue la lista.", 409)
    if task['estado'] != 'finalizada':
        raise VaciosError('Solo se aprueban tareas finalizadas.', 409)
    task_id = task['id']
    c.execute("UPDATE cv_tareas SET estado='aprobada', revision=revision+1 WHERE id=%s", (task_id,))
    from services.push_service import encolar
    message = (f"Se aprobó tu clasificación de {task['cajones_reales'] / 50:g} pallets."
               if task.get('cajones_reales') is not None else 'Se aprobó tu clasificación de vacíos.')
    encolar(c, empresa_id, [task['empleado_id']], 'vacios_asignacion', 'Asignación aprobada',
            message,
            {'asignacion_id': task_id, 'ruta': f'/vacios/{task_id}', 'accion': 'aprobada'},
            f'cv:{task_id}:{revision + 1}:aprobada', push=False)
    audit(c, task_id, 'web', actor_id, 'revisar', {'revision': revision})


def approve_batch(empresa_id, actor_id, selections):
    if not selections or len(selections) > 100:
        raise VaciosError('Seleccione entre 1 y 100 asignaciones para aprobar.')
    parsed = {}
    for value in selections:
        parts = str(value).split(':')
        if len(parts) != 2:
            raise VaciosError('Selección inválida. Recargue la lista.')
        task_id = integer(parts[0], 'Asignación', 1, 9223372036854775807)
        revision = integer(parts[1], 'Revisión')
        if task_id in parsed:
            raise VaciosError('No repita una asignación.')
        parsed[task_id] = revision
    # Una sola transacción: un conflicto revierte también auditoría y notificaciones.
    with repo.transaction() as c:
        for task_id, revision in sorted(parsed.items()):
            task = repo.detail(c, task_id, empresa_id, lock=True)
            if not task:
                raise VaciosError('Asignación no encontrada.', 404)
            _approve(c, empresa_id, actor_id, task, revision)
    return len(parsed)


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
            _approve(c, empresa_id, actor_id, task, revision)
            return
        c.execute('UPDATE cv_tareas SET revision=revision+1 WHERE id=%s', (task_id,))
        audit(c, task_id, 'web', actor_id, 'revisar', {k: v for k, v in data.items() if k != 'csrf_token'})


def dashboard(empresa_id, desde, hasta, *, filters=None):
    with repo.transaction(read_only=True) as c:
        rows = repo.tasks(c, empresa_id, desde=desde, hasta=hasta)
        pauses = repo.all_rows(c, """SELECT x.* FROM cv_pausas x JOIN cv_tareas t ON t.id=x.tarea_id
            JOIN cv_planes p ON p.id=t.plan_id WHERE t.empresa_id=%s AND p.fecha BETWEEN %s AND %s""", (empresa_id, desde, hasta))
        segments = repo.all_rows(c, """SELECT x.* FROM cv_tramos x JOIN cv_tareas t ON t.id=x.tarea_id
            JOIN cv_planes p ON p.id=t.plan_id WHERE t.empresa_id=%s AND p.fecha BETWEEN %s AND %s""", (empresa_id, desde, hasta))
    if filters:
        rows = [t for t in rows if
            (not filters.get('sucursal_id') or t['sucursal_id'] == filters['sucursal_id']) and
            (not filters.get('empleado_id') or t['empleado_id'] == filters['empleado_id']) and
            (not filters.get('tipo') or t['tipo'] == filters['tipo']) and
            (not filters.get('estado') or t['estado'] == filters['estado']) and
            (not filters.get('q') or filters['q'].casefold() in (str(t['id'])+' '+t['empleado_nombre']).casefold())]
    kinds = list(dict.fromkeys([*TIPOS, *[t['tipo'] for t in rows if t.get('tipo')], *[s['tipo'] for s in segments], *[o['tipo'] for t in rows for o in json.loads(t.get('objetivos_snapshot') or '[]')]]))
    by_task, by_segment = defaultdict(list), defaultdict(list)
    for pause in pauses:
        by_task[pause['tarea_id']].append(pause)
    for segment in segments:
        by_segment[segment['tarea_id']].append(segment)
    groups = {}
    for task in rows:
        task['metricas'] = metrics(task, by_task[task['id']])
        task['desglose'] = tramos.breakdown(task, by_segment[task['id']], by_task[task['id']], now_local())
        if task['estado'] == 'cancelada':
            continue
        group = groups.setdefault(task['empleado_id'], dict(empleado_id=task['empleado_id'], nombre=task['empleado_nombre'], asignados=0,
            aprobados=0, cajones=0, segundos=0, pausas=0, pendientes_revision=0, historicos=0,
            pallets_pendientes_aprobacion=0, pallets_realizados=0,
            tipos={k: dict(tipo=k, pallets=0, segundos=0, pausas=0, esperado=0, sin_objetivo=False, asignados=0, aprobados=0, cajones_planificados=0) for k in kinds}))
        group['asignados'] += task['pallets_asignados']
        group['pendientes_revision'] += task['estado'] == 'finalizada'
        if task['estado'] in ('finalizada', 'aprobada'):
            group['pallets_realizados'] += task['metricas']['pallets_reales'] or 0
        if task['estado'] == 'finalizada':
            group['pallets_pendientes_aprobacion'] += task['metricas']['pallets_reales'] or 0
        if task['modo_registro'] == 'por_tipo':
            typed = group['tipos'][task['tipo']]
            typed['asignados'] += task['pallets_asignados']
            if task['estado'] == 'aprobada':
                typed['aprobados'] += task['pallets_asignados']
                typed['cajones_planificados'] += task['cajones_reales'] or 0
        if task['estado'] != 'aprobada':
            continue
        group['aprobados'] += task['pallets_asignados']
        group['cajones'] += task['cajones_reales'] or 0
        group['segundos'] += task['metricas']['segundos_efectivos']
        group['pausas'] += task['metricas']['segundos_pausa']
        if task['modo_registro'] not in ('tramos', 'por_tipo'):
            group['historicos'] += 1
            continue
        for item in task['desglose']:
            target = group['tipos'][item['tipo']]
            target['pallets'] += item['pallets_reales'] or 0
            target['segundos'] += item['segundos_efectivos']
            target['pausas'] += item['segundos_pausa']
            target['esperado'] += item['segundos_esperados'] or 0
            if (item['cajones_reales'] or any(s['tipo'] == item['tipo'] for s in by_segment[task['id']])) and item['objetivo_pallets_hora'] is None:
                target['sin_objetivo'] = True
    for group in groups.values():
        group['pallets'] = group['cajones'] / 50
        group['kpi'] = productivity_kpi(group['pallets'], group['segundos'])
        group['cajones_hora'] = round(group['cajones'] * 3600 / group['segundos'], 2) if group['segundos'] else None
        group['pallets_hora'] = round(group['pallets'] * 3600 / group['segundos'], 2) if group['segundos'] else None
        group['cumplimiento'] = round(group['pallets'] / group['aprobados'] * 100, 1) if group['aprobados'] else None
        group['tipos'] = list(group['tipos'].values())
        for item in group['tipos']:
            item['pallets_hora'] = round(item['pallets'] * 3600 / item['segundos'], 2) if item['segundos'] else None
            item['objetivo'] = round(item['pallets'] * 3600 / item['esperado'], 2) if item['esperado'] and not item['sin_objetivo'] else None
            item['rendimiento'] = round(item['esperado'] / item['segundos'] * 100, 1) if item['segundos'] and not item['sin_objetivo'] else None
            item['desvio'] = item['segundos'] - item['esperado'] if not item['sin_objetivo'] else None
            item['cumplimiento'] = round(item['cajones_planificados'] / 50 / item['aprobados'] * 100, 1) if item['aprobados'] else None
        comparable = not group['historicos'] and not any(t['sin_objetivo'] for t in group['tipos'])
        expected = sum(t['esperado'] for t in group['tipos'])
        group['rendimiento'] = round(expected / group['segundos'] * 100, 1) if comparable and group['segundos'] else None
        group['desvio'] = group['segundos'] - expected if comparable else None
    return rows, sorted(groups.values(), key=lambda group: group['nombre'].strip().casefold())


def type_dashboard(groups):
    result = []
    for kind in dict.fromkeys(t['tipo'] for g in groups for t in g['tipos']):
        entries = [t for g in groups for t in g['tipos'] if t['tipo'] == kind]
        item = dict(tipo=kind, **{field: sum(t[field] for t in entries) for field in
            ('pallets', 'segundos', 'pausas', 'asignados', 'aprobados', 'cajones_planificados', 'esperado')})
        item['pallets_hora'] = round(item['pallets'] * 3600 / item['segundos'], 2) if item['segundos'] else None
        item['cumplimiento'] = round(item['cajones_planificados'] / 50 / item['aprobados'] * 100, 1) if item['aprobados'] else None
        result.append(item)
    return result
