"""Integration against an explicitly configured isolated MariaDB; never loads .env."""
import io
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import mysql.connector
import pytest
from flask import Flask
from PIL import Image
from werkzeug.datastructures import FileStorage

from repositories import carga_repository as dbrepo
from repositories import vacios_repository as repo
from routes import vacios_routes as mobile
from services import vacios_service as service
from web.vacios import routes as web
import utils.jwt_guard as jwt
import web.auth.decorators as auth


@pytest.fixture
def database(monkeypatch):
    port = os.getenv('VACIOS_TEST_DB_PORT')
    if not port:
        pytest.skip('Requires explicit VACIOS_TEST_DB_PORT for isolated test server.')
    settings = dict(host='127.0.0.1', port=int(port), user='root', password='', collation='utf8mb4_general_ci')
    admin = mysql.connector.connect(**settings)
    cursor = admin.cursor()
    name = 'vacios_test_' + uuid4().hex
    cursor.execute(f'CREATE DATABASE `{name}` CHARACTER SET utf8mb4')
    connect = lambda: mysql.connector.connect(**settings, database=name)
    monkeypatch.setattr(dbrepo, 'get_db', connect)
    db = connect()
    c = db.cursor()
    try:
        for sql in [
            'CREATE TABLE empresas (id INT PRIMARY KEY)',
            'CREATE TABLE sucursales (id INT PRIMARY KEY, empresa_id INT, nombre VARCHAR(100), activa INT)',
            'CREATE TABLE empleados (id INT PRIMARY KEY, empresa_id INT, sucursal_id INT, activo INT, nombre VARCHAR(100), apellido VARCHAR(100))',
            'INSERT INTO empresas VALUES (1),(2)',
            "INSERT INTO sucursales VALUES (1,1,'Centro',1),(2,2,'Otra',1)",
            "INSERT INTO empleados VALUES (10,1,1,1,'Ana','Pérez'),(11,1,1,1,'Juan','Díaz'),(20,2,2,1,'Otra','Persona')",
        ]:
            c.execute(sql)
        sql = (Path(__file__).resolve().parents[1] / 'migrations/20261215_01_clasificacion_vacios.sql').read_text(encoding='utf-8')
        for _ in range(2):
            for statement in sql.split(';'):
                if statement.strip():
                    c.execute(statement)
        db.commit()
        from scripts.migrate_20261215_03_tareas_diarias import migrate_cursor
        migrate_cursor(c)
        from scripts.migrate_20261215_04_anular_asignaciones import migrate_cursor as migrate_cancellations
        migrate_cancellations(c)
        migrate_cancellations(c)
        from scripts.migrate_20261216_01_tareas_periodicidad import migrate_cursor as migrate_periodicity
        migrate_periodicity(c)
        migrate_periodicity(c)
        from scripts.migrate_20261216_02_tareas_horarios import migrate_cursor as migrate_times
        migrate_times(c)
        migrate_times(c)
        from scripts.migrate_20261216_03_vacios_tramos import migrate_cursor as migrate_segments
        migrate_segments(c)
        migrate_segments(c)
        c.execute("CREATE TABLE kpis_definicion (id INT UNSIGNED PRIMARY KEY, empresa_id INT, sector_id INT, nombre VARCHAR(120), unidad VARCHAR(60), activo INT, tipo_acumulacion VARCHAR(20))")
        c.execute("CREATE TABLE kpis_sector_objetivo (empresa_id INT,sector_id INT,kpi_id INT,anio INT,objetivo_valor DECIMAL(14,4),condicion VARCHAR(20))")
        from scripts.migrate_20261216_04_vacios_kpi import migrate_cursor as migrate_kpi
        migrate_kpi(c)
        migrate_kpi(c)
        from scripts.migrate_20261216_05_vacios_plan_tipo import migrate_cursor as migrate_plan_type
        migrate_plan_type(c)
        migrate_plan_type(c)
        from scripts.migrate_20261231_01_vacios_catalogo import migrate_cursor as migrate_catalog
        migrate_catalog(c)
        migrate_catalog(c)
        from scripts.migrate_20261231_02_vacios_unidades import migrate_cursor as migrate_units
        migrate_units(c)
        migrate_units(c)
        from scripts.migrate_20261017_02_notificaciones import TABLE
        from services import push_service, push_reglas_service
        c.execute(TABLE)
        monkeypatch.setattr(push_service, 'activo', lambda: False)
        push_reglas_service.invalidar()
        db.commit()
        monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 8))
        yield connect
    finally:
        c.close()
        db.close()
        assert name.startswith('vacios_test_') and len(name) == 44
        cursor.execute(f'DROP DATABASE `{name}`')
        cursor.close()
        admin.close()


def plan(assignments=None, **overrides):
    data = dict(fecha='2026-12-15', sucursal_id=1, pallets_disponibles=20, procedencia='Viaje 10')
    data.update(overrides)
    # Simulate records created by the previous untyped planner for compatibility tests.
    data.update(pallets_propios=data['pallets_disponibles'], pallets_mixtos=0, pallets_competencia=0)
    pid = service.create_plan(1, 99, data, [(eid, qty, 'propios') for eid, qty in (assignments or [(10, 10), (11, 10)])])
    with repo.transaction() as c:
        c.execute("UPDATE cv_tareas SET modo_registro='tramos',tipo=NULL WHERE plan_id=%s", (pid,))
        c.execute('UPDATE cv_planes SET pallets_propios=NULL,pallets_competencia=NULL,pallets_mixtos=NULL WHERE id=%s', (pid,))
        return repo.all_rows(c, 'SELECT * FROM cv_tareas WHERE plan_id=%s ORDER BY id', (pid,))


def payload(revision, **fields):
    if 'pallets_completos' in fields and 'desglose' not in fields:
        amounts = dict(propios=0, competencia=0, mixtos=0)
        amounts[fields.get('tipo_envases', 'propios')] = fields['pallets_completos'] * 50 + fields.get('cajones_adicionales', 0)
        fields['desglose'] = amounts
    return dict(envio_id=str(uuid4()), revision=revision, **{'tipo_envases': 'propios', 'tramo_id': 1, **fields})


def photo():
    stream = io.BytesIO()
    Image.new('RGB', (20, 20), 'red').save(stream, 'PNG')
    stream.seek(0)
    return FileStorage(stream=stream, filename='foto.png', content_type='image/png')


def test_lifecycle_timing_partials_and_dashboard(database, monkeypatch):
    task = plan()[0]['id']
    assert service.get_detail(task, 1)['tipo'] is None
    assert service.get_detail(task, 1)['procedencia'] == ''
    service.command(1, 10, task, 'iniciar', payload(0))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 8, 30))
    service.command(1, 10, task, 'pausar', payload(1, motivo_id=1))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 8, 45))
    service.command(1, 10, task, 'reanudar', payload(2))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 9, 20))
    with repo.transaction() as c:
        door = repo.one(c, "SELECT id FROM cv_motivos WHERE empresa_id=1 AND nombre='Atención de puerta'")['id']
    service.command(1, 10, task, 'pausar', payload(3, motivo_id=door))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 10))
    service.command(1, 10, task, 'finalizar', payload(4, pallets_completos=8, cajones_adicionales=25, observacion='Atención de puerta'))
    result = service.get_detail(task, 1, 10)
    assert result['cajones_reales'] == 425
    assert result['metricas']['segundos_totales'] == 7200
    assert result['metricas']['segundos_pausa'] == 3300
    assert result['metricas']['segundos_efectivos'] == 3900
    assert all(p['fin'] for p in result['pausas'])
    assert service.dashboard(1, '2026-12-15', '2026-12-15')[1][0]['cajones'] == 0
    service.review(1, 99, task, {'revision': 5})
    group = next(r for r in service.dashboard(1, '2026-12-15', '2026-12-15')[1] if r['nombre'] == 'Pérez Ana')
    assert group['pallets'] == 8.5 and group['cumplimiento'] == 85
    assert group['pallets_hora'] == round(8.5 * 3600 / 3900, 2)


def test_idempotency_concurrency_and_active_exclusivity(database):
    task = plan()[0]['id']
    data = payload(0)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: service.command(1, 10, task, 'iniciar', data), range(2)))
    assert sorted(results) == [False, True]
    with pytest.raises(service.VaciosError) as err:
        service.command(1, 10, task, 'pausar', data)
    assert err.value.status == 409
    second = plan([(10, 1)])[0]['id']
    with pytest.raises(service.VaciosError, match='activa'):
        service.command(1, 10, second, 'iniciar', payload(0))
    with pytest.raises(service.VaciosError, match='cambió'):
        service.command(1, 10, task, 'pausar', payload(0, motivo_id=1))


def test_faltantes_require_photos_and_observations_do_not(database):
    task = plan()[0]['id']
    service.command(1, 10, task, 'iniciar', payload(0))
    data = payload(1, tipo='faltante', descripcion='Faltan envases', cantidad=20, unidad='envases', camion='12')
    with pytest.raises(service.VaciosError, match='foto'):
        service.command(1, 10, task, 'reportar', data)
    assert service.get_detail(task, 1)['reportes'] == []
    service.command(1, 10, task, 'reportar', data, [photo()])
    assert service.command(1, 10, task, 'reportar', data, [photo()]) is False
    result = service.get_detail(task, 1, 10)
    assert len(result['reportes']) == 1
    fid = result['reportes'][0]['fotos'][0]['id']
    assert repo.photo(fid, 1, 10)
    assert repo.photo(fid, 1, 11) is None
    assert repo.photo(fid, 2) is None
    service.command(1, 10, task, 'reportar', payload(2, tipo='observacion', descripcion='Material mezclado'))
    assert len(service.get_detail(task, 1)['reportes']) == 2
    service.review(1, 99, task, dict(revision=3, reporte_id=result['reportes'][0]['id'], estado='confirmado', resolucion='Conteo verificado'))
    assert service.get_detail(task, 1)['reportes'][0]['estado'] == 'confirmado'


def test_scope_validation_and_reason_history(database):
    with pytest.raises(service.VaciosError):
        plan([(20, 1)])
    with pytest.raises(service.VaciosError):
        plan([(10, 21)])
    with pytest.raises(service.VaciosError):
        plan([(10, 1), (10, 1)])
    task = plan()[0]['id']
    for company, eid in [(1, 11), (2, 20)]:
        with pytest.raises(service.VaciosError) as err:
            service.command(company, eid, task, 'iniciar', payload(0))
        assert err.value.status == 404
    service.command(1, 10, task, 'iniciar', payload(0))
    with repo.transaction() as c:
        other = repo.one(c, "SELECT id FROM cv_motivos WHERE empresa_id=1 AND nombre='Otros'")['id']
    with pytest.raises(service.VaciosError, match='observacion'):
        service.command(1, 10, task, 'pausar', payload(1, motivo_id=other))
    service.command(1, 10, task, 'pausar', payload(1, motivo_id=other, observacion='Esperando material'))
    service.save_reason(1, dict(id=other, nombre='Espera', requiere_observacion=1, activo=0))
    assert service.get_detail(task, 1)['pausas'][0]['motivo_nombre'] == 'Otros'
    with pytest.raises(service.VaciosError):
        service.command(1, 10, task, 'finalizar', payload(2, pallets_completos=8, cajones_adicionales=50))
    with pytest.raises(service.VaciosError):
        service.command(1, 10, task, 'finalizar', payload(2, pallets_completos=8, cajones_adicionales=0))


def test_routes_auth_contract_and_private_photos(database, monkeypatch):
    task = plan()[0]['id']
    app = Flask(__name__)
    app.register_blueprint(mobile.vacios_mobile_bp)
    monkeypatch.setattr(jwt, 'verificar_token', lambda token: {'empleado_id': int(token)})
    from routes import carga_routes
    monkeypatch.setattr(carga_routes, 'get_by_id', lambda eid: {'id': eid, 'empresa_id': 1, 'activo': 1})
    client = app.test_client()
    base = '/api/v1/mobile/vacios'
    assert client.get(base + '/config').status_code == 401
    headers = {'Authorization': 'Bearer 10'}
    assert client.get(base + '/config', headers=headers).json['habilitado'] is True
    assert client.post(base + '/asignaciones', headers=headers, json={'empleado_id': 11}).status_code == 405
    response = client.post(f'{base}/asignaciones/{task}/iniciar', headers=headers, json=payload(0))
    assert response.status_code == 200
    assert response.json['asignacion']['inicio'].endswith('-03:00')
    assert client.get(base + '/asignaciones', headers=headers).json['activa_id'] == task
    assert client.get(f'{base}/asignaciones/{task}', headers={'Authorization': 'Bearer 11'}).status_code == 404
    data = payload('1', tipo='faltante', descripcion='Faltante', cantidad='2', unidad='envases')
    data['fotos'] = (io.BytesIO(photo().read()), 'foto.png')
    response = client.post(f'{base}/asignaciones/{task}/reportar', headers=headers, data=data)
    assert response.status_code == 200
    url = response.json['asignacion']['reportes'][0]['fotos'][0]['url']
    assert client.get(url).status_code == 401
    image = client.get(url, headers=headers)
    assert image.status_code == 200 and image.mimetype == 'image/jpeg'
    assert image.headers['Cache-Control'] == 'private, no-store'


def test_admin_permissions_and_csrf(monkeypatch):
    from flask_wtf.csrf import CSRFProtect, generate_csrf
    app = Flask(__name__)
    app.secret_key = 'isolated-test-secret'
    CSRFProtect(app)
    app.register_blueprint(web.vacios_web_bp)
    app.add_url_rule('/token', view_func=lambda: generate_csrf())
    monkeypatch.setattr(auth, 'can_access_module', lambda uid, module, action: action == 'ver')
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 99
    token = client.get('/token').text
    for path in ['/planificar', '/motivos', '/motivos/1', '/asignaciones/1/revisar', '/asignaciones/1/anular', '/asignaciones/1/operar/iniciar']:
        assert client.post('/clasificacion-vacios' + path).status_code == 400
        assert client.post('/clasificacion-vacios' + path, data={'csrf_token': token}).status_code == 403


def test_distinct_concurrent_starts(database):
    tasks = [plan([(10, 1)])[0]['id'], plan([(10, 1)])[0]['id']]
    def start(task):
        try:
            return service.command(1, 10, task, 'iniciar', payload(0))
        except service.VaciosError as error:
            return error.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(start, tasks))
    assert results.count(True) == 1 and results.count(409) == 1


def test_future_start_and_approved_task_are_locked(database, monkeypatch):
    task = plan(fecha='2026-12-16')[0]['id']
    with pytest.raises(service.VaciosError, match='futura'):
        service.command(1, 10, task, 'iniciar', payload(0))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 16, 8))
    service.command(1, 10, task, 'iniciar', payload(0))
    service.command(1, 10, task, 'finalizar', payload(1, pallets_completos=10, cajones_adicionales=0))
    assert service.get_detail(task, 1)['metricas']['pallets_hora'] is None
    service.review(1, 99, task, {'revision': 2})
    with pytest.raises(service.VaciosError):
        service.command(1, 10, task, 'reportar', payload(3, tipo='observacion', descripcion='Late'))


def test_templates_render_and_escape_report_text(database):
    from jinja2 import ChoiceLoader, DictLoader
    root = Path(__file__).resolve().parents[1]
    app = Flask(__name__, template_folder=str(root / 'templates'))
    app.register_blueprint(web.vacios_web_bp)
    app.jinja_loader = ChoiceLoader([DictLoader({'base.html': '{% block content %}{% endblock %}'}), app.jinja_loader])
    app.jinja_env.globals.update(can_web=lambda *a: True, csrf_token=lambda: 'test')
    task_id = plan()[0]['id']
    service.command(1, 10, task_id, 'iniciar', payload(0))
    service.command(1, 10, task_id, 'reportar', payload(1, tipo='observacion', descripcion='<script>alert(1)</script>'))
    task = service.get_detail(task_id, 1)
    rows, dashboard = service.dashboard(1, '2026-12-15', '2026-12-15')
    with app.test_request_context():
        from flask import render_template
        html = render_template('vacios/detail.html', empresa_id=1, task=task, reasons=[], new_uuid=lambda: str(uuid4()))
        assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html
        assert '<script>alert(1)</script>' not in html
        assert 'Productividad por operario' in render_template('vacios/index.html', empresa_id=1, empresas=[], rows=rows, dashboard=dashboard, plans=[], desde='2026-12-15', hasta='2026-12-15')
        assert 'Revisar y crear asignaciones' in render_template('vacios/plan.html', empresa_id=1, employees=[], branches=[], today='2026-12-15')
        assert 'Nuevo motivo' in render_template('vacios/reasons.html', empresa_id=1, rows=[])


def test_panel_cannot_select_types_but_can_pause(database):
    task = plan()[0]['id']
    with pytest.raises(service.VaciosError) as error:
        service.command(1, 10, task, 'iniciar', payload(0), web_actor_id=99)
    assert error.value.status == 403
    service.command(1, 10, task, 'iniciar', payload(0))
    service.command(1, 10, task, 'pausar', payload(1, motivo_id=1), web_actor_id=99)
    result = service.get_detail(task, 1)
    assert result['eventos'][-1]['actor_id'] == 99
    assert result['pausas'][0]['tramo_id'] == result['tramos'][0]['id']
    with pytest.raises(service.VaciosError):
        service.command(1, 10, task, 'finalizar', payload(2, pallets_completos=10, cajones_adicionales=0), web_actor_id=99)


@pytest.mark.parametrize('value', [True, -1, '1.2', None, 'abc'])
def test_invalid_quantities(value):
    with pytest.raises(service.VaciosError):
        service.integer(value, 'Cantidad')


@pytest.mark.parametrize('sector,puesto,expected', [
    ('ALMACEN', 'OPERARIO INTERNO (PICKEROS)', True),
    (' Almacén ', 'Operario interno', True),
    ('ALMACEN', 'JEFE DE ALMACEN', False),
    ('OPERACIONES', 'OPERARIO INTERNO (PICKEROS)', False),
    (None, None, False),
])
def test_default_warehouse_team(sector, puesto, expected):
    assert web.default_warehouse_employee({'sector_nombre': sector, 'puesto_nombre': puesto}) is expected


def test_type_is_entered_by_each_worker_not_the_plan(database):
    tasks = plan(tipo='competencia')  # Una planificación antigua no impone tipo.
    assert all(task['tipo'] is None for task in tasks)
    data = payload(0)
    data.pop('tipo_envases')
    with pytest.raises(service.VaciosError, match='tipo_envases'):
        service.command(1, 10, tasks[0]['id'], 'iniciar', data)
    assert service.get_detail(tasks[0]['id'], 1)['estado'] == 'pendiente'
    service.command(1, 10, tasks[0]['id'], 'iniciar', payload(0, tipo_envases='propios'))
    service.command(1, 11, tasks[1]['id'], 'iniciar', payload(0, tipo_envases='competencia'))
    assert service.get_detail(tasks[0]['id'], 1)['tramos'][0]['tipo'] == 'propios'
    assert service.get_detail(tasks[1]['id'], 1)['tramos'][0]['tipo'] == 'competencia'
    with pytest.raises(service.VaciosError):
        service.command(1, 10, tasks[0]['id'], 'finalizar', payload(1, tipo_envases='mixtos', pallets_completos=10, cajones_adicionales=0))
    service.command(1, 10, tasks[0]['id'], 'finalizar', payload(1, pallets_completos=10, cajones_adicionales=0))
    assert service.get_detail(tasks[0]['id'], 1)['tipo'] is None


def test_type_migration_preserves_started_history_and_is_repeatable(database):
    from importlib import import_module
    migration = import_module('scripts.migrate_20261215_02_vacios_tipo_operario')
    tasks = plan()
    db = database()
    c = db.cursor()
    try:
        c.execute('ALTER TABLE cv_tareas ADD INDEX idx_test_plan (plan_id)')
        c.execute('ALTER TABLE cv_tareas DROP INDEX uq_cv_asignacion_tipo')
        c.execute('ALTER TABLE cv_tareas DROP COLUMN tipo')
        c.execute("UPDATE cv_planes SET tipo='competencia'")
        c.execute("ALTER TABLE cv_planes MODIFY COLUMN tipo ENUM('propios','competencia','mixtos') NOT NULL")
        c.execute("UPDATE cv_tareas SET estado='en_curso' WHERE id=%s", (tasks[0]['id'],))
        db.commit()
        migration.apply(c)
        db.commit()
        migration.apply(c)
        db.commit()
    finally:
        c.close()
        db.close()
    assert service.get_detail(tasks[0]['id'], 1)['tipo'] == 'competencia'
    assert service.get_detail(tasks[1]['id'], 1)['tipo'] is None
    assert plan()[0]['tipo'] is None


def test_multiple_daily_assignments_have_independent_records(database, monkeypatch):
    first = plan([(10, 3)])[0]['id']
    second = plan([(10, 5)])[0]['id']
    tomorrow = plan([(10, 7)], fecha='2026-12-16')[0]['id']
    assert len({first, second, tomorrow}) == 3
    service.command(1, 10, first, 'iniciar', payload(0))
    service.command(1, 10, first, 'reportar', payload(1, tipo='observacion', descripcion='Primer trabajo'))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 9))
    service.command(1, 10, first, 'finalizar', payload(2, pallets_completos=3, cajones_adicionales=0))
    service.command(1, 10, second, 'iniciar', payload(0, tipo_envases='competencia'))
    a, b, future = [service.get_detail(tid, 1, 10) for tid in (first, second, tomorrow)]
    assert a['estado'] == 'finalizada' and a['cajones_reales'] == 150
    assert len(a['reportes']) == 1
    assert b['estado'] == 'en_curso' and b['pallets_asignados'] == 5 and b['reportes'] == []
    assert future['estado'] == 'pendiente' and future['pallets_asignados'] == 7
    assert future['inicio'] is None and future['reportes'] == []


def test_planning_tomorrow_redirects_to_work_date(monkeypatch):
    app = Flask(__name__)
    app.secret_key = 'plan-test'
    app.register_blueprint(web.vacios_web_bp)
    monkeypatch.setattr(auth, 'can_access_module', lambda *args: True)
    monkeypatch.setattr(web, 'scope', lambda: (1, []))
    calls = []
    monkeypatch.setattr(service, 'create_plan', lambda *args: calls.append(args) or 123)
    client = app.test_client()
    with client.session_transaction() as session:
        session['user_id'] = 99
    response = client.post('/clasificacion-vacios/planificar', data={'fecha': '2026-12-16', 'cantidad_10_propios': '5'})
    assert response.status_code == 302
    assert 'desde=2026-12-16' in response.location and 'hasta=2026-12-16' in response.location
    assert calls[0][3] == [('10', '5', 'propios')]
