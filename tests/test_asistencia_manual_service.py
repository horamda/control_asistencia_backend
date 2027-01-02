import json
import sqlite3
from pathlib import Path
import pytest
from services import asistencia_manual_service as service
from repositories import asistencia_repository as summaries
from repositories import asistencia_marca_repository as marks
import utils.asistencia as rules

@pytest.fixture
def attendance_db(monkeypatch):
    db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
    db.create_function('CONCAT',-1,lambda *args: ''.join(str(a or '') for a in args))
    basic=['empresa_id','empleado_id','fecha','hora_entrada','hora_salida','estado','observaciones','created_at']
    for side in ['entrada','salida']:
        basic += [f'{c}_{side}' for c in ['lat','lon','foto','metodo','gps_ok','gps_ref_lat','gps_ref_lon']]
        basic += [f'gps_{c}_{side}_m' for c in ['distancia','tolerancia']]
    db.execute('CREATE TABLE asistencias (id INTEGER PRIMARY KEY AUTOINCREMENT,'+','.join(c+' TEXT' for c in basic)+')')
    markcols=['empresa_id','empleado_id','asistencia_id','fecha','hora','accion','metodo','tipo_marca','lat','lon','foto','gps_ok','gps_distancia_m','gps_tolerancia_m','gps_ref_lat','gps_ref_lon','estado','observaciones','fecha_creacion','gps_precision_m','gps_simulada','gps_edad_s']
    db.execute('CREATE TABLE asistencia_marcas (id INTEGER PRIMARY KEY AUTOINCREMENT,corregida_manualmente INTEGER DEFAULT 0,'+','.join(c+' TEXT' for c in markcols)+')')
    db.executescript('''CREATE TABLE asistencia_correcciones(id INTEGER PRIMARY KEY,asistencia_id INTEGER,usuario_id INTEGER,accion TEXT,antes TEXT,despues TEXT);
      CREATE TABLE empleados(id INTEGER PRIMARY KEY,empresa_id INTEGER,legajo TEXT,nombre TEXT,apellido TEXT,dni TEXT,sucursal_id INTEGER,sector_id INTEGER,activo INTEGER,estado TEXT);
      CREATE TABLE empresas(id INTEGER PRIMARY KEY,razon_social TEXT);
      CREATE TABLE sucursales(id INTEGER PRIMARY KEY,nombre TEXT);
      CREATE TABLE sectores(id INTEGER PRIMARY KEY,nombre TEXT);
      INSERT INTO empleados VALUES(10,1,'10','Ana','Perez','10',1,1,1,'activo');
      INSERT INTO empresas VALUES(1,'Empresa');
      INSERT INTO sucursales VALUES(1,'Central');
      INSERT INTO sectores VALUES(1,'Almacen');''')
    view=(Path(__file__).parents[1]/'migrations/20260920_03_asistencia_reportes.sql').read_text(encoding='utf-8').replace('CREATE OR REPLACE VIEW','CREATE VIEW')
    db.executescript(view)
    failure={'audit':False}
    class Cursor:
        def __init__(self,dictionary=False): self.dictionary=dictionary
        def execute(self,sql,args=()):
            if failure['audit'] and 'INSERT INTO asistencia_correcciones' in sql: raise RuntimeError('audit failed')
            sql=sql.replace('%s','?').replace(' FOR UPDATE','')
            self.c=db.execute(sql,args);self.lastrowid=self.c.lastrowid;self.rowcount=self.c.rowcount
        def fetchone(self):
            r=self.c.fetchone();return (dict(r) if self.dictionary else tuple(r)) if r else None
        def fetchall(self):return [dict(r) if self.dictionary else tuple(r) for r in self.c.fetchall()]
        def close(self):pass
    class Connection:
        def cursor(self,**kw):return Cursor(**kw)
        def commit(self):db.commit()
        def rollback(self):db.rollback()
        def start_transaction(self):pass
        def close(self):pass
    for module in [service,summaries,marks]:monkeypatch.setattr(module,'get_db',Connection)
    monkeypatch.setattr(rules,'get_horario_esperado',lambda *a:{'bloques':[{'entrada':'08:00','salida':'17:00'}],'tolerancia':5})
    yield db,failure
    db.close()


def payload(**kw):
    return {'empresa_id':1,'empleado_id':10,'fecha':'2026-09-18','hora_entrada':'08:00','hora_salida':'17:00',**kw}


def test_manual_create_and_report_consistency(attendance_db):
    db,_=attendance_db
    aid=service.save_manual(payload(),actor=99)
    assert summaries.get_by_id(aid)['estado']=='ok'
    rows=marks.get_for_export_admin(empleado_id=10)
    assert len(rows)==2
    assert all(r['metodo']=='manual' for r in rows)
    assert len(marks.get_page_by_empleado(10,1,20)[0])==2
    assert db.execute('SELECT COUNT(*) FROM asistencia_correcciones').fetchone()[0]==1


def test_manual_entry_without_schedule_is_recorded_and_audited(attendance_db,monkeypatch):
    db,_=attendance_db
    monkeypatch.setattr(rules,'get_horario_esperado',lambda *a:None)
    errors,_=rules.validar_asistencia(10,'2027-01-02','08:30','')
    assert errors  # Default validation for other callers remains strict.
    aid=service.save_manual(payload(fecha='2027-01-02',hora_entrada='08:30',hora_salida=''),actor=99)
    assert summaries.get_by_id(aid)['estado']=='ok'
    row=db.execute('SELECT hora,accion,metodo FROM asistencia_marcas').fetchone()
    assert tuple(row)==('08:30','ingreso','manual')
    assert db.execute('SELECT usuario_id FROM asistencia_correcciones').fetchone()[0]==99


def test_manual_outside_schedule_allowed_but_invalid_times_rejected(attendance_db,monkeypatch):
    aid=service.save_manual(payload(hora_entrada='06:30',hora_salida=''),actor=99)
    assert summaries.get_by_id(aid)['hora_entrada']=='06:30'
    monkeypatch.setattr(rules,'get_horario_esperado',lambda *a:None)
    with pytest.raises(ValueError,match='invalida'):
        service.save_manual(payload(fecha='2027-01-02',hora_entrada='25:30',hora_salida=''))
    with pytest.raises(ValueError,match='invalida'):
        service.save_manual(payload(fecha='2027-02-31',hora_entrada='08:30',hora_salida=''))


def test_manual_edit_recalculates_state_and_keeps_mark_id(attendance_db):
    db,_=attendance_db
    aid=service.save_manual(payload(hora_entrada='09:00'))
    row=marks.get_for_export_admin(accion='ingreso')[0]
    assert summaries.get_by_id(aid)['estado']=='tarde'
    service.change_mark(marca_id=row['id'],hora='08:00',accion='ingreso',actor=99)
    assert summaries.get_by_id(aid)['estado']=='ok'
    now=marks.get_for_export_admin(accion='ingreso')[0]
    assert now['id']==row['id'] and now['corregida_manualmente']==1
    audit=json.loads(db.execute('SELECT antes FROM asistencia_correcciones ORDER BY id DESC LIMIT 1').fetchone()[0])
    assert audit['resumen']['hora_entrada']=='09:00'


def test_summary_edit_synchronizes_and_complex_rejected(attendance_db):
    db,_=attendance_db
    aid=service.save_manual(payload())
    service.save_manual(payload(hora_entrada='09:00'),asistencia_id=aid)
    assert marks.get_for_export_admin(accion='ingreso')[0]['hora']=='09:00'
    service.change_mark(asistencia_id=aid,action='crear',accion='ingreso',hora='10:00')
    with pytest.raises(ValueError,match='varias marcas'):
        service.save_manual(payload(hora_entrada='08:00'),asistencia_id=aid)
    assert summaries.get_by_id(aid)['hora_entrada']=='09:00'


def test_failure_rolls_back_summary_marks_and_audit(attendance_db):
    db,fail=attendance_db
    aid=service.save_manual(payload())
    fail['audit']=True
    with pytest.raises(RuntimeError):service.save_manual(payload(hora_entrada='09:00'),asistencia_id=aid)
    assert summaries.get_by_id(aid)['hora_entrada']=='08:00'
    assert marks.get_for_export_admin(accion='ingreso')[0]['hora']=='08:00'
    with pytest.raises(RuntimeError):service.delete_manual(aid)
    assert summaries.get_by_id(aid)
    assert len(marks.get_for_export_admin())==2


def test_legacy_summary_is_visible_without_writes_or_duplicates(attendance_db):
    db,_=attendance_db
    aid=summaries.create(payload(estado='ok'))
    rows=marks.get_for_export_admin()
    assert len(rows)==2 and all(r['es_resumen']==1 and r['id'] is None for r in rows)
    assert db.execute('SELECT COUNT(*) FROM asistencia_marcas').fetchone()[0]==0
    service.save_manual(payload(),asistencia_id=aid)
    rows=marks.get_for_export_admin()
    assert len(rows)==2 and all(r['es_resumen']==0 for r in rows)


def test_add_to_legacy_absence_and_delete_recalculate(attendance_db):
    db,_=attendance_db
    aid=summaries.create(payload(hora_entrada=None,hora_salida=None,estado='ausente'))
    mid=service.change_mark(asistencia_id=aid,action='crear',accion='ingreso',hora='08:00')
    assert summaries.get_by_id(aid)['estado']=='ok'
    service.change_mark(marca_id=mid,action='eliminar')
    assert summaries.get_by_id(aid)['estado']=='ausente'
    service.delete_manual(aid)
    assert summaries.get_by_id(aid) is None
    assert not marks.get_for_export_admin()


def test_add_to_legacy_preserves_other_endpoint(attendance_db):
    db,_=attendance_db
    aid=summaries.create(payload(hora_salida=None,estado='ok'))
    service.change_mark(asistencia_id=aid,action='crear',accion='egreso',hora='17:00')
    assert summaries.get_by_id(aid)['hora_entrada']=='08:00'
    assert len(marks.get_for_export_admin())==2

def test_duplicate_manual_day_is_rejected(attendance_db):
    db,_=attendance_db
    service.save_manual(payload())
    with pytest.raises(ValueError):service.save_manual(payload())
    assert db.execute('SELECT COUNT(*) FROM asistencias').fetchone()[0]==1


def test_report_has_no_implicit_20000_row_cutoff(attendance_db):
    db,_=attendance_db
    db.executemany("INSERT INTO asistencia_marcas(empresa_id,empleado_id,fecha,hora,accion,metodo,tipo_marca) VALUES(1,10,'2026-09-18','08:00','ingreso','manual','jornada')",[()]*20001)
    db.commit()
    assert len(marks.get_for_export_admin())==20001
    assert len(marks.get_for_export_admin(limit=10))==10


def test_monthly_report_reflects_manual_hours(attendance_db):
    from services.asistencia_monthly_report_service import build_monthly_attendance_report
    db,_=attendance_db
    aid=service.save_manual(payload())
    employees=[{'id':10,'activo':1,'nombre':'Ana','apellido':'Perez'}]
    before=build_monthly_attendance_report(year=2026,month=9,empleados=employees,marcas=marks.get_for_export_admin(),justificaciones=[])
    service.save_manual(payload(hora_salida='16:00'),asistencia_id=aid)
    after=build_monthly_attendance_report(year=2026,month=9,empleados=employees,marcas=marks.get_for_export_admin(),justificaciones=[])
    assert before['kpis']['horas_trabajadas']==9
    assert after['kpis']['horas_trabajadas']==8
    assert summaries.get_by_id(aid)['estado']=='salida_anticipada'
    assert marks.get_for_export_admin(accion='egreso')[0]['hora']=='16:00'


def _egreso_app(hora):
    return summaries.upsert_resumen_desde_marca(empleado_id=10, fecha='2026-09-18', hora=hora, accion='egreso',
                                                metodo='qr', lat=None, lon=None, foto=None, estado='ok')


def test_ingreso_manual_tras_el_almuerzo_abre_tramo_y_la_app_puede_egresar(attendance_db):
    # Entra 7:00, sale 12:00, se olvida de fichar a las 14:00 (lo cargan a mano) y egresa con la app a las 17:00.
    db,_=attendance_db
    manana=service.save_manual(payload(hora_entrada='07:00',hora_salida='12:00'))
    service.change_mark(asistencia_id=manana,action='crear',accion='ingreso',hora='14:00',actor=99)
    filas=db.execute('SELECT id,hora_entrada,hora_salida FROM asistencias ORDER BY id').fetchall()
    assert [(f['hora_entrada'],f['hora_salida']) for f in filas]==[('07:00','12:00'),('14:00',None)]
    tarde=_egreso_app('17:00')
    assert tarde==filas[1]['id']
    assert summaries.get_by_id(tarde)['hora_salida']=='17:00'
    assert summaries.get_by_id(manana)['hora_salida']=='12:00'


def test_egreso_app_repara_ingreso_manual_cargado_antes_del_arreglo(attendance_db):
    db,_=attendance_db
    aid=service.save_manual(payload(hora_entrada='07:00',hora_salida='12:00'))
    # Dato viejo: el ingreso de las 14:00 quedo dentro del tramo de la manana (cerrado a las 12:00).
    db.execute("INSERT INTO asistencia_marcas(empresa_id,empleado_id,asistencia_id,fecha,hora,accion,metodo,tipo_marca)"
               " VALUES(1,10,?,'2026-09-18','14:00','ingreso','manual','jornada')",(aid,))
    db.commit()
    tarde=_egreso_app('17:00')
    assert tarde!=aid
    assert (summaries.get_by_id(tarde)['hora_entrada'],summaries.get_by_id(tarde)['hora_salida'])==('14:00','17:00')
    assert (summaries.get_by_id(aid)['hora_entrada'],summaries.get_by_id(aid)['hora_salida'])==('07:00','12:00')


def test_planilla_marca_fichadas_manuales_y_automaticas():
    from web.asistencias.planilla_helpers import _build_planilla_pares
    marcas=[dict(id=1,accion='ingreso',hora='07:00',metodo='qr',corregida_manualmente=0),
            dict(id=2,accion='egreso',hora='12:00',metodo='qr',corregida_manualmente=1),
            dict(id=3,accion='ingreso',hora='14:00',metodo='manual',observaciones='Olvido de fichada'),
            dict(id=4,accion='egreso',hora='17:00',metodo='automatico',observaciones='Egreso automatico por olvido')]
    pares,_=_build_planilla_pares(marcas,0)
    assert pares[0]['ingreso_origen'] is None
    assert pares[0]['egreso_origen']=={'codigo':'M','texto':'Corregida a mano (fichada original por qr)'}
    assert pares[1]['ingreso_origen']=={'codigo':'M','texto':'Cargada a mano desde el panel: Olvido de fichada'}
    assert pares[1]['egreso_origen']['codigo']=='A'


@pytest.mark.parametrize("ausente", [False, True])
def test_egreso_sin_ingreso_no_inventa_entrada_y_preserva_salida_al_reingresar(attendance_db, ausente):
    if ausente:
        summaries.create(payload(hora_entrada=None, hora_salida=None, estado='ausente'))
    args = dict(empleado_id=10, fecha='2026-09-18', metodo='qr', lat=None, lon=None, foto=None, estado='ok')
    aid = summaries.upsert_resumen_desde_marca(**args, hora='16:56', accion='egreso', permitir_egreso_sin_ingreso=True)
    row = summaries.get_by_id(aid)
    assert row['hora_entrada'] is None
    assert row['hora_salida'] == '16:56'
    with pytest.raises(ValueError):
        summaries.upsert_resumen_desde_marca(**args, hora='17:00', accion='egreso', permitir_egreso_sin_ingreso=True)
    siguiente = summaries.upsert_resumen_desde_marca(**args, hora='18:00', accion='ingreso')
    assert siguiente != aid
    assert summaries.get_by_id(aid)['hora_salida'] == '16:56'


@pytest.mark.parametrize('hora,esperado', [('09:00',False),('10:00',False),('15:59',False),('16:00',True),('16:56',True),('18:00',True),('18:01',False)])
def test_rango_egreso_conservador(hora, esperado):
    assert rules.es_rango_egreso(hora, {'bloques':[{'entrada':'09:00','salida':'17:00'}]}) is esperado


def test_rango_egreso_horario_partido_ambiguo_y_sin_horario():
    assert not rules.es_rango_egreso('16:56', None)
    bloques = [{'entrada':'09:00','salida':'13:00'}, {'entrada':'14:00','salida':'17:00'}]
    assert not rules.es_rango_egreso('13:30', {'bloques':bloques})
    assert not rules.es_rango_egreso('13:50', {'bloques':bloques})
    assert rules.es_rango_egreso('12:56', {'bloques':bloques})


def test_correction_rejects_stale_mark_and_preserves_audit_reason(attendance_db):
    db, _ = attendance_db
    aid = service.save_manual(payload())
    mid = marks.get_for_export_admin(accion='ingreso')[0]['id']
    with pytest.raises(ValueError, match='Otra persona'):
        service.change_mark(marca_id=mid, hora='09:00', accion='ingreso',
                            expected=('07:00', 'ingreso'), observaciones='Correccion')
    assert summaries.get_by_id(aid)['hora_entrada'] == '08:00'
    service.change_mark(marca_id=mid, action='eliminar', expected=('08:00', 'ingreso'),
                        observaciones='Duplicado confirmado', actor=99)
    audit = db.execute('SELECT despues FROM asistencia_correcciones ORDER BY id DESC LIMIT 1').fetchone()[0]
    assert json.loads(audit)['motivo'] == 'Duplicado confirmado'


def test_identical_times_are_flagged_even_without_minimum_interval():
    from web.asistencias.planilla_helpers import _build_planilla_pares
    _, errors = _build_planilla_pares([
        {'id': 1, 'hora': '08:00', 'accion': 'ingreso'},
        {'id': 2, 'hora': '08:00', 'accion': 'egreso'},
    ], 0)
    assert any('misma hora' in message for message in errors)


def test_insert_break_preserves_endpoints_and_splits_summaries(attendance_db):
    db, _ = attendance_db
    aid = service.save_manual(payload(hora_entrada='08:29', hora_salida='17:28'))
    original = marks.get_for_export_admin()
    new_id = service.insert_break(aid, salida='12:30', reingreso='13:30', motivo='Faltaba almuerzo',
                                 expected=('08:29', '17:28'), actor=99)
    first, second = summaries.get_by_id(aid), summaries.get_by_id(new_id)
    assert (first['hora_entrada'], first['hora_salida']) == ('08:29', '12:30')
    assert (second['hora_entrada'], second['hora_salida']) == ('13:30', '17:28')
    after = {m['id']: m for m in marks.get_for_export_admin()}
    assert len(after) == 4
    for mark in original:
        for key in ('hora', 'accion', 'metodo', 'foto', 'lat', 'lon'):
            assert after[mark['id']].get(key) == mark.get(key)
    with pytest.raises(ValueError):
        service.insert_break(aid, salida='12:30', reingreso='13:30', motivo='Reintento', expected=('08:29', '17:28'))
    assert len(marks.get_for_export_admin()) == 4


@pytest.mark.parametrize('salida,reingreso', [('07:00','13:30'),('13:30','12:30'),('12:30','18:00')])
def test_insert_break_rejects_invalid_sequence_without_changes(attendance_db, salida, reingreso):
    db, _ = attendance_db
    aid = service.save_manual(payload())
    with pytest.raises(ValueError):
        service.insert_break(aid, salida=salida, reingreso=reingreso, motivo='Correccion', expected=('08:00','17:00'))
    assert len(marks.get_for_export_admin()) == 2
    assert db.execute('SELECT COUNT(*) FROM asistencias').fetchone()[0] == 1


def test_insert_break_rolls_back_both_marks_and_new_summary_if_audit_fails(attendance_db):
    db, fail = attendance_db
    aid = service.save_manual(payload())
    fail['audit'] = True
    with pytest.raises(RuntimeError):
        service.insert_break(aid, salida='12:30', reingreso='13:30', motivo='Correccion', expected=('08:00','17:00'))
    assert len(marks.get_for_export_admin()) == 2
    assert db.execute('SELECT COUNT(*) FROM asistencias').fetchone()[0] == 1


def _two_intervals():
    first = service.save_manual(payload(hora_entrada='08:29', hora_salida='17:28'))
    mid = service.change_mark(asistencia_id=first, action='crear', accion='ingreso', hora='20:34')
    second = next(m['asistencia_id'] for m in marks.get_for_export_admin() if m['id'] == mid)
    service.change_mark(asistencia_id=second, action='crear', accion='egreso', hora='21:34')
    return first, second


def test_day_editor_moves_pair_and_fills_gap_preserving_original_marks(attendance_db):
    first, second = _two_intervals()
    original = {m['id']:m for m in marks.get_for_export_admin()}
    snapshot = service.day_editor(first)
    old_first, old_second = snapshot['pares']
    pairs = [dict(ingreso=old_first['ingreso'], egreso=dict(id=None,hora='12:30')),
             dict(ingreso=dict(id=None,hora='13:30'), egreso=old_first['egreso']), old_second]
    service.save_day_editor(first, pairs=pairs, version=snapshot['version'], reason='Faltaban fichadas del almuerzo', actor=99)
    after = {m['id']:m for m in marks.get_for_export_admin()}
    assert len(after) == 6
    for mid, mark in original.items():
        assert after[mid]['hora'] == mark['hora']
        assert after[mid]['accion'] == mark['accion']
        assert after[mid]['metodo'] == mark['metodo']
    assert summaries.get_by_id(first)['hora_salida'] == '12:30'
    assert summaries.get_by_id(second)['hora_entrada'] == '20:34'
    current = service.day_editor(first)
    assert [(p['ingreso']['hora'],p['egreso']['hora']) for p in current['pares']] == [
        ('08:29','12:30'),('13:30','17:28'),('20:34','21:34')]
    with pytest.raises(ValueError, match='cambió'):
        service.save_day_editor(first, pairs=pairs, version=snapshot['version'], reason='Reintento')
    assert len(marks.get_for_export_admin()) == 6


@pytest.mark.parametrize('invalid', ['gap','overlap','foreign','duplicate','reason'])
def test_day_editor_invalid_changes_are_atomic(attendance_db, invalid):
    first, _ = _two_intervals()
    snapshot = service.day_editor(first)
    pairs = snapshot['pares']
    if invalid == 'gap': pairs.insert(1, {})
    if invalid == 'overlap': pairs[1]['ingreso']['hora'] = '16:00'
    if invalid == 'foreign': pairs[0]['ingreso']['id'] = 999999
    if invalid == 'duplicate': pairs[1]['ingreso']['id'] = pairs[0]['ingreso']['id']
    with pytest.raises(ValueError):
        service.save_day_editor(first, pairs=pairs, version=snapshot['version'], reason='' if invalid=='reason' else 'Correccion')
    assert service.day_editor(first)['version'] == snapshot['version']


def test_day_editor_rolls_back_changes_if_audit_fails(attendance_db):
    db, failure = attendance_db
    first, _ = _two_intervals()
    snapshot = service.day_editor(first)
    pairs = snapshot['pares']
    pairs[0]['egreso']['hora'] = '12:30'
    pairs.insert(1, dict(ingreso=dict(id=None,hora='13:30'), egreso=dict(id=None,hora='17:28')))
    failure['audit'] = True
    with pytest.raises(RuntimeError):
        service.save_day_editor(first, pairs=pairs, version=snapshot['version'], reason='Correccion')
    assert service.day_editor(first)['version'] == snapshot['version']
    assert db.execute('SELECT COUNT(*) FROM asistencias').fetchone()[0] == 2
