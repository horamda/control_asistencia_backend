"""Operational delivery tests against the isolated module database; never FCM."""
import json
from datetime import datetime, timedelta, time
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.test_vacios_integration import database  # noqa: F401
from tests.test_tareas_diarias import daily_db, catalog, row, tasks  # noqa: F401
from services import operaciones_avisos_service as notices
from services import push_service as push, push_reglas_service as rules
from services import tareas_diarias_service as daily, vacios_service as bottles
from repositories import carga_repository as db


@pytest.fixture
def operational_db(daily_db, monkeypatch):
    from scripts.migrate_20261016_05_push import migrate_cursor as base
    from scripts.migrate_20261016_11_push_acuses import migrate_cursor as receipts
    from scripts.migrate_20261017_01_push_reglas import migrate_cursor as config
    with db.transaction() as c:
        base(c)
        receipts(c)
        config(c)
    clock = [datetime(2026, 12, 15, 8)]
    for module in (notices, push, daily, bottles, rules):
        monkeypatch.setattr(module, 'now_local', lambda: clock[0])
    monkeypatch.setattr(push, 'activo', lambda: True)
    monkeypatch.setattr(push, 'credenciales', lambda: {'project_id': 'test-only'})
    monkeypatch.setattr(push, '_post', lambda *a, **k: pytest.fail('Real FCM calls prohibited'))
    settings = {m['clave']: rules._defecto(m) for m in rules.CATALOGO}
    silence = [None, None]
    monkeypatch.setattr(rules, 'configuracion', lambda company: (settings, tuple(silence)))
    push.registrar_dispositivo({'id': 10, 'empresa_id': 1}, 'test-device-' + 'x' * 40, 'android')
    return clock, settings, silence


def rows(table):
    with db.transaction(read_only=True) as c:
        return db.all_rows(c, f'SELECT * FROM {table} ORDER BY id')


def send():
    sent = []
    push.procesar_cola(enviar=lambda cred, token, title, body, data: (sent.append((title, body, data)) or (True, None, False)))
    return sent


def plan(hours=('08:10',), employee=10, days=(1,)):
    item = row(catalog(foto_requerida=0), days=list(days), employee=employee, horarios=list(hours))
    daily.save_week(1, 99, 1, '2026-12-14', 0, [item])
    return item


def reminders_only(settings):
    settings['tareas_recordatorio']['activo'] = True
    with db.transaction() as c:
        c.execute('DELETE FROM push_envios')


def test_fifteen_occurrences_one_summary_and_noop_does_not_notify(operational_db):
    item = plan(hours=('08:10', '12:00', '18:00'), days=(1, 2, 3, 4, 5))
    assert len(tasks()) == 15
    assert len(rows('push_envios')) == len(rows('empleado_notificaciones')) == 1
    assert '15 nuevas' in rows('push_envios')[0]['cuerpo']
    daily.save_week(1, 99, 1, '2026-12-14', 1, [item])
    assert len(rows('push_envios')) == 1
    item['lugar'] = 'Otro sector'
    daily.save_week(1, 99, 1, '2026-12-14', 2, [item])
    assert len(rows('push_envios')) == 2
    assert '15 modificadas' in rows('push_envios')[1]['cuerpo']


def test_vacios_grouped_per_employee_and_approval_inbox_only(operational_db):
    bottles.create_plan(1, 99, dict(fecha='2026-12-15', sucursal_id=1,
        pallets_propios=2, pallets_mixtos=1, pallets_competencia=1),
        [(10, 1, 'propios'), (10, 1, 'mixtos'), (10, 1, 'competencia'), (11, 1, 'propios')])
    assert len(rows('push_envios')) == 2
    task = rows('cv_tareas')[0]
    with db.transaction() as c:
        c.execute("UPDATE cv_tareas SET estado='finalizada' WHERE id=%s", (task['id'],))
    bottles.review(1, 99, task['id'], {'revision': 0})
    assert len(rows('push_envios')) == 2
    assert len(rows('empleado_notificaciones')) == 3
    assert json.loads(rows('empleado_notificaciones')[-1]['datos'])['accion'] == 'aprobada'


def test_muted_push_still_keeps_inbox(operational_db):
    _, settings, _ = operational_db
    settings['tareas_diarias']['activo'] = False
    plan()
    assert rows('push_envios') == []
    assert len(rows('empleado_notificaciones')) == 1


def test_approval_inbox_only_return_includes_reason(operational_db):
    plan()
    task = tasks()[0]
    with db.transaction() as c:
        c.execute("UPDATE td_asignaciones SET estado='finalizada' WHERE id=%s", (task['id'],))
    daily.review(1, 99, task['id'], dict(revision=0, accion='devolver', nota='Falta limpiar el sector norte'))
    assert 'Falta limpiar el sector norte' in rows('push_envios')[-1]['cuerpo']
    with db.transaction() as c:
        c.execute("UPDATE td_asignaciones SET estado='finalizada' WHERE id=%s", (task['id'],))
    daily.review(1, 99, task['id'], dict(revision=1, accion='aprobar', nota=''))
    assert len(rows('push_envios')) == 2
    assert len(rows('empleado_notificaciones')) == 3


def test_reminders_opt_in_grouped_and_concurrent_deduplication(operational_db):
    _, settings, _ = operational_db
    item = plan()
    second = row(catalog(), horarios=['08:10'])
    daily.save_week(1, 99, 1, '2026-12-14', 1, [item, second])
    assert notices.recordatorios() == 0
    reminders_only(settings)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: notices.recordatorios(), range(2)))
    assert len(rows('push_envios')) == 1
    assert len(rows('empleado_notificaciones')) == 2  # reminders do not pollute inbox
    delivered = send()
    assert len(delivered) == 1
    assert delivered[0][2]['cantidad'] == '2'
    assert delivered[0][2]['ruta'] == '/tareas'


@pytest.mark.parametrize('change', ['started', 'cancelled', 'rescheduled', 'disabled', 'expired', 'other_employee', 'other_company'])
def test_revalidate_before_delivery(operational_db, change):
    clock, settings, _ = operational_db
    plan()
    reminders_only(settings)
    notices.recordatorios()
    with db.transaction() as c:
        changes = {
            'started': "estado='en_curso'", 'cancelled': "estado='cancelada'",
            'rescheduled': "hora_programada='09:00'", 'other_employee': 'empleado_id=11',
            'other_company': 'empresa_id=2',
        }
        if change in changes:
            c.execute('UPDATE td_asignaciones SET ' + changes[change])
    if change == 'disabled':
        settings['tareas_recordatorio']['activo'] = False
    if change == 'expired':
        clock[0] += timedelta(minutes=10)
    assert send() == []
    assert rows('push_envios')[0]['estado'] == 'descartado'


def test_partial_reminder_updates_count_and_destination(operational_db):
    _, settings, _ = operational_db
    item = plan()
    daily.save_week(1, 99, 1, '2026-12-14', 1, [item, row(catalog(), horarios=['08:10'])])
    reminders_only(settings)
    notices.recordatorios()
    first, second = tasks()
    with db.transaction() as c:
        c.execute("UPDATE td_asignaciones SET estado='cancelada' WHERE id=%s", (first['id'],))
    [delivery] = send()
    assert delivery[2]['cantidad'] == '1'
    assert delivery[2]['ruta'] == f"/tareas/{second['id']}"


def test_silence_and_expiry(operational_db):
    clock, settings, silence = operational_db
    silence[:] = [time(7), time(9)]
    plan()
    assert rows('push_envios')[0]['programado_para'] == datetime(2026, 12, 15, 9)
    assert send() == []
    reminders_only(settings)
    assert notices.recordatorios() == 0  # would expire while silenced
    silence[:] = [None, None]
    notices.recordatorios()
    # Changing silence after queueing is checked again by the sender.
    silence[:] = [time(7), time(9)]
    assert send() == []
    assert rows('push_envios')[0]['estado'] == 'descartado'
    clock[0] += timedelta(minutes=11)
    assert notices.recordatorios() == 0


def test_expired_summary_not_sent(operational_db):
    clock, _, _ = operational_db
    plan()
    clock[0] += timedelta(days=2)
    assert send() == []
    assert rows('push_envios')[0]['estado'] == 'descartado'


def test_next_day_reminder_across_midnight(operational_db):
    clock, settings, _ = operational_db
    clock[0] = datetime(2026, 12, 15, 23, 55)
    plan(hours=('00:05',), days=(2,))
    reminders_only(settings)
    assert notices.recordatorios() == 1
    [delivery] = send()
    assert delivery[2]['programada_at'] == '2026-12-16T00:05:00'


def test_failed_plan_rolls_back_assignments_and_notices(operational_db):
    first = row(catalog(), horarios=['08:10'])
    invalid = row(catalog(), employee=20)  # employee from another company
    with pytest.raises(daily.Error):
        daily.save_week(1, 99, 1, '2026-12-14', 0, [first, invalid])
    assert tasks() == []
    assert rows('push_envios') == rows('empleado_notificaciones') == []


def test_fcm_lifetime_matches_deadline(monkeypatch):
    monkeypatch.setattr(push, 'now_local', lambda: datetime(2026, 12, 15, 8))
    result = push._mensaje('token', 'title', 'body', {'vence_at': '2026-12-15T08:10:00'})['message']
    assert result['android']['ttl'] == '600s'
    assert result['webpush']['headers']['TTL'] == '600'
