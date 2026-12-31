from datetime import datetime
from uuid import uuid4
import pytest
from mysql.connector import IntegrityError
from tests.test_vacios_integration import database
from repositories import vacios_repository as repo
from services import vacios_service as s
from services import vacios_catalogo_service as catalog


def get_type(type_id):
    with repo.transaction(read_only=True) as c:
        return repo.one(c,'SELECT * FROM cv_tipos WHERE id=%s',(type_id,))


def assignment(kind, employee=10, available=10, quantity=5):
    pid=s.create_plan(1,99,dict(fecha='2026-12-15',sucursal_id=1,**{'pallets_'+kind:available}),[(employee,quantity,kind)])
    with repo.transaction(read_only=True) as c:
        return repo.one(c,'SELECT * FROM cv_tareas WHERE plan_id=%s',(pid,))


def command(revision, **kwargs):
    return dict(envio_id=str(uuid4()),revision=revision,**kwargs)


def test_catalog_create_rename_cancel_reactivate_preserves_assignment(database,monkeypatch):
    tid=catalog.save(1,99,dict(nombre='Botella retornable 1 litro',descripcion='Clasificar por marca'))
    row=get_type(tid)
    task=assignment(row['codigo'])
    catalog.save(1,99,dict(nombre='Botella retornable grande',descripcion='',revision=0),tid)
    assert s.get_detail(task['id'],1)['tipo_nombre']=='Botella retornable 1 litro'
    catalog.set_active(1,99,tid,dict(activo='0',revision=1,motivo='Fuera de uso'))
    with repo.transaction(read_only=True) as c:
        assert row['codigo'] not in [t['codigo'] for t in catalog.catalog(c,1,active_only=True)]
    with pytest.raises(s.VaciosError): assignment(row['codigo'])
    # Existing assignments can complete after their catalog type is deactivated.
    s.command(1,10,task['id'],'iniciar',command(0))
    monkeypatch.setattr(s,'now_local',lambda:datetime(2026,12,15,9))
    s.command(1,10,task['id'],'finalizar',command(1,pallets_completos=5,cajones_adicionales=0))
    s.review(1,99,task['id'],dict(revision=2))
    rows,groups=s.dashboard(1,'2026-12-15','2026-12-15',filters={'tipo':row['codigo']})
    assert groups[0]['pallets_hora']==5
    typed=next(t for t in s.type_dashboard(groups) if t['tipo']==row['codigo'])
    assert typed['pallets']==5
    catalog.set_active(1,99,tid,dict(activo='1',revision=2,motivo='Vuelve a utilizarse'))
    assert assignment(row['codigo'])['tipo']==row['codigo']
    with repo.transaction(read_only=True) as c:
        assert len(repo.all_rows(c,'SELECT * FROM cv_tipos_eventos WHERE tipo_id=%s',(tid,)))==4


def test_catalog_tenant_revision_duplicate_and_stale_form(database):
    tid=catalog.save(1,99,dict(nombre='Envase especial'))
    code=get_type(tid)['codigo']
    for action in [lambda:catalog.save(2,99,dict(nombre='Ajeno',revision=0),tid),
                   lambda:catalog.set_active(2,99,tid,dict(activo='0',revision=0,motivo='Ajeno'))]:
        with pytest.raises(s.VaciosError) as err: action()
        assert err.value.status==404
    with pytest.raises(IntegrityError):catalog.save(1,99,dict(nombre='Envase especial'))
    with pytest.raises(s.VaciosError):catalog.set_active(1,99,tid,dict(activo='0',revision=99,motivo='Desactualizado'))
    catalog.set_active(1,99,tid,dict(activo='0',revision=0,motivo='Prueba'))
    with pytest.raises(s.VaciosError):
        s.create_plan(1,99,dict(fecha='2026-12-15',sucursal_id=1,pallets_propios=3,**{'pallets_'+code:2}),[(10,1,'propios')])
    assert get_type(tid)['activo']==0


def test_assignment_edit_respects_budget_employee_type_and_revision(database):
    task=assignment('propios')
    data=dict(revision=0,empleado_id=11,pallets_asignados=8,tipo='propios',motivo='Cambio de turno')
    with pytest.raises(s.VaciosError):s.edit_assignment(2,99,task['id'],data)
    with pytest.raises(s.VaciosError):s.edit_assignment(1,99,task['id'],dict(data,pallets_asignados=11))
    with pytest.raises(s.VaciosError):s.edit_assignment(1,99,task['id'],dict(data,empleado_id=20))
    s.edit_assignment(1,99,task['id'],data)
    detail=s.get_detail(task['id'],1)
    assert detail['empleado_id']==11 and detail['pallets_asignados']==8 and detail['revision']==1
    assert detail['eventos'][-1]['accion']=='editar_asignacion'
    with pytest.raises(s.VaciosError):s.edit_assignment(1,99,task['id'],data)
    s.command(1,11,task['id'],'iniciar',command(1))
    with pytest.raises(s.VaciosError):s.edit_assignment(1,99,task['id'],dict(data,revision=2))


def test_filters_and_annulled_exclusion_use_same_rows(database):
    a=assignment('propios'); b=assignment('mixtos',employee=11)
    s.cancel(1,99,a['id'],dict(revision=0,motivo='Duplicado'))
    rows,groups=s.dashboard(1,'2026-12-15','2026-12-15',filters={'empleado_id':11,'tipo':'mixtos','estado':'pendiente'})
    assert [r['id'] for r in rows]==[b['id']]
    assert sum(g['asignados'] for g in groups)==5
    rows,groups=s.dashboard(1,'2026-12-15','2026-12-15',filters={'estado':'cancelada'})
    assert [r['id'] for r in rows]==[a['id']] and groups==[]


def test_portal_catalog_planner_dashboard_and_edit_pages(database,monkeypatch):
    import app as app_module
    from web.auth import decorators as auth
    from web.vacios import routes
    monkeypatch.setenv('APP_PORTAL','deposito')
    monkeypatch.delenv('PORTAL_DEPOSITO_URL',raising=False)
    monkeypatch.setattr(app_module,'init_db',lambda:None)
    monkeypatch.setattr(auth,'get_web_user_by_id',lambda uid:dict(id=99,activo=1,rol='supervisor',empresa_id=1))
    permissions={'clasificacion_vacios':dict(ver=True,crear=True,editar=True,aprobar=True)}
    monkeypatch.setattr(auth,'get_user_permissions',lambda uid:permissions)
    monkeypatch.setattr(routes,'scope',lambda:(1,[]))
    with repo.transaction() as c:
        c.execute('CREATE TABLE sectores (id INT PRIMARY KEY,empresa_id INT,nombre VARCHAR(100))')
        c.execute('CREATE TABLE puestos (id INT PRIMARY KEY,empresa_id INT,nombre VARCHAR(100))')
        c.execute('ALTER TABLE empleados ADD COLUMN sector_id INT, ADD COLUMN puesto_id INT')
    tid=catalog.save(1,99,dict(nombre='Botellas verdes'))
    code=get_type(tid)['codigo']
    task=assignment(code)
    app=app_module.create_app()
    app.config.update(TESTING=True,WTF_CSRF_ENABLED=False)
    client=app.test_client()
    with client.session_transaction() as session:session.update(user_id=99,user_role='supervisor')
    for url in ['/tipos-envase','/planificar','/?desde=2026-12-15&hasta=2026-12-15',f"/asignaciones/{task['id']}"]:
        response=client.get('/clasificacion-vacios'+url)
        assert response.status_code==200
        assert 'Botellas verdes' in response.text
        assert 'deposito-header' in response.text
    catalog.set_active(1,99,tid,dict(activo='0',revision=0,motivo='No disponible'))
    response=client.get('/clasificacion-vacios/planificar')
    assert f'data-available="{code}"' not in response.text
    assert 'Botellas verdes' in client.get('/clasificacion-vacios/tipos-envase').text
    permissions['clasificacion_vacios']['editar']=False
    assert client.post(f'/clasificacion-vacios/tipos-envase/{tid}/estado',data=dict(activo='1',revision=1,motivo='Intento')).status_code==403
    assert get_type(tid)['activo']==0
    app.config['WTF_CSRF_ENABLED']=True
    assert client.post('/clasificacion-vacios/tipos-envase',data=dict(nombre='Sin token')).status_code==400


def test_empty_active_catalog_blocks_planning(database):
    with repo.transaction() as c:c.execute('UPDATE cv_tipos SET activo=0 WHERE empresa_id=1')
    with pytest.raises(s.VaciosError):assignment('propios')
