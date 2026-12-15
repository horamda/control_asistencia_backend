WEB_MODULES = [
    {"code": "tareas_diarias", "label": "Tareas diarias y planificador", "group": "Operaciones", "roles": {"admin", "supervisor"}},
    {"code": "clasificacion_vacios", "label": "Clasificación de vacíos", "group": "Operaciones", "roles": {"admin", "supervisor"}},
    {"code": "epp", "label": "EPP: pedidos y talles", "group": "Operaciones", "roles": {"admin", "jefe", "supervisor"}},
    {"code": "epp_responsables", "label": "EPP: Seguridad e Higiene y entregas", "group": "Operaciones", "roles": {"admin"}},
    {"code": "reintegros", "label": "Viáticos y reintegros", "group": "Operaciones", "roles": {"admin", "rrhh", "supervisor", "jefe"}},
    {"code": "reintegros_pagos", "label": "Reintegros: registrar pagos", "group": "Operaciones", "roles": {"admin", "rrhh"}},
    {"code": "seguridad_higiene", "label": "Seguridad e Higiene", "group": "Operaciones", "roles": {"admin"}},
    {"code": "validacion_carga", "label": "Validacion de carga", "group": "Operaciones", "roles": {"admin"}},
    {"code": "organizacion", "label": "Organizacion", "group": "General", "roles": {"admin", "rrhh", "supervisor"}},
    {"code": "empresas", "label": "Empresas", "group": "Organizacion", "roles": {"admin"}},
    {"code": "sucursales", "label": "Sucursales", "group": "Organizacion", "roles": {"admin"}},
    {"code": "sectores", "label": "Sectores", "group": "Organizacion", "roles": {"admin"}},
    {"code": "puestos", "label": "Puestos", "group": "Organizacion", "roles": {"admin"}},
    {"code": "localidades", "label": "Localidades", "group": "Organizacion", "roles": {"admin"}},
    {"code": "empleados", "label": "Directorio de empleados", "group": "Capital Humano", "roles": {"admin", "rrhh", "supervisor"}},
    {"code": "legajos", "label": "Legajos", "group": "Capital Humano", "roles": {"admin", "rrhh", "supervisor", "jefe"}},
    {"code": "usuarios", "label": "Usuarios panel", "group": "Seguridad", "roles": {"admin"}},
    {"code": "roles_empleados", "label": "Roles empleados", "group": "Seguridad", "roles": {"admin"}},
    {"code": "horarios", "label": "Horarios", "group": "Horarios", "roles": {"admin", "rrhh"}},
    {"code": "jornada_laboral", "label": "Jornada laboral: reglas y convenios", "group": "Horarios", "roles": {"admin", "rrhh"}},
    {"code": "horas_jornada", "label": "Horas trabajadas (calculo de jornada)", "group": "Asistencia", "roles": {"admin", "rrhh"}},
    {"code": "horas_extras", "label": "Horas extras (autorizacion y cierre de mes)", "group": "Asistencia", "roles": {"admin", "rrhh"}},
    {"code": "banco_horas", "label": "Banco de horas", "group": "Asistencia", "roles": {"admin", "rrhh"}},
    {"code": "mapa_fichadas", "label": "Mapa de fichadas (ubicacion de cada fichada)", "group": "Asistencia", "roles": {"admin", "rrhh"}},
    {"code": "asistencias", "label": "Asistencias", "group": "Asistencia", "roles": {"admin", "rrhh", "supervisor"}},
    {"code": "justificaciones", "label": "Justificaciones", "group": "Asistencia", "roles": {"admin", "rrhh", "supervisor"}},
    {"code": "qr_puerta", "label": "QR puerta", "group": "Asistencia", "roles": {"admin", "rrhh"}},
    {"code": "reuniones", "label": "Reuniones", "group": "Reuniones", "roles": {"admin", "rrhh"}},
    {"code": "comunicados", "label": "Comunicados", "group": "Capital Humano", "roles": {"admin", "rrhh"}},
    {"code": "francos", "label": "Francos", "group": "Asistencia", "roles": {"admin", "rrhh"}},
    {"code": "vacaciones", "label": "Vacaciones", "group": "Asistencia", "roles": {"admin", "rrhh"}},
    {"code": "pedidos_empleados", "label": "Pedidos empleados", "group": "Operaciones", "roles": {"admin", "rrhh"}},
    {"code": "feedback", "label": "Feedback", "group": "Gestion", "roles": {"admin", "rrhh"}},
    {"code": "skap", "label": "SKAP", "group": "Gestion", "roles": {"admin", "rrhh", "supervisor"}},
    {"code": "kpis", "label": "KPIs", "group": "Gestion", "roles": {"admin", "rrhh"}},
    {"code": "compromiso", "label": "Indice de compromiso", "group": "Gestion", "roles": {"admin", "rrhh"}},
    {"code": "premios", "label": "Premios", "group": "Gestion", "roles": {"admin", "rrhh"}},
    {"code": "trivias", "label": "Trivias", "group": "Gestion", "roles": {"admin", "rrhh"}},
    {"code": "configuracion", "label": "Configuracion", "group": "Sistema", "roles": {"admin"}},
    {"code": "auditoria", "label": "Auditoria", "group": "Sistema", "roles": {"admin"}},
    {"code": "app_version", "label": "Versiones App", "group": "Sistema", "roles": {"admin"}},
    {"code": "mobile_stats", "label": "Uso de la app", "group": "Sistema", "roles": {"admin"}},
    {"code": "calificaciones_app", "label": "Calificaciones app", "group": "Sistema", "roles": {"admin"}},
]

WEB_MODULES_BY_CODE = {module["code"]: module for module in WEB_MODULES}
PERMISSION_ACTIONS = ("ver", "crear", "editar", "eliminar", "aprobar", "exportar")


def role_default_module_codes(role: str | None) -> set[str]:
    role_norm = str(role or "").strip().lower()
    if role_norm == "admin":
        return set(WEB_MODULES_BY_CODE)
    return {
        module["code"]
        for module in WEB_MODULES
        if role_norm in module["roles"]
    }


def default_permission_payload_for_role(role: str | None) -> dict[str, dict[str, bool]]:
    role_norm = str(role or "").strip().lower()
    allowed_modules = role_default_module_codes(role_norm)
    payload = {}
    for module in WEB_MODULES:
        enabled = module["code"] in allowed_modules
        payload[module["code"]] = {
            action: enabled
            for action in PERMISSION_ACTIONS
        }
    return payload
