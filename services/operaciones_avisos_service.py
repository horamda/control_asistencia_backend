"""Operational notices: transactional summaries and short-lived scheduled reminders."""
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, time

from repositories import carga_repository as db
from services.carga_service import now_local
from services import push_service as push, push_reglas_service as reglas


def _recordatorio_texto(count, scheduled):
    label = 'tarea programada' if count == 1 else 'tareas programadas'
    return f'Tenés {count} {label} a las {scheduled:%H:%M}.'


def resumen_plan(c, company, module, plan_id, revision, changes):
    grouped = defaultdict(Counter)
    for employee, action in changes:
        grouped[employee][action] += 1
    kind = 'tarea_diaria' if module == 'tareas' else 'vacios_asignacion'
    title = 'Plan de tareas actualizado' if module == 'tareas' else 'Clasificación de vacíos asignada'
    for employee, counts in grouped.items():
        parts = [f"{counts[action]} {label}" for action, label in
                 [('asignada', 'nuevas'), ('actualizada', 'modificadas')] if counts[action]]
        push.encolar(c, company, [employee], kind, title,
                     'Tenés asignaciones: ' + ', '.join(parts) + '. Consultá el plan en Mis tareas.',
                     {'ruta': f'/{module}', 'accion': 'resumen_plan', 'plan_id': plan_id,
                      'cantidad': sum(counts.values()), 'vence_at': (now_local() + timedelta(days=1)).isoformat()},
                     f'{module}:plan:{plan_id}:{revision}:{employee}')


def recordatorios():
    """One durable key per employee and scheduled instant, shared by all workers.

    Reminders are opt-in. Read-only selection is revalidated before actual delivery.
    Never backfill already due reminders after an outage.
    """
    now = now_local()
    if not push.activo():
        return 0
    with db.transaction(read_only=True) as c:
        rows = db.all_rows(c, """SELECT a.id,a.empresa_id,a.empleado_id,a.fecha,a.hora_programada
            FROM td_asignaciones a JOIN empleados e ON e.id=a.empleado_id AND e.empresa_id=a.empresa_id
            WHERE e.activo=1 AND a.estado IN ('pendiente','devuelta') AND a.hora_programada IS NOT NULL
              AND a.fecha BETWEEN %s AND %s""", (now.date(), (now + timedelta(minutes=120)).date()))
    groups = defaultdict(list)
    for row in rows:
        rule = reglas.regla(row['empresa_id'], 'tareas_recordatorio')
        if not rule or not rule['activo']:
            continue
        scheduled = datetime.combine(row['fecha'], time.fromisoformat(row['hora_programada']))
        if now < scheduled <= now + timedelta(minutes=rule['parametro']):
            groups[(row['empresa_id'], row['empleado_id'], scheduled)].append(row['id'])
    total = 0
    for (company, employee, scheduled), ids in groups.items():
        allowed, deferred, _ = reglas.planificar(company, 'tareas_recordatorio', now)
        if not allowed or (deferred and deferred >= scheduled):
            continue
        with db.transaction() as c:
            total += push.encolar(c, company, [employee], 'tareas_recordatorio', 'Tareas próximas',
                _recordatorio_texto(len(ids), scheduled),
                {'ruta': '/tareas', 'accion': 'recordatorio', 'programada_at': scheduled.isoformat(),
                 'vence_at': scheduled.isoformat()},
                f'td:recordatorio:{company}:{employee}:{scheduled:%Y%m%d%H%M}', bandeja=False)
    return total


def preparar_envio(c, envio, now):
    """Return (payload override, discard reason, defer until) for operational pushes."""
    if envio['tipo'] not in ('tarea_diaria', 'vacios_asignacion', 'tareas_recordatorio'):
        return None, None, None
    data = json.loads(envio.get('datos') or '{}')
    deadline = datetime.fromisoformat(data['vence_at']) if data.get('vence_at') else None
    if deadline and deadline <= now:
        return None, 'Aviso vencido', None
    allowed, deferred, _ = reglas.planificar(envio['empresa_id'], reglas.TIPO_REGLA[envio['tipo']], now)
    if not allowed:
        return None, 'Avisos desactivados', None
    if deferred:
        if deadline and deferred >= deadline:
            return None, 'El aviso vence durante el horario de silencio', None
        return None, None, deferred
    if envio['tipo'] != 'tareas_recordatorio':
        return None, None, None
    scheduled = datetime.fromisoformat(data['programada_at'])
    rows = db.all_rows(c, """SELECT a.id FROM td_asignaciones a
        JOIN empleados e ON e.id=a.empleado_id AND e.empresa_id=a.empresa_id
        WHERE a.empresa_id=%s AND a.empleado_id=%s AND e.activo=1
          AND a.estado IN ('pendiente','devuelta') AND a.fecha=%s AND a.hora_programada=%s""",
        (envio['empresa_id'], envio['empleado_id'], scheduled.date(), scheduled.strftime('%H:%M')))
    if not rows:
        return None, 'Las tareas ya no están pendientes en ese horario', None
    data['cantidad'] = str(len(rows))
    data['ruta'] = f"/tareas/{rows[0]['id']}" if len(rows) == 1 else '/tareas'
    return dict(envio, cuerpo=_recordatorio_texto(len(rows), scheduled),
                datos=json.dumps(data)), None, None
