import datetime as dt
import json
from contextlib import nullcontext

from services import external_horas_service as service


def test_daily_report_scope_and_all_states(monkeypatch):
    employees = [dict(id=i, legajo=str(i), nombre="Ana", apellido="Perez", sucursal_id=i,
                      sucursal_nombre=site, sector_id=1, sector_nombre=sector)
                 for i, site, sector in [(1, "Casa Central", "Logística"), (2, "Dolores", "LOGISTICA"),
                                         (3, "Otra", "Logistica"), (4, "Dolores", "Ventas"),
                                         (5, "CASA CENTRAL", "OPERACIONES"), (6, "Dolores", "Almacén"),
                                         (7, "CHASCOMUS", "OPERACIONES"), (8, "Dolores", None)]]
    monkeypatch.setattr(service.db, "transaction", lambda **kw: nullcontext(None))
    monkeypatch.setattr(service.calc, "_empleados", lambda *args: employees)
    states = [None, "pendiente", "visto_jefe", "rechazada", "aprobada", "liquidada", "compensada"]
    days = [dict(fecha=dt.date(2026, 12, i + 1), estado="normal", motivo=None,
                 programados=480, fichados=540 if state else 480, trabajados=540 if state else 480,
                 ordinarios=480, excedente=60 if state else 0, detalle_tramos=[]) for i, state in enumerate(states)]
    days.append(dict(days[0], fecha=dt.date(2026, 12, 8), estado="revisar", motivo="Falta egreso"))
    def calculate(company, start, end, filters):
        assert company == 7
        assert filters["ids"] == {1, 2, 5, 6}
        return dict(empleados=[dict(empleado=employees[0], dias=days)], calculado_at=dt.datetime(2026, 12, 8))
    monkeypatch.setattr(service.calc, "calcular", calculate)
    decisions = {(1, days[i]["fecha"]): dict(estado=state, resuelto_por=9,
                                             minutos_habil=30, minutos_descanso=0)
                 for i, state in enumerate(states) if state and state != "pendiente"}
    monkeypatch.setattr(service.extras, "_decisiones", lambda *args: decisions)
    report = service.consultar(7, "2026-12-01", "2026-12-08")
    assert report["count"] == 8
    assert [r["estado_horas_extras"] for r in report["data"][:7]] == ["sin_extras", *states[1:]]
    assert report["data"][4]["minutos_excedente"] == 60
    assert report["data"][4]["minutos_extras_aprobados"] == 30
    assert report["data"][3]["minutos_extras_aprobados"] == 0
    assert report["data"][-1]["estado_jornada"] == "revisar"


def _reporte(monkeypatch, marcas, programados=480, decision=None):
    """Pasa marcas reales por el motor (sin base) y devuelve la fila del 1/12/2026."""
    dia1 = dt.date(2026, 12, 1)
    filas = [dict(id=i, fecha=dt.date(2026, 12, d), hora=h, accion=a, metodo=m)
             for i, (d, h, a, m) in enumerate(marcas)]
    pares, sueltas = service.calc.emparejar(filas)
    esperado = dict(horario="Turno", bloques=[(420, 420 + programados)], anula=False, tipo_excepcion=None)
    dia = service.calc._dia(dia1, pares[dia1], sueltas[dia1], esperado, {}, None, None, dt.date(2026, 12, 20))
    empleado = dict(id=1, legajo="1", nombre="Ana", apellido="Perez", sucursal_id=1, sucursal_nombre="Dolores",
                    sector_id=1, sector_nombre="Almacen")
    monkeypatch.setattr(service.db, "transaction", lambda **kw: nullcontext(None))
    monkeypatch.setattr(service.calc, "_empleados", lambda *args: [empleado])
    monkeypatch.setattr(service.calc, "calcular", lambda *args: dict(
        empleados=[dict(empleado=empleado, dias=[dia])], calculado_at=dt.datetime(2026, 12, 20)))
    monkeypatch.setattr(service.extras, "_decisiones", lambda *args: {(1, dia1): decision} if decision else {})
    fila = service.consultar(7, "2026-12-01", "2026-12-01")["data"][0]
    json.dumps(fila)
    return fila


def test_jornada_de_7_a_15_son_8_horas(monkeypatch):
    fila = _reporte(monkeypatch, [(1, "07:00", "ingreso", "qr"), (1, "15:00", "egreso", "qr")])
    assert (fila["ingreso"], fila["egreso"]) == ("2026-12-01T07:00:00", "2026-12-01T15:00:00")
    assert (fila["horas_totales"], fila["cantidad_tramos"]) == (8.0, 1)


def test_tramos_y_totales_no_dependen_de_la_aprobacion_ni_del_horario(monkeypatch):
    marcas = [(1, "07:00", "ingreso", "qr"), (1, "12:00", "egreso", "qr"),
              (1, "13:00", "ingreso", "qr"), (1, "16:30", "egreso", "qr")]
    for estado in (None, "rechazada", "aprobada"):
        decision = estado and dict(estado=estado, resuelto_por=9, minutos_habil=30, minutos_descanso=0)
        fila = _reporte(monkeypatch, marcas, decision=decision)
        assert fila["horas_totales"] == 8.5
        assert [t["horas"] for t in fila["tramos"]] == [5.0, 3.5]
        assert fila["minutos_extras_aprobados"] == (30 if estado == "aprobada" else 0)
    for programados in (0, 240, 600):
        assert _reporte(monkeypatch, marcas, programados=programados)["horas_totales"] == 8.5


def test_fichada_incompleta_se_informa_sin_sumar(monkeypatch):
    fila = _reporte(monkeypatch, [(1, "07:00", "ingreso", "qr"), (1, "12:00", "egreso", "qr"),
                                  (1, "13:00", "ingreso", "qr")])
    assert (fila["horas_totales"], fila["egreso"], fila["estado_jornada"]) == (5.0, None, "revisar")
    assert fila["tramos"][1] == dict(ingreso="2026-12-01T13:00:00", egreso=None, minutos=None, horas=None,
                                     completo=False, automatico=False)
    solo_egreso = _reporte(monkeypatch, [(1, "15:00", "egreso", "qr")])
    assert (solo_egreso["ingreso"], solo_egreso["egreso"]) == (None, "2026-12-01T15:00:00")


def test_turno_nocturno_cierre_automatico_y_dia_sin_fichadas(monkeypatch):
    fila = _reporte(monkeypatch, [(1, "22:00", "ingreso", "qr"), (2, "06:00", "egreso", "auto_cierre")])
    assert (fila["horas_totales"], fila["egreso"]) == (8.0, "2026-12-02T06:00:00")
    assert fila["tramos"][0]["automatico"] is True
    vacia = _reporte(monkeypatch, [])
    assert (vacia["horas_totales"], vacia["tramos"], vacia["ingreso"], vacia["egreso"]) == (0.0, [], None, None)
