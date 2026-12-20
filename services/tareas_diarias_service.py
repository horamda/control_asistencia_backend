"""Catálogo, semanas y ejecución individual. Sin borrado físico del historial."""
import calendar
import hashlib
import json
import logging
import re
from datetime import datetime, time, timedelta
from uuid import UUID, uuid4

from repositories import tareas_diarias_repository as repo
from services.carga_service import CargaError as Error, now_local, date_field, text_field, prepare_photos
from services.vacios_service import integer
from services.actividad_operativa_service import ensure_free

FRECUENCIAS = ('diaria', 'semanal', 'quincenal', 'mensual', 'bimestral', 'trimestral', 'semestral', 'anual')
MESES_POR_PERIODO = {'mensual': 1, 'bimestral': 2, 'trimestral': 3, 'semestral': 6, 'anual': 12}
CON_REFERENCIA = ('quincenal', 'bimestral', 'trimestral', 'semestral', 'anual')
DIAS = ('Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo')
MAX_HORARIOS = 24


def parse_hours(value):
    if value is None or value == '':
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            raise Error('Horarios inválidos. Use una lista de horas HH:MM.')
    if not isinstance(value, list) or len(value) > MAX_HORARIOS:
        raise Error(f'Agregue hasta {MAX_HORARIOS} horarios por tarea.')
    if any(not isinstance(hour, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', hour) for hour in value):
        raise Error('Cada horario debe tener formato HH:MM, entre 00:00 y 23:59.')
    if len(value) != len(set(value)):
        raise Error('No repita horarios dentro de la misma tarea.')
    return sorted(value)


def schedule_metadata(task, now=None):
    hour = task.get('hora_programada')
    scheduled = datetime.combine(task['fecha'], time.fromisoformat(hour)) if hour else None
    return dict(hora_programada=hour, programada_at=scheduled,
                atrasada=bool(scheduled and task['estado'] in ('pendiente', 'devuelta') and (now or now_local()) > scheduled))


def monday(value):
    day = date_field(value)
    return day - timedelta(days=day.weekday())


def audit(c, company, entity, entity_id, actor, action, data, *, employee=False, envio=None, digest=None):
    repo.insert(c, 'td_auditoria', dict(empresa_id=company, entidad=entity, entidad_id=entity_id,
        actor_tipo='empleado' if employee else ('web' if actor else 'sistema'), actor_id=actor, accion=action,
        datos=json.dumps(data, ensure_ascii=False, default=str), creado_at=now_local(), envio_id=envio, envio_hash=digest))


def notify(c, task, action, changes=None):
    if changes is not None and action in ('asignada', 'actualizada'):
        changes.append((task['empleado_id'], action))
        return
    from services.push_service import encolar
    encolar(c, task['empresa_id'], [task['empleado_id']], 'tarea_diaria', 'Tareas de FichaYA',
            f"{task['tarea_nombre']} · {task['fecha']} {task.get('hora_programada') or 'sin horario'}: {action}" + (f". Motivo: {task.get('revision_nota', '')}" if action == 'devuelta' else ''),
            {'asignacion_id': task['id'], 'ruta': f"/tareas/{task['id']}", 'accion': action,
             'hora_programada': task.get('hora_programada') or ''},
            f"td:{task['id']}:{task['revision']}:{action}", push=action != 'aprobada')


def save_catalog(company, actor, data, task_id=None):
    name = text_field(data, 'nombre', 120)
    instructions = text_field(data, 'instrucciones', 4000, False)
    frequency = data.get('frecuencia')
    if frequency not in FRECUENCIAS:
        raise Error('Seleccione una periodicidad válida.')
    reference = date_field(data.get('fecha_referencia')) if frequency in CON_REFERENCIA else None
    month_day = integer(data.get('dia_mes'), 'Día del mes', 1, 31) if frequency == 'mensual' else (
        reference.day if frequency in MESES_POR_PERIODO else None)
    unit = text_field(data, 'unidad', 40, False)
    photo = integer(data.get('foto_requerida', 1), 'Foto obligatoria', 0, 1)
    active = integer(data.get('activo', 1), 'Activo', 0, 1)
    priority = data.get('prioridad', 'normal')
    if priority not in ('normal', 'alta'):
        raise Error('Prioridad inválida.')
    values = dict(nombre=name, instrucciones=instructions, frecuencia=frequency, dia_mes=month_day, fecha_referencia=reference,
                  unidad=unit, foto_requerida=photo, activo=active, prioridad=priority)
    if 'horarios' in data or not task_id:
        values['horarios'] = json.dumps(parse_hours(data.get('horarios')))
    with repo.transaction() as c:
        if task_id:
            old = repo.one(c, 'SELECT * FROM td_catalogo WHERE id=%s AND empresa_id=%s FOR UPDATE', (task_id, company))
            if not old:
                raise Error('Tarea no encontrada.', 404)
            if old['revision'] != integer(data.get('revision'), 'Revisión'):
                raise Error('La tarea cambió. Recargue el catálogo.', 409)
            c.execute('UPDATE td_catalogo SET ' + ','.join(f'{key}=%s' for key in values) + ',revision=revision+1 WHERE id=%s', (*values.values(), task_id))
            audit(c, company, 'catalogo', task_id, actor, 'editar', {'antes': old, 'despues': values})
        else:
            task_id = repo.insert(c, 'td_catalogo', dict(empresa_id=company, **values))
            audit(c, company, 'catalogo', task_id, actor, 'crear', values)
    return task_id


def monthly_days(week, month_day):
    return [i for i in range(7) if (week + timedelta(days=i)).day ==
            min(month_day, calendar.monthrange((week + timedelta(days=i)).year, (week + timedelta(days=i)).month)[1])]


def period_days(week, frequency, month_day=None, reference=None):
    """Días habilitados de la semana; la quincena conserva el ciclo al mover un domingo."""
    week = monday(week)
    if frequency == 'diaria':
        return list(range(6))
    if frequency == 'semanal':
        return list(range(7))
    if frequency == 'mensual':
        return monthly_days(week, month_day)
    reference = date_field(reference)
    result = []
    for index in range(7):
        day = week + timedelta(days=index)
        if frequency == 'quincenal':
            if day.weekday() == 6:
                continue
            # Un lunes también puede corresponder al domingo nominal anterior.
            candidates = [day, day - timedelta(days=1)] if day.weekday() == 0 else [day]
            due = any(candidate >= reference and (candidate - reference).days % 15 == 0 for candidate in candidates)
        else:
            interval = MESES_POR_PERIODO[frequency]
            months = (day.year - reference.year) * 12 + day.month - reference.month
            due = day >= reference and months % interval == 0 and day.day == min(
                reference.day, calendar.monthrange(day.year, day.month)[1])
        if due:
            result.append(index)
    return result


def period_description(config):
    frequency = config['frecuencia']
    label = frequency.capitalize()
    if frequency == 'mensual':
        return f"{label} · día {config['dia_mes']}"
    if frequency in CON_REFERENCIA:
        reference = date_field(config['fecha_referencia']).strftime('%d/%m/%Y')
        return f'{label} · desde {reference}'
    return label


def week_detail(company, branch, week):
    week = monday(week)
    with repo.transaction(read_only=True) as c:
        plan = repo.one(c, 'SELECT * FROM td_planes WHERE empresa_id=%s AND sucursal_id=%s AND semana=%s', (company, branch, week))
        rows = repo.all_rows(c, 'SELECT * FROM td_filas WHERE plan_id=%s AND activo=1 ORDER BY id', (plan['id'],)) if plan else []
        tasks = repo.all_rows(c, '''SELECT a.id,a.fila_id,a.fecha,a.estado,a.unidad,a.hora_programada FROM td_asignaciones a
            JOIN td_filas f ON f.id=a.fila_id WHERE f.plan_id=%s ORDER BY a.fecha,a.hora_programada,a.id''', (plan['id'],)) if plan else []
        history = repo.all_rows(c, "SELECT * FROM td_auditoria WHERE empresa_id=%s AND entidad='plan' AND entidad_id=%s ORDER BY id DESC LIMIT 50", (company, plan['id'])) if plan else []
    for row in rows:
        row['horarios'] = parse_hours(row['horarios'])
        previous = next((t for t in tasks if t['fila_id'] == row['id']), None)
        if previous:
            row['unidad'] = previous['unidad']
        row['dias'] = [i for i in range(7) if row['dias'] & (1 << i)]
        row['registros'] = [{'id': t['id'], 'dia': (t['fecha'] - week).days, 'estado': t['estado'], 'hora_programada': t['hora_programada']}
                            for t in tasks if t['fila_id'] == row['id']]
    for entry in history:
        entry['resumen_ui'] = _plan_history_summary(entry.get('datos'))
    return {'plan': plan, 'filas': rows, 'historial': history, 'semana': week, 'revision': plan['revision'] if plan else 0}


def _plan_history_summary(raw):
    """Readable audit metadata; preserve the original audit payload unchanged."""
    try:
        payload = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except (ValueError, TypeError):
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get('despues'), list):
        return None
    return {'asignaciones': sum(1 for row in payload['despues']
                                if isinstance(row, dict) and row.get('activo', True)),
            'repetir': payload.get('repetir')}


def _cancel_assignment(c, task, actor, reason):
    reason = text_field({'motivo': reason}, 'motivo', 2000)
    if task['estado'] not in ('pendiente', 'en_curso', 'pausada', 'devuelta', 'finalizada'):
        raise Error('No puede anular una asignación aprobada o ya anulada.', 409)
    now = now_local()
    c.execute('UPDATE td_pausas SET fin=%s WHERE asignacion_id=%s AND fin IS NULL', (now, task['id']))
    c.execute("""UPDATE td_asignaciones SET estado='cancelada',motivo_anulacion=%s,anulada_at=%s,anulada_por=%s,
        fin=COALESCE(fin,CASE WHEN inicio IS NOT NULL THEN %s ELSE NULL END),revision=revision+1 WHERE id=%s""",
        (reason, now, actor, now, task['id']))
    audit(c, task['empresa_id'], 'asignacion', task['id'], actor, 'anular',
          {'motivo': reason, 'estado_anterior': task['estado']})
    notify(c, dict(task, revision=task['revision'] + 1), 'cancelada')


def cancel(company, actor, task_id, data):
    reason = text_field(data, 'motivo', 2000)
    revision = integer(data.get('revision'), 'Revisión')
    with repo.transaction() as c:
        # Mismo orden de bloqueo que el planificador: plan, luego asignación.
        plan = repo.one(c, '''SELECT p.id FROM td_planes p JOIN td_filas f ON f.plan_id=p.id
            JOIN td_asignaciones a ON a.fila_id=f.id WHERE a.id=%s AND a.empresa_id=%s''', (task_id, company))
        if not plan:
            raise Error('Asignación no encontrada.', 404)
        repo.one(c, 'SELECT id FROM td_planes WHERE id=%s FOR UPDATE', (plan['id'],))
        task = repo.assignment(c, task_id, company, lock=True)
        if task['revision'] != revision:
            raise Error('La asignación cambió. Recargue antes de anular.', 409)
        _cancel_assignment(c, task, actor, reason)
        c.execute('UPDATE td_planes SET revision=revision+1 WHERE id=%s', (plan['id'],))
        audit(c, company, 'plan', plan['id'], actor, 'anular_asignacion', {'asignacion_id': task_id, 'motivo': reason})


def _sync_assignment(c, company, branch, row, employee, catalog, day, selected, actor, cancellation_reason, changes=None):
    existing = repo.all_rows(c, 'SELECT * FROM td_asignaciones WHERE fila_id=%s AND fecha=%s ORDER BY id FOR UPDATE', (row['id'], day))
    by_hour = {task['hora_programada']: task for task in existing}
    desired = (row['horarios'] or [None]) if selected else []
    for task in existing:
        if task['hora_programada'] not in desired:
            _sync_occurrence(c, company, branch, row, employee, catalog, day, False, actor, cancellation_reason, task['hora_programada'], task, changes)
    for hour in desired:
        _sync_occurrence(c, company, branch, row, employee, catalog, day, True, actor, cancellation_reason, hour, by_hour.get(hour), changes)


def _sync_occurrence(c, company, branch, row, employee, catalog, day, selected, actor, cancellation_reason, hour, task, changes=None):
    if not selected:
        if task and task['estado'] != 'cancelada':
            if task['estado'] != 'pendiente':
                raise Error(f"No puede quitar la asignación #{task['id']}: ya fue iniciada o revisada.", 409)
            _cancel_assignment(c, task, actor, cancellation_reason)
        return
    if task:
        if task['estado'] == 'cancelada':
            # Una anulación es definitiva; guardar o repetir la semana no la reactiva.
            return
        changed = task['lugar'] != row['lugar'] or task['cantidad'] != row['cantidad']
        if task['estado'] != 'pendiente':
            if changed:
                raise Error(f"La asignación #{task['id']} ya comenzó; no se puede cambiar su alcance.", 409)
            return
        if changed:
            c.execute("UPDATE td_asignaciones SET estado='pendiente',lugar=%s,cantidad=%s,revision=revision+1 WHERE id=%s",
                      (row['lugar'], row['cantidad'], task['id']))
            audit(c, company, 'asignacion', task['id'], actor, 'actualizar', {'lugar': row['lugar'], 'cantidad': row['cantidad']})
            notify(c, dict(task, revision=task['revision'] + 1), 'actualizada', changes)
        return
    if day < now_local().date():
        raise Error('No se pueden crear nuevas asignaciones para días pasados.')
    if not catalog['activo']:
        raise Error('No se generan nuevas asignaciones de una tarea inactiva.')
    task_id = repo.insert(c, 'td_asignaciones', dict(empresa_id=company, sucursal_id=branch, fila_id=row['id'],
        empleado_id=employee['id'], catalogo_id=catalog['id'], empleado_nombre=f"{employee['apellido']} {employee['nombre']}",
        tarea_nombre=catalog['nombre'], instrucciones=catalog['instrucciones'], fecha=day, hora_programada=hour, lugar=row['lugar'],
        cantidad=row['cantidad'], unidad=catalog['unidad'], foto_requerida=catalog['foto_requerida'], prioridad=catalog['prioridad']))
    audit(c, company, 'asignacion', task_id, actor, 'asignar', {'fila_id': row['id'], 'fecha': day, 'hora_programada': hour, 'empleado_id': employee['id']})
    notify(c, {'id': task_id, 'empresa_id': company, 'empleado_id': employee['id'], 'tarea_nombre': catalog['nombre'],
               'fecha': day, 'hora_programada': hour, 'revision': 0}, 'asignada', changes)


def save_week(company, actor, branch, week, revision, rows, repeat=False, *, only_if_missing=False, cancellation_reason=''):
    branch = integer(branch, 'Sucursal', 1)
    week = monday(week)
    revision = integer(revision, 'Revisión')
    if not isinstance(rows, list) or len(rows) > 200:
        raise Error('La semana admite hasta 200 filas.')
    parsed, keys = [], set()
    for data in rows:
        if not isinstance(data, dict):
            raise Error('Fila inválida.')
        try:
            key = str(UUID(str(data.get('clave'))))
        except (ValueError, TypeError, AttributeError):
            raise Error('Cada fila necesita una clave UUID estable.')
        if key in keys:
            raise Error('Hay filas duplicadas.')
        keys.add(key)
        days = data.get('dias', [])
        if not isinstance(days, list) or len(days) > 7:
            raise Error('Días inválidos.')
        days = sorted({integer(d, 'Día', 0, 6) for d in days})
        parsed.append(dict(clave=key, empleado_id=integer(data.get('empleado_id'), 'Empleado', 1),
            catalogo_id=integer(data.get('catalogo_id'), 'Tarea', 1), dias=days,
            horarios=parse_hours(data['horarios']) if 'horarios' in data else None,
            lugar=text_field(data, 'lugar', 200, False),
            cantidad=integer(data['cantidad'], 'Cantidad', 1) if data.get('cantidad') not in ('', None) else None))
    with repo.transaction() as c:
        if not repo.one(c, 'SELECT id FROM sucursales WHERE id=%s AND empresa_id=%s AND activa=1', (branch, company)):
            raise Error('Sucursal inválida.')
        c.execute('INSERT IGNORE INTO td_planes (empresa_id,sucursal_id,semana,creado_por,creado_at) VALUES (%s,%s,%s,%s,%s)', (company, branch, week, actor, now_local()))
        inserted = c.rowcount == 1
        plan = repo.one(c, 'SELECT * FROM td_planes WHERE empresa_id=%s AND sucursal_id=%s AND semana=%s FOR UPDATE', (company, branch, week))
        if only_if_missing and not inserted:
            return plan['id']
        if plan['revision'] != revision:
            raise Error('Otra persona modificó esta semana. Recargue antes de guardar.', 409)
        old_rows = repo.all_rows(c, 'SELECT * FROM td_filas WHERE plan_id=%s', (plan['id'],))
        old_by_key = {r['clave']: r for r in old_rows}
        changes = []
        occurrence_count = 0
        for row in parsed:
            old = old_by_key.get(row['clave'])
            if old and (old['empleado_id'], old['catalogo_id']) != (row['empleado_id'], row['catalogo_id']):
                raise Error('Para cambiar empleado o tarea, quite la fila pendiente y agregue otra.')
            employee = repo.one(c, 'SELECT * FROM empleados WHERE id=%s AND empresa_id=%s', (row['empleado_id'], company))
            catalog = repo.one(c, 'SELECT * FROM td_catalogo WHERE id=%s AND empresa_id=%s', (row['catalogo_id'], company))
            employee_available = employee and employee['activo'] and employee['sucursal_id'] == branch
            if not employee or not catalog or (not old and (not catalog['activo'] or not employee_available)):
                raise Error('Seleccione empleados activos de la sucursal y tareas habilitadas.')
            if row['horarios'] is None:
                row['horarios'] = parse_hours(old['horarios'] if old else catalog['horarios'])
            # A new daily assignment without an explicit selection starts on the
            # remaining working days. Explicit selections remain valid exceptions.
            if not old and catalog['frecuencia'] == 'diaria' and not row['dias']:
                row['dias'] = [d for d in range(6) if week + timedelta(days=d) >= now_local().date()]
            occurrence_count += len(row['dias']) * max(1, len(row['horarios']))
            if occurrence_count > 2000:
                raise Error('La semana admite hasta 2000 ejecuciones. Reduzca filas, días u horarios.')
            if old and not employee_available and (sum(1 << d for d in row['dias']) != old['dias'] or row['lugar'] != old['lugar'] or row['cantidad'] != old['cantidad'] or row['horarios'] != parse_hours(old['horarios'])):
                raise Error('Un empleado dado de baja o trasladado solo conserva sus registros existentes. Quite la fila para cancelar pendientes.')
            frequency, month_day = (old['frecuencia'], old['dia_mes']) if old else (catalog['frecuencia'], catalog['dia_mes'])
            reference = old['fecha_referencia'] if old else catalog['fecha_referencia']
            if frequency == 'semanal' and len(row['dias']) > 1:
                raise Error(f"{catalog['nombre']}: una tarea semanal se marca una sola vez por fila.")
            allowed_days = period_days(week, frequency, month_day, reference)
            if old and frequency == 'diaria' and old['dias'] & (1 << 6):
                allowed_days = [*allowed_days, 6]  # Preserve legacy Sunday records.
            if any(d not in allowed_days for d in row['dias']):
                raise Error(f"{catalog['nombre']}: los días marcados no corresponden a su periodicidad.")
            mask = sum(1 << d for d in row['dias'])
            values = dict(dias=mask, lugar=row['lugar'], cantidad=row['cantidad'], horarios=json.dumps(row['horarios']), activo=1)
            if old:
                row['id'] = old['id']
                c.execute('UPDATE td_filas SET dias=%s,lugar=%s,cantidad=%s,horarios=%s,activo=1 WHERE id=%s', (mask, row['lugar'], row['cantidad'], values['horarios'], old['id']))
            else:
                row['id'] = repo.insert(c, 'td_filas', dict(plan_id=plan['id'], clave=row['clave'], empleado_id=row['empleado_id'],
                    catalogo_id=row['catalogo_id'], frecuencia=frequency, dia_mes=month_day, fecha_referencia=reference, **values))
            for d in range(7):
                selected = d in row['dias']
                if selected and not catalog['activo'] and (not old or not old['dias'] & (1 << d)):
                    raise Error('No se generan nuevas asignaciones de una tarea inactiva.')
                _sync_assignment(c, company, branch, row, employee, catalog, week + timedelta(days=d), selected, actor, cancellation_reason, changes)
        for old in old_rows:
            if old['clave'] not in keys and old['activo']:
                for d in range(7):
                    _sync_assignment(c, company, branch, old, None, None, week + timedelta(days=d), False, actor, cancellation_reason, changes)
                c.execute('UPDATE td_filas SET activo=0,dias=0 WHERE id=%s', (old['id'],))
        c.execute('UPDATE td_planes SET revision=revision+1,repetir=%s WHERE id=%s', (int(bool(repeat)), plan['id']))
        from services.operaciones_avisos_service import resumen_plan
        resumen_plan(c, company, 'tareas', plan['id'], revision + 1, changes)
        audit(c, company, 'plan', plan['id'], actor, 'guardar', {'antes': old_rows, 'despues': parsed, 'repetir': bool(repeat)})
    return plan['id']


def copy_rows(company, branch, source_week, target_week, *, daily_only=False):
    source = week_detail(company, branch, source_week)
    with repo.transaction(read_only=True) as c:
        employees = {r['id'] for r in repo.all_rows(c, 'SELECT id FROM empleados WHERE empresa_id=%s AND sucursal_id=%s AND activo=1', (company, branch))}
        catalogs = {r['id']: r for r in repo.all_rows(c, 'SELECT * FROM td_catalogo WHERE empresa_id=%s AND activo=1', (company,))}
    result = []
    for row in source['filas']:
        catalog = catalogs.get(row['catalogo_id'])
        if row['empleado_id'] not in employees or not catalog:
            continue
        if daily_only and (row['frecuencia'] != 'diaria' or catalog['frecuencia'] != 'diaria'):
            continue
        days = (list(range(6)) if catalog['frecuencia'] == 'diaria' else row['dias'] if catalog['frecuencia'] == 'semanal' else
                period_days(target_week, catalog['frecuencia'], catalog['dia_mes'], catalog['fecha_referencia']))
        if catalog['frecuencia'] == 'semanal':
            days = days[:1]
        result.append(dict(clave=str(uuid4()), empleado_id=row['empleado_id'], catalogo_id=row['catalogo_id'],
                           horarios=row['horarios'],
                           lugar=row['lugar'], cantidad=row['cantidad'], dias=[d for d in days if target_week + timedelta(days=d) >= now_local().date()]))
    return result


def generate_recurring():
    """Completa semana actual y siguiente; nunca reemplaza una semana ya guardada."""
    current = monday(now_local().date())
    for target in (current, current + timedelta(days=7)):
        with repo.transaction(read_only=True) as c:
            sources = repo.all_rows(c, '''SELECT p.* FROM td_planes p JOIN sucursales s ON s.id=p.sucursal_id AND s.empresa_id=p.empresa_id
                WHERE p.semana<%s AND s.activa=1
                AND (p.repetir=1 OR EXISTS (SELECT 1 FROM td_filas f
                    WHERE f.plan_id=p.id AND f.activo=1 AND f.frecuencia='diaria'))
                AND NOT EXISTS (SELECT 1 FROM td_planes n WHERE n.empresa_id=p.empresa_id AND n.sucursal_id=p.sucursal_id
                    AND n.semana>p.semana AND n.semana<=%s)''', (target, target))
        for source in sources:
            try:
                rows = copy_rows(source['empresa_id'], source['sucursal_id'], source['semana'], target,
                                 daily_only=not source['repetir'])
                save_week(source['empresa_id'], None, source['sucursal_id'], target, 0, rows,
                          bool(source['repetir']), only_if_missing=True)
            except Exception:
                logging.getLogger(__name__).exception('No se pudo repetir el plan %s para %s', source['id'], target)


def metrics(task, pauses):
    end = task['fin'] or now_local()
    total = max(0, (end - task['inicio']).total_seconds()) if task['inicio'] else 0
    paused = sum(max(0, ((p['fin'] or end) - p['inicio']).total_seconds()) for p in pauses if p['intento'] == task['intento'])
    total += task['segundos_acumulados']
    paused += task['segundos_pausa_acumulados']
    return dict(segundos_totales=round(total, 3), segundos_pausa=round(paused, 3), segundos_efectivos=round(max(0, total - paused), 3))


def detail(task_id, company, employee=None):
    with repo.transaction(read_only=True) as c:
        task = repo.assignment(c, task_id, company, employee)
        if not task:
            raise Error('Asignación no encontrada.', 404)
        task['pausas'] = repo.all_rows(c, 'SELECT * FROM td_pausas WHERE asignacion_id=%s ORDER BY id', (task_id,))
        task['evidencias'] = repo.all_rows(c, 'SELECT * FROM td_evidencias WHERE asignacion_id=%s ORDER BY id', (task_id,))
        photos = repo.all_rows(c, 'SELECT f.id,f.evidencia_id FROM td_fotos f JOIN td_evidencias e ON e.id=f.evidencia_id WHERE e.asignacion_id=%s', (task_id,))
        for ev in task['evidencias']:
            ev['fotos'] = [dict(id=p['id'], url=f"/api/v1/mobile/tareas/fotos/{p['id']}") for p in photos if p['evidencia_id'] == ev['id']]
        if employee is None:
            task['historial'] = repo.all_rows(c, "SELECT * FROM td_auditoria WHERE empresa_id=%s AND entidad='asignacion' AND entidad_id=%s ORDER BY id", (company, task_id))
    task['metricas'] = metrics(task, task['pausas'])
    task.pop('horario_clave', None)
    task.update(schedule_metadata(task))
    task['fecha_servidor'] = now_local()
    return task


def command(company, employee, task_id, action, data, files=()):
    if action not in ('ver', 'iniciar', 'pausar', 'reanudar', 'evidencia', 'finalizar', 'no_realizar'):
        raise Error('Acción desconocida.', 404)
    try:
        envio = str(UUID(str(data.get('envio_id'))))
    except (ValueError, TypeError, AttributeError):
        raise Error('envio_id debe ser UUID y conservarse en los reintentos.')
    revision = integer(data.get('revision'), 'Revisión')
    if len(json.dumps(data).encode()) > 16000:
        raise Error('Demasiado texto en el envío.')
    photos = prepare_photos(files)
    if photos and action not in ('evidencia', 'finalizar'):
        raise Error('Las fotos se adjuntan en evidencia o finalizar.')
    digest = hashlib.sha256(json.dumps([action, data, [p['sha256'] for p in photos]], sort_keys=True).encode()).hexdigest()
    with repo.transaction() as c:
        if not repo.one(c, 'SELECT id FROM empleados WHERE id=%s AND empresa_id=%s AND activo=1 FOR UPDATE', (employee, company)):
            raise Error('Empleado no habilitado.', 403)
        task = repo.assignment(c, task_id, company, employee, lock=True)
        if not task:
            raise Error('Asignación no encontrada.', 404)
        previous = repo.one(c, "SELECT envio_hash FROM td_auditoria WHERE entidad='asignacion' AND entidad_id=%s AND envio_id=%s", (task_id, envio))
        if previous:
            if previous['envio_hash'] != digest:
                raise Error('envio_id ya usado con otros datos.', 409)
            return False
        if task['revision'] != revision:
            raise Error('La asignación cambió. Actualice el detalle.', 409)
        state, now = task['estado'], now_local()
        if action == 'ver':
            c.execute('UPDATE td_asignaciones SET visto_at=COALESCE(visto_at,%s) WHERE id=%s', (now, task_id))
        elif action == 'iniciar':
            if state not in ('pendiente', 'devuelta'):
                raise Error('La tarea no está pendiente de inicio.', 409)
            if task['fecha'] > now.date():
                raise Error('No se puede iniciar antes de la fecha asignada.')
            ensure_free(c, company, employee)
            c.execute("UPDATE td_asignaciones SET estado='en_curso',inicio=%s,visto_at=COALESCE(visto_at,%s) WHERE id=%s", (now, now, task_id))
        elif action == 'pausar':
            if state != 'en_curso':
                raise Error('Solo se pausa una tarea en curso.', 409)
            reason = repo.one(c, 'SELECT * FROM cv_motivos WHERE id=%s AND empresa_id=%s AND activo=1', (integer(data.get('motivo_id'), 'Motivo', 1), company))
            if not reason:
                raise Error('Motivo inválido.')
            note = text_field(data, 'observacion', 2000, bool(reason['requiere_observacion']))
            repo.insert(c, 'td_pausas', dict(asignacion_id=task_id, intento=task['intento'], motivo_id=reason['id'],
                motivo_nombre=reason['nombre'], observacion=note, inicio=now))
            c.execute("UPDATE td_asignaciones SET estado='pausada' WHERE id=%s", (task_id,))
        elif action == 'reanudar':
            if state != 'pausada':
                raise Error('La tarea no está pausada.', 409)
            c.execute('UPDATE td_pausas SET fin=%s WHERE asignacion_id=%s AND fin IS NULL', (now, task_id))
            c.execute("UPDATE td_asignaciones SET estado='en_curso' WHERE id=%s", (task_id,))
        else:
            allowed = ('pendiente', 'devuelta', 'en_curso', 'pausada') if action == 'no_realizar' else ('en_curso', 'pausada')
            if state not in allowed:
                raise Error('La tarea no permite esta acción en su estado actual.', 409)
            note = text_field(data, 'observacion', 2000, False)
            if action == 'evidencia' and not note and not photos:
                raise Error('Agregue una observación o una foto.')
            if photos or (note and action == 'evidencia'):
                evidence_id = repo.insert(c, 'td_evidencias', dict(asignacion_id=task_id, intento=task['intento'], observacion=note, creado_at=now))
                for photo in photos:
                    repo.insert(c, 'td_fotos', dict(evidencia_id=evidence_id, contenido=photo['contenido']))
            if action in ('finalizar', 'no_realizar'):
                outcome = 'no_realizada' if action == 'no_realizar' else data.get('resultado', 'completa')
                if outcome not in ('completa', 'incompleta', 'no_realizada') or (outcome != 'completa' and not note):
                    raise Error('Indique el resultado y explique si quedó incompleta o no realizada.')
                if task['foto_requerida'] and outcome == 'completa' and not repo.one(c, '''SELECT f.id FROM td_fotos f
                    JOIN td_evidencias e ON e.id=f.evidencia_id WHERE e.asignacion_id=%s AND e.intento=%s LIMIT 1''', (task_id, task['intento'])):
                    raise Error('Esta tarea requiere al menos una foto del intento actual.')
                actual = integer(data.get('cantidad_real'), 'Cantidad realizada') if task['unidad'] and outcome != 'no_realizada' else None
                if task['cantidad'] is not None and actual != task['cantidad'] and not note:
                    raise Error('Explique la diferencia con la cantidad asignada.')
                c.execute('UPDATE td_pausas SET fin=%s WHERE asignacion_id=%s AND fin IS NULL', (now, task_id))
                c.execute("UPDATE td_asignaciones SET estado='finalizada',fin=%s,resultado=%s,cantidad_real=%s,observacion_cierre=%s WHERE id=%s", (now, outcome, actual, note, task_id))
        c.execute('UPDATE td_asignaciones SET revision=revision+1 WHERE id=%s', (task_id,))
        audit(c, company, 'asignacion', task_id, employee, action, data, employee=True, envio=envio, digest=digest)
    return True


def review(company, actor, task_id, data):
    action = data.get('accion')
    if action not in ('aprobar', 'devolver'):
        raise Error('Acción de revisión inválida.')
    note = text_field(data, 'nota', 2000, action == 'devolver')
    with repo.transaction() as c:
        task = repo.assignment(c, task_id, company, lock=True)
        if not task:
            raise Error('Asignación no encontrada.', 404)
        if task['revision'] != integer(data.get('revision'), 'Revisión') or task['estado'] != 'finalizada':
            raise Error('Solo puede revisar el último cierre pendiente.', 409)
        if action == 'devolver':
            pauses = repo.all_rows(c, 'SELECT * FROM td_pausas WHERE asignacion_id=%s', (task_id,))
            times = metrics(task, pauses)
            c.execute("""UPDATE td_asignaciones SET estado='devuelta',revision_nota=%s,segundos_acumulados=%s,
                segundos_pausa_acumulados=%s,inicio=NULL,fin=NULL,intento=intento+1,resultado=NULL,cantidad_real=NULL,
                observacion_cierre=NULL,revision=revision+1 WHERE id=%s""", (note, times['segundos_totales'], times['segundos_pausa'], task_id))
        else:
            c.execute("UPDATE td_asignaciones SET estado='aprobada',revision_nota=%s,revision=revision+1 WHERE id=%s", (note, task_id))
        audit(c, company, 'asignacion', task_id, actor, action, {'nota': note, 'cierre': task})
        notify(c, dict(task, revision=task['revision'] + 1, revision_nota=note), 'devuelta' if action == 'devolver' else 'aprobada')
