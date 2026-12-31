from datetime import datetime
import json
import pytest
from tests.test_vacios_integration import database
from tests.test_vacios_catalogo import command
from tests.test_vacios_kpi_config import seed
from services import vacios_service as s
from services import vacios_unidades as units
from repositories import vacios_repository as repo


@pytest.mark.parametrize('value,unit,expected', [('1','cajones',1),('75','cajones',75),('1.5','pallets',75),('0.02','pallets',1),('0','cajones',0)])
def test_exact_conversion(value,unit,expected):
    assert units.boxes(value,unit)==expected


@pytest.mark.parametrize('value,unit', [('1.1','cajones'),('0.01','pallets'),('-1','cajones'),('NaN','pallets'),('Infinity','pallets'),('1e999999999','pallets'),('1','envases'),('50000001','cajones')])
def test_reject_fractional_boxes_invalid_units_and_limits(value,unit):
    with pytest.raises(s.VaciosError):units.boxes(value,unit)


def create(unit,qty,employee=10):
    pid=s.create_plan(1,99,dict(fecha='2026-12-15',sucursal_id=1,unidad_carga=unit,pallets_propios=qty),[(employee,qty,'propios')])
    with repo.transaction(read_only=True) as c:
        assert repo.one(c,'SELECT unidad_carga FROM cv_planes WHERE id=%s',(pid,))['unidad_carga']==unit
        return repo.one(c,'SELECT * FROM cv_tareas WHERE plan_id=%s',(pid,))


def test_assignment_unit_persists_edit_preserves_budget_and_audit(database):
    task=create('cajones',75)
    detail=s.get_detail(task['id'],1)
    assert detail['unidad_asignacion']=='cajones'
    assert detail['cantidad_asignada']==75 and detail['pallets_asignados']==1.5
    edit=dict(revision=0,empleado_id=10,tipo='propios',unidad_asignacion='cajones',cantidad_asignada=76,motivo='Corrección')
    with pytest.raises(s.VaciosError):s.edit_assignment(1,99,task['id'],edit)
    s.edit_assignment(1,99,task['id'],dict(edit,cantidad_asignada='1.5',unidad_asignacion='pallets'))
    updated=s.get_detail(task['id'],1)
    assert updated['unidad_asignacion']=='pallets' and updated['cantidad_asignada']==1.5
    event=json.loads(updated['eventos'][-1]['datos'])
    assert event['anterior']['unidad_asignacion']=='cajones' and event['nuevo']['unidad_asignacion']=='pallets'
    assert updated['cajones_asignados']==75


def test_mixed_units_approval_kpi_and_one_box_round_trip(database,monkeypatch):
    for unit,qty,employee in [('cajones',1,10),('pallets','1.5',11)]:
        task=create(unit,qty,employee)
        monkeypatch.setattr(s,'now_local',lambda:datetime(2026,12,15,8))
        s.command(1,employee,task['id'],'iniciar',command(0))
        monkeypatch.setattr(s,'now_local',lambda:datetime(2026,12,15,9))
        close=command(1,cantidad=qty,unidad_carga=unit)
        assert s.command(1,employee,task['id'],'finalizar',close,web_actor_id=99)
        assert not s.command(1,employee,task['id'],'finalizar',close,web_actor_id=99)
        s.review(1,99,task['id'],dict(revision=2))
        detail=s.get_detail(task['id'],1)
        assert detail['cantidad_asignada']==float(qty) and detail['unidad_asignacion']==unit
        assert detail['cajones_reales']==units.boxes(qty,unit)
    rows,groups=s.dashboard(1,'2026-12-15','2026-12-15')
    kpi=s.kpi_service.apply_targets(rows,groups,dict(objetivos=[dict(anio=2026,pallets_hora=0.76)]))
    assert kpi['valor']==0.76 and kpi['cajones_hora']==38 and kpi['estado']=='verde'


def test_kpi_box_target_normalizes_without_changing_compliance(database):
    seed()
    with repo.transaction() as c:
        c.execute("UPDATE kpis_definicion SET unidad='cajones/h' WHERE id=14")
        c.execute('UPDATE kpis_sector_objetivo SET objetivo_valor=225 WHERE kpi_id=14 AND anio=2026')
    s.kpi_service.save_link(1,99,dict(kpi_id=14,revision=1))
    with repo.transaction(read_only=True) as c:
        config=s.kpi_service.configuration(c,1,2026,2026)
    assert config['objetivos'][0]['pallets_hora']==4.5
    assert config['objetivos'][0]['cajones_hora']==225
    s.tramos.save_objective(1,99,dict(tipo='propios',pallets_hora=225,unidad_objetivo='cajones'))
    with repo.transaction(read_only=True) as c:
        assert s.tramos.objectives(c,1)[0]['pallets_hora']==4.5


def test_new_close_format_cannot_silently_mix_units():
    with pytest.raises(s.VaciosError):s.quantity(dict(cantidad=75,unidad_carga='cajones',pallets_completos=1,cajones_adicionales=25))
    assert s.quantity(dict(pallets_completos=1,cajones_adicionales=25))==75
