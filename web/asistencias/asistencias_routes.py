from utils.export_safety import SafeCsvWriter
from repositories.attendance_report_repository import approved_justifications
import csv
import datetime
import io

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, session, url_for
from utils.forms import parse_date as _parse_date_iso, parse_float as _parse_float, parse_int as _parse_int

from repositories.asistencia_marca_repository import get_by_id as get_marca_by_id
from repositories.asistencia_marca_repository import get_for_export_admin as get_marcas_admin_export
from repositories.asistencia_marca_repository import get_page_admin as get_marcas_admin_page
from repositories.asistencia_marca_repository import backfill_from_asistencias as backfill_marcas
from repositories.asistencia_dia_no_laborable_repository import get_dates as get_dias_no_laborables
from repositories.asistencia_dia_no_laborable_repository import replace_month_dates as replace_dias_no_laborables
from repositories.configuracion_empresa_repository import get_by_empresa_id as get_configuracion_empresa_by_id
from repositories.asistencia_repository import get_by_id, get_page
from repositories.empleado_repository import attach_periodos_laborales, get_all as get_empleados
from repositories.empresa_repository import get_all as get_empresas
from repositories.sucursal_repository import get_all as get_sucursales
from repositories.sector_repository import get_all as get_sectores
from repositories.vacaciones_repository import get_periodos_aprobados_export as get_vacaciones_aprobadas_export
from utils.asistencia import generar_ausentes, generar_ausentes_rango, get_horario_esperado, validar_asistencia
from services.asistencia_manual_service import save_manual, change_mark, delete_manual, insert_break, day_editor, save_day_editor
from utils.audit import log_audit
from web.auth.decorators import has_role, role_required, permission_required
from services.export_excel_service import generar_historial_marcas_excel, generar_planilla_fichadas_excel
from services.asistencia_reporte_service import build_asistencia_reporte_csv
from repositories.justificacion_repository import get_page as get_justificaciones_page
from services.asistencia_monthly_report_service import (
    build_monthly_attendance_report,
    month_bounds,
    parse_month,
    parse_non_laborable_days,
)

from web.asistencias.planilla_helpers import (
    DEFAULT_INTERVALO_MINIMO_ENTRE_FICHADAS_MIN,
    _build_marcas_from_asistencias,
    _build_planilla_pares,
    _get_intervalo_minimo_fichadas_min,
    _parse_hhmm,
    _to_bool_flag,
    _to_date_iso,
    _to_hhmm,
    _to_minutes,
)

asistencias_bp = Blueprint("asistencias", __name__, url_prefix="/asistencias")


def _report_scope_args() -> dict:
    return {
        "mes": request.values.get("mes") or request.args.get("mes") or "",
        "empresa_id": request.values.get("empresa_id") or request.args.get("empresa_id") or "",
        "sucursal_id": request.values.get("sucursal_id") or request.args.get("sucursal_id") or "",
        "sector_id": request.values.get("sector_id") or request.args.get("sector_id") or "",
        "tab": request.values.get("tab") or request.args.get("tab") or "resumen",
    }


def _parse_report_non_laborable_dates(raw: str | None, *, year: int, month: int) -> list[str]:
    dates = []
    seen = set()
    for iso in parse_non_laborable_days(raw, year=year, month=month):
        if iso not in seen:
            seen.add(iso)
            dates.append(iso)
    return sorted(dates)


def _can_edit_report_non_laborable_days() -> bool:
    user_id = session.get("user_id")
    if not user_id:
        return False
    try:
        return has_role(user_id, "admin")
    except Exception:
        current_app.logger.warning("report_non_laborable_role_error", exc_info=True)
        return False


def _get_empleados_control_asistencia(**kwargs):
    try:
        return get_empleados(**kwargs, requiere_control_asistencia=1)
    except TypeError:
        empleados = get_empleados(**kwargs)
        return [
            e
            for e in empleados
            if int(e.get("requiere_control_asistencia", 1) or 0) == 1
        ]


def _resolve_planilla_filters(args):
    today = datetime.date.today().isoformat()
    empresa_id = args.get("empresa_id", type=int)
    sucursal_id = args.get("sucursal_id", type=int)
    sector_id = args.get("sector_id", type=int)
    jefe_directo_id = args.get("jefe_directo_id", type=int)
    fecha_raw = args.get("fecha") or today
    error = (args.get("error") or "").strip() or None
    msg = (args.get("msg") or "").strip() or None
    try:
        fecha = _parse_date_iso(fecha_raw) or today
    except ValueError:
        fecha = today
        if not error:
            error = "Fecha invalida. Use formato YYYY-MM-DD."
    return {
        "today": today,
        "empresa_id": empresa_id,
        "sucursal_id": sucursal_id,
        "sector_id": sector_id,
        "jefe_directo_id": jefe_directo_id,
        "fecha": fecha,
        "error": error,
        "msg": msg,
    }


def _planilla_redirect(
    *,
    empresa_id: int | None,
    sucursal_id: int | None,
    sector_id: int | None = None,
    jefe_directo_id: int | None = None,
    fecha: str,
    error: str | None = None,
    msg: str | None = None,
):
    params = {"fecha": fecha}
    if empresa_id:
        params["empresa_id"] = empresa_id
    if sucursal_id:
        params["sucursal_id"] = sucursal_id
    if sector_id:
        params["sector_id"] = sector_id
    if jefe_directo_id:
        params["jefe_directo_id"] = jefe_directo_id
    if error:
        params["error"] = error
    if msg:
        params["msg"] = msg
    return redirect(url_for("asistencias.planilla", **params))


def _marca_for_form(marca: dict):
    data = dict(marca or {})
    data["hora"] = _to_hhmm(data.get("hora"))
    data["fecha"] = _to_date_iso(data.get("fecha"))
    return data


def _format_empleado_nombre(empleado: dict | None) -> str:
    if not empleado:
        return ""
    return f"{empleado.get('apellido') or ''} {empleado.get('nombre') or ''}".strip()


def _id_value(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _same_id(left, right) -> bool:
    left_id = _id_value(left)
    right_id = _id_value(right)
    return left_id is not None and right_id is not None and left_id == right_id


def _build_planilla_context(
    *,
    empresa_id: int | None,
    sucursal_id: int | None,
    sector_id: int | None,
    jefe_directo_id: int | None,
    fecha: str,
):
    empresas = get_empresas(include_inactive=True)
    all_sucursales = get_sucursales(include_inactive=True)
    all_sectores = get_sectores(include_inactive=True)
    sucursales = [s for s in all_sucursales if not empresa_id or _same_id(s.get("empresa_id"), empresa_id)]
    sectores = [s for s in all_sectores if not empresa_id or _same_id(s.get("empresa_id"), empresa_id)]

    config_empresa = get_configuracion_empresa_by_id(empresa_id) if empresa_id else None
    intervalo_minimo_fichadas = _get_intervalo_minimo_fichadas_min(config_empresa)

    empleados = _get_empleados_control_asistencia(include_inactive=True)
    empleados_by_id = {_id_value(e.get("id")): e for e in empleados if _id_value(e.get("id"))}
    jefes_directos = []
    seen_jefes = set()
    for e in empleados:
        jefe_id = _id_value(e.get("reporta_a_empleado_id"))
        if not jefe_id or jefe_id in seen_jefes:
            continue
        jefe = empleados_by_id.get(jefe_id)
        if not jefe:
            continue
        if empresa_id and not _same_id(jefe.get("empresa_id"), empresa_id):
            continue
        seen_jefes.add(jefe_id)
        jefes_directos.append(jefe)
    jefes_directos.sort(key=lambda e: ((e.get("apellido") or "").lower(), (e.get("nombre") or "").lower()))

    empleados_filtrados = []
    for e in empleados:
        if empresa_id and not _same_id(e.get("empresa_id"), empresa_id):
            continue
        if sucursal_id and not _same_id(e.get("sucursal_id"), sucursal_id):
            continue
        if sector_id and not _same_id(e.get("sector_id"), sector_id):
            continue
        if jefe_directo_id and not _same_id(e.get("reporta_a_empleado_id"), jefe_directo_id):
            continue
        empleados_filtrados.append(e)

    marcas = get_marcas_admin_export(
        empresa_id=empresa_id,
        fecha_desde=fecha,
        fecha_hasta=fecha,
        limit=None,
    )
    asistencias_rows, _ = get_page(1, 20000, None, fecha, fecha, None)

    marcas_por_empleado = {}
    for m in marcas:
        marca_empleado_id = _id_value(m.get("empleado_id"))
        emp_info = empleados_by_id.get(marca_empleado_id)
        if not emp_info:
            continue
        if sucursal_id and not _same_id(emp_info.get("sucursal_id"), sucursal_id):
            continue
        if sector_id and not _same_id(emp_info.get("sector_id"), sector_id):
            continue
        if jefe_directo_id and not _same_id(emp_info.get("reporta_a_empleado_id"), jefe_directo_id):
            continue
        marcas_por_empleado.setdefault(marca_empleado_id, []).append(m)

    asistencias_por_empleado = {}
    for a in asistencias_rows:
        empleado_id = _id_value(a.get("empleado_id"))
        if not empleado_id:
            continue
        if not _to_hhmm(a.get("hora_entrada")) and not _to_hhmm(a.get("hora_salida")):
            continue
        emp_info = empleados_by_id.get(empleado_id)
        if not emp_info:
            continue
        if empresa_id and not _same_id(emp_info.get("empresa_id"), empresa_id):
            continue
        if sucursal_id and not _same_id(emp_info.get("sucursal_id"), sucursal_id):
            continue
        if sector_id and not _same_id(emp_info.get("sector_id"), sector_id):
            continue
        if jefe_directo_id and not _same_id(emp_info.get("reporta_a_empleado_id"), jefe_directo_id):
            continue
        asistencias_por_empleado.setdefault(empleado_id, []).append(a)

    # Si no filtran empresa, evita una planilla gigante: mostrar solo quienes tuvieron marcas ese dia.
    if not empresa_id:
        ids_con_marca = {emp_id for emp_id in marcas_por_empleado.keys() if emp_id}
        ids_con_asistencia = {emp_id for emp_id in asistencias_por_empleado.keys() if emp_id}
        ids_visibles = ids_con_marca | ids_con_asistencia
        empleados_filtrados = [e for e in empleados_filtrados if _id_value(e.get("id")) in ids_visibles]

    planilla_rows = []
    max_pares = 3
    for e in empleados_filtrados:
        empleado_id = _id_value(e.get("id"))
        emp_marcas = marcas_por_empleado.get(empleado_id, [])
        if emp_marcas:
            source_marcas = emp_marcas
        else:
            source_marcas = _build_marcas_from_asistencias(asistencias_por_empleado.get(empleado_id, []))

        emp_marcas = sorted(
            source_marcas,
            key=lambda row: (_to_hhmm(row.get("hora")) or "", row.get("id") or 0),
        )
        pares, errores = _build_planilla_pares(emp_marcas, intervalo_minimo_fichadas)
        max_pares = max(max_pares, len(pares))

        asistencia_ids = []
        seen_ids = set()
        for par in pares:
            asistencia_id = par.get("asistencia_id")
            if asistencia_id and asistencia_id not in seen_ids:
                seen_ids.add(asistencia_id)
                asistencia_ids.append(asistencia_id)

        planilla_rows.append(
            {
                "empleado_id": empleado_id,
                "apellido": e.get("apellido"),
                "nombre": e.get("nombre"),
                "dni": e.get("dni"),
                "sector_id": e.get("sector_id"),
                "sector_nombre": e.get("sector_nombre"),
                "jefe_directo_id": e.get("reporta_a_empleado_id"),
                "jefe_directo_nombre": _format_empleado_nombre(empleados_by_id.get(e.get("reporta_a_empleado_id"))),
                "pares": pares,
                "errores": errores,
                "asistencia_ids": asistencia_ids,
                "asistencia_base_id": asistencia_ids[0] if asistencia_ids else None,
            }
        )

    planilla_rows.sort(key=lambda r: ((r.get("apellido") or "").lower(), (r.get("nombre") or "").lower()))
    empresa_sel = next((emp for emp in empresas if _same_id(emp.get("id"), empresa_id)), None)
    sucursal_sel = next((s for s in sucursales if _same_id(s.get("id"), sucursal_id)), None)
    sector_sel = next((s for s in sectores if _same_id(s.get("id"), sector_id)), None)
    jefe_directo_sel = next((j for j in jefes_directos if _same_id(j.get("id"), jefe_directo_id)), None)
    return {
        "empresas": empresas,
        "sucursales": sucursales,
        "sectores": sectores,
        "jefes_directos": jefes_directos,
        "empresa_sel": empresa_sel,
        "sucursal_sel": sucursal_sel,
        "sector_sel": sector_sel,
        "jefe_directo_sel": jefe_directo_sel,
        "planilla_rows": planilla_rows,
        "max_pares": max_pares,
        "intervalo_minimo_fichadas": intervalo_minimo_fichadas,
    }


def _extract_form_data(form):
    return {
        "empleado_id": int(form.get("empleado_id")) if (form.get("empleado_id") or "").isdigit() else None,
        "fecha": (form.get("fecha") or "").strip(),
        "hora_entrada": (form.get("hora_entrada") or "").strip(),
        "hora_salida": (form.get("hora_salida") or "").strip(),
        "lat_entrada": _parse_float(form.get("lat_entrada")),
        "lon_entrada": _parse_float(form.get("lon_entrada")),
        "lat_salida": _parse_float(form.get("lat_salida")),
        "lon_salida": _parse_float(form.get("lon_salida")),
        "foto_entrada": (form.get("foto_entrada") or "").strip(),
        "foto_salida": (form.get("foto_salida") or "").strip(),
        "metodo_entrada": (form.get("metodo_entrada") or "").strip(),
        "metodo_salida": (form.get("metodo_salida") or "").strip(),
        "observaciones": (form.get("observaciones") or "").strip(),
    }


def _validate(form):
    errors = []
    if not (form.get("empleado_id") or "").isdigit():
        errors.append("Empleado es requerido.")
    if not (form.get("fecha") or "").strip():
        errors.append("Fecha es requerida.")

    for field, label, min_v, max_v in [
        ("lat_entrada", "Lat entrada", -90, 90),
        ("lat_salida", "Lat salida", -90, 90),
        ("lon_entrada", "Lon entrada", -180, 180),
        ("lon_salida", "Lon salida", -180, 180),
    ]:
        value = (form.get(field) or "").strip()
        if value:
            try:
                v = float(value)
            except ValueError:
                errors.append(f"{label} invalida.")
                continue
            if v < min_v or v > max_v:
                errors.append(f"{label} fuera de rango.")

    for field, label in [
        ("metodo_entrada", "Metodo entrada"),
        ("metodo_salida", "Metodo salida"),
    ]:
        value = (form.get(field) or "").strip()
        if value and value not in {"qr", "manual", "facial"}:
            errors.append(f"{label} invalido.")

    empleado_id = int(form.get("empleado_id")) if (form.get("empleado_id") or "").isdigit() else None
    fecha = (form.get("fecha") or "").strip()
    hora_entrada = (form.get("hora_entrada") or "").strip()
    hora_salida = (form.get("hora_salida") or "").strip()
    extra_errors, _ = validar_asistencia(empleado_id, fecha, hora_entrada, hora_salida, manual=True)
    errors.extend(extra_errors)
    return errors


@asistencias_bp.route("/")
@role_required("admin", "rrhh", "supervisor")
def listado():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per", 20, type=int)
    empleado_id = request.args.get("empleado_id", type=int)
    search = request.args.get("q")
    fecha_desde = request.args.get("fecha_desde")
    fecha_hasta = request.args.get("fecha_hasta")
    sucursal_id = request.args.get("sucursal_id", type=int)
    sector_id = request.args.get("sector_id", type=int)
    error = (request.args.get("error") or "").strip() or None
    asistencias, total = get_page(
        page,
        per_page,
        empleado_id,
        fecha_desde,
        fecha_hasta,
        search,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
    )
    empleados = _get_empleados_control_asistencia(include_inactive=True)
    sucursales = get_sucursales(include_inactive=True)
    sectores = get_sectores(include_inactive=True)
    return render_template(
        "asistencias/listado.html",
        asistencias=asistencias,
        empleados=empleados,
        empleado_id=empleado_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        sucursales=sucursales,
        sucursal_id=sucursal_id,
        sectores=sectores,
        sector_id=sector_id,
        q=search,
        error=error,
        page=page,
        per_page=per_page,
        total=total,
        today=datetime.date.today().isoformat(),
    )


@asistencias_bp.route("/planilla")
@role_required("admin", "rrhh", "supervisor")
def planilla():
    filters = _resolve_planilla_filters(request.args)
    context = _build_planilla_context(
        empresa_id=filters["empresa_id"],
        sucursal_id=filters["sucursal_id"],
        sector_id=filters["sector_id"],
        jefe_directo_id=filters["jefe_directo_id"],
        fecha=filters["fecha"],
    )
    return render_template(
        "asistencias/planilla.html",
        empresa_id=filters["empresa_id"],
        sucursal_id=filters["sucursal_id"],
        sector_id=filters["sector_id"],
        jefe_directo_id=filters["jefe_directo_id"],
        fecha=filters["fecha"],
        today=filters["today"],
        error=filters["error"],
        msg=filters["msg"],
        **context,
    )


@asistencias_bp.route("/planilla.xls")
@role_required("admin", "rrhh", "supervisor")
def planilla_xls():
    filters = _resolve_planilla_filters(request.args)
    context = _build_planilla_context(
        empresa_id=filters["empresa_id"],
        sucursal_id=filters["sucursal_id"],
        sector_id=filters["sector_id"],
        jefe_directo_id=filters["jefe_directo_id"],
        fecha=filters["fecha"],
    )
    try:
        excel_bytes = generar_planilla_fichadas_excel(
            planilla_rows=context["planilla_rows"],
            empresa_sel=context["empresa_sel"],
            sucursal_sel=context["sucursal_sel"],
            sector_sel=context["sector_sel"],
            jefe_directo_sel=context["jefe_directo_sel"],
            fecha=filters["fecha"],
            intervalo_minimo_fichadas=context["intervalo_minimo_fichadas"],
            max_pares=context["max_pares"],
        )
    except Exception as exc:
        current_app.logger.exception("planilla_excel_error")
        return Response(f"Error al generar la planilla Excel: {exc}", status=500, mimetype="text/plain")

    filename = f"planilla_fichadas_{filters['fecha']}.xlsx"
    return Response(
        excel_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@asistencias_bp.route("/planilla.pdf")
@role_required("admin", "rrhh", "supervisor")
def planilla_pdf():
    filters = _resolve_planilla_filters(request.args)
    context = _build_planilla_context(
        empresa_id=filters["empresa_id"],
        sucursal_id=filters["sucursal_id"],
        sector_id=filters["sector_id"],
        jefe_directo_id=filters["jefe_directo_id"],
        fecha=filters["fecha"],
    )
    auto_print = (request.args.get("auto_print") or "").strip() == "1"
    return render_template(
        "asistencias/planilla_pdf.html",
        empresa_id=filters["empresa_id"],
        sucursal_id=filters["sucursal_id"],
        sector_id=filters["sector_id"],
        jefe_directo_id=filters["jefe_directo_id"],
        fecha=filters["fecha"],
        auto_print=auto_print,
        **context,
    )


@asistencias_bp.route("/reportes")
@role_required("admin", "rrhh", "supervisor")
def reportes_mensuales():
    year, month = parse_month(request.args.get("mes"))
    first, last = month_bounds(year, month)
    mes = f"{year:04d}-{month:02d}"
    active_tab = (request.args.get("tab") or "resumen").strip().lower()
    if active_tab not in {"planilla", "resumen", "ausencias", "analisis", "jornada"}:
        active_tab = "resumen"
    empresa_id = request.args.get("empresa_id", type=int)
    sucursal_id = request.args.get("sucursal_id", type=int)
    sector_id = request.args.get("sector_id", type=int)

    empresas = get_empresas(include_inactive=True)
    all_sucursales = get_sucursales(include_inactive=True)
    all_sectores = get_sectores(include_inactive=True)
    sucursales = [s for s in all_sucursales if not empresa_id or int(s.get("empresa_id") or 0) == int(empresa_id)]
    sectores = [s for s in all_sectores if not empresa_id or int(s.get("empresa_id") or 0) == int(empresa_id)]
    if sucursal_id:
        sucursal = next((s for s in all_sucursales if int(s.get("id") or 0) == int(sucursal_id)), None)
        if sucursal:
            empresa_id = int(sucursal.get("empresa_id") or empresa_id or 0) or empresa_id
            sectores = [s for s in all_sectores if int(s.get("empresa_id") or 0) == int(empresa_id or 0)]
    if sector_id:
        sector = next((s for s in all_sectores if int(s.get("id") or 0) == int(sector_id)), None)
        if sector:
            empresa_id = int(sector.get("empresa_id") or empresa_id or 0) or empresa_id
            sectores = [s for s in all_sectores if int(s.get("empresa_id") or 0) == int(empresa_id or 0)]

    persisted_non_laborable_days = get_dias_no_laborables(
        year=year,
        month=month,
        empresa_id=empresa_id,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
    )
    non_laborable_days = (
        parse_non_laborable_days(request.args.get("nl"), year=year, month=month)
        if request.args.get("nl") is not None
        else persisted_non_laborable_days
    )
    non_laborable_days = set(non_laborable_days)
    for day in (first + datetime.timedelta(days=i) for i in range((last - first).days + 1)):
        if day.weekday() == 6:
            non_laborable_days.add(day.isoformat())

    empleados = _get_empleados_control_asistencia(
        include_inactive=True,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
    )
    if empresa_id:
        empleados = [e for e in empleados if int(e.get("empresa_id") or 0) == int(empresa_id)]
    try:
        empleados = attach_periodos_laborales(empleados)
    except Exception:
        # Sin periodos se usa la ventana fecha_ingreso..fecha_baja de cada empleado.
        current_app.logger.warning("reporte_mensual_periodos_laborales_error", exc_info=True)

    marcas = get_marcas_admin_export(
        sucursal_id=sucursal_id,
        sector_id=sector_id,
        empresa_id=empresa_id,
        fecha_desde=first.isoformat(),
        fecha_hasta=last.isoformat(),
        limit=None,
        order_asc=True,
    )
    if sucursal_id or sector_id:
        empleado_ids = {int(e.get("id")) for e in empleados if e.get("id")}
        marcas = [m for m in marcas if int(m.get("empleado_id") or 0) in empleado_ids]

    justificaciones = approved_justifications(
        fecha_desde=first.isoformat(),
        fecha_hasta=last.isoformat(),
        sucursal_id=sucursal_id,
        empresa_id=empresa_id,
        sector_id=sector_id,
    )
    if empresa_id:
        empleado_ids = {int(e.get("id")) for e in empleados if e.get("id")}
        justificaciones = [j for j in justificaciones if int(j.get("empleado_id") or 0) in empleado_ids]
    if sector_id:
        empleado_ids = {int(e.get("id")) for e in empleados if e.get("id")}
        justificaciones = [j for j in justificaciones if int(j.get("empleado_id") or 0) in empleado_ids]
    vacaciones = get_vacaciones_aprobadas_export(
        fecha_desde=first.isoformat(),
        fecha_hasta=last.isoformat(),
        empresa_id=empresa_id,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
    )

    report = build_monthly_attendance_report(
        year=year,
        month=month,
        empleados=empleados,
        marcas=marcas,
        justificaciones=justificaciones,
        vacaciones=vacaciones,
        non_laborable_days=non_laborable_days,
    )
    prev_month = first - datetime.timedelta(days=1)
    next_month = last + datetime.timedelta(days=1)
    ausentismo_delta_pct = None
    if active_tab == "resumen":
        prev_first, prev_last = month_bounds(prev_month.year, prev_month.month)
        prev_marcas = get_marcas_admin_export(
            sucursal_id=sucursal_id,
            sector_id=sector_id,
            empresa_id=empresa_id,
            fecha_desde=prev_first.isoformat(),
            fecha_hasta=prev_last.isoformat(),
            limit=None,
            order_asc=True,
        )
        if sucursal_id:
            empleado_ids = {int(e.get("id")) for e in empleados if e.get("id")}
            prev_marcas = [m for m in prev_marcas if int(m.get("empleado_id") or 0) in empleado_ids]
        if sector_id:
            empleado_ids = {int(e.get("id")) for e in empleados if e.get("id")}
            prev_marcas = [m for m in prev_marcas if int(m.get("empleado_id") or 0) in empleado_ids]
        prev_justificaciones = approved_justifications(
            fecha_desde=prev_first.isoformat(),
            fecha_hasta=prev_last.isoformat(),
            sucursal_id=sucursal_id,
            empresa_id=empresa_id,
            sector_id=sector_id,
        )
        if empresa_id:
            empleado_ids = {int(e.get("id")) for e in empleados if e.get("id")}
            prev_justificaciones = [j for j in prev_justificaciones if int(j.get("empleado_id") or 0) in empleado_ids]
        if sector_id:
            empleado_ids = {int(e.get("id")) for e in empleados if e.get("id")}
            prev_justificaciones = [j for j in prev_justificaciones if int(j.get("empleado_id") or 0) in empleado_ids]
        prev_vacaciones = get_vacaciones_aprobadas_export(
            fecha_desde=prev_first.isoformat(),
            fecha_hasta=prev_last.isoformat(),
            empresa_id=empresa_id,
            sucursal_id=sucursal_id,
            sector_id=sector_id,
        )
        prev_non_laborable_days = get_dias_no_laborables(
            year=prev_month.year,
            month=prev_month.month,
            empresa_id=empresa_id,
            sucursal_id=sucursal_id,
            sector_id=sector_id,
        )
        prev_report = build_monthly_attendance_report(
            year=prev_month.year,
            month=prev_month.month,
            empleados=empleados,
            marcas=prev_marcas,
            justificaciones=prev_justificaciones,
            vacaciones=prev_vacaciones,
            non_laborable_days=prev_non_laborable_days,
        )
        prev_ausentismo = float(prev_report["kpis"].get("ausentismo_pct") or 0)
        current_ausentismo = float(report["kpis"].get("ausentismo_pct") or 0)
        if prev_ausentismo > 0 and report["kpis"]["dias_posibles"]:
            ausentismo_delta_pct = round(((current_ausentismo - prev_ausentismo) * 100.0) / prev_ausentismo, 2)
    empresa_sel = next((e for e in empresas if int(e.get("id") or 0) == int(empresa_id or 0)), None)
    sucursal_sel = next((s for s in all_sucursales if int(s.get("id") or 0) == int(sucursal_id or 0)), None)
    sector_sel = next((s for s in sectores if int(s.get("id") or 0) == int(sector_id or 0)), None)
    month_names = [
        "",
        "Enero",
        "Febrero",
        "Marzo",
        "Abril",
        "Mayo",
        "Junio",
        "Julio",
        "Agosto",
        "Septiembre",
        "Octubre",
        "Noviembre",
        "Diciembre",
    ]
    return render_template(
        "asistencias/reportes.html",
        mes=mes,
        year=year,
        month=month,
        month_label=f"{month_names[month]} {year}",
        prev_mes=f"{prev_month.year:04d}-{prev_month.month:02d}",
        next_mes=f"{next_month.year:04d}-{next_month.month:02d}",
        active_tab=active_tab,
        empresa_id=empresa_id,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
        empresas=empresas,
        sucursales=sucursales,
        sectores=sectores,
        empresa_sel=empresa_sel,
        sucursal_sel=sucursal_sel,
        sector_sel=sector_sel,
        msg=request.args.get("msg"),
        nl=",".join(str(datetime.date.fromisoformat(d).day) for d in sorted(non_laborable_days)),
        ausentismo_delta_pct=ausentismo_delta_pct,
        can_edit_non_laborable_days=_can_edit_report_non_laborable_days(),
        **report,
    )


@asistencias_bp.route("/reportes/dias-no-laborables", methods=["POST"])
@role_required("admin")
def reportes_dias_no_laborables_guardar():
    year, month = parse_month(request.form.get("mes"))
    empresa_id = request.form.get("empresa_id", type=int)
    sucursal_id = request.form.get("sucursal_id", type=int)
    sector_id = request.form.get("sector_id", type=int)
    fechas = _parse_report_non_laborable_dates(request.form.get("nl"), year=year, month=month)
    replace_dias_no_laborables(
        year=year,
        month=month,
        dates=set(fechas),
        empresa_id=empresa_id,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
        actor_id=session.get("user_id"),
    )
    # Las reuniones usan este mismo calendario: las fechas futuras se recalculan.
    try:
        from services.feriado_service import reprogramar_reuniones
        reprogramar_reuniones(empresa_id, datetime.date(year, month, 1))
    except Exception:
        current_app.logger.warning("reuniones_reprogramar_error", exc_info=True)
    args = _report_scope_args()
    args["msg"] = "Dias no laborables guardados."
    return redirect(url_for("asistencias.reportes_mensuales", **args))


@asistencias_bp.route('/planilla/fila/<int:asistencia_id>', methods=['GET', 'POST'])
@role_required('admin', 'rrhh', 'supervisor')
def planilla_fila(asistencia_id):
    try:
        if request.method == 'GET':
            return jsonify(day_editor(asistencia_id))
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(error='Datos de corrección inválidos.'), 400
        save_day_editor(asistencia_id, pairs=data.get('pares'), version=data.get('version'),
                        reason=data.get('motivo'), actor=session.get('user_id'))
        return jsonify(ok=True)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400


@asistencias_bp.route('/planilla/tramo/<int:asistencia_id>/insertar', methods=['GET', 'POST'])
@role_required('admin', 'rrhh', 'supervisor')
def planilla_insertar_pausa(asistencia_id):
    attendance = get_by_id(asistencia_id)
    if not attendance:
        abort(404)
    filters = {key: request.values.get(key, '') for key in
               ('empresa_id', 'sucursal_id', 'sector_id', 'jefe_directo_id')}
    filters['fecha'] = str(attendance['fecha'])[:10]
    error = None
    if request.method == 'POST':
        try:
            insert_break(asistencia_id, salida=request.form.get('salida'), reingreso=request.form.get('reingreso'),
                         motivo=request.form.get('motivo'), actor=session.get('user_id'),
                         expected=(request.form.get('entrada_original'), request.form.get('salida_original')))
            return redirect(url_for('asistencias.planilla', **filters, msg='Salida y reingreso agregados. Tramos recalculados.'))
        except ValueError as exc:
            error = str(exc)
    return render_template('asistencias/planilla_insertar_pausa.html', asistencia=attendance,
                           entrada=_to_hhmm(attendance.get('hora_entrada')),
                           salida=_to_hhmm(attendance.get('hora_salida')), filtros=filters, error=error), (400 if error else 200)


@asistencias_bp.route("/planilla/marca/editar/<int:marca_id>", methods=["GET", "POST"])
@role_required("admin", "rrhh", "supervisor")
def planilla_marca_editar(marca_id):
    marca = get_marca_by_id(marca_id)
    if not marca:
        return _planilla_redirect(
            empresa_id=request.args.get("empresa_id", type=int),
            sucursal_id=request.args.get("sucursal_id", type=int),
            sector_id=request.args.get("sector_id", type=int),
            jefe_directo_id=request.args.get("jefe_directo_id", type=int),
            fecha=(request.args.get("fecha") or datetime.date.today().isoformat()),
            error="Marca no encontrada.",
        )

    empresa_id = request.values.get("empresa_id", type=int)
    sucursal_id = request.values.get("sucursal_id", type=int)
    sector_id = request.values.get("sector_id", type=int)
    jefe_directo_id = request.values.get("jefe_directo_id", type=int)
    fecha = (request.values.get("fecha") or _to_date_iso(marca.get("fecha")) or datetime.date.today().isoformat()).strip()

    if request.method == "POST":
        hora_raw = request.form.get("hora")
        accion = (request.form.get("accion") or "").strip().lower()
        observaciones = (request.form.get("observaciones") or "").strip() or None
        try:
            hora = _parse_hhmm(hora_raw)
            if not observaciones or len(observaciones) > 1000:
                raise ValueError('Indique el motivo de la corrección (hasta 1000 caracteres).')
            if accion not in {"ingreso", "egreso"}:
                raise ValueError("Accion invalida.")
        except ValueError as exc:
            return render_template(
                "asistencias/planilla_marca_form.html",
                mode="edit",
                marca=_marca_for_form({**marca, "hora": hora_raw, "accion": accion, "observaciones": observaciones}),
                empresa_id=empresa_id,
                sucursal_id=sucursal_id,
                sector_id=sector_id,
                jefe_directo_id=jefe_directo_id,
                fecha=fecha,
                error=str(exc),
            )

        try:
            change_mark(marca_id=marca_id, hora=hora, accion=accion, observaciones=observaciones, actor=session.get('user_id'),
                expected=(request.form['hora_original'], request.form.get('accion_original')) if 'hora_original' in request.form else None)
        except ValueError as exc:
            return render_template("asistencias/planilla_marca_form.html", mode="edit",
                marca=_marca_for_form({**marca, "hora": hora, "accion": accion, "observaciones": observaciones}),
                empresa_id=empresa_id, sucursal_id=sucursal_id, sector_id=sector_id,
                jefe_directo_id=jefe_directo_id, fecha=fecha, error=str(exc)), 400
        return _planilla_redirect(
            empresa_id=empresa_id,
            sucursal_id=sucursal_id,
            sector_id=sector_id,
            jefe_directo_id=jefe_directo_id,
            fecha=fecha,
            msg=f"Marca #{marca_id} actualizada.",
        )

    return render_template(
        "asistencias/planilla_marca_form.html",
        mode="edit",
        marca=_marca_for_form(marca),
        empresa_id=empresa_id,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
        jefe_directo_id=jefe_directo_id,
        fecha=fecha,
        error=None,
    )


@asistencias_bp.route("/planilla/marca/eliminar/<int:marca_id>", methods=["POST"])
@role_required("admin", "rrhh", "supervisor")
def planilla_marca_eliminar(marca_id):
    empresa_id = request.form.get("empresa_id", type=int)
    sucursal_id = request.form.get("sucursal_id", type=int)
    sector_id = request.form.get("sector_id", type=int)
    jefe_directo_id = request.form.get("jefe_directo_id", type=int)
    fecha = (request.form.get("fecha") or datetime.date.today().isoformat()).strip()

    marca = get_marca_by_id(marca_id)
    if not marca:
        return _planilla_redirect(
            empresa_id=empresa_id,
            sucursal_id=sucursal_id,
            sector_id=sector_id,
            jefe_directo_id=jefe_directo_id,
            fecha=fecha,
            error="Marca no encontrada.",
        )

    try:
        reason = (request.form.get('observaciones') or '').strip()
        if not reason or len(reason) > 1000:
            raise ValueError('Indique el motivo de la eliminación (hasta 1000 caracteres).')
        change_mark(marca_id=marca_id, action='eliminar', actor=session.get('user_id'), observaciones=reason,
            expected=(request.form['hora_original'], request.form.get('accion_original')) if 'hora_original' in request.form else None)
    except ValueError as exc:
        return _planilla_redirect(empresa_id=empresa_id, sucursal_id=sucursal_id,
            sector_id=sector_id, jefe_directo_id=jefe_directo_id, fecha=fecha, error=str(exc))
    return _planilla_redirect(
        empresa_id=empresa_id,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
        jefe_directo_id=jefe_directo_id,
        fecha=fecha,
        msg=f"Marca #{marca_id} eliminada.",
    )


@asistencias_bp.route("/planilla/marca/agregar", methods=["GET", "POST"])
@role_required("admin", "rrhh", "supervisor")
def planilla_marca_agregar():
    asistencia_id = request.values.get("asistencia_id", type=int)
    empresa_id = request.values.get("empresa_id", type=int)
    sucursal_id = request.values.get("sucursal_id", type=int)
    sector_id = request.values.get("sector_id", type=int)
    jefe_directo_id = request.values.get("jefe_directo_id", type=int)
    fecha = (request.values.get("fecha") or datetime.date.today().isoformat()).strip()
    accion = (request.values.get("accion") or "").strip().lower()

    if not asistencia_id:
        return _planilla_redirect(
            empresa_id=empresa_id,
            sucursal_id=sucursal_id,
            sector_id=sector_id,
            jefe_directo_id=jefe_directo_id,
            fecha=fecha,
            error="Debe indicar una asistencia para agregar la marca.",
        )

    asistencia = get_by_id(asistencia_id)
    if not asistencia:
        return _planilla_redirect(
            empresa_id=empresa_id,
            sucursal_id=sucursal_id,
            sector_id=sector_id,
            jefe_directo_id=jefe_directo_id,
            fecha=fecha,
            error="Asistencia no encontrada.",
        )
    if accion not in {"ingreso", "egreso"}:
        accion = "egreso"

    if request.method == "POST":
        hora_raw = request.form.get("hora")
        observaciones = (request.form.get("observaciones") or "").strip() or None
        try:
            hora = _parse_hhmm(hora_raw)
            if not observaciones or len(observaciones) > 1000:
                raise ValueError('Indique el motivo de la corrección (hasta 1000 caracteres).')
        except ValueError as exc:
            return render_template(
                "asistencias/planilla_marca_form.html",
                mode="new",
                marca=_marca_for_form({
                    "asistencia_id": asistencia_id,
                    "fecha": asistencia.get("fecha"),
                    "accion": accion,
                    "hora": hora_raw,
                    "observaciones": observaciones,
                }),
                empresa_id=empresa_id,
                sucursal_id=sucursal_id,
                sector_id=sector_id,
                jefe_directo_id=jefe_directo_id,
                fecha=fecha,
                error=str(exc),
            )

        try:
            marca_id = change_mark(asistencia_id=asistencia_id, action='crear', hora=hora,
                accion=accion, observaciones=observaciones, actor=session.get('user_id'))
        except ValueError as exc:
            return render_template("asistencias/planilla_marca_form.html", mode="new",
                marca=_marca_for_form({"asistencia_id": asistencia_id, "fecha": fecha, "hora": hora,
                                      "accion": accion, "observaciones": observaciones}),
                empresa_id=empresa_id, sucursal_id=sucursal_id, sector_id=sector_id,
                jefe_directo_id=jefe_directo_id, fecha=fecha, error=str(exc)), 400
        return _planilla_redirect(
            empresa_id=empresa_id,
            sucursal_id=sucursal_id,
            sector_id=sector_id,
            jefe_directo_id=jefe_directo_id,
            fecha=fecha,
            msg=f"Marca #{marca_id} agregada.",
        )

    return render_template(
        "asistencias/planilla_marca_form.html",
        mode="new",
        marca=_marca_for_form({
            "asistencia_id": asistencia_id,
            "fecha": asistencia.get("fecha"),
            "accion": accion,
            "hora": "",
            "observaciones": "",
        }),
        empresa_id=empresa_id,
        sucursal_id=sucursal_id,
        sector_id=sector_id,
        jefe_directo_id=jefe_directo_id,
        fecha=fecha,
        error=None,
    )


@asistencias_bp.route("/marcas")
@role_required("admin", "rrhh", "supervisor")
def marcas():
    page = request.args.get("page", 1, type=int) or 1
    page = max(1, page)
    per_page = request.args.get("per", 20, type=int) or 20
    per_page = max(1, min(per_page, 100))

    empresa_id = request.args.get("empresa_id", type=int)
    empleado_id = request.args.get("empleado_id", type=int)
    q = (request.args.get("q") or "").strip()
    tipo_marca = (request.args.get("tipo_marca") or "").strip() or None
    accion = (request.args.get("accion") or "").strip() or None
    metodo = (request.args.get("metodo") or "").strip() or None
    gps_ok = request.args.get("gps_ok", type=int)
    backfill_ingresos = request.args.get("backfill_ingresos", type=int)
    backfill_egresos = request.args.get("backfill_egresos", type=int)

    error = None
    try:
        fecha_desde = _parse_date_iso(request.args.get("fecha_desde"))
        fecha_hasta = _parse_date_iso(request.args.get("fecha_hasta"))
    except ValueError:
        fecha_desde = None
        fecha_hasta = None
        error = "Rango de fechas invalido. Use formato YYYY-MM-DD."

    rows, total = get_marcas_admin_page(
        page=page,
        per_page=per_page,
        empresa_id=empresa_id,
        empleado_id=empleado_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        tipo_marca=tipo_marca,
        accion=accion,
        metodo=metodo,
        search=q or None,
        gps_ok=gps_ok if gps_ok in (0, 1) else None,
    )

    return render_template(
        "asistencias/marcas.html",
        marcas=rows,
        total=total,
        page=page,
        per_page=per_page,
        empresas=get_empresas(include_inactive=True),
        empleados=_get_empleados_control_asistencia(include_inactive=True),
        empresa_id=empresa_id,
        empleado_id=empleado_id,
        fecha_desde=fecha_desde or "",
        fecha_hasta=fecha_hasta or "",
        tipo_marca=tipo_marca or "",
        accion=accion or "",
        metodo=metodo or "",
        gps_ok=gps_ok if gps_ok in (0, 1) else "",
        q=q,
        error=error,
        backfill_ingresos=backfill_ingresos,
        backfill_egresos=backfill_egresos,
    )


@asistencias_bp.route("/marcas.csv")
@role_required("admin", "rrhh", "supervisor")
def marcas_csv():
    empresa_id = request.args.get("empresa_id", type=int)
    empleado_id = request.args.get("empleado_id", type=int)
    q = (request.args.get("q") or "").strip()
    tipo_marca = (request.args.get("tipo_marca") or "").strip() or None
    accion = (request.args.get("accion") or "").strip() or None
    metodo = (request.args.get("metodo") or "").strip() or None
    gps_ok = request.args.get("gps_ok", type=int)

    try:
        fecha_desde = _parse_date_iso(request.args.get("fecha_desde"))
        fecha_hasta = _parse_date_iso(request.args.get("fecha_hasta"))
    except ValueError:
        return redirect(url_for("asistencias.marcas"))

    rows = get_marcas_admin_export(
        empresa_id=empresa_id,
        empleado_id=empleado_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        tipo_marca=tipo_marca,
        accion=accion,
        metodo=metodo,
        search=q or None,
        gps_ok=gps_ok if gps_ok in (0, 1) else None,
        limit=None,
    )

    out = io.StringIO()
    writer = SafeCsvWriter(out)
    writer.writerow(
        [
            "id",
            "empresa",
            "empleado",
            "dni",
            "fecha",
            "hora",
            "accion",
            "tipo_marca",
            "metodo",
            "gps_ok",
            "gps_distancia_m",
            "gps_tolerancia_m",
            "lat",
            "lon",
            "estado",
            "observaciones",
            "fecha_creacion",
            "corregida_manualmente",
            "es_resumen",
        ]
    )

    for r in rows:
        writer.writerow(
            [
                r.get("id"),
                r.get("empresa_nombre"),
                f"{r.get('apellido') or ''} {r.get('nombre') or ''}".strip(),
                r.get("dni"),
                r.get("fecha"),
                r.get("hora"),
                r.get("accion"),
                r.get("tipo_marca"),
                r.get("metodo"),
                r.get("gps_ok"),
                r.get("gps_distancia_m"),
                r.get("gps_tolerancia_m"),
                r.get("lat"),
                r.get("lon"),
                r.get("estado"),
                r.get("observaciones"),
                r.get("fecha_creacion"),
                int(bool(r.get("corregida_manualmente"))),
                int(bool(r.get("es_resumen"))),
            ]
        )

    csv_content = "\ufeff" + out.getvalue()
    filename = f"historial_marcas_{datetime.date.today().isoformat()}.csv"
    return Response(
        csv_content,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@asistencias_bp.route("/marcas/reporte.csv")
@role_required("admin", "rrhh", "supervisor")
def marcas_reporte_csv():
    empresa_id = request.args.get("empresa_id", type=int)
    empleado_id = request.args.get("empleado_id", type=int)
    q = (request.args.get("q") or "").strip()
    tipo_marca = (request.args.get("tipo_marca") or "").strip() or None
    accion = (request.args.get("accion") or "").strip() or None
    metodo = (request.args.get("metodo") or "").strip() or None
    gps_ok = request.args.get("gps_ok", type=int)

    try:
        fecha_desde = _parse_date_iso(request.args.get("fecha_desde"))
        fecha_hasta = _parse_date_iso(request.args.get("fecha_hasta"))
    except ValueError:
        return redirect(url_for("asistencias.marcas"))

    rows = get_marcas_admin_export(
        empresa_id=empresa_id,
        empleado_id=empleado_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        tipo_marca=tipo_marca,
        accion=accion,
        metodo=metodo,
        search=q or None,
        gps_ok=gps_ok if gps_ok in (0, 1) else None,
        limit=None,
        order_asc=True,
    )

    csv_content = build_asistencia_reporte_csv(rows)
    filename = f"reporte_asistencia_{datetime.date.today().isoformat()}.csv"
    return Response(
        csv_content,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@asistencias_bp.route("/marcas.xlsx")
@role_required("admin", "rrhh", "supervisor")
def marcas_xlsx():
    empresa_id = request.args.get("empresa_id", type=int)
    empleado_id = request.args.get("empleado_id", type=int)
    q = (request.args.get("q") or "").strip()
    tipo_marca = (request.args.get("tipo_marca") or "").strip() or None
    accion = (request.args.get("accion") or "").strip() or None
    metodo = (request.args.get("metodo") or "").strip() or None
    gps_ok = request.args.get("gps_ok", type=int)

    try:
        fecha_desde = _parse_date_iso(request.args.get("fecha_desde"))
        fecha_hasta = _parse_date_iso(request.args.get("fecha_hasta"))
    except ValueError:
        return redirect(url_for("asistencias.marcas"))

    rows = get_marcas_admin_export(
        empresa_id=empresa_id,
        empleado_id=empleado_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        tipo_marca=tipo_marca,
        accion=accion,
        metodo=metodo,
        search=q or None,
        gps_ok=gps_ok if gps_ok in (0, 1) else None,
        limit=None,
    )

    empresas = get_empresas(include_inactive=True)
    empleados = _get_empleados_control_asistencia(include_inactive=True)
    filtros = {
        "empresa_id": empresa_id,
        "empresa_label": next((e.get("razon_social") for e in empresas if int(e.get("id") or 0) == int(empresa_id or 0)), None),
        "empleado_id": empleado_id,
        "empleado_label": next(
            (
                f"{e.get('apellido') or ''} {e.get('nombre') or ''}".strip()
                for e in empleados
                if int(e.get("id") or 0) == int(empleado_id or 0)
            ),
            None,
        ),
        "fecha_desde": fecha_desde.isoformat() if fecha_desde else "-",
        "fecha_hasta": fecha_hasta.isoformat() if fecha_hasta else "-",
        "tipo_marca": tipo_marca or "Todos",
        "accion": accion or "Todas",
        "metodo": metodo or "Todos",
        "gps_ok": gps_ok if gps_ok in (0, 1) else None,
        "q": q or None,
    }

    workbook = generar_historial_marcas_excel(rows=rows, filtros=filtros)
    filename = f"historial_marcas_{datetime.date.today().isoformat()}.xlsx"
    return Response(
        workbook,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@asistencias_bp.route("/marcas/backfill", methods=["POST"])
@role_required("admin")
def marcas_backfill():
    inserted_ingresos, inserted_egresos = backfill_marcas()

    return redirect(
        url_for(
            "asistencias.marcas",
            page=_parse_int(request.form.get("page")) or 1,
            per=_parse_int(request.form.get("per")) or 20,
            empresa_id=request.form.get("empresa_id") or "",
            empleado_id=request.form.get("empleado_id") or "",
            fecha_desde=request.form.get("fecha_desde") or "",
            fecha_hasta=request.form.get("fecha_hasta") or "",
            tipo_marca=request.form.get("tipo_marca") or "",
            accion=request.form.get("accion") or "",
            metodo=request.form.get("metodo") or "",
            gps_ok=request.form.get("gps_ok") or "",
            q=request.form.get("q") or "",
            backfill_ingresos=inserted_ingresos,
            backfill_egresos=inserted_egresos,
        )
    )


@asistencias_bp.route("/nuevo", methods=["GET", "POST"])
@role_required("admin", "rrhh", "supervisor")
def nuevo():
    empleados = _get_empleados_control_asistencia(include_inactive=True)
    if request.method == "POST":
        errors = _validate(request.form)
        data = _extract_form_data(request.form)
        if request.args.get('desde_planilla') == '1' and not (data.get('observaciones') or '').strip():
            errors.append('Indique el motivo de la corrección manual.')
        if errors:
            return render_template("asistencias/form.html", mode="new", data=data, errors=errors, empleados=empleados)

        _, estado_calc = validar_asistencia(
            data.get("empleado_id"),
            data.get("fecha"),
            data.get("hora_entrada"),
            data.get("hora_salida"),
        )
        data["estado"] = estado_calc or ("ausente" if not data.get("hora_entrada") and not data.get("hora_salida") else "ok")

        try:
            asistencia_id = save_manual(data, actor=session.get('user_id'))
        except ValueError as exc:
            return render_template("asistencias/form.html", mode="new", data=data, errors=[str(exc)], empleados=empleados), 400
        if request.args.get('desde_planilla') == '1':
            return redirect(url_for('asistencias.planilla', fecha=data['fecha'], empresa_id=data.get('empresa_id') or ''))
        return redirect(url_for("asistencias.listado"))

    initial = dict(empleado_id=request.args.get('empleado_id', type=int), fecha=request.args.get('fecha', ''))
    return render_template("asistencias/form.html", mode="new", data=initial, empleados=empleados)


@asistencias_bp.route("/generar-ausentes", methods=["POST"])
@role_required("admin", "rrhh", "supervisor")
def generar_ausentes_post():
    modo = (request.form.get("modo") or "").strip().lower()
    fecha = (request.form.get("fecha") or "").strip()
    fecha_desde = (request.form.get("fecha_desde") or "").strip()
    fecha_hasta = (request.form.get("fecha_hasta") or "").strip()
    hoy = datetime.date.today()
    hoy_iso = hoy.isoformat()

    if modo == "rango":
        if not (fecha_desde and fecha_hasta):
            return redirect(url_for("asistencias.listado"))
        try:
            desde_dt = datetime.date.fromisoformat(fecha_desde)
            hasta_dt = datetime.date.fromisoformat(fecha_hasta)
        except ValueError:
            return redirect(url_for("asistencias.listado", error="Rango de fechas invalido. Use formato YYYY-MM-DD."))

        if desde_dt > hoy:
            return redirect(url_for("asistencias.listado", error=f"fecha_desde no puede ser mayor a hoy ({hoy_iso})."))
        if hasta_dt > hoy:
            return redirect(url_for("asistencias.listado", error=f"fecha_hasta no puede ser mayor a hoy ({hoy_iso})."))

        _, errors = generar_ausentes_rango(fecha_desde, fecha_hasta)
        if errors:
            return redirect(
                url_for(
                    "asistencias.listado",
                    error=errors[0],
                    fecha_desde=fecha_desde,
                    fecha_hasta=fecha_hasta,
                )
            )
        return redirect(
            url_for(
                "asistencias.listado",
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
            )
        )

    if modo and modo != "dia":
        return redirect(url_for("asistencias.listado"))

    if not fecha:
        return redirect(url_for("asistencias.listado"))
    try:
        fecha_dt = datetime.date.fromisoformat(fecha)
    except ValueError:
        return redirect(url_for("asistencias.listado", error="Fecha invalida."))

    if fecha_dt > hoy:
        return redirect(url_for("asistencias.listado", error=f"fecha no puede ser mayor a hoy ({hoy_iso})."))

    _, errors = generar_ausentes(fecha)
    if errors:
        return redirect(url_for("asistencias.listado", error=errors[0], fecha_desde=fecha, fecha_hasta=fecha))
    return redirect(url_for("asistencias.listado", fecha_desde=fecha, fecha_hasta=fecha))


@asistencias_bp.route("/editar/<int:asistencia_id>", methods=["GET", "POST"])
@role_required("admin", "rrhh", "supervisor")
def editar(asistencia_id):
    asistencia = get_by_id(asistencia_id)
    if not asistencia:
        abort(404)

    empleados = _get_empleados_control_asistencia(include_inactive=True)
    if request.method == "POST":
        errors = _validate(request.form)
        data = _extract_form_data(request.form)
        if errors:
            merged = dict(asistencia)
            merged.update(data)
            return render_template("asistencias/form.html", mode="edit", data=merged, errors=errors, empleados=empleados)

        _, estado_calc = validar_asistencia(
            data.get("empleado_id"),
            data.get("fecha"),
            data.get("hora_entrada"),
            data.get("hora_salida"),
        )
        data["estado"] = estado_calc or ("ausente" if not data.get("hora_entrada") and not data.get("hora_salida") else "ok")

        try:
            save_manual(data, asistencia_id=asistencia_id, actor=session.get('user_id'))
        except ValueError as exc:
            return render_template("asistencias/form.html", mode="edit", data={**asistencia, **data}, errors=[str(exc)], empleados=empleados), 400
        return redirect(url_for("asistencias.listado"))

    return render_template("asistencias/form.html", mode="edit", data=asistencia, empleados=empleados)


@asistencias_bp.route("/eliminar/<int:asistencia_id>", methods=["POST"])
@role_required("admin", "rrhh", "supervisor")
def eliminar(asistencia_id):
    delete_manual(asistencia_id, actor=session.get('user_id'))
    return redirect(url_for("asistencias.listado"))


@asistencias_bp.route("/horario-esperado")
@role_required("admin", "rrhh", "supervisor")
def horario_esperado():
    empleado_id = request.args.get("empleado_id", type=int)
    fecha = (request.args.get("fecha") or "").strip()
    if not empleado_id or not fecha:
        return jsonify({"error": "empleado_id y fecha son requeridos"}), 400
    try:
        data = get_horario_esperado(empleado_id, fecha)
    except ValueError:
        return jsonify({"error": "fecha invalida"}), 400
    if not data:
        return jsonify({"error": "sin horario esperado"}), 404
    return jsonify(data)


# ======================
# Reporte de llegadas tarde
# ======================

def _llegadas_tarde_datos():
    from services import llegadas_tarde_service as tarde

    hoy = datetime.date.today()
    try:
        desde = datetime.date.fromisoformat(_parse_date_iso(request.args.get("desde")) or hoy.replace(day=1).isoformat())
        hasta = datetime.date.fromisoformat(_parse_date_iso(request.args.get("hasta")) or hoy.isoformat())
    except ValueError:
        raise ValueError("Fecha inválida. Usá el selector de fecha.")
    filtros = dict(empresa_id=request.args.get("empresa_id", type=int),
                   sucursal_id=request.args.get("sucursal_id", type=int),
                   sector_id=request.args.get("sector_id", type=int),
                   q=(request.args.get("q") or "").strip())
    datos = tarde.reporte(desde=desde, hasta=hasta, **filtros)
    return tarde, datos, filtros


@asistencias_bp.route("/llegadas-tarde")
@role_required("admin", "rrhh", "supervisor")
def llegadas_tarde():
    try:
        _, datos, filtros = _llegadas_tarde_datos()
    except ValueError as exc:
        return render_template("asistencias/llegadas_tarde.html", error=str(exc), datos=None, filtros={},
                               empresas=get_empresas(include_inactive=True), sucursales=get_sucursales(include_inactive=True),
                               sectores=get_sectores(include_inactive=True)), 400
    empresa_id = filtros["empresa_id"]
    sucursales = [s for s in get_sucursales(include_inactive=True)
                  if not empresa_id or int(s.get("empresa_id") or 0) == empresa_id]
    sectores = [s for s in get_sectores(include_inactive=True)
                if not empresa_id or int(s.get("empresa_id") or 0) == empresa_id]
    return render_template("asistencias/llegadas_tarde.html", datos=datos, filtros=filtros, error=None,
                           empresas=get_empresas(include_inactive=True), sucursales=sucursales, sectores=sectores)


@asistencias_bp.route("/llegadas-tarde.xlsx")
@role_required("admin", "rrhh", "supervisor")
def llegadas_tarde_excel():
    try:
        tarde, datos, _ = _llegadas_tarde_datos()
    except ValueError as exc:
        return Response(str(exc), status=400, mimetype="text/plain")
    nombre = f"llegadas_tarde_{datos['desde']:%Y%m%d}_{datos['hasta']:%Y%m%d}.xlsx"
    return Response(tarde.excel(datos),
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@asistencias_bp.get('/en-vivo')
@permission_required('asistencias', 'ver')
def vivo():
    from services.asistencia_vivo_service import snapshot
    company, companies = _vivo_scope()
    branch, sector = _vivo_filters()
    data = snapshot(company, branch, sector)
    response = current_app.make_response(render_template('asistencias/vivo.html', empresa_id=company,
        empresas=companies, sucursal_id=branch, sector_ids=sector, **data))
    response.headers['Cache-Control'] = 'private, no-store'
    return response


def _vivo_scope():
    from web.carga.carga_routes import scope
    from services.carga_service import CargaError
    try:
        return scope()
    except CargaError as error:
        abort(400, str(error))


def _vivo_filters():
    result = []
    for key in ('sucursal_id', 'sector_id'):
        values = request.args.getlist(key)
        if len(values)>200:
            abort(400, 'Demasiados filtros.')
        parsed = []
        for raw in values:
            if raw and (not raw.isdecimal() or len(raw)>10):
                abort(400, 'Filtro inválido.')
            if raw:
                parsed.append(int(raw))
        result.append(list(dict.fromkeys(parsed)) if key=='sector_id' else (parsed[0] if parsed else None))
    return result


@asistencias_bp.get('/en-vivo/datos')
@permission_required('asistencias', 'ver')
def vivo_datos():
    from services.asistencia_vivo_service import snapshot
    company, _ = _vivo_scope()
    data = snapshot(company, *_vivo_filters())
    response = jsonify(html=render_template('asistencias/_vivo_content.html', **data),
        fecha=data['fecha'], actualizado=data['actualizado'], sucursales=data['sucursales'], sectores=data['sectores'])
    response.headers['Cache-Control'] = 'private, no-store'
    return response
