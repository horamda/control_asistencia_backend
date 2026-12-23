import datetime as dt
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
                 ordinarios=480, excedente=60 if state else 0) for i, state in enumerate(states)]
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
