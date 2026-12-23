"""Read-only daily logistics report using the panel's live calculation engine."""
import unicodedata

from repositories import carga_repository as db
from services import jornada_calculo_service as calc
from services import horas_extras_service as extras


# Sectores del panel que la empresa considera Logistica (nombres normalizados).
SECTORES = {"operaciones", "almacen", "logistica"}
SUCURSALES = {"casa central", "dolores"}


def _normalizar(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value or "")
                            if not unicodedata.combining(c)).casefold().split())


def consultar(empresa_id, desde, hasta, sucursal_id=None, empleado_id=None):
    desde, hasta = calc._rango(desde, hasta)
    filtros = {"sucursal_id": sucursal_id, "empleado_id": empleado_id}
    with db.transaction(read_only=True) as c:
        empleados = calc._empleados(c, empresa_id, filtros, desde, hasta)
    ids = {int(e["id"]) for e in empleados
           if _normalizar(e["sector_nombre"]) in SECTORES
           and _normalizar(e["sucursal_nombre"]) in SUCURSALES}
    datos = calc.calcular(empresa_id, desde, hasta, {**filtros, "ids": ids})
    with db.transaction(read_only=True) as c:
        decisiones = extras._decisiones(c, empresa_id, desde, hasta, ids)
    filas = []
    for resultado in datos["empleados"]:
        empleado = resultado["empleado"]
        for dia in resultado["dias"]:
            decision = decisiones.get((int(empleado["id"]), dia["fecha"]))
            fila = {k: empleado[k] for k in ("legajo", "nombre", "apellido", "sucursal_id",
                                             "sucursal_nombre", "sector_id", "sector_nombre")}
            fila.update(empresa_id=empresa_id, empleado_id=int(empleado["id"]),
                        fecha=dia["fecha"].isoformat(), estado_jornada=dia["estado"],
                        observacion=dia["motivo"],
                        estado_horas_extras=extras.estado_visible(decision)
                        if decision or dia["excedente"] else "sin_extras",
                        minutos_extras_aprobados=extras._aprobados(decision))
            for clave in ("programados", "fichados", "trabajados", "ordinarios", "excedente"):
                fila[f"minutos_{clave}"] = dia[clave]
            filas.append(fila)
    return {"data": filas, "count": len(filas), "calculado_at": datos["calculado_at"].isoformat(),
            "fuente": "calculo_en_vivo", "fecha_desde": desde.isoformat(), "fecha_hasta": hasta.isoformat()}
