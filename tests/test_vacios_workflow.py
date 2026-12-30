from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
import sqlite3

import pytest
from flask import Flask, render_template
from jinja2 import ChoiceLoader, DictLoader

from services import vacios_service as service
from services import push_service
from web.vacios import routes as web
from web.auth import decorators as auth
from tests.test_vacios_integration import database, plan, payload


@pytest.fixture
def approval_db(monkeypatch):
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.executescript('''CREATE TABLE cv_tareas (id INTEGER PRIMARY KEY, empresa_id INTEGER,
        empleado_id INTEGER, pallets_asignados INTEGER, estado TEXT, revision INTEGER);
        CREATE TABLE events (task_id INTEGER, kind TEXT);
        INSERT INTO cv_tareas VALUES (1,1,10,5,'finalizada',2),(2,1,11,4,'finalizada',3),
        (3,2,12,9,'finalizada',1),(4,1,13,3,'en_curso',1);''')

    class Cursor:
        def execute(self, sql, args=()):
            self.result = db.execute(sql.replace('%s', '?').replace(' FOR UPDATE', ''), args)

        def fetchone(self):
            row = self.result.fetchone()
            return dict(row) if row else None

    @contextmanager
    def transaction(**kwargs):
        try:
            yield Cursor()
            db.commit()
        except Exception:
            db.rollback()
            raise

    monkeypatch.setattr(service.repo, 'transaction', transaction)
    monkeypatch.setattr(service, 'audit', lambda c, tid, *a: c.execute('INSERT INTO events VALUES (%s,%s)', (tid, 'audit')))
    monkeypatch.setattr(push_service, 'encolar', lambda c, *a, **kw: c.execute('INSERT INTO events VALUES (%s,%s)', (a[5]['asignacion_id'], 'notification')))
    yield db
    db.close()


def test_batch_approves_once_and_keeps_individual_audit(approval_db):
    assert service.approve_batch(1, 99, ['2:3', '1:2']) == 2
    assert [tuple(r) for r in approval_db.execute('SELECT estado, revision FROM cv_tareas WHERE id IN (1,2) ORDER BY id')] == [('aprobada', 3), ('aprobada', 4)]
    assert approval_db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 4
    with pytest.raises(service.VaciosError):
        service.approve_batch(1, 99, ['1:2'])
    assert approval_db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 4


@pytest.mark.parametrize('selection', [['1:2','2:0'], ['1:2','3:1'], ['1:2','4:1'], ['1:2','999:0']])
def test_batch_conflict_rolls_back_entire_selection(approval_db, selection):
    with pytest.raises(service.VaciosError):
        service.approve_batch(1, 99, selection)
    assert tuple(approval_db.execute('SELECT estado,revision FROM cv_tareas WHERE id=1').fetchone()) == ('finalizada', 2)
    assert approval_db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 0


@pytest.mark.parametrize('selection', [[], ['1:2','1:2'], ['bad'], ['-1:0'], ['1:-1'], ['1:2'] * 101])
def test_batch_invalid_selection(approval_db, selection):
    with pytest.raises(service.VaciosError):
        service.approve_batch(1, 99, selection)


def test_batch_notification_failure_rolls_back(approval_db, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('notification unavailable')
    monkeypatch.setattr(push_service, 'encolar', fail)
    with pytest.raises(RuntimeError):
        service.approve_batch(1, 99, ['1:2'])
    assert tuple(approval_db.execute('SELECT estado,revision FROM cv_tareas WHERE id=1').fetchone()) == ('finalizada', 2)


def test_approval_notification_uses_actual_production(approval_db, monkeypatch):
    approval_db.execute('ALTER TABLE cv_tareas ADD COLUMN cajones_reales INTEGER DEFAULT 350')
    messages = []
    monkeypatch.setattr(push_service, 'encolar', lambda c, *a, **kw: messages.append(a[4]))
    service.approve_batch(1, 99, ['1:2'])
    assert messages == ['Se aprobó tu clasificación de 7 pallets.']


def test_batch_mysql_lifecycle_and_conflict(database, monkeypatch):
    tasks = plan()
    for task in tasks:
        service.command(1, task['empleado_id'], task['id'], 'iniciar', payload(0))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026,12,15,10))
    for task in tasks:
        service.command(1, task['empleado_id'], task['id'], 'finalizar', payload(1, pallets_completos=10, cajones_adicionales=0))
    with pytest.raises(service.VaciosError):
        service.approve_batch(1, 99, [f"{tasks[0]['id']}:2", f"{tasks[1]['id']}:1"])
    assert all(service.get_detail(t['id'], 1)['estado'] == 'finalizada' for t in tasks)
    assert service.approve_batch(1, 99, [f"{t['id']}:2" for t in tasks]) == 2
    _, groups = service.dashboard(1, '2026-12-15', '2026-12-15')
    assert sum(g['pallets'] for g in groups) == 20
    assert sum(g['pallets_pendientes_aprobacion'] for g in groups) == 0
    assert all(g['pallets_hora'] == 5 for g in groups)
    first = tasks[0]['id']
    before = service.get_detail(first, 1)
    with pytest.raises(service.VaciosError) as denied:
        service.cancel(1, 99, first, dict(revision=3, motivo='Carga incorrecta'))
    assert denied.value.status == 403
    with pytest.raises(service.VaciosError):
        service.cancel(1, 99, first, dict(revision=3, motivo='   '), allow_approved=True)
    service.cancel(1, 99, first, dict(revision=3, motivo='Carga incorrecta'), allow_approved=True)
    after = service.get_detail(first, 1)
    assert after['estado'] == 'cancelada'
    assert after['motivo_anulacion'] == 'Carga incorrecta'
    assert after['anulada_por'] == 99
    assert after['cajones_reales'] == before['cajones_reales']
    assert after['inicio'] == before['inicio'] and after['fin'] == before['fin']
    assert after['eventos'][-1]['accion'] == 'anular'
    _, groups = service.dashboard(1, '2026-12-15', '2026-12-15')
    assert sum(g['pallets'] for g in groups) == 10
    assert sum(g['asignados'] for g in groups) == 10
    assert sum(g['pallets_realizados'] for g in groups) == 10
    assert sum(g['segundos'] for g in groups) == 7200
    with pytest.raises(service.VaciosError):
        service.approve_batch(1, 99, [f'{first}:4'])


def sample_dashboard(monkeypatch):
    start = datetime(2026, 12, 29, 8)
    rows = []
    for tid, employee, status, pallets, seconds in [
        (1, 10, 'aprobada', 9, 3600), (2, 11, 'aprobada', 9, 10800),
        (3, 10, 'finalizada', 4, 1800), (4, 10, 'pendiente', None, 0),
        (5, 10, 'cancelada', 100, 1),
    ]:
        rows.append(dict(id=tid, empleado_id=employee, empleado_nombre=f'Operario {employee}',
            fecha=date(2026,12,29), revision=0, estado=status, modo_registro='legacy', tipo='propios',
            pallets_asignados=5, cajones_reales=None if pallets is None else pallets*50,
            inicio=start if seconds else None, fin=start+timedelta(seconds=seconds) if seconds else None))
    monkeypatch.setattr(service.repo, 'tasks', lambda *a, **kw: rows)
    @contextmanager
    def transaction(**kwargs):
        yield None
    monkeypatch.setattr(service.repo, 'transaction', transaction)
    monkeypatch.setattr(service.repo, 'all_rows', lambda *a, **kw: [])
    return service.dashboard(1, '2026-12-29', '2026-12-29')


def test_dashboard_separates_assigned_produced_pending_and_approved(monkeypatch):
    rows, groups = sample_dashboard(monkeypatch)
    assert sum(g['asignados'] for g in groups) == 20
    assert sum(g['pallets_realizados'] for g in groups) == 22
    assert sum(g['pallets_pendientes_aprobacion'] for g in groups) == 4
    assert sum(g['pallets'] for g in groups) == 18
    assert sum(g['segundos'] for g in groups) == 14400
    assert service.productivity_kpi(18, 14400)['valor'] == 4.5


def test_dashboard_renders_kpi_without_target_and_only_finished_selectable(monkeypatch):
    rows, groups = sample_dashboard(monkeypatch)
    app = Flask(__name__, template_folder=str(Path(__file__).resolve().parents[1] / 'templates'))
    app.register_blueprint(web.vacios_web_bp)
    app.jinja_loader = ChoiceLoader([DictLoader({'base.html': '{% block content %}{% endblock %}'}), app.jinja_loader])
    app.jinja_env.globals.update(can_web=lambda *a: True, csrf_token=lambda: 'test')
    with app.test_request_context():
        html = render_template('vacios/index.html', empresa_id=1, empresas=[], rows=rows, dashboard=groups,
                               plans=[], desde='2026-12-29', hasta='2026-12-29')
    assert '4.5 pallets/h' in html
    assert 'Sin meta configurada' in html
    assert 'value="3:0"' in html
    assert 'value="1:0"' not in html


def test_approval_route_requires_permission_and_preserves_period(monkeypatch):
    app = Flask(__name__)
    app.secret_key = 'test'
    app.register_blueprint(web.vacios_web_bp)
    monkeypatch.setattr(web, 'scope', lambda: (1, []))
    monkeypatch.setattr(auth, 'can_access_module', lambda *a: False)
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['user_id'] = 99
    assert client.post('/clasificacion-vacios/aprobar-seleccionadas').status_code == 403
    monkeypatch.setattr(auth, 'can_access_module', lambda *a: True)
    calls = []
    monkeypatch.setattr(service, 'approve_batch', lambda *a: calls.append(a) or 1)
    response = client.post('/clasificacion-vacios/aprobar-seleccionadas', data={
        'desde':'2026-12-29', 'hasta':'2026-12-29', 'asignaciones':'1:2'})
    assert response.status_code == 302
    assert calls == [(1, 99, ['1:2'])]
    assert 'desde=2026-12-29' in response.location and response.location.endswith('#cv-approvals')


@pytest.mark.parametrize('module,can_approve,expected', [
    ('clasificacion_vacios', True, True), ('clasificacion_vacios', False, False),
    ('tareas_diarias', True, False),
])
def test_approved_cancellation_button_is_scoped(module, can_approve, expected):
    app = Flask(__name__, template_folder=str(Path(__file__).resolve().parents[1] / 'templates'))
    app.jinja_env.globals.update(can_web=lambda m,a: a == 'editar' or can_approve, csrf_token=lambda: 'test')
    with app.test_request_context():
        html = render_template('almacen/_anular_asignacion.html', task=dict(id=1,revision=3,estado='aprobada'),
                               cancel_module=module,cancel_url='/cancel',empresa_id=1)
    assert ('id="assignment-cancel-open"' in html) == expected
