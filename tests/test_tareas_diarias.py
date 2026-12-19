"""Planificación y ejecución contra MariaDB aislado; nunca usa la base real."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date
from pathlib import Path
from uuid import uuid4

import pytest
from flask import Flask
from jinja2 import ChoiceLoader, DictLoader

from tests.test_vacios_integration import database, photo, plan as vacios_plan, payload
from services import tareas_diarias_service as s
from services import vacios_service as vacios
from services import push_service
from repositories import tareas_diarias_repository as repo
from routes import tareas_diarias_routes as mobile
from web.tareas import routes as web
import web.auth.decorators as auth
import utils.jwt_guard as jwt


@pytest.fixture
def daily_db(database, monkeypatch):
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8))
    monkeypatch.setattr(push_service, 'activo', lambda: False)
    from scripts.migrate_20261017_02_notificaciones import TABLE
    with repo.transaction() as c:
        c.execute(TABLE)
        c.execute('CREATE TABLE sectores (id INT PRIMARY KEY, empresa_id INT, nombre VARCHAR(100))')
        c.execute('CREATE TABLE puestos (id INT PRIMARY KEY, empresa_id INT, nombre VARCHAR(100))')
        c.execute('ALTER TABLE empleados ADD COLUMN sector_id INT, ADD COLUMN puesto_id INT')
    return database


def catalog(frequency='diaria', **overrides):
    data = dict(nombre='Tarea ' + uuid4().hex[:8], instrucciones='Instrucciones de prueba', frecuencia=frequency,
                foto_requerida=1, unidad='', prioridad='normal', dia_mes=31)
    data.update(overrides)
    return s.save_catalog(1, 99, data)


def row(task_id, days=None, employee=10, **overrides):
    return dict(clave=str(uuid4()), empleado_id=employee, catalogo_id=task_id, dias=days if days is not None else [1],
                lugar='Depósito', cantidad=None, **overrides)


def tasks():
    with repo.transaction() as c:
        return repo.all_rows(c, 'SELECT * FROM td_asignaciones ORDER BY id')


def test_daily_defaults_and_continues_without_repeating_other_frequencies(daily_db, monkeypatch):
    daily = catalog(horarios=['12:00', '19:00'])
    weekly = catalog('semanal')
    s.save_week(1, 99, 1, '2026-12-14', 0, [row(daily, []), row(weekly, [2])], False)
    initial = s.week_detail(1, 1, '2026-12-14')
    assert initial['filas'][0]['dias'] == [1, 2, 3, 4, 5]
    assert len(initial['filas'][0]['registros']) == 10
    s.generate_recurring()
    future = s.week_detail(1, 1, '2026-12-21')
    assert len(future['filas']) == 1
    assert future['plan']['repetir'] == 0
    assert future['filas'][0]['dias'] == list(range(6))
    assert len(future['filas'][0]['registros']) == 12
    before = len(tasks())
    s.generate_recurring()
    assert len(tasks()) == before
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2027, 1, 4, 8))
    s.generate_recurring()
    assert len(s.week_detail(1, 1, '2027-01-04')['filas'][0]['registros']) == 12
    assert all(t['fecha'].weekday() != 6 for t in tasks())


def test_daily_repetition_stops_when_latest_plan_removes_row(daily_db, monkeypatch):
    s.save_week(1, 99, 1, '2026-12-14', 0, [row(catalog(), [])])
    s.generate_recurring()
    future = s.week_detail(1, 1, '2026-12-21')
    s.save_week(1, 99, 1, '2026-12-21', future['revision'], [], cancellation_reason='Fin de asignacion')
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 21, 8))
    s.generate_recurring()
    assert s.week_detail(1, 1, '2026-12-28')['plan'] is None


def test_catalog_frequency_and_history(daily_db):
    tid = catalog('mensual')
    with repo.transaction() as c:
        task = repo.one(c, 'SELECT * FROM td_catalogo WHERE id=%s', (tid,))
    assert task['dia_mes'] == 31
    s.save_catalog(1, 99, dict(task, activo=0), tid)
    with repo.transaction() as c:
        assert repo.one(c, 'SELECT activo FROM td_catalogo WHERE id=%s', (tid,))['activo'] == 0
        assert repo.one(c, "SELECT COUNT(*) n FROM td_auditoria WHERE entidad='catalogo' AND entidad_id=%s", (tid,))['n'] == 2
    with pytest.raises(s.Error):
        catalog('mensual', dia_mes=32)
    with pytest.raises(s.Error):
        s.save_catalog(2, 99, task, tid)


def test_week_cells_independent_idempotency_cancel_is_terminal(daily_db):
    task_id = catalog()
    rows = [row(task_id, [1, 3]), row(task_id, [2], employee=11)]
    s.save_week(1, 99, 1, '2026-12-14', 0, rows)
    assert len(tasks()) == 3
    with repo.transaction() as c:
        assert repo.one(c, "SELECT COUNT(*) n FROM empleado_notificaciones WHERE tipo='tarea_diaria'")['n'] == 2
    with pytest.raises(s.Error, match='modificó'):
        s.save_week(1, 99, 1, '2026-12-14', 0, rows)
    s.save_week(1, 99, 1, '2026-12-14', 1, rows)
    assert len(tasks()) == 3
    rows[0]['dias'] = [1]
    with pytest.raises(s.Error):
        s.save_week(1, 99, 1, '2026-12-14', 2, rows)
    assert tasks()[1]['estado'] == 'pendiente'
    s.save_week(1, 99, 1, '2026-12-14', 2, rows, cancellation_reason='Cambio de prioridad')
    assert tasks()[1]['estado'] == 'cancelada'
    rows[0]['dias'] = [1, 3]
    s.save_week(1, 99, 1, '2026-12-14', 3, rows)
    assert len(tasks()) == 3 and tasks()[1]['estado'] == 'cancelada'
    assert tasks()[1]['motivo_anulacion'] == 'Cambio de prioridad'


def test_invalid_dates_scope_and_frequency_are_atomic(daily_db):
    weekly = catalog('semanal')
    for rows in [[row(weekly, [1, 2])], [row(weekly, [1], employee=20)], [row(weekly, [0])]]:
        with pytest.raises(s.Error):
            s.save_week(1, 99, 1, '2026-12-14', 0, rows)
        assert tasks() == []
    monthly = catalog('mensual', dia_mes=16)
    with pytest.raises(s.Error):
        s.save_week(1, 99, 1, '2026-12-14', 0, [row(monthly, [1])])
    s.save_week(1, 99, 1, '2026-12-14', 0, [row(monthly, [2])])
    assert tasks()[0]['fecha'] == date(2026, 12, 16)


def test_view_not_start_and_required_evidence_with_retry(daily_db, monkeypatch):
    rows = [row(catalog())]
    s.save_week(1, 99, 1, '2026-12-14', 0, rows)
    tid = tasks()[0]['id']
    s.command(1, 10, tid, 'ver', payload(0))
    assert s.detail(tid, 1)['inicio'] is None
    assert s.detail(tid, 1)['visto_at'] is not None
    data = payload(1)
    assert s.command(1, 10, tid, 'iniciar', data)
    assert s.command(1, 10, tid, 'iniciar', data) is False
    with pytest.raises(s.Error):
        s.command(1, 10, tid, 'finalizar', payload(2))
    assert s.detail(tid, 1)['estado'] == 'en_curso'
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 30))
    s.command(1, 10, tid, 'pausar', payload(2, motivo_id=1))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 8, 45))
    end = payload(3, observacion='Limpieza terminada')
    s.command(1, 10, tid, 'finalizar', end, [photo()])
    assert s.command(1, 10, tid, 'finalizar', end, [photo()]) is False
    result = s.detail(tid, 1, 10)
    assert result['metricas']['segundos_totales'] == 2700
    assert result['metricas']['segundos_pausa'] == 900
    assert result['metricas']['segundos_efectivos'] == 1800
    fid = result['evidencias'][0]['fotos'][0]['id']
    assert repo.photo(fid, 1, 10)
    assert repo.photo(fid, 1, 11) is None and repo.photo(fid, 2) is None
    s.review(1, 99, tid, {'revision':4, 'accion':'aprobar'})
    assert s.detail(tid, 1)['estado'] == 'aprobada'
    with pytest.raises(s.Error):
        s.command(1, 10, tid, 'evidencia', payload(5, observacion='Tarde'))


def test_rework_keeps_time_history_and_requires_new_photo(daily_db, monkeypatch):
    s.save_week(1, 99, 1, '2026-12-14', 0, [row(catalog())])
    tid = tasks()[0]['id']
    s.command(1, 10, tid, 'iniciar', payload(0))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 9))
    s.command(1, 10, tid, 'finalizar', payload(1), [photo()])
    s.review(1, 99, tid, {'revision':2, 'accion':'devolver', 'nota':'Falta un sector'})
    s.command(1, 10, tid, 'iniciar', payload(3))
    with pytest.raises(s.Error, match='foto'):
        s.command(1, 10, tid, 'finalizar', payload(4))
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2026, 12, 15, 9, 30))
    s.command(1, 10, tid, 'finalizar', payload(4), [photo()])
    result = s.detail(tid, 1)
    assert result['intento'] == 2 and len(result['evidencias']) == 2
    assert result['metricas']['segundos_efectivos'] == 5400
    assert any(e['accion'] == 'devolver' for e in result['historial'])


def test_no_double_activity_with_vacios_in_both_directions(daily_db):
    s.save_week(1, 99, 1, '2026-12-14', 0, [row(catalog(foto_requerida=0))])
    tid = tasks()[0]['id']
    vid = vacios_plan([(10, 1)])[0]['id']
    vacios.command(1, 10, vid, 'iniciar', payload(0))
    with pytest.raises(s.Error, match='activa'):
        s.command(1, 10, tid, 'iniciar', payload(0))
    vacios.command(1, 10, vid, 'finalizar', payload(1, pallets_completos=1, cajones_adicionales=0))
    s.command(1, 10, tid, 'iniciar', payload(0))
    other = vacios_plan([(10, 1)])[0]['id']
    with pytest.raises(s.Error, match='activa'):
        vacios.command(1, 10, other, 'iniciar', payload(0))


def test_concurrent_start_and_save_revision(daily_db):
    tid = catalog(foto_requerida=0)
    rows = [row(tid), row(tid)]
    s.save_week(1, 99, 1, '2026-12-14', 0, rows)
    def start(task):
        try:
            s.command(1, 10, task['id'], 'iniciar', payload(0))
            return 200
        except s.Error as error:
            return error.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(start, tasks())) == [200,409]
    with pytest.raises(s.Error, match='iniciada'):
        s.save_week(1, 99, 1, '2026-12-14', 1, [], cancellation_reason='Cambio de plan')
    assert len(s.week_detail(1, 1, '2026-12-14')['filas']) == 2


def test_recurring_monthly_clamps_and_never_overwrites(daily_db, monkeypatch):
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2027, 1, 25, 8))
    tid = catalog('mensual', dia_mes=31)
    s.save_week(1, 99, 1, '2027-01-25', 0, [row(tid, [6])], True)
    s.generate_recurring()
    following = s.week_detail(1,1,'2027-02-01')
    assert len(following['filas']) == 1 and following['filas'][0]['dias'] == []
    s.generate_recurring()
    assert len(tasks()) == 1
    monkeypatch.setattr(s, 'now_local', lambda: datetime(2027, 2, 22, 8))
    s.generate_recurring()
    assert any(t['fecha'] == date(2027,2,28) for t in tasks())
    current = s.week_detail(1,1,'2027-02-22')
    s.save_week(1,99,1,'2027-02-22',current['revision'],current['filas'],False)
    s.generate_recurring()
    assert s.week_detail(1,1,'2027-02-22')['plan']['repetir'] == 0


def test_quantity_incomplete_and_not_done(daily_db):
    s.save_week(1,99,1,'2026-12-14',0,[dict(row(catalog(unidad='cajas')),cantidad=30)])
    tid=tasks()[0]['id']
    s.command(1,10,tid,'iniciar',payload(0))
    with pytest.raises(s.Error):
        s.command(1,10,tid,'finalizar',payload(1,resultado='incompleta',cantidad_real=20))
    s.command(1,10,tid,'finalizar',payload(1,resultado='incompleta',cantidad_real=20,observacion='Faltan materiales'))
    assert s.detail(tid,1)['resultado']=='incompleta'


def test_mobile_scope_and_contract(daily_db, monkeypatch):
    s.save_week(1,99,1,'2026-12-14',0,[row(catalog())])
    tid=tasks()[0]['id']
    app=Flask(__name__); app.register_blueprint(mobile.tareas_mobile_bp)
    monkeypatch.setattr(jwt,'verificar_token',lambda token: {'empleado_id':int(token)})
    from routes import carga_routes
    monkeypatch.setattr(carga_routes,'get_by_id',lambda eid: {'id':eid,'empresa_id':1,'activo':1})
    client=app.test_client(); base='/api/v1/mobile/tareas'; headers={'Authorization':'Bearer 10'}
    assert client.get(base+'/config').status_code==401
    assert client.get(base+'/config',headers=headers).json['habilitado']
    assert client.get(base+'/asignaciones',headers=headers).json['total']==1
    vacios_plan([(10, 1)])
    inbox = client.get(base+'/bandeja',headers=headers).json
    assert inbox['total'] == 2
    assert {r['modulo'] for r in inbox['items']} == {'vacios', 'tareas'}
    assert client.post(base+'/asignaciones',headers=headers,json={}).status_code==405
    assert client.get(f'{base}/asignaciones/{tid}',headers={'Authorization':'Bearer 11'}).status_code==404
    response=client.post(f'{base}/asignaciones/{tid}/iniciar',headers=headers,json=payload(0))
    assert response.status_code==200 and response.json['asignacion']['inicio'].endswith('-03:00')
    assert client.get(base+'/bandeja',headers=headers).json['activa'] == {'id':tid,'modulo':'tareas'}


def test_admin_render_and_mutation_permissions(daily_db,monkeypatch):
    from flask_wtf.csrf import CSRFProtect, generate_csrf
    app=Flask(__name__,template_folder=str(Path(__file__).resolve().parents[1]/'templates'))
    app.secret_key='test-only'; CSRFProtect(app); app.register_blueprint(web.tareas_web_bp)
    app.add_url_rule('/token',view_func=lambda:generate_csrf())
    app.jinja_loader=ChoiceLoader([DictLoader({'base.html':'{% block content %}{% endblock %}'}),app.jinja_loader])
    app.jinja_env.globals.update(can_web=lambda *a:True)
    monkeypatch.setattr(auth,'can_access_module',lambda *a:True)
    monkeypatch.setattr(web,'scope',lambda:(1,[]))
    client=app.test_client()
    with client.session_transaction() as session: session['user_id']=99
    for path in ['/','/catalogo','/planificador?semana=2026-12-14']:
        assert client.get('/tareas-diarias'+path).status_code==200
    monkeypatch.setattr(auth,'can_access_module',lambda uid,module,action:action=='ver')
    token=client.get('/token').text
    for path in ['/planificador','/catalogo','/catalogo/1','/asignaciones/1/revisar','/asignaciones/1/anular']:
        assert client.post('/tareas-diarias'+path).status_code==400
        assert client.post('/tareas-diarias'+path,data={'csrf_token':token}).status_code==403


@pytest.mark.parametrize('week,day,expected', [('2027-02-22',31,[6]),('2028-02-28',31,[1]),('2026-12-14',1,[])])
def test_monthly_day_calendar(week,day,expected):
    assert s.monthly_days(s.monday(week),day)==expected


def cancellation_task(kind):
    if kind == 'vacios':
        return vacios_plan([(10, 2)])[0]['id'], vacios, vacios.get_detail
    s.save_week(1, 99, 1, '2026-12-14', 0, [row(catalog(foto_requerida=0))])
    return tasks()[0]['id'], s, s.detail


@pytest.mark.parametrize('kind', ['tareas', 'vacios'])
def test_cancel_paused_preserves_evidence_stops_time_and_notifies(daily_db, monkeypatch, kind):
    tid, service, detail = cancellation_task(kind)
    service.command(1, 10, tid, 'iniciar', payload(0))
    if kind == 'tareas':
        service.command(1, 10, tid, 'evidencia', payload(1, observacion='Evidencia previa'), [photo()])
    else:
        service.command(1, 10, tid, 'reportar', payload(1, tipo='observacion', descripcion='Evidencia previa'), [photo()])
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 8, 10))
    with repo.transaction() as c:
        reason = repo.one(c, "SELECT id FROM cv_motivos WHERE empresa_id=1 AND nombre='Desayuno'")['id']
    service.command(1, 10, tid, 'pausar', payload(2, motivo_id=reason))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 8, 15))
    service.cancel(1, 99, tid, {'revision':3, 'motivo':'Cambio de prioridad'})
    cancelled = detail(tid, 1)
    assert cancelled['estado'] == 'cancelada'
    assert cancelled['motivo_anulacion'] == 'Cambio de prioridad' and cancelled['anulada_por'] == 99
    assert cancelled['fin'] == cancelled['anulada_at'] == cancelled['pausas'][0]['fin']
    assert cancelled['metricas']['segundos_totales'] == 900
    assert cancelled['metricas']['segundos_pausa'] == 300
    assert cancelled['metricas']['segundos_efectivos'] == 600
    evidence = cancelled['evidencias' if kind == 'tareas' else 'reportes'][0]
    assert len(evidence['fotos']) == 1
    assert repo.photo(evidence['fotos'][0]['id'],1,10) if kind == 'tareas' else vacios.repo.photo(evidence['fotos'][0]['id'],1,10)
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026, 12, 15, 9))
    assert detail(tid,1)['metricas'] == cancelled['metricas']
    for action in ('iniciar','reanudar','finalizar'):
        with pytest.raises(s.Error):
            service.command(1,10,tid,action,payload(4))
    with repo.transaction() as c:
        notice_type = 'tarea_diaria' if kind == 'tareas' else 'vacios_asignacion'
        notices = repo.all_rows(c, 'SELECT * FROM empleado_notificaciones WHERE tipo=%s', (notice_type,))
        assert any('cancelada' in str(notice) for notice in notices)
    # La anulación libera la exclusión entre los dos módulos.
    if kind == 'tareas':
        other = vacios_plan([(10,1)])[0]['id']
        vacios.command(1,10,other,'iniciar',payload(0))
    else:
        s.save_week(1,99,1,'2026-12-14',0,[row(catalog())])
        s.command(1,10,tasks()[0]['id'],'iniciar',payload(0))
        _, groups = vacios.dashboard(1,'2026-12-15','2026-12-15')
        assert groups == []


@pytest.mark.parametrize('kind', ['tareas', 'vacios'])
def test_cancel_validation_company_revision_and_once(daily_db, kind):
    tid, service, detail = cancellation_task(kind)
    for data in [{'revision':0,'motivo':'  '}, {'revision':1,'motivo':'Cambio'}]:
        with pytest.raises(s.Error):
            service.cancel(1,99,tid,data)
    with pytest.raises(s.Error) as missing:
        service.cancel(2,99,tid,{'revision':0,'motivo':'Cambio'})
    assert missing.value.status == 404
    def cancel_once(_):
        try:
            service.cancel(1,99,tid,{'revision':0,'motivo':'Cambio'})
            return 200
        except s.Error as error:
            return error.status
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(cancel_once, range(2))) == [200,409]
    cancelled = detail(tid,1)
    assert cancelled['inicio'] is None and cancelled['fin'] is None
    assert cancelled['metricas']['segundos_totales'] == 0
    assert cancelled['revision'] == 1


@pytest.mark.parametrize('kind', ['tareas', 'vacios'])
def test_cancel_approved_rejected_and_finished_clock_preserved(daily_db, monkeypatch, kind):
    tid, service, detail = cancellation_task(kind)
    service.command(1,10,tid,'iniciar',payload(0))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026,12,15,8,10))
    service.command(1,10,tid,'finalizar',payload(1,pallets_completos=2,cajones_adicionales=0))
    closed = detail(tid,1)
    if kind == 'tareas':
        service.review(1,99,tid,{'revision':2,'accion':'aprobar'})
    else:
        service.review(1,99,tid,{'revision':2})
    with pytest.raises(s.Error):
        service.cancel(1,99,tid,{'revision':3,'motivo':'No permitido'})
    assert detail(tid,1)['fin'] == closed['fin']


def test_cancel_plan_stale_save_and_recurrence(daily_db):
    tid, service, detail = cancellation_task('tareas')
    old = s.week_detail(1,1,'2026-12-14')
    s.cancel(1,99,tid,{'revision':0,'motivo':'Empleado ausente'})
    with pytest.raises(s.Error, match='modificó'):
        s.save_week(1,99,1,'2026-12-14',old['revision'],old['filas'])
    current = s.week_detail(1,1,'2026-12-14')
    s.save_week(1,99,1,'2026-12-14',current['revision'],current['filas'],True)
    assert detail(tid,1)['estado'] == 'cancelada'
    s.generate_recurring()
    future = s.week_detail(1,1,'2026-12-21')
    assert future['filas'][0]['registros'][0]['estado'] == 'pendiente'


@pytest.mark.parametrize('kind', ['tareas', 'vacios'])
@pytest.mark.parametrize('finished', [False, True])
def test_cancel_running_or_finished_preserves_end_and_production(daily_db, monkeypatch, kind, finished):
    tid, service, detail = cancellation_task(kind)
    service.command(1,10,tid,'iniciar',payload(0))
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026,12,15,8,10))
    revision = 1
    if finished:
        service.command(1,10,tid,'finalizar',payload(1,pallets_completos=2,cajones_adicionales=0))
        revision = 2
    monkeypatch.setattr(service, 'now_local', lambda: datetime(2026,12,15,8,20))
    service.cancel(1,99,tid,{'revision':revision,'motivo':'Cambio de trabajo'})
    task = detail(tid,1)
    assert task['fin'] == datetime(2026,12,15,8,10 if finished else 20)
    assert task['anulada_at'] == datetime(2026,12,15,8,20)
    if kind == 'vacios':
        assert task['cajones_reales'] == (100 if finished else None)
        assert task['metricas']['cumplimiento_pct'] is None


def test_cancel_returned_attempt_retains_previous_time(daily_db,monkeypatch):
    tid, service, detail = cancellation_task('tareas')
    s.command(1,10,tid,'iniciar',payload(0))
    monkeypatch.setattr(s,'now_local',lambda:datetime(2026,12,15,8,10))
    s.command(1,10,tid,'finalizar',payload(1))
    s.review(1,99,tid,{'revision':2,'accion':'devolver','nota':'Rehacer'})
    s.cancel(1,99,tid,{'revision':3,'motivo':'No es necesario rehacer'})
    task=detail(tid,1)
    assert task['estado']=='cancelada' and task['intento']==2
    assert task['metricas']['segundos_efectivos']==600
    assert task['inicio'] is None and task['fin'] is None


@pytest.mark.parametrize('frequency', s.FRECUENCIAS)
def test_catalog_all_periodicities_and_reference_validation(daily_db, frequency):
    options = {'fecha_referencia':'2026-12-18'} if frequency in s.CON_REFERENCIA else {}
    task_id = catalog(frequency, **options)
    with repo.transaction() as c:
        task = repo.one(c, 'SELECT * FROM td_catalogo WHERE id=%s', (task_id,))
    assert task['frecuencia'] == frequency
    assert task['fecha_referencia'] == (date(2026,12,18) if options else None)
    if frequency in s.CON_REFERENCIA:
        with pytest.raises(s.Error):
            catalog(frequency)
        with pytest.raises(s.Error):
            catalog(frequency, fecha_referencia='2026-02-30')
        s.save_catalog(1,99,dict(task,frecuencia='diaria'),task_id)
        with repo.transaction() as c:
            changed = repo.one(c,'SELECT * FROM td_catalogo WHERE id=%s',(task_id,))
        assert changed['fecha_referencia'] is None and changed['dia_mes'] is None


@pytest.mark.parametrize('week,reference,expected', [
    ('2026-12-14','2026-12-18',[4]),
    ('2026-12-28','2026-12-18',[5]),  # Sábado habilitado.
    ('2027-01-11','2026-12-18',[]),   # Domingo 17 pasa al lunes 18.
    ('2027-01-18','2026-12-18',[0]),
    ('2027-02-01','2026-12-18',[0]),  # No se arrastra el desplazamiento del domingo.
    ('2026-12-07','2026-12-13',[]),   # Referencia en domingo.
    ('2026-12-14','2026-12-13',[0]),
    ('2026-12-21','2026-12-13',[]),
    ('2026-12-28','2026-12-13',[0]),
])
def test_fortnightly_workdays_without_cycle_drift(week,reference,expected):
    assert s.period_days(week,'quincenal',reference=reference) == expected


@pytest.mark.parametrize('frequency,reference,week,expected', [
    ('bimestral','2026-12-31','2027-01-25',[]),
    ('bimestral','2026-12-31','2027-02-22',[6]),
    ('bimestral','2026-12-31','2027-04-26',[4]),
    ('trimestral','2026-11-30','2027-02-22',[6]),
    ('semestral','2026-08-31','2027-02-22',[6]),
    ('semestral','2026-08-31','2027-08-30',[1]),
    ('anual','2028-02-29','2029-02-26',[2]),
    ('anual','2028-02-29','2032-02-23',[6]),
    ('anual','2028-02-29','2027-02-22',[]),
])
def test_calendar_periods_end_of_month_and_leap_year(frequency,reference,week,expected):
    assert s.period_days(week,frequency,reference=reference) == expected


def test_fortnightly_scheduler_keeps_anchor_across_empty_weeks(daily_db,monkeypatch):
    task_id = catalog('quincenal',fecha_referencia='2026-12-18')
    s.save_week(1,99,1,'2026-12-14',0,[row(task_id,[4])],True)
    for when in [datetime(2026,12,21,8),datetime(2026,12,28,8),datetime(2027,1,11,8),datetime(2027,1,18,8),datetime(2027,2,1,8)]:
        monkeypatch.setattr(s,'now_local',lambda when=when:when)
        s.generate_recurring()
        s.generate_recurring()
    dates = [t['fecha'] for t in tasks()]
    assert dates == [date(2026,12,18),date(2027,1,2),date(2027,1,18),date(2027,2,1)]
    assert all(d.weekday() != 6 for d in dates)
    empty = s.week_detail(1,1,'2026-12-21')['filas'][0]
    assert empty['dias'] == [] and empty['fecha_referencia'] == date(2026,12,18)


def test_periodic_plan_enforces_dates_and_preserves_snapshot(daily_db):
    task_id = catalog('quincenal',fecha_referencia='2026-12-18')
    with pytest.raises(s.Error,match='periodicidad'):
        s.save_week(1,99,1,'2026-12-14',0,[row(task_id,[5])],True)
    assert tasks() == []
    initial = row(task_id,[4])
    s.save_week(1,99,1,'2026-12-14',0,[initial],True)
    with repo.transaction() as c:
        task = repo.one(c,'SELECT * FROM td_catalogo WHERE id=%s',(task_id,))
    s.save_catalog(1,99,dict(task,fecha_referencia='2026-12-19'),task_id)
    # La fila guardada conserva el calendario original; las futuras copias usan el catálogo actualizado.
    s.save_week(1,99,1,'2026-12-14',1,[initial],True)
    detail = s.week_detail(1,1,'2026-12-14')
    assert detail['filas'][0]['fecha_referencia'] == date(2026,12,18)
    copied = s.copy_rows(1,1,date(2026,12,14),date(2026,12,28))
    assert copied[0]['dias'] == []  # El 03/01 cae domingo, pasa al 04/01.


@pytest.mark.parametrize('frequency,reference,target,expected', [
    ('bimestral','2026-12-31','2027-02-22','2027-02-28'),
    ('trimestral','2026-12-31','2027-03-29','2027-03-31'),
    ('semestral','2026-12-31','2027-06-28','2027-06-30'),
    ('anual','2026-12-31','2027-12-27','2027-12-31'),
])
def test_scheduler_generates_long_periods(daily_db,monkeypatch,frequency,reference,target,expected):
    task_id=catalog(frequency,fecha_referencia=reference)
    s.save_week(1,99,1,'2026-12-28',0,[row(task_id,[3])],True)
    monkeypatch.setattr(s,'now_local',lambda:datetime.fromisoformat(target+'T08:00:00'))
    s.generate_recurring()
    s.generate_recurring()
    assert [t['fecha'] for t in tasks()] == [date.fromisoformat(reference),date.fromisoformat(expected)]


def test_admin_periodicity_dates_are_iso_and_use_plan_snapshot(daily_db,monkeypatch):
    import re
    task_id=catalog('quincenal',fecha_referencia='2026-12-18')
    s.save_week(1,99,1,'2027-01-18',0,[row(task_id,[0])])
    with repo.transaction() as c:
        task=repo.one(c,'SELECT * FROM td_catalogo WHERE id=%s',(task_id,))
    s.save_catalog(1,99,dict(task,fecha_referencia='2026-12-20'),task_id)
    app=Flask(__name__,template_folder=str(Path(__file__).resolve().parents[1]/'templates'))
    app.secret_key='test-only'; app.register_blueprint(web.tareas_web_bp)
    app.jinja_loader=ChoiceLoader([DictLoader({'base.html':'{% block content %}{% endblock %}'}),app.jinja_loader])
    app.jinja_env.globals.update(can_web=lambda *a:True,csrf_token=lambda:'test')
    monkeypatch.setattr(auth,'can_access_module',lambda *a:True)
    monkeypatch.setattr(web,'scope',lambda:(1,[]))
    client=app.test_client()
    with client.session_transaction() as session: session['user_id']=99
    response=client.get('/tareas-diarias/planificador?semana=2027-01-18')
    assert response.status_code==200
    data=json.loads(re.search(r'id="td-data">(.*?)</script>',response.text,re.S).group(1))
    assert data['filas'][0]['fecha_referencia']=='2026-12-18'
    assert data['filas'][0]['dias_habilitados']==[0]
    updated=next(t for t in data['tareas'] if t['id']==task_id)
    assert updated['fecha_referencia']=='2026-12-20' and updated['dias_habilitados']==[1]
    response=client.get('/tareas-diarias/catalogo')
    assert response.status_code==200
    for frequency in s.FRECUENCIAS:
        assert f'value="{frequency}"' in response.text
    catalog_data=json.loads(re.search(r'id="catalog-data">(.*?)</script>',response.text,re.S).group(1))
    assert next(t for t in catalog_data if t['id']==task_id)['fecha_referencia']=='2026-12-20'


@pytest.mark.parametrize('value', [['24:00'], ['9:00'], ['10:60'], ['10:00:00'], ['10:00','10:00'], [''], [None], {}, '10:00', ['00:00']*25])
def test_invalid_execution_hours(value):
    with pytest.raises(s.Error):
        s.parse_hours(value)


def test_three_daily_times_are_independent_and_save_does_not_duplicate(daily_db):
    task_id=catalog(horarios=['18:00','10:00','15:00'])
    rows=[row(task_id)]
    s.save_week(1,99,1,'2026-12-14',0,rows)
    assigned=tasks()
    assert [t['hora_programada'] for t in assigned]==['10:00','15:00','18:00']
    assert len({t['id'] for t in assigned})==3
    detail=s.week_detail(1,1,'2026-12-14')
    assert detail['filas'][0]['horarios']==['10:00','15:00','18:00']
    assert len(detail['filas'][0]['registros'])==3
    s.save_week(1,99,1,'2026-12-14',1,rows)
    assert [t['id'] for t in tasks()]==[t['id'] for t in assigned]
    with repo.transaction() as c:
        assert repo.one(c,"SELECT COUNT(*) n FROM empleado_notificaciones WHERE tipo='tarea_diaria'")['n']==1


def test_schedule_overrides_split_employees_and_repeat_preserves_hours(daily_db,monkeypatch):
    tid=catalog(horarios=['10:00','15:00','18:00'])
    rows=[row(tid,horarios=['10:00','18:00']),row(tid,employee=11,horarios=['15:00'])]
    s.save_week(1,99,1,'2026-12-14',0,rows,True)
    assert [(t['empleado_id'],t['hora_programada']) for t in tasks()]==[(10,'10:00'),(10,'18:00'),(11,'15:00')]
    with repo.transaction() as c:
        definition=repo.one(c,'SELECT * FROM td_catalogo WHERE id=%s',(tid,))
    s.save_catalog(1,99,dict(definition,horarios=['08:00']),tid)
    monkeypatch.setattr(s,'now_local',lambda:datetime(2026,12,21,8))
    s.generate_recurring()
    copied=s.week_detail(1,1,'2026-12-21')
    assert [r['horarios'] for r in copied['filas']]==[['10:00','18:00'],['15:00']]
    assert sum(len(r['registros']) for r in copied['filas'])==18


def test_change_pending_time_cancels_old_with_reason_and_started_is_protected(daily_db):
    tid=catalog(horarios=['10:00','15:00','18:00'],foto_requerida=0)
    rows=[row(tid)]
    s.save_week(1,99,1,'2026-12-14',0,rows)
    original=tasks()
    rows[0]['horarios']=['10:00','16:00','18:00']
    with pytest.raises(s.Error):
        s.save_week(1,99,1,'2026-12-14',1,rows)
    assert len(tasks())==3 and tasks()[1]['estado']=='pendiente'
    s.save_week(1,99,1,'2026-12-14',1,rows,cancellation_reason='Cambio de turno')
    updated=tasks()
    assert len(updated)==4 and updated[1]['estado']=='cancelada'
    assert updated[1]['motivo_anulacion']=='Cambio de turno'
    assert updated[3]['hora_programada']=='16:00'
    s.command(1,10,original[0]['id'],'iniciar',payload(0))
    rows[0]['horarios']=['11:00','16:00','18:00']
    with pytest.raises(s.Error,match='iniciada'):
        s.save_week(1,99,1,'2026-12-14',2,rows,cancellation_reason='No debe cambiar la iniciada')
    assert len(tasks())==4 and tasks()[0]['hora_programada']=='10:00'


def test_cancel_one_time_keeps_other_occurrences_and_execution_separate(daily_db):
    tid=catalog(horarios=['10:00','15:00','18:00'])
    rows=[row(tid)]
    s.save_week(1,99,1,'2026-12-14',0,rows)
    first,second,third=tasks()
    s.cancel(1,99,second['id'],{'revision':0,'motivo':'No se necesita esta limpieza'})
    s.save_week(1,99,1,'2026-12-14',2,rows)
    assert [t['estado'] for t in tasks()]==['pendiente','cancelada','pendiente']
    s.command(1,10,first['id'],'iniciar',payload(0))
    s.command(1,10,first['id'],'evidencia',payload(1,observacion='Primera limpieza'),[photo()])
    with pytest.raises(s.Error,match='activa'):
        s.command(1,10,third['id'],'iniciar',payload(0))
    s.command(1,10,first['id'],'finalizar',payload(2))
    s.command(1,10,third['id'],'iniciar',payload(0))
    with pytest.raises(s.Error,match='foto'):
        s.command(1,10,third['id'],'finalizar',payload(1))
    assert len(s.detail(first['id'],1)['evidencias'])==1
    assert s.detail(third['id'],1)['evidencias']==[]


def test_untimed_and_midnight_are_distinct_and_new_hours_do_not_backfill(daily_db):
    tid=catalog(horarios=['00:00'])
    rows=[row(tid,horarios=[]),row(tid,employee=11)]
    s.save_week(1,99,1,'2026-12-14',0,rows)
    assert [t['hora_programada'] for t in tasks()]==[None,'00:00']
    assert s.detail(tasks()[0]['id'],1)['programada_at'] is None
    assert s.detail(tasks()[1]['id'],1)['programada_at']==datetime(2026,12,15,0,0)
    with pytest.raises(s.Error,match='pasados'):
        s.save_week(1,99,1,'2026-12-14',1,[row(tid,[0])],cancellation_reason='Cambio')
    assert len(tasks())==2


def test_mobile_scheduled_fields_order_and_lateness(daily_db,monkeypatch):
    s.save_week(1,99,1,'2026-12-14',0,[row(catalog(horarios=['18:00','10:00','15:00'])),row(catalog())])
    monkeypatch.setattr(s,'now_local',lambda:datetime(2026,12,15,12))
    app=Flask(__name__); app.register_blueprint(mobile.tareas_mobile_bp)
    monkeypatch.setattr(jwt,'verificar_token',lambda token:{'empleado_id':int(token)})
    from routes import carga_routes
    monkeypatch.setattr(carga_routes,'get_by_id',lambda eid:{'id':eid,'empresa_id':1,'activo':1})
    client=app.test_client(); headers={'Authorization':'Bearer 10'}; base='/api/v1/mobile/tareas'
    listing=client.get(base+'/asignaciones',headers=headers).json
    assert [t['hora_programada'] for t in listing['items']]==['10:00','15:00','18:00',None]
    assert [t['atrasada'] for t in listing['items']]==[True,False,False,False]
    assert listing['items'][0]['programada_at']=='2026-12-15T10:00:00-03:00'
    task_id=listing['items'][0]['id']
    detail=client.get(f'{base}/asignaciones/{task_id}',headers=headers).json
    assert detail['hora_programada']=='10:00' and detail['atrasada']
    assert 'horario_clave' not in detail
    s.cancel(1,99,task_id,{'revision':0,'motivo':'Cancelada'})
    assert not s.detail(task_id,1)['atrasada']
    vacios_plan([(10,1)])
    inbox=client.get(base+'/bandeja',headers=headers).json
    assert [t['hora_programada'] for t in inbox['items'][:3]]==['10:00','15:00','18:00']
    bottle=next(t for t in inbox['items'] if t['modulo']=='vacios')
    assert bottle['hora_programada'] is None and bottle['programada_at'] is None and not bottle['atrasada']
    pending = client.get(base+'/bandeja?modulo=tareas&vista=pendientes', headers=headers).json
    assert [t['hora_programada'] for t in pending['items']] == ['15:00', '18:00', None]
    assert pending['conteos'] == {'pendientes': 3, 'historial': 1}
    history = client.get(base+'/bandeja?modulo=tareas&vista=historial&estado=cancelada', headers=headers).json
    assert [t['id'] for t in history['items']] == [task_id]
    assert client.get(base+'/bandeja?modulo=vacios&vista=historial', headers=headers).json['total'] == 0


def test_existing_untimed_assignment_migration_preserves_identity(daily_db):
    s.save_week(1,99,1,'2026-12-14',0,[row(catalog())])
    original=tasks()[0]
    # Recrear únicamente las columnas/índices anteriores en esta DB aislada.
    with repo.transaction() as c:
        c.execute('ALTER TABLE td_asignaciones ADD UNIQUE KEY uq_td_ocurrencia (fila_id,fecha)')
        c.execute('ALTER TABLE td_asignaciones DROP INDEX uq_td_ocurrencia_hora')
        c.execute('ALTER TABLE td_asignaciones DROP COLUMN horario_clave, DROP COLUMN hora_programada')
        from scripts.migrate_20261216_02_tareas_horarios import migrate_cursor
        migrate_cursor(c); migrate_cursor(c)
    migrated=tasks()[0]
    assert migrated['id']==original['id'] and migrated['revision']==original['revision']
    assert migrated['estado']=='pendiente' and migrated['hora_programada'] is None
