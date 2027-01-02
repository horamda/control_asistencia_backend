from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3
import pytest
from flask import Flask
from jinja2 import ChoiceLoader, DictLoader
from services import asistencia_vivo_service as service
from web.asistencias import asistencias_routes as routes
from web.auth import decorators as auth
from web.carga import carga_routes


@pytest.fixture
def database(monkeypatch):
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.create_function('TIME_FORMAT',2,lambda value,fmt:str(value)[:5] if value is not None else None)
    db.executescript('''
        CREATE TABLE empleados(id INTEGER,empresa_id INTEGER,legajo TEXT,apellido TEXT,nombre TEXT,sucursal_id INTEGER,sector_id INTEGER,activo INTEGER);
        CREATE TABLE sucursales(id INTEGER,empresa_id INTEGER,nombre TEXT);
        CREATE TABLE sectores(id INTEGER,empresa_id INTEGER,nombre TEXT);
        CREATE TABLE asistencia_marcas_reporte(empresa_id INTEGER,empleado_id INTEGER,fecha TEXT,hora TEXT,accion TEXT);
        INSERT INTO sucursales VALUES(1,1,'Centro'),(2,1,'Norte'),(3,2,'Ajena');
        INSERT INTO sectores VALUES(1,1,'Depósito'),(2,1,'Ventas'),(3,2,'Ajeno');
        INSERT INTO empleados VALUES(1,1,'100','Zapata','Ana',1,1,1),(2,1,'101','Alonso','Luis',1,1,1),
            (3,1,'102','Barrera','Luz',2,2,1),(4,1,'103','Inactivo','Uno',1,1,0),(5,2,'999','Otra','Empresa',3,3,1),
            (6,1,'104','Sin','Sector',NULL,NULL,1);
        INSERT INTO asistencia_marcas_reporte VALUES(1,1,'2027-01-02','08:00:00','ingreso'),(1,1,'2027-01-02','12:00:00','ingreso'),
            (1,1,'2027-01-02','14:00:00','egreso'),(1,2,'2027-01-02','07:00:00','egreso'),
            (1,3,'2027-01-01','09:00:00','ingreso'),(1,4,'2027-01-02','08:00:00','ingreso'),
            (2,5,'2027-01-02','08:00:00','ingreso'),(1,6,'2027-01-02','00:00:00','ingreso');
    ''')
    db.execute('ALTER TABLE empleados ADD COLUMN requiere_control_asistencia INTEGER DEFAULT 1')
    class Cursor:
        def execute(self,sql,args=()): self.result=db.execute(sql.replace('%s','?'),tuple(str(a) if hasattr(a,'isoformat') else a for a in args))
        def fetchall(self): return [dict(row) for row in self.result.fetchall()]
    @contextmanager
    def transaction(**kwargs): yield Cursor()
    monkeypatch.setattr(service.repo,'transaction',transaction)
    monkeypatch.setattr(service,'now_local',lambda:datetime(2027,1,2,10))
    yield db
    db.close()


def test_active_scope_duplicates_midnight_and_departures(database):
    data=service.snapshot(1)
    assert data['resumen']==dict(total=4,ingresaron=2,pendientes=2,porcentaje=50)
    assert [r['id'] for r in data['ingresaron']]==[6,1]
    assert [r['id'] for r in data['pendientes']]==[2,3]
    assert data['ingresaron'][1]['ingreso']=='08:00'
    assert service.snapshot(2)['resumen']['total']==1
    filtered=service.snapshot(1,1,1)
    assert filtered['resumen']['porcentaje']==50 and filtered['resumen']['total']==2
    assert service.snapshot(1,0,0)['resumen']['porcentaje']==100
    assert service.snapshot(1,3)['resumen']['total']==0
    combined=service.snapshot(1,sector=[1,2,1])
    assert combined['resumen']==dict(total=3,ingresaron=1,pendientes=2,porcentaje=33.3)
    assert service.snapshot(1,1,[1,2])['resumen']['total']==2
    assert service.snapshot(1,sector=[])['resumen']['total']==4
    assert service.snapshot(1,sector=[0,1])['resumen']['ingresaron']==2


def test_refresh_arrival_correction_inactivation_and_midnight(database,monkeypatch):
    database.execute("INSERT INTO asistencia_marcas_reporte VALUES (1,2,'2027-01-02','10:00:00','ingreso')")
    assert service.snapshot(1,1)['resumen']['porcentaje']==100
    database.execute("DELETE FROM asistencia_marcas_reporte WHERE empleado_id=2 AND accion='ingreso'")
    assert service.snapshot(1,1)['resumen']['porcentaje']==50
    database.execute('UPDATE empleados SET activo=0 WHERE id=2')
    assert service.snapshot(1,1)['resumen']['porcentaje']==100
    monkeypatch.setattr(service,'now_local',lambda:datetime(2027,1,3,0,0,1))
    assert service.snapshot(1)['resumen']['ingresaron']==0
    assert service.snapshot(1)['fecha']=='2027-01-03'


def test_exempt_personnel_excluded_from_both_lists_groups_and_denominator(database):
    # Exclude an employee who entered and another who did not; keep both active.
    database.execute('UPDATE empleados SET requiere_control_asistencia=0 WHERE id IN (1,2)')
    data=service.snapshot(1)
    assert data['resumen']==dict(total=2,ingresaron=1,pendientes=1,porcentaje=50)
    assert [r['id'] for r in data['ingresaron']]==[6]
    assert [r['id'] for r in data['pendientes']]==[3]
    assert service.snapshot(1,1,[1])['resumen']==dict(total=0,ingresaron=0,pendientes=0,porcentaje=0)
    assert sum(group['total'] for group in data['grupos'])==2
    assert database.execute('SELECT SUM(activo) FROM empleados WHERE id IN (1,2)').fetchone()[0]==2
    database.execute('UPDATE empleados SET requiere_control_asistencia=NULL WHERE id=2')
    assert service.snapshot(1)['resumen']['total']==3


def test_routes_permissions_tenant_scope_no_cache_and_escaped_names(database,monkeypatch):
    app=Flask(__name__,template_folder=str(Path(__file__).resolve().parents[1]/'templates'))
    app.secret_key='test'
    app.register_blueprint(routes.asistencias_bp)
    app.add_url_rule('/login',endpoint='web_auth.login',view_func=lambda:'login')
    app.jinja_loader=ChoiceLoader([DictLoader({'base.html':'{% block extra_head %}{% endblock %}{% block content %}{% endblock %}'}),app.jinja_loader])
    monkeypatch.setattr(auth,'get_web_user_by_id',lambda uid:dict(id=1,activo=1,rol='supervisor',empresa_id=1))
    monkeypatch.setattr(auth,'get_user_permissions',lambda uid:{'asistencias':{'ver':True}})
    client=app.test_client()
    assert client.get('/asistencias/en-vivo/datos').status_code==302
    with client.session_transaction() as session:session['user_id']=1
    database.execute("UPDATE empleados SET apellido='<script>alert(1)</script>' WHERE id=1")
    for path in ['/asistencias/en-vivo','/asistencias/en-vivo/datos?empresa_id=2']:
        response=client.get(path)
        assert response.status_code==200
        assert response.headers['Cache-Control']=='private, no-store'
        text=response.json['html'] if response.is_json else response.text
        assert '&lt;script&gt;' in text and '<script>alert' not in text
        assert 'Otra Empresa' not in text
    assert client.get('/asistencias/en-vivo/datos?sucursal_id=abc').status_code==400
    combined=client.get('/asistencias/en-vivo/datos?sector_id=1&sector_id=2')
    assert combined.status_code==200 and '1/3' in combined.json['html']
    assert 'Sin Sector' not in combined.json['html']
    page=client.get('/asistencias/en-vivo?sector_id=1&sector_id=2')
    assert 'value="1" checked' in page.text and 'value="2" checked' in page.text
    assert client.get('/asistencias/en-vivo/datos?sector_id=1&sector_id=abc').status_code==400
    monkeypatch.setattr(auth,'get_user_permissions',lambda uid:{'asistencias':{'ver':False}})
    assert client.get('/asistencias/en-vivo/datos').status_code==403
