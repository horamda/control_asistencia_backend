from datetime import datetime

import pytest

from tests.test_vacios_integration import database, plan, payload, photo
from repositories import vacios_repository as repo
from services import vacios_service as s
from services import vacios_tramos_service as tr


def target(kind, rate, version=''):
    tr.save_objective(1, 99, dict(tipo=kind, pallets_hora=rate, version=version))


def test_mixed_work_measures_each_type_and_freezes_targets(database, monkeypatch):
    for kind, rate in [('propios', 10), ('competencia', 8), ('mixtos', 3)]:
        target(kind, rate)
    tid = plan([(10, 12)])[0]['id']
    s.command(1, 10, tid, 'iniciar', payload(0))
    d = s.get_detail(tid, 1)
    target('propios', 100, d['objetivos'][0]['id'])
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 30))
    change = payload(1, pallets_completos=5, cajones_adicionales=0, tipo_envases='competencia')
    s.command(1, 10, tid, 'cambiar_tipo', change)
    assert s.command(1, 10, tid, 'cambiar_tipo', change) is False
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 45))
    s.command(1, 10, tid, 'pausar', payload(2, motivo_id=1))
    with pytest.raises(s.VaciosError):
        s.command(1, 10, tid, 'cambiar_tipo', payload(3, pallets_completos=4, cajones_adicionales=0))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 9))
    s.command(1, 10, tid, 'reanudar', payload(3))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 9, 15))
    s.command(1, 10, tid, 'cambiar_tipo', payload(4, pallets_completos=4, cajones_adicionales=0, tipo_envases='mixtos'))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 10, 15))
    finish = payload(5, pallets_completos=3, cajones_adicionales=0, desglose=dict(propios=250, competencia=200, mixtos=150))
    s.command(1, 10, tid, 'finalizar', finish)
    d = s.get_detail(tid, 1)
    assert [r['pallets_reales'] for r in d['desglose']] == [5, 4, 3]
    assert [r['pallets_hora'] for r in d['desglose']] == [10, 8, 3]
    assert d['metricas']['segundos_efectivos'] == 7200
    assert d['metricas']['segundos_esperados'] == 7200
    assert d['metricas']['rendimiento_pct'] == 100
    assert sum(r['segundos_pausa'] for r in d['desglose']) == 900
    s.review(1, 99, tid, dict(revision=6))
    group = s.dashboard(1, '2026-12-15', '2026-12-15')[1][0]
    assert group['pallets'] == 12 and group['rendimiento'] == 100
    assert [r['objetivo'] for r in group['tipos']] == [10, 8, 3]
    assert s.command(1, 10, tid, 'finalizar', finish) is False


def test_breakdown_required_and_atomic_rollback(database):
    tid = plan([(10, 1)])[0]['id']
    s.command(1, 10, tid, 'iniciar', payload(0))
    for breakdown in [None, {'propios': 50}, dict(propios=0, competencia=50, mixtos=0)]:
        with pytest.raises(s.VaciosError):
            s.command(1, 10, tid, 'finalizar', payload(1, pallets_completos=1, cajones_adicionales=0, desglose=breakdown))
        d = s.get_detail(tid, 1)
        assert d['revision'] == 1 and d['tramos'][0]['fin'] is None
    s.command(1, 10, tid, 'finalizar', payload(1, pallets_completos=1, cajones_adicionales=0))
    assert len(s.get_detail(tid, 1)['desglose']) == 3


def test_report_scope_and_evidence_stay_with_segment(database):
    a, b = plan()
    s.command(1, 10, a['id'], 'iniciar', payload(0))
    s.command(1, 11, b['id'], 'iniciar', payload(0))
    foreign = s.get_detail(b['id'], 1)['tramo_activo_id']
    with pytest.raises(s.VaciosError) as error:
        s.command(1, 10, a['id'], 'reportar', payload(1, tramo_id=foreign, tipo='observacion', descripcion='test'))
    assert error.value.status == 404
    segment = s.get_detail(a['id'], 1)['tramo_activo_id']
    s.command(1, 10, a['id'], 'reportar', payload(1, tramo_id=segment, tipo='faltante', descripcion='Faltan', cantidad=2, unidad='envases', camion='42', cliente='Cliente'), [photo()])
    report = s.get_detail(a['id'], 1)['reportes'][0]
    assert report['tramo_id'] == segment and report['camion'] == '42' and report['fotos']


def test_unknown_targets_and_historical_data_are_not_invented(database, monkeypatch):
    tid = plan([(10, 1)])[0]['id']
    s.command(1, 10, tid, 'iniciar', payload(0))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 9))
    s.command(1, 10, tid, 'finalizar', payload(1, pallets_completos=1, cajones_adicionales=0))
    s.review(1, 99, tid, dict(revision=2))
    assert s.get_detail(tid, 1)['metricas']['rendimiento_pct'] is None
    assert s.dashboard(1, '2026-12-15', '2026-12-15')[1][0]['rendimiento'] is None
    legacy = plan([(10, 2)])[0]['id']
    with repo.transaction() as c:
        c.execute("UPDATE cv_tareas SET modo_registro='historico', estado='aprobada', tipo='mixtos', cajones_reales=100, inicio='2026-12-15 09:00', fin='2026-12-15 10:00' WHERE id=%s", (legacy,))
    d = s.get_detail(legacy, 1)
    assert d['tramos'] == [] and d['modo_registro'] == 'historico'
    assert d['desglose'][0]['cajones_reales'] is None
    assert d['desglose'][2]['pallets_reales'] == 2
    assert d['desglose'][2]['segundos_efectivos'] is None


def test_objectives_versions_validation_and_company_scope(database):
    target('propios', '10.125')
    with repo.transaction(read_only=True) as c:
        current = tr.objectives(c, 1)[0]
        assert tr.objectives(c, 2)[0]['pallets_hora'] is None
    with pytest.raises(s.VaciosError) as error:
        target('propios', 12)
    assert error.value.status == 409
    for value in ['NaN', 'Infinity', 0, -1, '1.0001']:
        with pytest.raises(s.VaciosError):
            target('propios', value, current['id'])
    tr.save_objective(1, 99, dict(tipo='propios', activo='0', version=current['id']))
    with repo.transaction(read_only=True) as c:
        assert tr.objectives(c, 1)[0]['pallets_hora'] is None
        assert len(repo.all_rows(c, 'SELECT * FROM cv_objetivos')) == 2


def test_repeated_type_partials_zero_production_and_cancel(database, monkeypatch):
    target('propios', 4)
    tid = plan([(10, 2)])[0]['id']
    s.command(1, 10, tid, 'iniciar', payload(0))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 15))
    s.command(1, 10, tid, 'cambiar_tipo', payload(1, pallets_completos=1, cajones_adicionales=25))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 30))
    s.command(1, 10, tid, 'cambiar_tipo', payload(2, pallets_completos=0, cajones_adicionales=25))
    with pytest.raises(s.VaciosError):
        s.command(1, 10, tid, 'finalizar', payload(3, pallets_completos=0, cajones_adicionales=0, desglose=dict(propios=100, competencia=0, mixtos=0)))
    s.command(1, 10, tid, 'finalizar', payload(3, pallets_completos=0, cajones_adicionales=0, observacion_tramo='Sin material adicional', desglose=dict(propios=100, competencia=0, mixtos=0)))
    d = s.get_detail(tid, 1)
    assert d['desglose'][0]['pallets_reales'] == 2
    assert d['desglose'][0]['rendimiento_pct'] == 100


def test_objectives_page_and_permission_checks(database, monkeypatch):
    from flask import Flask
    from jinja2 import ChoiceLoader, DictLoader
    from pathlib import Path
    from flask_wtf.csrf import CSRFProtect, generate_csrf
    from web.vacios import routes as web
    import web.auth.decorators as auth

    app = Flask(__name__, template_folder=str(Path(__file__).resolve().parents[1] / 'templates'))
    app.secret_key = 'isolated'
    app.jinja_loader = ChoiceLoader([DictLoader({'base.html': '{% block content %}{% endblock %}'}), app.jinja_loader])
    app.jinja_env.globals['can_web'] = lambda *args: True
    app.register_blueprint(web.vacios_web_bp)
    CSRFProtect(app)
    app.add_url_rule('/token', view_func=generate_csrf)
    monkeypatch.setattr(web, 'scope', lambda: (1, []))
    monkeypatch.setattr(auth, 'can_access_module', lambda *args: True)
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 99
    assert client.get('/clasificacion-vacios/objetivos').status_code == 200
    path = '/clasificacion-vacios/objetivos/propios'
    assert client.post(path, data=dict(pallets_hora=10)).status_code == 400
    data = dict(pallets_hora=10, version='', csrf_token=client.get('/token').text)
    assert client.post(path, data=data).status_code == 302
    response = client.get('/clasificacion-vacios/objetivos')
    assert response.status_code == 200 and '10.0' in response.text
    monkeypatch.setattr(auth, 'can_access_module', lambda uid, module, action: action == 'ver')
    assert client.post(path, data=data).status_code == 403
