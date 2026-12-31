import datetime as dt

import pytest

from services import cumpleanos_service as birthdays
from services import notificaciones_service as inbox
from services import push_reglas_service as rules
from services import push_service as push
from tests.test_push import clave_rsa, firebase, push_db  # noqa: F401
from tests.test_reuniones import reuniones_db  # noqa: F401
from tests.test_seguridad import database  # noqa: F401


@pytest.fixture
def birthday_db(push_db, monkeypatch):
    clock = {'now': dt.datetime(2026, 12, 31, 8)}
    for module in (birthdays, inbox, rules, push):
        monkeypatch.setattr(module, 'now_local', lambda: clock['now'])
    with birthdays.db.transaction() as c:
        c.execute('ALTER TABLE empleados ADD COLUMN fecha_nacimiento DATE NULL')
        c.execute("UPDATE empleados SET fecha_nacimiento='1990-12-31' WHERE id IN (10,13,20)")
        c.execute('UPDATE empleados SET activo=0 WHERE id=13')
    rules.invalidar()
    yield clock
    rules.invalidar()


def rows(table):
    assert table in ('empleado_notificaciones', 'push_envios')
    with birthdays.db.transaction(read_only=True) as c:
        return birthdays.db.all_rows(c, f'SELECT * FROM {table} ORDER BY id')


def test_birthday_company_scope_inactive_privacy_and_dedup(birthday_db):
    assert birthdays.avisar() == 5
    notices = rows('empleado_notificaciones')
    assert {(r['empresa_id'],r['empleado_id']) for r in notices} == {(1,10),(1,11),(1,12),(1,14),(2,20)}
    assert all('Ana Perez' in r['mensaje'] for r in notices if r['empresa_id'] == 1)
    assert all('1990' not in r['mensaje'] and 'fecha_nacimiento' not in (r['datos'] or '') for r in notices)
    assert all(r['ruta'] == '/notificaciones' and r['referencia_id'] is None for r in notices)
    assert len(rows('push_envios')) == 5
    assert birthdays.avisar() == 0
    birthday_db['now'] = dt.datetime(2026,12,31,18)
    assert birthdays.avisar() == 0
    assert len(rows('empleado_notificaciones')) == 5
    birthday_db['now'] = dt.datetime(2027,12,31,8)
    assert birthdays.avisar() == 5


def test_birthday_hour_and_restart_same_day(birthday_db):
    birthday_db['now'] = dt.datetime(2026,12,31,7,59)
    assert birthdays.avisar() == 0
    assert rows('empleado_notificaciones') == []
    birthday_db['now'] = dt.datetime(2026,12,31,11,20)
    assert birthdays.avisar() == 5
    rules.invalidar()  # A restart loses the cache, not the deduplication records.
    assert birthdays.avisar() == 0


def test_birthday_disabled_and_custom_hour(birthday_db):
    with birthdays.db.transaction() as c:
        c.execute("INSERT INTO push_reglas (empresa_id,clave,activo,destinatarios,momento,parametro,actualizado_at) VALUES (1,'cumpleanos',0,'empresa','inmediato',9,%s)", (birthday_db['now'],))
    rules.invalidar()
    assert birthdays.avisar() == 1  # Only the other company.
    with birthdays.db.transaction() as c:
        c.execute("UPDATE push_reglas SET activo=1 WHERE empresa_id=1 AND clave='cumpleanos'")
    rules.invalidar()
    assert birthdays.avisar() == 0  # Company 1 still waits until 09:00.
    birthday_db['now'] = dt.datetime(2026,12,31,9)
    assert birthdays.avisar() == 4


def test_birthday_keeps_inbox_without_firebase(birthday_db, monkeypatch):
    monkeypatch.setattr(push, 'activo', lambda: False)
    assert birthdays.avisar() == 5
    assert len(rows('empleado_notificaciones')) == 5
    assert rows('push_envios') == []
    assert birthdays.avisar() == 0


def test_february_29_and_no_previous_day_catchup(birthday_db):
    with birthdays.db.transaction() as c:
        c.execute('UPDATE empleados SET fecha_nacimiento=NULL')
        c.execute("UPDATE empleados SET fecha_nacimiento='2000-02-29' WHERE id=10")
    birthday_db['now'] = dt.datetime(2027,2,28,8)
    assert birthdays.avisar() == 4
    birthday_db['now'] = dt.datetime(2027,3,1,8)
    assert birthdays.avisar() == 0
    birthday_db['now'] = dt.datetime(2028,2,28,8)
    assert birthdays.avisar() == 0
    birthday_db['now'] = dt.datetime(2028,2,29,8)
    assert birthdays.avisar() == 4


def test_birthday_catalog_is_enabled_at_eight_and_has_inbox():
    default = rules._defecto(rules.POR_CLAVE['cumpleanos'])
    assert default['activo'] and default['parametro'] == 8
    assert default['destinatarios'] == ['empresa']
    assert inbox.en_bandeja('cumpleanos')


def test_scheduler_registers_birthday_at_five_minute_boundaries(monkeypatch):
    from utils import push_scheduler as scheduler
    jobs = []
    class FakeScheduler:
        def __init__(self, **kwargs):
            assert str(kwargs['timezone']) == 'America/Argentina/Buenos_Aires'
        def add_job(self, callback, trigger, **kwargs):
            jobs.append((callback, trigger, kwargs))
        def start(self):
            pass
    monkeypatch.setattr(scheduler, 'BackgroundScheduler', FakeScheduler)
    monkeypatch.setattr(scheduler, '_scheduler', None)
    scheduler.init_push_scheduler(None)
    job = next(job for job in jobs if job[2]['id'] == 'push_cumpleanos')
    assert job[1] == 'cron' and job[2]['minute'] == '*/5' and job[2]['second'] == 0
    assert job[2]['max_instances'] == 1
