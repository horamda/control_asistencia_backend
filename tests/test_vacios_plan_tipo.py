from datetime import datetime
from uuid import uuid4

import pytest
from tests.test_vacios_integration import database, photo
from repositories import vacios_repository as repo
from services import vacios_service as s


def data(revision, **fields):
    return dict(envio_id=str(uuid4()), revision=revision, **fields)


def typed_plan(assignments=None, **overrides):
    values = dict(fecha='2026-12-15', sucursal_id=1, pallets_propios=1, pallets_mixtos=1, pallets_competencia=1)
    values.update(overrides)
    pid = s.create_plan(1, 99, values, assignments if assignments is not None else [(10, 1, 'propios'), (10, 1, 'mixtos'), (10, 1, 'competencia')])
    with repo.transaction(read_only=True) as c:
        return repo.all_rows(c, 'SELECT * FROM cv_tareas WHERE plan_id=%s ORDER BY id', (pid,))


def test_three_types_are_three_independent_assignments_and_rates(database, monkeypatch):
    tasks = typed_plan()
    assert len({t['id'] for t in tasks}) == 3
    assert {t['tipo'] for t in tasks} == set(s.TIPOS)
    assert all(t['modo_registro'] == 'por_tipo' for t in tasks)
    first, second, third = [t['id'] for t in tasks]
    s.command(1, 10, first, 'iniciar', data(0))
    with pytest.raises(s.VaciosError) as err:
        s.command(1, 10, second, 'iniciar', data(0))
    assert err.value.status == 409
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 10))
    s.command(1, 10, first, 'pausar', data(1, motivo_id=1))
    with pytest.raises(s.VaciosError):
        s.command(1, 10, second, 'iniciar', data(0))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 20))
    s.command(1, 10, first, 'reanudar', data(2))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 40))
    finish = data(3, pallets_completos=1, cajones_adicionales=0)
    s.command(1, 10, first, 'finalizar', finish)
    s.review(1, 99, first, dict(revision=4))
    assert s.command(1, 10, first, 'finalizar', finish) is False
    s.command(1, 10, second, 'iniciar', data(0))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 9, 40))
    s.command(1, 10, second, 'finalizar', data(1, pallets_completos=1, cajones_adicionales=0))
    s.review(1, 99, second, dict(revision=2))
    s.command(1, 10, third, 'iniciar', data(0))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 9, 55))
    s.command(1, 10, third, 'finalizar', data(1, pallets_completos=1, cajones_adicionales=0))
    s.review(1, 99, third, dict(revision=2))
    _, groups = s.dashboard(1, '2026-12-15', '2026-12-15')
    group = groups[0]
    assert group['asignados'] == 3 and group['pallets'] == 3
    assert group['segundos'] == 6300 and group['pausas'] == 600
    assert [t['pallets_hora'] for t in group['tipos']] == [2, 4, 1]
    assert all(t['asignados'] == 1 and t['cumplimiento'] == 100 for t in group['tipos'])
    assert [t['pallets_hora'] for t in s.type_dashboard(groups)] == [2, 4, 1]
    for task in tasks:
        detail = s.get_detail(task['id'], 1)
        assert detail['tipo_fijado'] is True
        assert detail['tipo'] == task['tipo']
        assert len(detail['tramos']) == 1
        assert detail['tramos'][0]['tipo'] == task['tipo']


def test_plan_validates_each_type_and_requires_typed_input(database):
    with pytest.raises(s.VaciosError):
        typed_plan([(10, 2, 'propios')])  # Total fits, but own stock is just 1.
    with pytest.raises(s.VaciosError):
        typed_plan([(10, 1, 'propios'), (10, 1, 'propios')], pallets_propios=2)
    with pytest.raises(s.VaciosError):
        typed_plan([(20, 1, 'mixtos')])
    with pytest.raises(s.VaciosError):
        typed_plan([(10, 1)])
    with pytest.raises(s.VaciosError):
        typed_plan([(10, 1, 'otro')])
    tasks = typed_plan()
    with repo.transaction(read_only=True) as c:
        plan = repo.one(c, 'SELECT * FROM cv_planes WHERE id=%s', (tasks[0]['plan_id'],))
        assert plan['pallets_disponibles'] == 3
        assert plan['pallets_propios'] == plan['pallets_competencia'] == plan['pallets_mixtos'] == 1


def test_worker_cannot_change_type_or_mix_production(database):
    tid = typed_plan()[1]['id']  # Mixtos.
    with pytest.raises(s.VaciosError):
        s.command(1, 10, tid, 'iniciar', data(0, tipo_envases='propios'))
    s.command(1, 10, tid, 'iniciar', data(0))
    for extra in [dict(tipo_envases='propios'), dict(desglose=dict(propios=50, mixtos=0, competencia=0))]:
        with pytest.raises(s.VaciosError):
            s.command(1, 10, tid, 'finalizar', data(1, pallets_completos=1, cajones_adicionales=0, **extra))
    with pytest.raises(s.VaciosError):
        s.command(1, 10, tid, 'cambiar_tipo', data(1, tipo_envases='mixtos', pallets_completos=1, cajones_adicionales=0))
    assert s.get_detail(tid, 1)['revision'] == 1
    assert s.get_detail(tid, 1)['tramos'][0]['fin'] is None


def test_reports_without_segment_id_are_isolated_and_photos_required(database):
    first, second, _ = typed_plan()
    s.command(1, 10, first['id'], 'iniciar', data(0))
    report = data(1, tipo='faltante', descripcion='Faltan envases', cantidad=1, unidad='envases', cliente='Cliente A')
    with pytest.raises(s.VaciosError):
        s.command(1, 10, first['id'], 'reportar', report)
    s.command(1, 10, first['id'], 'reportar', report, [photo()])
    d = s.get_detail(first['id'], 1)
    assert d['reportes'][0]['tramo_id'] == d['tramos'][0]['id']
    assert s.get_detail(second['id'], 1)['reportes'] == []
    s.command(1, 10, first['id'], 'finalizar', data(2, pallets_completos=1, cajones_adicionales=0))
    s.command(1, 10, second['id'], 'iniciar', data(0))
    with pytest.raises(s.VaciosError):
        s.command(1, 10, second['id'], 'reportar', data(1, tipo='observacion', descripcion='No mezclar', tramo_id=d['tramos'][0]['id']))


def test_cancel_one_does_not_change_other_types(database, monkeypatch):
    from services import push_service
    monkeypatch.setattr(push_service, 'encolar', lambda *args: None)
    first, second, third = typed_plan()
    s.cancel(1, 99, first['id'], dict(revision=0, motivo='No hay material propio'))
    assert s.get_detail(first['id'], 1)['estado'] == 'cancelada'
    assert all(s.get_detail(t['id'], 1)['estado'] == 'pendiente' for t in (second, third))
    _, groups = s.dashboard(1, '2026-12-15', '2026-12-15')
    assert groups[0]['asignados'] == 2
    assert next(t for t in s.type_dashboard(groups) if t['tipo'] == 'propios')['asignados'] == 0


def test_zero_and_partial_closures_keep_planned_type(database):
    tasks = typed_plan()
    tid = tasks[0]['id']
    s.command(1, 10, tid, 'iniciar', data(0))
    with pytest.raises(s.VaciosError):
        s.command(1, 10, tid, 'finalizar', data(1, pallets_completos=0, cajones_adicionales=25))
    s.command(1, 10, tid, 'finalizar', data(1, pallets_completos=0, cajones_adicionales=25, observacion='Quedó medio pallet'))
    assert s.get_detail(tid, 1)['cajones_reales'] == 25
    tid = tasks[1]['id']
    s.command(1, 10, tid, 'iniciar', data(0))
    s.command(1, 10, tid, 'finalizar', data(1, pallets_completos=0, cajones_adicionales=0, observacion='Sin material'))
    assert s.get_detail(tid, 1)['tipo'] == 'mixtos'


def test_mobile_lists_three_cards_with_planned_types(database, monkeypatch):
    from flask import Flask
    from routes import vacios_routes, tareas_diarias_routes, carga_routes
    import utils.jwt_guard as jwt
    tasks = typed_plan()
    app = Flask(__name__)
    app.register_blueprint(vacios_routes.vacios_mobile_bp)
    app.register_blueprint(tareas_diarias_routes.tareas_mobile_bp)
    monkeypatch.setattr(jwt, 'verificar_token', lambda token: {'empleado_id': int(token)})
    monkeypatch.setattr(carga_routes, 'get_by_id', lambda eid: dict(id=eid, empresa_id=1, activo=1))
    client = app.test_client()
    headers = {'Authorization': 'Bearer 10'}
    config = client.get('/api/v1/mobile/vacios/config', headers=headers).json
    assert config['version_contrato'] == '1.64.0' and config['planificacion_por_tipo'] is True
    listed = client.get('/api/v1/mobile/vacios/asignaciones', headers=headers).json['items']
    inbox = client.get('/api/v1/mobile/tareas/bandeja?desde=2026-12-15&hasta=2026-12-15', headers=headers).json['items']
    assert {t['id'] for t in listed} == {t['id'] for t in tasks}
    assert {t['tipo_envases'] for t in inbox} == set(s.TIPOS)
    assert all(t['tipo_fijado'] and t['pallets_asignados'] == 1 for t in inbox), [(t['tipo_fijado'], t['modo_registro'], t['pallets_asignados']) for t in inbox]
    assert all(t['tipo_fijado'] and t['tipo'] in s.TIPOS for t in listed)
    response = client.post(f"/api/v1/mobile/vacios/asignaciones/{tasks[0]['id']}/iniciar", headers=headers, json=data(0))
    assert response.status_code == 200
    assert response.json['asignacion']['tipo'] == 'propios'


def test_web_form_creates_three_assignments(database, monkeypatch):
    from flask import Flask
    from web.vacios import routes as web
    import web.auth.decorators as auth
    app = Flask(__name__)
    app.secret_key = 'test'
    app.register_blueprint(web.vacios_web_bp)
    monkeypatch.setattr(auth, 'can_access_module', lambda *args: True)
    monkeypatch.setattr(web, 'scope', lambda: (1, []))
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 99
    response = client.post('/clasificacion-vacios/planificar', data=dict(fecha='2026-12-15', sucursal_id=1,
        pallets_propios=1, pallets_mixtos=1, pallets_competencia=1,
        cantidad_10_propios=1, cantidad_10_mixtos=1, cantidad_10_competencia=1))
    assert response.status_code == 302
    with repo.transaction(read_only=True) as c:
        tasks = repo.all_rows(c, 'SELECT tipo,pallets_asignados FROM cv_tareas')
    assert len(tasks) == 3 and {t['tipo'] for t in tasks} == set(s.TIPOS)


def test_new_migration_preserves_existing_records(database):
    from scripts.migrate_20261216_05_vacios_plan_tipo import migrate_cursor
    tasks = typed_plan()
    db = database()
    c = db.cursor()
    try:
        migrate_cursor(c)
        migrate_cursor(c)
        db.commit()
    finally:
        c.close()
        db.close()
    assert all(s.get_detail(t['id'], 1)['tipo'] == t['tipo'] for t in tasks)
