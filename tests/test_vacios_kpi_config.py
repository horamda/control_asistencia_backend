from datetime import date

import pytest
from tests.test_vacios_integration import database, plan, payload
from services import vacios_kpi_service as k
from services import vacios_service as s
from repositories import vacios_repository as repo


def seed():
    with repo.transaction() as c:
        c.execute("INSERT INTO kpis_definicion VALUES (14,1,2,'CLASIFICACION DE VACIOS','PALLETS/HS',1,'promedio'),(20,2,3,'Otro','PALLETS/HS',1,'promedio')")
        c.execute("INSERT INTO kpis_sector_objetivo VALUES (1,2,14,2026,4.5,'gte'),(1,2,14,2027,6,'gte')")
    k.save_link(1, 99, dict(kpi_id=14, revision=0))


def test_existing_annual_objective_updates_without_copy(database):
    seed()
    tid = plan()[0]['id']
    detail = s.get_detail(tid, 1)
    assert detail['kpi_productividad']['objetivo'] == 4.5
    assert detail['kpi_productividad']['estado'] == 'sin_datos'
    with repo.transaction() as c:
        c.execute('UPDATE kpis_sector_objetivo SET objetivo_valor=5 WHERE anio=2026')
    assert s.get_detail(tid, 1)['kpi_productividad']['objetivo'] == 5
    with repo.transaction() as c:
        c.execute("UPDATE kpis_sector_objetivo SET condicion='lte' WHERE anio=2026")
    assert s.get_detail(tid, 1)['kpi_productividad']['estado'] == 'sin_objetivo'


def test_link_scope_revision_and_missing_year(database):
    seed()
    with pytest.raises(s.VaciosError):
        k.save_link(1, 99, dict(kpi_id=20, revision=1))
    with pytest.raises(s.VaciosError) as error:
        k.save_link(1, 99, dict(kpi_id=14, revision=0))
    assert error.value.status == 409
    with repo.transaction(read_only=True) as c:
        assert k.configuration(c, 2, 2026, 2026)['kpi_id'] is None
        assert k.configuration(c, 1, 2028, 2028)['objetivos'][0]['pallets_hora'] is None


def test_cross_year_target_is_weighted_by_effective_hours():
    rows = [dict(estado='aprobada', empleado_id=1, fecha=date(year, 12, 1), metricas=dict(segundos_efectivos=seconds)) for year, seconds in [(2026, 3600), (2027, 10800)]]
    groups = [dict(empleado_id=1, pallets=22.5, segundos=14400)]
    config = dict(objetivos=[dict(anio=2026, pallets_hora=4.5), dict(anio=2027, pallets_hora=6)])
    result = k.apply_targets(rows, groups, config)
    assert result['objetivo'] == 5.625 and result['porcentaje'] == 100
    assert groups[0]['kpi'] == result
    config['objetivos'][1]['pallets_hora'] = None
    assert k.apply_targets(rows, groups, config)['estado'] == 'sin_objetivo'


def test_no_hardcoded_default():
    assert k.productivity_kpi(8, 3600)['estado'] == 'sin_objetivo'
    assert k.productivity_kpi(4.5, 3600, 5)['estado'] == 'amarillo'


def test_mobile_config_and_detail_contract(database, monkeypatch):
    from flask import Flask
    from routes import vacios_routes as mobile, carga_routes
    import utils.jwt_guard as jwt
    seed()
    tid = plan()[0]['id']
    app = Flask(__name__)
    app.register_blueprint(mobile.vacios_mobile_bp)
    monkeypatch.setattr(jwt, 'verificar_token', lambda token: {'empleado_id': int(token)})
    monkeypatch.setattr(carga_routes, 'get_by_id', lambda eid: {'id': eid, 'empresa_id': 1, 'activo': 1})
    client = app.test_client()
    headers = {'Authorization': 'Bearer 10'}
    base = '/api/v1/mobile/vacios'
    config = client.get(base + '/config', headers=headers).json
    assert config['version_contrato'] == '1.66.0'
    assert config['objetivo_general']['objetivos'] == [dict(anio=2026, pallets_hora=4.5, cajones_hora=225)]
    detail = client.get(f'{base}/asignaciones/{tid}', headers=headers).json
    assert detail['kpi_productividad']['estado'] == 'sin_datos'
    assert detail['kpi_productividad']['objetivo'] == 4.5
    response = client.post(f'{base}/asignaciones/{tid}/iniciar', headers=headers, json=payload(0))
    assert response.status_code == 200 and response.json['asignacion']['kpi_productividad']['valor'] is None
    assert client.get(f'{base}/asignaciones/{tid}', headers={'Authorization': 'Bearer 11'}).status_code == 404


def test_migration_links_existing_kpi_once(database):
    from scripts.migrate_20261216_04_vacios_kpi import migrate_cursor
    with repo.transaction() as c:
        c.execute("INSERT INTO kpis_definicion VALUES (14,1,2,'CLASIFICACION DE VACIOS','PALLETS/HS',1,'promedio')")
    db = database()
    c = db.cursor()
    try:
        migrate_cursor(c)
        db.commit()
        c.execute('SELECT kpi_id FROM cv_configuracion_kpi WHERE empresa_id=1')
        assert c.fetchone()[0] == 14
        c.execute('UPDATE cv_configuracion_kpi SET kpi_id=NULL WHERE empresa_id=1')
        db.commit()
        migrate_cursor(c)
        db.commit()
        c.execute('SELECT kpi_id FROM cv_configuracion_kpi WHERE empresa_id=1')
        assert c.fetchone()[0] is None
    finally:
        c.close()
        db.close()
