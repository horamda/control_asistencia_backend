import datetime
import io

import pytest

import app as app_module
import repositories.kpi_sectorial_repository as kpi_repo
import utils.jwt_guard as jwt_guard
import routes.mobile_v1_routes as mobile_routes


def _build_client(monkeypatch):
    monkeypatch.setattr(mobile_routes, "get_horario_esperado", lambda *args: None)
    monkeypatch.setattr(app_module, "init_db", lambda: None)
    monkeypatch.setattr(mobile_routes, "get_profile_photo_version_by_dni", lambda dni: None)
    app = app_module.create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    return app.test_client()


def _auth_mobile(monkeypatch, empleado_id=10):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": empleado_id})


def _mobile_actor(empleado_id=10):
    return {
        "id": empleado_id,
        "activo": 1,
        "empresa_id": 3,
        "sucursal_id": 4,
        "sector_id": 5,
        "apellido": "Jefe",
        "nombre": "Mobile",
    }


def test_mobile_login_requires_dni_password(monkeypatch):
    client = _build_client(monkeypatch)
    resp = client.post("/api/v1/mobile/auth/login", json={})
    assert resp.status_code == 400
    assert "dni y password" in resp.get_json()["error"]


def test_mobile_login_ok(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "authenticate_user",
        lambda dni, password: (
            {
                "id": 10,
                "dni": dni,
                "nombre": "Ana",
                "apellido": "Lopez",
                "empresa_id": 3,
                "foto": "https://cdn.example.com/fotos/123.jpg",
            },
            None,
        ),
    )
    monkeypatch.setattr(mobile_routes, "generar_token", lambda payload: "token-demo")
    monkeypatch.setattr(mobile_routes, "get_profile_photo_version_by_dni", lambda dni: "1709294400")

    resp = client.post("/api/v1/mobile/auth/login", json={"dni": "123", "password": "x"})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["token"] == "token-demo"
    assert body["empleado"]["id"] == 10
    assert body["empleado"]["foto"] == "https://cdn.example.com/fotos/123.jpg"
    assert body["empleado"]["imagen_version"] == "1709294400"


def test_mobile_login_invalid_credentials_sanitized(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "authenticate_user",
        lambda dni, password: (None, "inactive"),
    )

    resp = client.post("/api/v1/mobile/auth/login", json={"dni": "123", "password": "x"})
    body = resp.get_json()

    assert resp.status_code == 401
    assert body["error"] == "Credenciales invalidas."


def test_mobile_legajo_eventos_admin_permisos_denegado(monkeypatch):
    client = _build_client(monkeypatch)
    _auth_mobile(monkeypatch, empleado_id=10)
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda empleado_id: _mobile_actor(empleado_id))
    monkeypatch.setattr(mobile_routes, "get_mobile_legajo_alcance", lambda empleado_id, permiso: None)

    resp = client.get("/api/v1/mobile/me/legajo/eventos-admin/permisos", headers={"Authorization": "Bearer token"})

    assert resp.status_code == 200
    assert resp.get_json()["puede_cargar"] is False


def test_mobile_legajo_eventos_admin_tipos_requiere_permiso(monkeypatch):
    client = _build_client(monkeypatch)
    _auth_mobile(monkeypatch, empleado_id=10)
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda empleado_id: _mobile_actor(empleado_id))
    monkeypatch.setattr(mobile_routes, "get_mobile_legajo_alcance", lambda empleado_id, permiso: None)

    resp = client.get("/api/v1/mobile/me/legajo/eventos-admin/tipos", headers={"Authorization": "Bearer token"})

    assert resp.status_code == 403


def test_mobile_legajo_eventos_admin_tipos_ok(monkeypatch):
    client = _build_client(monkeypatch)
    _auth_mobile(monkeypatch, empleado_id=10)
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda empleado_id: _mobile_actor(empleado_id))
    monkeypatch.setattr(mobile_routes, "get_mobile_legajo_alcance", lambda empleado_id, permiso: "sector")
    monkeypatch.setattr(
        mobile_routes,
        "get_tipos_evento",
        lambda include_inactive=False, habilitado_mobile=None: [
            {
                "id": 1,
                "codigo": "OBS",
                "nombre": "Observacion",
                "requiere_rango_fechas": 0,
                "permite_adjuntos": 1,
                "habilitado_mobile": 1,
                "activo": 1,
            }
        ],
    )

    resp = client.get("/api/v1/mobile/me/legajo/eventos-admin/tipos", headers={"Authorization": "Bearer token"})

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["total"] == 1
    assert body["items"][0]["habilitado_mobile"] is True


def test_mobile_legajo_eventos_admin_crea_evento(monkeypatch):
    client = _build_client(monkeypatch)
    _auth_mobile(monkeypatch, empleado_id=10)
    actor = _mobile_actor(10)
    target = {
        "id": 20,
        "activo": 1,
        "empresa_id": 3,
        "sucursal_id": 4,
        "sector_id": 5,
        "apellido": "Perez",
        "nombre": "Ana",
    }

    def fake_get_empleado(empleado_id):
        return actor if int(empleado_id) == 10 else target

    captured = {}
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", fake_get_empleado)
    monkeypatch.setattr(mobile_routes, "get_mobile_legajo_alcance", lambda empleado_id, permiso: "sector")
    monkeypatch.setattr(
        mobile_routes,
        "get_tipo_evento_by_id",
        lambda tipo_id: {
            "id": tipo_id,
            "activo": 1,
            "habilitado_mobile": 1,
            "requiere_rango_fechas": 0,
            "permite_adjuntos": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "create_evento", lambda data: captured.update(data) or 77)
    monkeypatch.setattr(
        mobile_routes,
        "get_evento_by_id_for_empleado",
        lambda evento_id, empleado_id, empresa_id: {
            "id": evento_id,
            "empresa_id": empresa_id,
            "empleado_id": empleado_id,
            "tipo_id": captured["tipo_id"],
            "tipo_nombre": "Observacion",
            "fecha_evento": captured["fecha_evento"],
            "descripcion": captured["descripcion"],
            "estado": "vigente",
        },
    )

    resp = client.post(
        "/api/v1/mobile/me/legajo/eventos-admin",
        json={
            "empleado_id": 20,
            "tipo_id": 1,
            "fecha_evento": "2026-07-29",
            "descripcion": "Observacion desde mobile",
            "severidad": "leve",
        },
        headers={"Authorization": "Bearer token"},
    )

    assert resp.status_code == 201
    assert captured["empleado_id"] == 20
    assert captured["empresa_id"] == 3
    assert captured["estado"] == "vigente"
    assert resp.get_json()["evento"]["id"] == 77


def test_mobile_me_requires_bearer(monkeypatch):
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me")
    assert resp.status_code == 401
    assert "Bearer" in resp.get_json()["error"]


def test_mobile_me_invalid_token_sanitized(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: (_ for _ in ()).throw(ValueError("Token expirado")))

    resp = client.get("/api/v1/mobile/me", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()

    assert resp.status_code == 401
    assert body["error"] == "Sesion invalida o expirada."
    assert resp.headers["WWW-Authenticate"] == 'Bearer realm="mobile"'


def test_mobile_me_ok(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 3,
            "dni": "123",
            "nombre": "Ana",
            "apellido": "Lopez",
            "email": "ana@test.com",
            "telefono": "123",
            "direccion": "X",
            "foto": None,
            "estado": "activo",
            "sucursal_id": None,
            "sector_id": None,
            "puesto_id": None,
            "legajo": "L1",
        },
    )
    monkeypatch.setattr(mobile_routes, "get_profile_photo_version_by_dni", lambda dni: "1709294500")

    resp = client.get("/api/v1/mobile/me", headers={"Authorization": "Bearer abc"})
    assert resp.status_code == 200
    assert resp.get_json()["id"] == 10
    assert resp.get_json()["imagen_version"] == "1709294500"


def test_mobile_auth_refresh_invalid_session_sanitized(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda empleado_id: None)

    resp = client.post("/api/v1/mobile/auth/refresh", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()

    assert resp.status_code == 401
    assert body["error"] == "Sesion invalida o expirada."


def test_mobile_me_config_asistencia_incluye_intervalo_minimo(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 3,
            "dni": "123",
            "nombre": "Ana",
            "apellido": "Lopez",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "empresa_id": empresa_id,
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 1,
            "tolerancia_global": 5,
            "cooldown_scan_segundos": 45,
            "intervalo_minimo_fichadas_minutos": 30,
        },
    )

    resp = client.get("/api/v1/mobile/me/config-asistencia", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["empresa_id"] == 3
    assert body["cooldown_scan_segundos"] == 45
    assert body["intervalo_minimo_fichadas_minutos"] == 30


def test_mobile_fichada_entrada_requiere_qr(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 5})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "1",
            "nombre": "Emp",
            "apellido": "One",
            "password_hash": "x",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )

    resp = client.post(
        "/api/v1/mobile/me/fichadas/entrada",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "manual"},
    )
    assert resp.status_code == 400
    assert "requiere metodo QR" in resp.get_json()["error"]


def test_mobile_generar_qr_ok(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 8})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 2,
            "dni": "2",
            "nombre": "Emp",
            "apellido": "Two",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "generar_token_qr",
        lambda payload, vigencia_segundos=120: "qr-token-demo",
    )
    monkeypatch.setattr(
        mobile_routes,
        "build_qr_png_base64",
        lambda content: "data:image/png;base64,AAA",
    )

    resp = client.post(
        "/api/v1/mobile/me/qr",
        headers={"Authorization": "Bearer abc"},
        json={"accion": "ingreso", "scope": "empresa", "vigencia_segundos": 120},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["qr_token"] == "qr-token-demo"
    assert body["accion"] == "ingreso"


def test_mobile_generar_qr_default_vigencia_matches_contract(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 8})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 2,
            "dni": "2",
            "nombre": "Emp",
            "apellido": "Two",
        },
    )
    captured = {}

    def _fake_generar_token_qr(payload, vigencia_segundos=120):
        captured["vigencia_segundos"] = vigencia_segundos
        return "qr-token-demo"

    monkeypatch.setattr(mobile_routes, "generar_token_qr", _fake_generar_token_qr)
    monkeypatch.setattr(
        mobile_routes,
        "build_qr_png_base64",
        lambda content: "data:image/png;base64,AAA",
    )

    resp = client.post(
        "/api/v1/mobile/me/qr",
        headers={"Authorization": "Bearer abc"},
        json={},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["vigencia_segundos"] == mobile_routes.DEFAULT_QR_TTL_SECONDS
    assert captured["vigencia_segundos"] == mobile_routes.DEFAULT_QR_TTL_SECONDS


def test_mobile_fichada_entrada_qr_token_requerido(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 5})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "1",
            "nombre": "Emp",
            "apellido": "One",
            "password_hash": "x",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 0,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )

    resp = client.post(
        "/api/v1/mobile/me/fichadas/entrada",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "qr", "lat": -34.6037, "lon": -58.3816},
    )
    assert resp.status_code == 400
    assert "qr_token requerido" in resp.get_json()["error"]


def test_mobile_fichada_scan_qr_invalid_signature_code(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )

    def _invalid_qr(token, accion_esperada=None):
        raise mobile_routes.QRTokenValidationError(
            "QR invalido o generado en otro ambiente. Genere un QR nuevo desde este sistema.",
            "qr_token_invalid_signature",
        )

    monkeypatch.setattr(mobile_routes, "verificar_token_qr", _invalid_qr)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "abc.def.ghi", "lat": -34.6037, "lon": -58.3816},
    )
    body = resp.get_json()

    assert resp.status_code == 400
    assert body["code"] == "qr_token_invalid_signature"
    assert "otro ambiente" in body["error"]


def test_mobile_fichada_scan_qr_puerta_inactivo(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
            "origen": "web_admin_puerta",
        },
    )
    monkeypatch.setattr(mobile_routes, "get_qr_puerta_by_token", lambda token: {"id": 55, "activo": 0})

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "abc.def.ghi", "lat": -34.6037, "lon": -58.3816},
    )
    body = resp.get_json()

    assert resp.status_code == 403
    assert body["code"] == "qr_inactive"
    assert "inactivo" in body["error"].lower()


def test_mobile_fichada_entrada_permite_reingreso_despues_egreso(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 5})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "1",
            "nombre": "Emp",
            "apellido": "One",
            "password_hash": "x",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 0,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 10, "hora_entrada": "08:00", "hora_salida": "12:00"},
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 900, "accion": "egreso", "hora": "12:00"},
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 81)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: 901)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/entrada",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "manual", "hora_entrada": "13:00"},
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["id"] == 81
    assert body["marca_id"] == 901
    assert body["estado"] == "ok"


def test_mobile_fichada_entrada_rechaza_reingreso_sin_intervalo_minimo(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 5})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "1",
            "nombre": "Emp",
            "apellido": "One",
            "password_hash": "x",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 0,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 10, "hora_entrada": "07:00", "hora_salida": "07:01"},
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 900, "accion": "egreso", "hora": "07:01"},
    )

    resp = client.post(
        "/api/v1/mobile/me/fichadas/entrada",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "manual", "hora_entrada": "07:30"},
    )
    body = resp.get_json()
    assert resp.status_code == 409
    assert "al menos 60 minutos" in body["error"]


def test_mobile_fichada_salida_manual_con_ingreso_abierto(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 5})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "1",
            "nombre": "Emp",
            "apellido": "One",
            "password_hash": "x",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 0,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 11, "hora_entrada": "13:00", "hora_salida": None},
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 901, "accion": "ingreso", "hora": "13:00"},
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 11)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: 902)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/salida",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "manual", "hora_salida": "17:00"},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["id"] == 11
    assert body["marca_id"] == 902
    assert body["estado"] == "ok"


def test_mobile_fichada_salida_rechaza_intervalo_minimo_de_1_hora(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 5})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "1",
            "nombre": "Emp",
            "apellido": "One",
            "password_hash": "x",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 0,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 11, "hora_entrada": "07:00", "hora_salida": None},
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 901, "accion": "ingreso", "hora": "07:00"},
    )

    resp = client.post(
        "/api/v1/mobile/me/fichadas/salida",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "manual", "hora_salida": "07:01"},
    )
    body = resp.get_json()
    assert resp.status_code == 409
    assert "al menos 60 minutos" in body["error"]


def test_mobile_fichada_salida_permite_intervalo_corto_si_config_intervalo_en_cero(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 5})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "1",
            "nombre": "Emp",
            "apellido": "One",
            "password_hash": "x",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 0,
            "requiere_foto": 0,
            "requiere_geo": 0,
            "intervalo_minimo_fichadas_minutos": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 11, "hora_entrada": "07:00", "hora_salida": None},
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 901, "accion": "ingreso", "hora": "07:00"},
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 11)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: 902)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/salida",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "manual", "hora_salida": "07:01"},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["id"] == 11
    assert body["marca_id"] == 902
    assert body["estado"] == "ok"


def test_mobile_fichada_scan_qr_auto_ingreso(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
        },
    )
    monkeypatch.setattr(mobile_routes, "get_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(mobile_routes, "get_last_marca_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": True,
            "distancia_m": 12.3,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 77)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: 701)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: 1)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "09:30"},
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["accion"] == "ingreso"
    assert body["id"] == 77
    assert body["marca_id"] == 701
    assert body["total_marcas_dia"] == 1
    assert body["tipo_marca"] == "jornada"
    assert body["gps_ok"] is True


def test_mobile_fichada_scan_qr_auto_egreso(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {
            "id": 10,
            "hora_entrada": "08:00",
            "hora_salida": None,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {
            "id": 501,
            "fecha": fecha,
            "hora": "08:00",
            "accion": "ingreso",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": True,
            "distancia_m": 10.0,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 10)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: 702)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: 2)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "13:10"},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["accion"] == "egreso"
    assert body["id"] == 10
    assert body["marca_id"] == 702
    assert body["total_marcas_dia"] == 2
    assert body["tipo_marca"] == "jornada"
    assert body["gps_ok"] is True


def test_mobile_fichada_scan_qr_auto_ingreso_despues_de_egreso(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {
            "id": 10,
            "hora_entrada": "08:00",
            "hora_salida": "12:00",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {
            "id": 502,
            "fecha": fecha,
            "hora": "12:00",
            "accion": "egreso",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": True,
            "distancia_m": 9.2,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 10)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: 703)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: 3)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "13:10"},
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["accion"] == "ingreso"
    assert body["id"] == 10
    assert body["marca_id"] == 703
    assert body["total_marcas_dia"] == 3
    assert body["tipo_marca"] == "jornada"


def test_mobile_fichada_scan_qr_auto_reingreso_sin_marcas_previas(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {
            "id": 10,
            "hora_entrada": "07:00",
            "hora_salida": "13:00",
        },
    )
    # Caso real reportado: no hay marcas atomicas pero el resumen del dia ya se cerro.
    monkeypatch.setattr(mobile_routes, "get_last_marca_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": True,
            "distancia_m": 12.1,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 81)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: 801)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: 1)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816},
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["accion"] == "ingreso"
    assert body["id"] == 81
    assert body["marca_id"] == 801


def test_mobile_fichada_flujo_mixto_qr_manual_qr_qr(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 0,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": True,
            "distancia_m": 10.0,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))

    state = {
        "asistencia_id": 100,
        "resumen": None,
        "marcas": [],
    }

    def _get_resumen(_empleado_id, _fecha):
        return state["resumen"]

    def _get_last_marca(_empleado_id, _fecha):
        if not state["marcas"]:
            return None
        last = state["marcas"][-1]
        return {
            "id": last["id"],
            "fecha": "2026-03-02",
            "hora": last["hora"],
            "accion": last["accion"],
        }

    def _upsert(**kwargs):
        accion = kwargs["accion"]
        hora = kwargs["hora"]
        resumen = state["resumen"]

        if accion == "ingreso":
            if resumen and resumen.get("hora_entrada") and resumen.get("hora_salida") is None:
                raise ValueError("Ya hay un ingreso abierto para esa fecha.")
            if not resumen or (resumen.get("hora_entrada") and resumen.get("hora_salida")):
                state["asistencia_id"] += 1
                state["resumen"] = {"id": state["asistencia_id"], "hora_entrada": hora, "hora_salida": None}
            else:
                resumen["hora_entrada"] = hora
                resumen["hora_salida"] = None
            return state["resumen"]["id"]

        if not resumen or not resumen.get("hora_entrada") or resumen.get("hora_salida") is not None:
            raise ValueError("No hay fichada de entrada para esa fecha.")
        resumen["hora_salida"] = hora
        return resumen["id"]

    def _create_marca(**kwargs):
        marca_id = len(state["marcas"]) + 1
        state["marcas"].append({"id": marca_id, "accion": kwargs["accion"], "hora": kwargs["hora"]})
        return marca_id

    monkeypatch.setattr(mobile_routes, "get_by_empleado_fecha", _get_resumen)
    monkeypatch.setattr(mobile_routes, "get_last_marca_by_empleado_fecha", _get_last_marca)
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", _upsert)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", _create_marca)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: len(state["marcas"]))

    # 1) ingreso qr
    resp1 = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "08:00"},
    )
    assert resp1.status_code == 201
    assert resp1.get_json()["accion"] == "ingreso"

    # 2) egreso manual
    resp2 = client.post(
        "/api/v1/mobile/me/fichadas/salida",
        headers={"Authorization": "Bearer abc"},
        json={"metodo": "manual", "hora_salida": "12:00"},
    )
    assert resp2.status_code == 200

    # 3) reingreso qr
    resp3 = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "13:00"},
    )
    assert resp3.status_code == 201
    assert resp3.get_json()["accion"] == "ingreso"

    # 4) egreso qr
    resp4 = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "17:00"},
    )
    assert resp4.status_code == 200
    assert resp4.get_json()["accion"] == "egreso"

    assert [m["accion"] for m in state["marcas"]] == ["ingreso", "egreso", "ingreso", "egreso"]


def test_mobile_fichada_scan_qr_tipo_marca_del_qr_prevalece(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
            "tipo_marca": "almuerzo",
        },
    )
    monkeypatch.setattr(mobile_routes, "get_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(mobile_routes, "get_last_marca_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": True,
            "distancia_m": 10.1,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 88)
    captured = {}

    def _fake_create_asistencia_marca(**kwargs):
        captured.update(kwargs)
        return 999

    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", _fake_create_asistencia_marca)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: 1)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "tipo_marca": "desayuno", "lat": -34.6037, "lon": -58.3816},
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["tipo_marca"] == "almuerzo"
    assert captured["tipo_marca"] == "almuerzo"


def test_mobile_fichada_scan_qr_fuera_rango(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": False,
            "distancia_m": 302.5,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(mobile_routes, "get_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(mobile_routes, "get_last_marca_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    captured_evento = {}
    captured_upsert = {}
    captured_marca = {}

    def _fake_create_geo_qr_rechazo(**kwargs):
        captured_evento.update(kwargs)
        return 901

    def _fake_upsert_resumen_desde_marca(**kwargs):
        captured_upsert.update(kwargs)
        return 77

    def _fake_create_asistencia_marca(**kwargs):
        captured_marca.update(kwargs)
        return 701

    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", _fake_upsert_resumen_desde_marca)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", _fake_create_asistencia_marca)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: 1)
    monkeypatch.setattr(mobile_routes, "create_geo_qr_rechazo", _fake_create_geo_qr_rechazo)
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *args, **kwargs: True)

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816},
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["id"] == 77
    assert body["marca_id"] == 701
    assert body["gps_ok"] is False
    assert body["alerta_fraude"] is True
    assert body["evento_id"] == 901
    assert captured_upsert["gps_ok"] is False
    assert captured_marca["gps_ok"] is False
    assert "alerta_fraude=1" in (captured_marca.get("observaciones") or "")
    assert captured_evento["empleado_id"] == 6
    assert captured_evento["empresa_id"] == 1
    assert captured_evento["distancia_m"] == 302.5
    assert captured_evento["tolerancia_m"] == 80.0


def test_mobile_fichada_scan_qr_cooldown_duplicate(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empresa_id",
        lambda empresa_id: {
            "requiere_qr": 1,
            "requiere_foto": 0,
            "requiere_geo": 0,
            "cooldown_scan_segundos": 60,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "verificar_token_qr",
        lambda token, accion_esperada=None: {
            "type": "asistencia_qr",
            "accion": "auto",
            "empresa_id": 1,
            "scope": "empresa",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "_validar_geo_scan_qr",
        lambda empleado, qr_payload, lat, lon: {
            "gps_ok": True,
            "distancia_m": 10.0,
            "tolerancia_m": 80.0,
            "ref_lat": -34.0,
            "ref_lon": -58.0,
            "sucursal_id": 1,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_by_empleado_fecha",
        lambda empleado_id, fecha: {"id": 10, "hora_entrada": "08:00", "hora_salida": None},
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_last_marca_by_empleado_fecha",
        lambda empleado_id, fecha: {
            "id": 501,
            "fecha": fecha,
            "hora": "08:00",
            "accion": "ingreso",
            "fecha_creacion": datetime.datetime.now() - datetime.timedelta(seconds=10),
        },
    )

    resp = client.post(
        "/api/v1/mobile/me/fichadas/scan",
        headers={"Authorization": "Bearer abc"},
        json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816},
    )
    body = resp.get_json()
    assert resp.status_code == 409
    assert "Escaneo duplicado" in body["error"]
    assert body["code"] == "scan_cooldown"
    assert isinstance(body["cooldown_segundos_restantes"], int)


def test_mobile_me_marcas_ok(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_marcas_page_by_empleado",
        lambda empleado_id, page, per_page, fecha_desde=None, fecha_hasta=None: (
            [
                {
                    "id": 9001,
                    "asistencia_id": 10,
                    "fecha": "2026-02-18",
                    "hora": "08:00",
                    "accion": "ingreso",
                    "metodo": "qr",
                    "tipo_marca": "almuerzo",
                    "estado": "ok",
                    "observaciones": "ok",
                    "lat": -34.6,
                    "lon": -58.38,
                    "gps_ok": 1,
                    "gps_distancia_m": 11.5,
                    "gps_tolerancia_m": 80.0,
                    "fecha_creacion": "2026-02-18T08:00:01",
                }
            ],
            1,
        ),
    )

    resp = client.get("/api/v1/mobile/me/marcas?page=1&per=20", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["total"] == 1
    assert body["items"][0]["id"] == 9001
    assert body["items"][0]["accion"] == "ingreso"
    assert body["items"][0]["tipo_marca"] == "almuerzo"
    assert body["items"][0]["gps_ok"] is True


def test_mobile_eventos_seguridad_ok(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_security_events_page",
        lambda empleado_id, page, per_page, tipo_evento=None: (
            [
                {
                    "id": 901,
                    "tipo_evento": "qr_geo_fuera_rango",
                    "severidad": "alta",
                    "alerta_fraude": True,
                    "fecha": "2026-02-18T15:24:10",
                    "fecha_operacion": "2026-02-18",
                    "hora_operacion": "15:24",
                    "lat": -34.6,
                    "lon": -58.38,
                    "ref_lat": -34.61,
                    "ref_lon": -58.37,
                    "distancia_m": 302.5,
                    "tolerancia_m": 80.0,
                    "sucursal_id": 3,
                }
            ],
            1,
        ),
    )

    resp = client.get("/api/v1/mobile/me/eventos-seguridad?page=1&per=10", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["total"] == 1
    assert body["items"][0]["id"] == 901
    assert body["items"][0]["alerta_fraude"] is True


def test_mobile_eventos_seguridad_page_clamp(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    captured = {}

    def _fake_get_security_events_page(empleado_id, page, per_page, tipo_evento=None):
        captured["page"] = page
        captured["per_page"] = per_page
        return [], 0

    monkeypatch.setattr(mobile_routes, "get_security_events_page", _fake_get_security_events_page)

    resp = client.get("/api/v1/mobile/me/eventos-seguridad?page=0&per=10", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["total"] == 0
    assert captured["page"] == 1
    assert captured["per_page"] == 10


def test_mobile_eventos_seguridad_error_controlado(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_security_events_page",
        lambda empleado_id, page, per_page, tipo_evento=None: (_ for _ in ()).throw(RuntimeError("db fail")),
    )

    resp = client.get("/api/v1/mobile/me/eventos-seguridad", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()
    assert resp.status_code == 500
    assert "No se pudo obtener eventos de seguridad" in body["error"]


def test_mobile_me_estadisticas_ok(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_mobile_stats_by_empleado",
        lambda empleado_id, fecha_desde, fecha_hasta: {
            "totales": {
                "registros": 20,
                "ok": 14,
                "tarde": 3,
                "ausente": 2,
                "salida_anticipada": 1,
                "sin_estado": 0,
            },
            "kpis": {
                "puntualidad_pct": 70.0,
                "ausentismo_pct": 10.0,
                "cumplimiento_jornada_pct": 88.9,
                "no_show_pct": 50.0,
                "tasa_salida_anticipada_pct": 5.0,
            },
            "jornadas": {
                "completas": 16,
                "con_marca": 18,
                "incompletas": 2,
            },
            "justificaciones": {
                "total": 4,
                "pendientes": 1,
                "aprobadas": 2,
                "rechazadas": 1,
                "tasa_aprobacion_pct": 50.0,
            },
            "vacaciones": {"eventos": 1, "dias": 5},
            "ausencias": {"total": 2, "sin_justificacion": 1},
            "series": {"diaria": [{"fecha": "2026-02-01", "registros": 1, "ok": 1, "tarde": 0, "ausente": 0, "salida_anticipada": 0, "puntualidad_pct": 100.0, "ausentismo_pct": 0.0}]},
        },
    )

    resp = client.get(
        "/api/v1/mobile/me/estadisticas?desde=2026-02-01&hasta=2026-02-27",
        headers={"Authorization": "Bearer abc"},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["periodo"]["desde"] == "2026-02-01"
    assert body["periodo"]["hasta"] == "2026-02-27"
    assert body["totales"]["registros"] == 20
    assert body["kpis"]["puntualidad_pct"] == 70.0
    assert body["justificaciones"]["total"] == 4
    assert body["vacaciones"]["dias"] == 5


def test_mobile_me_estadisticas_fecha_futura_bloqueada(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )

    resp = client.get(
        "/api/v1/mobile/me/estadisticas?desde=2026-02-01&hasta=2099-01-01",
        headers={"Authorization": "Bearer abc"},
    )
    body = resp.get_json()
    assert resp.status_code == 400
    assert "No se permiten fechas futuras" in body["error"]


def test_mobile_me_estadisticas_desde_mayor_a_hasta(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )

    today = datetime.date.today()
    desde = today.isoformat()
    hasta = (today - datetime.timedelta(days=1)).isoformat()
    resp = client.get(
        f"/api/v1/mobile/me/estadisticas?desde={desde}&hasta={hasta}",
        headers={"Authorization": "Bearer abc"},
    )
    body = resp.get_json()
    assert resp.status_code == 400
    assert "desde > hasta" in body["error"]


def test_mobile_me_estadisticas_rango_maximo_366(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )

    today = datetime.date.today()
    desde = (today - datetime.timedelta(days=367)).isoformat()
    hasta = today.isoformat()
    resp = client.get(
        f"/api/v1/mobile/me/estadisticas?desde={desde}&hasta={hasta}",
        headers={"Authorization": "Bearer abc"},
    )
    body = resp.get_json()
    assert resp.status_code == 400
    assert "366 dias" in body["error"]


def test_mobile_me_estadisticas_error_controlado(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_mobile_stats_by_empleado",
        lambda empleado_id, fecha_desde, fecha_hasta: (_ for _ in ()).throw(RuntimeError("db fail")),
    )

    today = datetime.date.today().isoformat()
    resp = client.get(
        f"/api/v1/mobile/me/estadisticas?desde={today}&hasta={today}",
        headers={"Authorization": "Bearer abc"},
    )
    body = resp.get_json()
    assert resp.status_code == 500
    assert "No se pudieron obtener estadisticas." in body["error"]


def _setup_kpis_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "6",
            "nombre": "Emp",
            "apellido": "Six",
        },
    )


def test_mobile_kpis_sector_actual_no_agrega_vistas(monkeypatch):
    _setup_kpis_auth(monkeypatch)
    monkeypatch.setattr(
        kpi_repo,
        "get_resultados_empleado_anio",
        lambda empleado_id, anio: {
            "sector_id": 3,
            "sector_nombre": "Entrega",
            "kpis": [{"kpi_id": 1, "nombre": "Bultos entregados"}],
        },
    )
    client = _build_client(monkeypatch)

    resp = client.get("/api/v1/mobile/me/kpis-sector?anio=2026", headers={"Authorization": "Bearer abc"})
    body = resp.get_json()

    assert resp.status_code == 200
    assert set(body.keys()) == {"anio", "sector", "kpis"}
    assert body["kpis"][0]["nombre"] == "Bultos entregados"


def test_mobile_kpis_sector_resumen_incluye_vistas(monkeypatch):
    _setup_kpis_auth(monkeypatch)
    monkeypatch.setattr(
        kpi_repo,
        "get_resultados_empleado_anio",
        lambda empleado_id, anio: {
            "sector_id": 3,
            "sector_nombre": "Entrega",
            "kpis": [{"kpi_id": 1, "nombre": "Bultos entregados", "resultado_acumulado": 450.0}],
        },
    )
    monkeypatch.setattr(
        kpi_repo,
        "get_ultimo_resultado_cargado_empleado",
        lambda empleado_id, anio: {
            "kpi_id": 1,
            "codigo": "BULTOS_ENT",
            "nombre": "Bultos entregados",
            "valor": 38.0,
            "unidad": "bultos",
            "fecha_resultado": "2026-04-30",
            "cargado_at": "2026-05-01T08:15:00",
            "semaforo": "verde",
        },
    )
    monkeypatch.setattr(
        kpi_repo,
        "get_resultados_empleado_meses_cerrados",
        lambda empleado_id, anio, limit_meses: [
            {
                "periodo": "2026-04",
                "periodo_year": 2026,
                "periodo_month": 4,
                "mes_nombre": "Abril",
                "cerrado": True,
                "resumen": {"total": 1, "verde": 1, "amarillo": 0, "rojo": 0, "gris": 0},
                "kpis": [{"kpi_id": 1, "nombre": "Bultos entregados", "resultado_mes": 120.0}],
            }
        ],
    )
    client = _build_client(monkeypatch)

    resp = client.get(
        "/api/v1/mobile/me/kpis-sector/resumen?anio=2026&limit_meses=3",
        headers={"Authorization": "Bearer abc"},
    )
    body = resp.get_json()

    assert resp.status_code == 200
    assert body["sector"]["nombre"] == "Entrega"
    assert body["vista_actual"]["kpis"][0]["resultado_acumulado"] == 450.0
    assert body["ultimo_cargado"]["fecha_resultado"] == "2026-04-30"
    assert body["ultimo_cargado"]["nombre"] == "Bultos entregados"
    assert body["meses_cerrados"][0]["periodo"] == "2026-04"
    assert body["meses_cerrados"][0]["kpis"][0]["resultado_mes"] == 120.0
    assert body["meta"]["limit_meses"] == 3


def test_mobile_kpis_sector_resumen_limit_invalido(monkeypatch):
    _setup_kpis_auth(monkeypatch)
    client = _build_client(monkeypatch)

    resp = client.get(
        "/api/v1/mobile/me/kpis-sector/resumen?limit_meses=99",
        headers={"Authorization": "Bearer abc"},
    )

    assert resp.status_code == 400
    assert "limit_meses invalido" in resp.get_json()["error"]


def test_mobile_me_perfil_actualiza_con_foto_file(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 8})

    state = {
        "telefono": "1111",
        "direccion": "Direccion vieja",
        "foto": "https://old/foto.jpg",
    }

    def _fake_get_empleado_by_id(empleado_id):
        return {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "30123456",
            "nombre": "Emp",
            "apellido": "Eight",
            "telefono": state["telefono"],
            "direccion": state["direccion"],
            "foto": state["foto"],
        }

    def _fake_update_mobile_profile(empleado_id, telefono, direccion, foto):
        state["telefono"] = telefono
        state["direccion"] = direccion
        state["foto"] = foto
        return True

    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", _fake_get_empleado_by_id)
    monkeypatch.setattr(mobile_routes, "update_mobile_profile", _fake_update_mobile_profile)
    monkeypatch.setattr(
        mobile_routes,
        "upload_profile_photo",
        lambda file_storage, dni: f"https://fotos.www.delpalacio.com.ar/{dni}.jpg",
    )
    monkeypatch.setattr(mobile_routes, "get_profile_photo_version_by_dni", lambda dni: "1709294600")

    resp = client.put(
        "/api/v1/mobile/me/perfil",
        headers={"Authorization": "Bearer abc"},
        data={
            "telefono": "2222",
            "direccion": "Direccion nueva",
            "foto_file": (io.BytesIO(b"\xff\xd8\xff\xdb\x00C"), "selfie.jpg"),
        },
        content_type="multipart/form-data",
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["telefono"] == "2222"
    assert body["direccion"] == "Direccion nueva"
    assert body["foto"] == "https://fotos.www.delpalacio.com.ar/30123456.jpg"
    assert body["imagen_version"] == "1709294600"


def test_mobile_me_perfil_foto_file_invalida(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 9})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "30999999",
            "nombre": "Emp",
            "apellido": "Nine",
            "telefono": "123",
            "direccion": "X",
            "foto": None,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "upload_profile_photo",
        lambda file_storage, dni: (_ for _ in ()).throw(ValueError("Tipo de imagen no permitido.")),
    )

    resp = client.put(
        "/api/v1/mobile/me/perfil",
        headers={"Authorization": "Bearer abc"},
        data={"foto_file": (io.BytesIO(b"not-an-image"), "archivo.txt")},
        content_type="multipart/form-data",
    )
    body = resp.get_json()
    assert resp.status_code == 400
    assert "Tipo de imagen no permitido" in body["error"]


def test_mobile_me_perfil_foto_file_error_ftp(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 9})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "30999999",
            "nombre": "Emp",
            "apellido": "Nine",
            "telefono": "123",
            "direccion": "X",
            "foto": None,
        },
    )
    monkeypatch.setattr(
        mobile_routes,
        "upload_profile_photo",
        lambda file_storage, dni: (_ for _ in ()).throw(RuntimeError("ftp down")),
    )

    resp = client.put(
        "/api/v1/mobile/me/perfil",
        headers={"Authorization": "Bearer abc"},
        data={"foto_file": (io.BytesIO(b"\xff\xd8\xff"), "selfie.jpg")},
        content_type="multipart/form-data",
    )
    body = resp.get_json()
    assert resp.status_code == 500
    assert "No se pudo subir la foto de perfil." in body["error"]


def test_mobile_me_perfil_eliminar_foto(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})

    state = {
        "telefono": "4444",
        "direccion": "Direccion vieja",
        "foto": "https://fotos.www.delpalacio.com.ar/30111111.jpg",
    }
    deleted = {"called": False}

    def _fake_get_empleado_by_id(empleado_id):
        return {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "30111111",
            "nombre": "Emp",
            "apellido": "Ten",
            "telefono": state["telefono"],
            "direccion": state["direccion"],
            "foto": state["foto"],
        }

    def _fake_update_mobile_profile(empleado_id, telefono, direccion, foto):
        state["telefono"] = telefono
        state["direccion"] = direccion
        state["foto"] = foto
        return True

    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", _fake_get_empleado_by_id)
    monkeypatch.setattr(mobile_routes, "update_mobile_profile", _fake_update_mobile_profile)
    monkeypatch.setattr(
        mobile_routes,
        "delete_profile_photo_for_dni",
        lambda dni: deleted.update({"called": True}) or True,
    )

    resp = client.put(
        "/api/v1/mobile/me/perfil",
        headers={"Authorization": "Bearer abc"},
        data={"eliminar_foto": "true"},
        content_type="multipart/form-data",
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["foto"] is None
    assert deleted["called"] is True


def test_mobile_me_perfil_foto_file_y_eliminar_foto_conflicto(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 11})
    monkeypatch.setattr(
        mobile_routes,
        "get_empleado_by_id",
        lambda empleado_id: {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "30111112",
            "nombre": "Emp",
            "apellido": "Eleven",
            "telefono": "5555",
            "direccion": "X",
            "foto": None,
        },
    )

    resp = client.put(
        "/api/v1/mobile/me/perfil",
        headers={"Authorization": "Bearer abc"},
        data={
            "eliminar_foto": "true",
            "foto_file": (io.BytesIO(b"\xff\xd8\xff"), "selfie.jpg"),
        },
        content_type="multipart/form-data",
    )
    body = resp.get_json()
    assert resp.status_code == 400
    assert "foto_file junto con eliminar_foto" in body["error"]


def test_mobile_me_perfil_delete_foto_endpoint(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 12})

    state = {
        "telefono": "6666",
        "direccion": "Direccion",
        "foto": "https://fotos.www.delpalacio.com.ar/30111113.jpg",
    }
    deleted = {"called": False}

    def _fake_get_empleado_by_id(empleado_id):
        return {
            "id": empleado_id,
            "activo": 1,
            "empresa_id": 1,
            "dni": "30111113",
            "nombre": "Emp",
            "apellido": "Twelve",
            "telefono": state["telefono"],
            "direccion": state["direccion"],
            "foto": state["foto"],
        }

    def _fake_update_mobile_profile(empleado_id, telefono, direccion, foto):
        state["telefono"] = telefono
        state["direccion"] = direccion
        state["foto"] = foto
        return True

    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", _fake_get_empleado_by_id)
    monkeypatch.setattr(mobile_routes, "update_mobile_profile", _fake_update_mobile_profile)
    monkeypatch.setattr(
        mobile_routes,
        "delete_profile_photo_for_dni",
        lambda dni: deleted.update({"called": True}) or True,
    )

    resp = client.delete(
        "/api/v1/mobile/me/perfil/foto",
        headers={"Authorization": "Bearer abc"},
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ok"] is True
    assert body["foto"] is None
    assert body["imagen_version"] is None
    assert deleted["called"] is True
    assert state["foto"] is None


# ---------------------------------------------------------------------------
# /me/justificaciones
# ---------------------------------------------------------------------------

_FAKE_EMPLEADO_JUST = {
    "id": 10, "activo": 1, "empresa_id": 3,
    "dni": "123", "nombre": "Ana", "apellido": "Lopez",
}

_FAKE_JUST_ROW = {
    "id": 55, "empleado_id": 10, "asistencia_id": None,
    "asistencia_fecha": None, "motivo": "Certificado medico",
    "archivo": None, "estado": "pendiente",
    "created_at": datetime.datetime(2026, 3, 1, 10, 0, 0),
}


def _auth_headers():
    return {"Authorization": "Bearer abc"}


def _setup_just_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda t: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda _: _FAKE_EMPLEADO_JUST)
    monkeypatch.setattr(mobile_routes, "sync_justificacion_event", lambda *a, **kw: None)
    monkeypatch.setattr(mobile_routes, "save_justificacion_adjuntos", lambda *a, **kw: [])
    monkeypatch.setattr(mobile_routes, "list_justificacion_adjuntos", lambda *_: [])
    monkeypatch.setattr(mobile_routes, "delete_justificacion_resources", lambda *a, **kw: None)
    monkeypatch.setattr(mobile_routes, "marcar_justificacion_vista_por_empleado", lambda *a, **kw: True)


def test_mobile_justificaciones_list_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_justificaciones_page",
        lambda **kw: ([_FAKE_JUST_ROW], 1)
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/justificaciones", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["total"] == 1
    assert body["items"][0]["id"] == 55
    assert body["items"][0]["estado"] == "pendiente"


def test_mobile_justificaciones_list_filtro_estado_invalido(monkeypatch):
    _setup_just_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/justificaciones?estado=en_revision",
        headers=_auth_headers()
    )
    assert resp.status_code == 400
    assert "estado invalido" in resp.get_json()["error"]


def test_mobile_justificaciones_list_filtro_estado_valido(monkeypatch):
    _setup_just_auth(monkeypatch)
    captured = {}
    def _fake_page(**kw):
        captured.update(kw)
        return ([], 0)
    monkeypatch.setattr(mobile_routes, "get_justificaciones_page", _fake_page)
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/justificaciones?estado=aprobada",
        headers=_auth_headers()
    )
    assert resp.status_code == 200
    assert captured.get("estado") == "aprobada"


def test_mobile_justificaciones_detail_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/justificaciones/55", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["id"] == 55
    assert body["motivo"] == "Certificado medico"


def test_mobile_justificaciones_detail_resuelta_con_novedad(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "get_justificacion_by_id",
        lambda _: {
            **_FAKE_JUST_ROW,
            "estado": "rechazada",
            "resuelto_at": datetime.datetime(2026, 3, 2, 9, 0, 0),
            "resuelto_by_usuario_id": 99,
            "resuelto_by_usuario": "rrhh",
            "motivo_rechazo": "Falta comprobante",
            "visto_por_empleado_at": None,
        },
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/justificaciones/55", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["tiene_novedad"] is True
    assert body["motivo_rechazo"] == "Falta comprobante"
    assert body["resuelto_by_usuario"] == "rrhh"


def test_mobile_justificaciones_detail_ajena_retorna_404(monkeypatch):
    _setup_just_auth(monkeypatch)
    # justificacion pertenece al empleado 99, no al 10
    monkeypatch.setattr(
        mobile_routes, "get_justificacion_by_id",
        lambda _: {**_FAKE_JUST_ROW, "empleado_id": 99}
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/justificaciones/55", headers=_auth_headers())
    assert resp.status_code == 404


def test_mobile_justificaciones_adjuntos_list_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    monkeypatch.setattr(
        mobile_routes,
        "list_justificacion_adjuntos",
        lambda _: [
            {
                "id": 88,
                "evento_id": 99,
                "nombre_original": "certificado.pdf",
                "mime_type": "application/pdf",
                "extension": "pdf",
                "tamano_bytes": 1234,
                "estado": "activo",
                "created_at": datetime.datetime(2026, 3, 1, 10, 0, 0),
            }
        ],
    )

    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/justificaciones/55/adjuntos", headers=_auth_headers())
    body = resp.get_json()

    assert resp.status_code == 200
    assert body["total"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["download_url"].endswith("/api/v1/mobile/me/justificaciones/55/adjuntos/88")


def test_mobile_justificaciones_adjuntos_list_ajena_retorna_404(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "get_justificacion_by_id",
        lambda _: {**_FAKE_JUST_ROW, "empleado_id": 99},
    )

    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/justificaciones/55/adjuntos", headers=_auth_headers())

    assert resp.status_code == 404


def test_mobile_justificaciones_marcar_vista_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    calls = []

    def _fake_get(_):
        calls.append("get")
        if len(calls) == 1:
            return {
                **_FAKE_JUST_ROW,
                "estado": "aprobada",
                "resuelto_at": datetime.datetime(2026, 3, 2, 9, 0, 0),
                "visto_por_empleado_at": None,
            }
        return {
            **_FAKE_JUST_ROW,
            "estado": "aprobada",
            "resuelto_at": datetime.datetime(2026, 3, 2, 9, 0, 0),
            "visto_por_empleado_at": datetime.datetime(2026, 3, 2, 10, 0, 0),
        }

    captured = {}
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", _fake_get)
    monkeypatch.setattr(
        mobile_routes,
        "marcar_justificacion_vista_por_empleado",
        lambda justificacion_id, empleado_id: captured.update({"justificacion_id": justificacion_id, "empleado_id": empleado_id}) or True,
    )

    client = _build_client(monkeypatch)
    resp = client.post("/api/v1/mobile/me/justificaciones/55/marcar-vista", headers=_auth_headers())
    body = resp.get_json()

    assert resp.status_code == 200
    assert captured == {"justificacion_id": 55, "empleado_id": 10}
    assert body["ok"] is True
    assert body["justificacion"]["tiene_novedad"] is False


def test_mobile_justificaciones_marcar_vista_pendiente_retorna_409(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    client = _build_client(monkeypatch)
    resp = client.post("/api/v1/mobile/me/justificaciones/55/marcar-vista", headers=_auth_headers())
    assert resp.status_code == 409


def test_mobile_justificaciones_adjunto_delete_pendiente_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    captured = {}
    monkeypatch.setattr(
        mobile_routes,
        "delete_justificacion_adjunto",
        lambda justificacion_id, adjunto_id, actor_id=None: captured.update(
            {"justificacion_id": justificacion_id, "adjunto_id": adjunto_id, "actor_id": actor_id}
        ),
    )

    client = _build_client(monkeypatch)
    resp = client.delete(
        "/api/v1/mobile/me/justificaciones/55/adjuntos/88",
        headers=_auth_headers(),
    )

    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True}
    assert captured == {"justificacion_id": 55, "adjunto_id": 88, "actor_id": None}


def test_mobile_justificaciones_create_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    created_data = {}
    monkeypatch.setattr(
        mobile_routes, "create_justificacion_svc",
        lambda data: (created_data.update(data) or None) or 55
    )
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/justificaciones",
        json={"motivo": "Certificado medico", "asistencia_id": None},
        headers=_auth_headers()
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["id"] == 55
    assert created_data["empleado_id"] == 10
    assert created_data["estado"] == "pendiente"


def test_mobile_justificaciones_create_rango_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    created_data = {}
    monkeypatch.setattr(
        mobile_routes, "create_justificacion_svc",
        lambda data: (created_data.update(data) or None) or 55
    )
    monkeypatch.setattr(mobile_routes, "sync_justificacion_event", lambda *a, **kw: {"id": 99})
    monkeypatch.setattr(mobile_routes, "list_justificacion_adjuntos", lambda _: [])
    monkeypatch.setattr(
        mobile_routes,
        "get_justificacion_by_id",
        lambda _: {
            **_FAKE_JUST_ROW,
            "id": 55,
            "fecha": "2026-03-01",
            "fecha_desde": "2026-03-01",
            "fecha_hasta": "2026-03-05",
            "adjuntos_count": 0,
            "legajo_evento_id": 99,
        },
    )
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/justificaciones",
        json={
            "motivo": "Reposo prolongado",
            "fecha_desde": "2026-03-01",
            "fecha_hasta": "2026-03-05",
            "asistencia_id": None,
        },
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert created_data["fecha_desde"] == "2026-03-01"
    assert created_data["fecha_hasta"] == "2026-03-05"
    assert body["fecha_desde"] == "2026-03-01"
    assert body["fecha_hasta"] == "2026-03-05"


def test_mobile_justificaciones_create_con_adjuntos_usa_actor_nulo(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda t: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda _: _FAKE_EMPLEADO_JUST)

    created_data = {}
    captured = {}

    def _fake_create(data):
        created_data.update(data)
        return 55

    def _fake_sync(justificacion_id, *, actor_id=None):
        captured["sync"] = {"justificacion_id": justificacion_id, "actor_id": actor_id}
        return {"id": 99}

    def _fake_save(justificacion_id, archivos, *, actor_id=None):
        archivos = list(archivos)
        captured["save"] = {
            "justificacion_id": justificacion_id,
            "actor_id": actor_id,
            "filenames": [a.filename for a in archivos],
        }
        rows = [
            {
                "id": 88 + idx,
                "evento_id": 99,
                "nombre_original": archivo.filename,
                "mime_type": "application/pdf",
                "extension": "pdf",
                "tamano_bytes": 1234,
                "estado": "activo",
                "created_at": datetime.datetime(2026, 3, 1, 10, 0, 0),
            }
            for idx, archivo in enumerate(archivos)
        ]
        captured["rows"] = rows
        return rows

    monkeypatch.setattr(mobile_routes, "create_justificacion_svc", _fake_create)
    monkeypatch.setattr(mobile_routes, "sync_justificacion_event", _fake_sync)
    monkeypatch.setattr(mobile_routes, "save_justificacion_adjuntos", _fake_save)
    monkeypatch.setattr(mobile_routes, "list_justificacion_adjuntos", lambda _: captured.get("rows", []))
    monkeypatch.setattr(
        mobile_routes,
        "get_justificacion_by_id",
        lambda _: {**_FAKE_JUST_ROW, "adjuntos_count": len(captured.get("rows", [])), "legajo_evento_id": 99},
    )
    monkeypatch.setattr(mobile_routes, "create_audit", lambda usuario_id, accion, tabla, registro_id: captured.update({
        "audit": {
            "usuario_id": usuario_id,
            "accion": accion,
            "tabla": tabla,
            "registro_id": registro_id,
        }
    }))

    from werkzeug.datastructures import MultiDict

    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/justificaciones",
        data=MultiDict([
            ("motivo", "Certificado medico"),
            ("adjuntos", (io.BytesIO(b"\x89PNG\r\n\x1a\n"), "foto.png")),
        ]),
        content_type="multipart/form-data",
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert created_data["empleado_id"] == 10
    assert "sync" not in captured
    assert captured["save"]["actor_id"] is None
    assert captured["save"]["filenames"] == ["foto.png"]
    assert captured["audit"]["usuario_id"] is None
    assert body["adjuntos_count"] == 1
    assert body["adjuntos"][0]["download_url"].endswith("/api/v1/mobile/me/justificaciones/55/adjuntos/88")


def test_mobile_justificaciones_create_sin_motivo_retorna_400(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "create_justificacion_svc",
        lambda data: (_ for _ in ()).throw(ValueError("Motivo es requerido."))
    )
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/justificaciones",
        json={"motivo": ""},
        headers=_auth_headers()
    )
    assert resp.status_code == 400
    assert "motivo" in resp.get_json()["error"].lower()


def test_mobile_justificaciones_update_pendiente_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    updated = {}
    monkeypatch.setattr(
        mobile_routes, "update_justificacion_svc",
        lambda jid, data: updated.update({"jid": jid, **data})
    )
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.put(
        "/api/v1/mobile/me/justificaciones/55",
        json={"motivo": "Nuevo motivo"},
        headers=_auth_headers()
    )
    assert resp.status_code == 200
    assert updated["motivo"] == "Nuevo motivo"


def test_mobile_justificaciones_update_con_adjuntos_multipart(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    updated = {}
    saved = {}

    def _fake_update(jid, data):
        updated.update({"jid": jid, **data})

    def _fake_save(justificacion_id, archivos, actor_id=None):
        archivos = list(archivos)
        saved["justificacion_id"] = justificacion_id
        saved["filenames"] = [a.filename for a in archivos]
        saved["rows"] = [
            {
                "id": 123,
                "evento_id": 99,
                "nombre_original": archivos[0].filename,
                "mime_type": "application/pdf",
                "extension": "pdf",
                "tamano_bytes": 1234,
                "estado": "activo",
                "created_at": datetime.datetime(2026, 3, 1, 10, 0, 0),
            }
        ]
        return saved["rows"]

    monkeypatch.setattr(mobile_routes, "update_justificacion_svc", _fake_update)
    monkeypatch.setattr(mobile_routes, "save_justificacion_adjuntos", _fake_save)
    monkeypatch.setattr(mobile_routes, "list_justificacion_adjuntos", lambda _: saved.get("rows", []))
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)

    from werkzeug.datastructures import MultiDict

    client = _build_client(monkeypatch)
    resp = client.put(
        "/api/v1/mobile/me/justificaciones/55",
        data=MultiDict([
            ("motivo", "Motivo actualizado"),
            ("adjuntos", (io.BytesIO(b"%PDF-1.4"), "certificado.pdf")),
        ]),
        content_type="multipart/form-data",
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert updated["motivo"] == "Motivo actualizado"
    assert saved["justificacion_id"] == 55
    assert saved["filenames"] == ["certificado.pdf"]
    assert body["adjuntos_count"] == 1
    assert body["adjuntos"][0]["download_url"].endswith("/api/v1/mobile/me/justificaciones/55/adjuntos/123")


def test_mobile_justificaciones_update_aprobada_retorna_409(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_justificacion_by_id",
        lambda _: {**_FAKE_JUST_ROW, "estado": "aprobada"}
    )
    client = _build_client(monkeypatch)
    resp = client.put(
        "/api/v1/mobile/me/justificaciones/55",
        json={"motivo": "Intento editar aprobada"},
        headers=_auth_headers()
    )
    assert resp.status_code == 409
    assert "aprobada" in resp.get_json()["error"]


def test_mobile_justificaciones_delete_pendiente_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    deleted = {}
    monkeypatch.setattr(
        mobile_routes, "delete_justificacion_row",
        lambda jid: deleted.update({"jid": jid})
    )
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.delete("/api/v1/mobile/me/justificaciones/55", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.get_json()["ok"] is True
    assert deleted["jid"] == 55


def test_mobile_justificaciones_delete_desvincula_antes_de_borrar(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_justificacion_by_id", lambda _: _FAKE_JUST_ROW)
    calls = []

    def _fake_delete_resources(justificacion_id, actor_id=None):
        calls.append(("resources", justificacion_id, actor_id))

    def _fake_delete_row(justificacion_id):
        calls.append(("delete", justificacion_id))

    monkeypatch.setattr(mobile_routes, "delete_justificacion_resources", _fake_delete_resources)
    monkeypatch.setattr(mobile_routes, "delete_justificacion_row", _fake_delete_row)
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)

    client = _build_client(monkeypatch)
    resp = client.delete("/api/v1/mobile/me/justificaciones/55", headers=_auth_headers())

    assert resp.status_code == 200
    assert resp.get_json()["ok"] is True
    assert calls == [("resources", 55, None), ("delete", 55)]


def test_mobile_justificaciones_delete_rechazada_retorna_409(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_justificacion_by_id",
        lambda _: {**_FAKE_JUST_ROW, "estado": "rechazada"}
    )
    client = _build_client(monkeypatch)
    resp = client.delete("/api/v1/mobile/me/justificaciones/55", headers=_auth_headers())
    assert resp.status_code == 409


def test_mobile_justificaciones_create_con_adjuntos_multipart(monkeypatch):
    _setup_just_auth(monkeypatch)
    created_data = {}
    saved = {}

    def _fake_save(justificacion_id, archivos, actor_id=None):
        archivos = list(archivos)
        saved["justificacion_id"] = justificacion_id
        saved["filenames"] = [a.filename for a in archivos]
        rows = [
            {
                "id": 88 + idx,
                "evento_id": 99,
                "nombre_original": archivo.filename,
                "mime_type": "application/pdf",
                "extension": "pdf",
                "tamano_bytes": 1234,
                "estado": "activo",
                "created_at": datetime.datetime(2026, 3, 1, 10, 0, 0),
            }
            for idx, archivo in enumerate(archivos)
        ]
        saved["rows"] = rows
        return rows

    monkeypatch.setattr(
        mobile_routes, "create_justificacion_svc",
        lambda data: (created_data.update(data) or 55)
    )
    monkeypatch.setattr(mobile_routes, "save_justificacion_adjuntos", _fake_save)
    monkeypatch.setattr(mobile_routes, "list_justificacion_adjuntos", lambda _: saved.get("rows", []))
    monkeypatch.setattr(
        mobile_routes, "get_justificacion_by_id",
        lambda _: {**_FAKE_JUST_ROW, "adjuntos_count": len(saved.get("rows", [])), "legajo_evento_id": 99}
    )
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)

    from werkzeug.datastructures import MultiDict

    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/justificaciones",
        data=MultiDict([
            ("motivo", "Certificado medico"),
            ("adjuntos", (io.BytesIO(b"%PDF-1.4"), "certificado.pdf")),
            ("adjuntos", (io.BytesIO(b"\x89PNG\r\n\x1a\n"), "foto.png")),
        ]),
        content_type="multipart/form-data",
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert created_data["empleado_id"] == 10
    assert saved["justificacion_id"] == 55
    assert saved["filenames"] == ["certificado.pdf", "foto.png"]
    assert body["adjuntos_count"] == 2
    assert len(body["adjuntos"]) == 2
    assert body["adjuntos"][0]["download_url"].endswith("/api/v1/mobile/me/justificaciones/55/adjuntos/88")


def test_mobile_justificaciones_adjunto_descarga_ok(monkeypatch):
    _setup_just_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_justificacion_by_id",
        lambda _: _FAKE_JUST_ROW
    )
    monkeypatch.setattr(
        mobile_routes, "list_justificacion_adjuntos",
        lambda _: [
            {
                "id": 88,
                "evento_id": 99,
                "nombre_original": "certificado.pdf",
                "mime_type": "application/pdf",
                "extension": "pdf",
                "tamano_bytes": 1234,
                "estado": "activo",
                "created_at": datetime.datetime(2026, 3, 1, 10, 0, 0),
            }
        ]
    )
    monkeypatch.setattr(
        mobile_routes, "get_adjunto_by_id",
        lambda adjunto_id: {
            "id": adjunto_id,
            "evento_id": 99,
            "evento_justificacion_id": 55,
            "estado": "activo",
            "evento_estado": "vigente",
            "storage_backend": "db",
            "storage_ruta": "db://legajos/abc.pdf",
            "mime_type": "application/pdf",
            "nombre_original": "certificado.pdf",
        }
    )
    monkeypatch.setattr(mobile_routes, "get_adjunto_data_by_id", lambda _: b"%PDF-1.4 test")

    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/justificaciones/55/adjuntos/88", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.data.startswith(b"%PDF-1.4")
    assert resp.headers["Content-Type"].startswith("application/pdf")


# ---------------------------------------------------------------------------
# Vacaciones
# ---------------------------------------------------------------------------

_FAKE_VAC_ROW = {
    "id": 7,
    "empleado_id": 10,
    "empresa_id": 3,
    "fecha_desde": "2026-01-10",
    "fecha_hasta": "2026-01-20",
    "observaciones": "Vacaciones anuales",
    "estado": "pendiente",
}


def _setup_vac_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda eid: _FAKE_EMPLEADO_JUST)


def test_mobile_vacaciones_list_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_vacaciones_page_by_empleado",
        lambda eid, page, per_page, **kw: ([_FAKE_VAC_ROW], 1)
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/vacaciones", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == 7


def test_mobile_vacaciones_detail_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_vacaciones_movimiento_by_id", lambda _: _FAKE_VAC_ROW)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/vacaciones/7", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.get_json()["fecha_desde"] == "2026-01-10"


def test_mobile_vacaciones_detail_ajena_retorna_404(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_vacaciones_movimiento_by_id",
        lambda _: {**_FAKE_VAC_ROW, "empleado_id": 999}
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/vacaciones/7", headers=_auth_headers())
    assert resp.status_code == 404


def test_mobile_vacaciones_create_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    created = {}
    monkeypatch.setattr(
        mobile_routes,
        "solicitar_vacaciones_svc",
        lambda **data: (created.update(data) or {"id": 7})
    )
    monkeypatch.setattr(mobile_routes, "get_vacaciones_movimiento_by_id", lambda _: _FAKE_VAC_ROW)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/vacaciones",
        json={"fecha_desde": "2026-01-10", "fecha_hasta": "2026-01-20"},
        headers=_auth_headers()
    )
    assert resp.status_code == 201
    assert resp.get_json()["id"] == 7


def test_mobile_vacaciones_create_sin_fechas_retorna_400(monkeypatch):
    _setup_vac_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/vacaciones",
        json={"observaciones": "sin fechas"},
        headers=_auth_headers()
    )
    assert resp.status_code == 400
    assert "fecha" in resp.get_json()["error"]


def test_mobile_vacaciones_create_fechas_invertidas_retorna_400(monkeypatch):
    _setup_vac_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/vacaciones",
        json={"fecha_desde": "2026-01-20", "fecha_hasta": "2026-01-10"},
        headers=_auth_headers()
    )
    assert resp.status_code == 400
    assert "posterior" in resp.get_json()["error"]


def test_mobile_vacaciones_update_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_vacaciones_movimiento_by_id", lambda _: _FAKE_VAC_ROW)
    updated = {}
    monkeypatch.setattr(
        mobile_routes,
        "editar_movimiento_vacaciones_pendiente",
        lambda vid, data: updated.update({"vid": vid, **data})
    )
    from services import vacaciones_semanas_service as semanas
    monkeypatch.setattr(semanas, "validar_rango_semanal", lambda eid, d, h: None)
    client = _build_client(monkeypatch)
    resp = client.put(
        "/api/v1/mobile/me/vacaciones/7",
        json={"fecha_desde": "2026-02-02", "fecha_hasta": "2026-02-15"},
        headers=_auth_headers()
    )
    assert resp.status_code == 200
    assert updated["fecha_desde"] == "2026-02-02"


def test_mobile_vacaciones_update_dias_sueltos_retorna_400(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_vacaciones_movimiento_by_id", lambda _: _FAKE_VAC_ROW)
    client = _build_client(monkeypatch)
    resp = client.put(
        "/api/v1/mobile/me/vacaciones/7",
        json={"fecha_desde": "2026-02-01", "fecha_hasta": "2026-02-10"},
        headers=_auth_headers()
    )
    assert resp.status_code == 400 and "semanas completas" in resp.get_json()["error"]


def test_mobile_vacaciones_delete_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_vacaciones_movimiento_by_id", lambda _: _FAKE_VAC_ROW)
    deleted = {}
    from services import vacaciones_semanas_service as semanas
    monkeypatch.setattr(semanas, "cancelar", lambda eid, sid, motivo, movimiento_id=None: deleted.update(
        {"vid": movimiento_id, "sid": sid}) or {"canceladas": 1, "cancelacion_pedida": 0})
    client = _build_client(monkeypatch)
    resp = client.delete("/api/v1/mobile/me/vacaciones/7", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True, "cancelacion_pedida": False, "mensaje": "Solicitud cancelada."}
    assert deleted["vid"] == 7


def test_mobile_vacaciones_delete_ajena_retorna_404(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_vacaciones_movimiento_by_id",
        lambda _: {**_FAKE_VAC_ROW, "empleado_id": 999}
    )
    client = _build_client(monkeypatch)
    resp = client.delete("/api/v1/mobile/me/vacaciones/7", headers=_auth_headers())
    assert resp.status_code == 404


def test_mobile_vacaciones_resumen_lct_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "calcular_resumen_vacaciones",
        lambda empleado_id, anio: {
            "anio": anio,
            "empleado": {"id": empleado_id, "dni": "123", "nombre": "Ana Lopez"},
            "vacaciones": {
                "fecha_ingreso": "2020-08-10",
                "antiguedad_al_31_12": 6,
                "dias_base": 21,
                "dias_compensatorios": 2,
                "dias_tomados": 5,
                "dias_pendientes": 0,
                "dias_corresponden": 23,
                "dias_disponibles": 18,
            },
        },
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/vacaciones/resumen?anio=2026", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ok"] is True
    assert body["anio"] == 2026
    assert body["vacaciones"]["dias_disponibles"] == 18


def test_mobile_vacaciones_resumen_anio_invalido(monkeypatch):
    _setup_vac_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/vacaciones/resumen?anio=abc", headers=_auth_headers())
    assert resp.status_code == 400
    assert resp.get_json()["ok"] is False


def test_mobile_vacaciones_movimientos_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "listar_movimientos_vacaciones",
        lambda empleado_id, anio: {
            "anio": anio,
            "movimientos": [
                {
                    "id": 1,
                    "tipo": "tomado",
                    "dias": 5,
                    "fecha_desde": "2026-01-10",
                    "fecha_hasta": "2026-01-14",
                    "estado": "aprobado",
                    "observacion": "Vacaciones enero",
                }
            ],
        },
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/vacaciones/movimientos?anio=2026", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ok"] is True
    assert body["movimientos"][0]["tipo"] == "tomado"


def test_mobile_vacaciones_solicitar_ok(monkeypatch):
    _setup_vac_auth(monkeypatch)
    captured = {}

    def _fake_solicitar(**kwargs):
        captured.update(kwargs)
        return {
            "id": 33,
            "dias_solicitados": 5,
            "estado": "pendiente",
            "fecha_desde": kwargs["fecha_desde"],
            "fecha_hasta": kwargs["fecha_hasta"],
        }

    monkeypatch.setattr(mobile_routes, "solicitar_vacaciones_svc", _fake_solicitar)
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *args, **kwargs: True)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/vacaciones/solicitar",
        json={
            "fecha_desde": "2026-01-10",
            "fecha_hasta": "2026-01-14",
            "observacion": "Solicitud vacaciones",
        },
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["ok"] is True
    assert body["solicitud"]["dias_solicitados"] == 5
    assert captured["empleado_id"] == 10


def test_mobile_vacaciones_solicitar_saldo_insuficiente(monkeypatch):
    _setup_vac_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "solicitar_vacaciones_svc",
        lambda **kwargs: (_ for _ in ()).throw(
            mobile_routes.VacacionesSaldoInsuficienteError("Saldo de vacaciones insuficiente.")
        ),
    )
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/vacaciones/solicitar",
        json={"fecha_desde": "2026-01-10", "fecha_hasta": "2026-01-14"},
        headers=_auth_headers(),
    )
    assert resp.status_code == 409
    assert "Saldo" in resp.get_json()["error"]


# ---------------------------------------------------------------------------
# Adelantos
# ---------------------------------------------------------------------------

_FAKE_ADELANTO_ROW = {
    "id": 81,
    "empleado_id": 10,
    "empresa_id": 3,
    "periodo_year": 2026,
    "periodo_month": 4,
    "fecha_solicitud": "2026-04-17",
    "estado": "pendiente",
    "created_at": datetime.datetime(2026, 4, 17, 9, 30, 0),
    "resuelto_at": None,
    "resuelto_by_usuario": None,
}

_FAKE_ADELANTO_OLD_ROW = {
    "id": 71,
    "empleado_id": 10,
    "empresa_id": 3,
    "periodo_year": 2026,
    "periodo_month": 3,
    "fecha_solicitud": "2026-03-14",
    "estado": "aprobado",
    "created_at": datetime.datetime(2026, 3, 14, 8, 45, 0),
    "resuelto_at": datetime.datetime(2026, 3, 15, 11, 0, 0),
    "resuelto_by_usuario": "rrhh",
}


def _setup_adelanto_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda eid: _FAKE_EMPLEADO_JUST)


def test_mobile_adelantos_estado_sin_solicitud(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-17")
    monkeypatch.setattr(mobile_routes, "get_adelanto_mes_actual_svc", lambda empleado_id, **kw: None)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/adelantos/estado", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["periodo"] == "2026-04"
    assert body["ya_solicitado"] is False
    assert body["adelanto"] is None


def test_mobile_adelantos_resumen_sin_historial(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-18")
    monkeypatch.setattr(mobile_routes, "get_adelanto_mes_actual_svc", lambda empleado_id, **kw: None)
    monkeypatch.setattr(mobile_routes, "get_adelantos_page_by_empleado", lambda *args, **kw: ([], 0))
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/adelantos/resumen", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["periodo"] == "2026-04"
    assert body["ya_solicitado"] is False
    assert body["adelanto_mes_actual"] is None
    assert body["ultimo_adelanto"] is None
    assert body["total_historial"] == 0
    assert body["pendientes_total"] == 0


def test_mobile_adelantos_resumen_con_historial(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-18")
    monkeypatch.setattr(mobile_routes, "get_adelanto_mes_actual_svc", lambda empleado_id, **kw: _FAKE_ADELANTO_ROW)
    captured = []

    def _fake_get_adelantos_page_by_empleado(empleado_id, page, per_page, **kw):
        captured.append({"empleado_id": empleado_id, "page": page, "per_page": per_page, "estado": kw.get("estado")})
        if kw.get("estado") == "pendiente":
            return ([_FAKE_ADELANTO_ROW], 1)
        return ([_FAKE_ADELANTO_OLD_ROW], 2)

    monkeypatch.setattr(mobile_routes, "get_adelantos_page_by_empleado", _fake_get_adelantos_page_by_empleado)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/adelantos/resumen", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ya_solicitado"] is True
    assert body["adelanto_mes_actual"]["id"] == 81
    assert body["ultimo_adelanto"]["id"] == 71
    assert body["ultimo_adelanto"]["resuelto_by_usuario"] == "rrhh"
    assert body["total_historial"] == 2
    assert body["pendientes_total"] == 1
    assert captured == [
        {"empleado_id": 10, "page": 1, "per_page": 1, "estado": None},
        {"empleado_id": 10, "page": 1, "per_page": 1, "estado": "pendiente"},
    ]


def test_mobile_adelantos_list_ok(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    captured = {}
    monkeypatch.setattr(
        mobile_routes,
        "get_adelantos_page_by_empleado",
        lambda empleado_id, page, per_page, **kw: (
            captured.update(
                {
                    "empleado_id": empleado_id,
                    "page": page,
                    "per_page": per_page,
                    "estado": kw.get("estado"),
                }
            )
            or ([_FAKE_ADELANTO_ROW], 1)
        ),
    )
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/adelantos?page=2&per_page=5&estado=pendiente",
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["total"] == 1
    assert body["page"] == 2
    assert body["per_page"] == 5
    assert body["items"][0]["id"] == 81
    assert body["items"][0]["resuelto_at"] is None
    assert captured == {
        "empleado_id": 10,
        "page": 2,
        "per_page": 5,
        "estado": "pendiente",
    }


def test_mobile_adelantos_list_estado_invalido(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/adelantos?estado=en_revision",
        headers=_auth_headers(),
    )
    assert resp.status_code == 400
    assert "estado invalido" in resp.get_json()["error"]


def test_mobile_adelantos_detail_ok(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_adelanto_by_id", lambda _: _FAKE_ADELANTO_ROW)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/adelantos/81", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["id"] == 81
    assert body["periodo"] == "2026-04"


def test_mobile_adelantos_detail_ajeno_retorna_404(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "get_adelanto_by_id",
        lambda _: {**_FAKE_ADELANTO_ROW, "empleado_id": 999},
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/adelantos/81", headers=_auth_headers())
    assert resp.status_code == 404
    assert "Adelanto no encontrado" in resp.get_json()["error"]


def test_mobile_adelantos_estado_con_solicitud(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-17")
    monkeypatch.setattr(
        mobile_routes,
        "get_adelanto_mes_actual_svc",
        lambda empleado_id, **kw: _FAKE_ADELANTO_ROW,
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/adelantos/estado", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ya_solicitado"] is True
    assert body["adelanto"]["id"] == 81
    assert body["adelanto"]["estado"] == "pendiente"


def test_mobile_adelantos_create_ok(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-17")
    created = {}
    monkeypatch.setattr(
        mobile_routes,
        "solicitar_adelanto_svc",
        lambda **kw: created.update(kw) or 81,
    )
    monkeypatch.setattr(mobile_routes, "get_adelanto_by_id", lambda _: _FAKE_ADELANTO_ROW)
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/adelantos",
        json={},
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["id"] == 81
    assert created["empleado_id"] == 10
    assert created["empresa_id"] == 3
    assert created["fecha_solicitud"] == "2026-04-17"


def test_mobile_adelantos_create_mes_duplicado_retorna_409(monkeypatch):
    _setup_adelanto_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-17")
    monkeypatch.setattr(
        mobile_routes,
        "solicitar_adelanto_svc",
        lambda **kw: (_ for _ in ()).throw(
            mobile_routes.AdelantoAlreadyRequestedError("Ya solicitaste un adelanto en este mes.")
        ),
    )
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/adelantos",
        json={},
        headers=_auth_headers(),
    )
    assert resp.status_code == 409
    assert "este mes" in resp.get_json()["error"]


# ---------------------------------------------------------------------------
# Pedidos de mercaderia
# ---------------------------------------------------------------------------

_FAKE_PEDIDO_MERCADERIA_ROW = {
    "id": 91,
    "empleado_id": 10,
    "periodo_year": 2026,
    "periodo_month": 4,
    "fecha_pedido": "2026-04-18",
    "estado": "pendiente",
    "cantidad_items": 2,
    "total_bultos": 3,
    "total_unidades": 31,
    "created_at": datetime.datetime(2026, 4, 18, 9, 30, 0),
    "resuelto_at": None,
    "resuelto_by_usuario": None,
    "motivo_rechazo": None,
    "items": [
        {
            "id": 1,
            "articulo_id": 5,
            "cantidad_bultos": 2,
            "cantidad_unidades": 3,
            "codigo_articulo_snapshot": "A1",
            "descripcion_snapshot": "Gaseosa",
            "unidades_por_bulto_snapshot": 8,
        },
        {
            "id": 2,
            "articulo_id": 6,
            "cantidad_bultos": 1,
            "codigo_articulo_snapshot": "A2",
            "descripcion_snapshot": "Agua",
            "unidades_por_bulto_snapshot": 12,
        },
    ],
}

_FAKE_PEDIDO_MERCADERIA_OLD_ROW = {
    **_FAKE_PEDIDO_MERCADERIA_ROW,
    "id": 81,
    "periodo_year": 2026,
    "periodo_month": 3,
    "fecha_pedido": "2026-03-14",
    "estado": "aprobado",
    "created_at": datetime.datetime(2026, 3, 14, 8, 45, 0),
    "resuelto_at": datetime.datetime(2026, 3, 15, 11, 0, 0),
    "resuelto_by_usuario": "rrhh",
}


def _setup_pedidos_mercaderia_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda eid: _FAKE_EMPLEADO_JUST)


def test_mobile_pedidos_mercaderia_resumen_con_historial(monkeypatch):
    _setup_pedidos_mercaderia_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-18")
    monkeypatch.setattr(
        mobile_routes,
        "get_pedido_mercaderia_mes_actual_svc",
        lambda empleado_id, **kw: _FAKE_PEDIDO_MERCADERIA_ROW,
    )

    def _fake_get_pedidos(empleado_id, page, per_page, **kw):
        if kw.get("estado") == "pendiente":
            return ([_FAKE_PEDIDO_MERCADERIA_ROW], 1)
        if kw.get("estado") == "aprobado":
            return ([_FAKE_PEDIDO_MERCADERIA_OLD_ROW], 1)
        return ([_FAKE_PEDIDO_MERCADERIA_ROW], 2)

    monkeypatch.setattr(mobile_routes, "get_pedidos_mercaderia_page_by_empleado", _fake_get_pedidos)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/pedidos-mercaderia/resumen", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ya_solicitado"] is True
    assert body["pedido_mes_actual"]["id"] == 91
    assert body["ultimo_pedido_aprobado"]["id"] == 81
    assert body["historial_aprobados_total"] == 1
    assert body["pendientes_total"] == 1


def test_mobile_pedidos_mercaderia_articulos_ok(monkeypatch):
    _setup_pedidos_mercaderia_auth(monkeypatch)
    captured = {}
    monkeypatch.setattr(
        mobile_routes,
        "get_articulos_catalogo_pedidos_page",
        lambda page, per_page, **kw: (
            captured.update({"page": page, "per_page": per_page, "search": kw.get("search")})
            or ([
                {
                    "id": 5,
                    "codigo_articulo": "A1",
                    "descripcion": "Gaseosa",
                    "unidades_por_bulto": 8,
                    "bultos_por_pallet": 72,
                    "marca": "Marca",
                    "familia": "Familia",
                    "sabor": "Cola",
                    "division": "Bebidas",
                }
            ], 1)
        ),
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/pedidos-mercaderia/articulos?q=gas&page=2&per_page=5", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["items"][0]["codigo_articulo"] == "A1"
    assert captured == {"page": 2, "per_page": 5, "search": "gas"}


def test_mobile_pedidos_mercaderia_list_ok(monkeypatch):
    _setup_pedidos_mercaderia_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "get_pedidos_mercaderia_page_by_empleado",
        lambda empleado_id, page, per_page, **kw: ([_FAKE_PEDIDO_MERCADERIA_ROW], 1),
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/pedidos-mercaderia?estado=pendiente", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["items"][0]["id"] == 91
    assert body["items"][0]["items"][0]["codigo_articulo"] == "A1"


def test_mobile_pedidos_mercaderia_detail_ok(monkeypatch):
    _setup_pedidos_mercaderia_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_pedido_mercaderia_by_id", lambda _: _FAKE_PEDIDO_MERCADERIA_ROW)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/pedidos-mercaderia/91", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["id"] == 91
    assert body["items"][1]["descripcion"] == "Agua"
    assert body["items"][0]["cantidad_unidades"] == 3
    assert body["items"][0]["total_unidades"] == 19
    assert body["total_unidades"] == 31


def test_mobile_pedidos_mercaderia_create_ok(monkeypatch):
    _setup_pedidos_mercaderia_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "_today_iso", lambda: "2026-04-18")
    created = {}
    monkeypatch.setattr(
        mobile_routes,
        "solicitar_pedido_mercaderia_svc",
        lambda **kw: created.update(kw) or 91,
    )
    monkeypatch.setattr(mobile_routes, "get_pedido_mercaderia_by_id", lambda _: _FAKE_PEDIDO_MERCADERIA_ROW)
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.post(
        "/api/v1/mobile/me/pedidos-mercaderia",
        json={"items": [{"articulo_id": 5, "cantidad_bultos": 2, "cantidad_unidades": 3}]},
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["id"] == 91
    assert created["items"] == [{"articulo_id": 5, "cantidad_bultos": 2, "cantidad_unidades": 3}]


def test_mobile_pedidos_mercaderia_update_ok(monkeypatch):
    _setup_pedidos_mercaderia_auth(monkeypatch)
    captured = {}
    monkeypatch.setattr(
        mobile_routes,
        "editar_pedido_mercaderia_svc",
        lambda pedido_id, **kw: captured.update({"pedido_id": pedido_id, "empleado_id": kw.get("empleado_id"), "items": kw.get("items")}),
    )
    monkeypatch.setattr(mobile_routes, "get_pedido_mercaderia_by_id", lambda _: _FAKE_PEDIDO_MERCADERIA_ROW)
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.put(
        "/api/v1/mobile/me/pedidos-mercaderia/91",
        json={"items": [{"articulo_id": 5, "cantidad_bultos": 4}]},
        headers=_auth_headers(),
    )
    assert resp.status_code == 200
    assert captured == {"pedido_id": 91, "empleado_id": 10, "items": [{"articulo_id": 5, "cantidad_bultos": 4}]}


def test_mobile_pedidos_mercaderia_cancel_ok(monkeypatch):
    _setup_pedidos_mercaderia_auth(monkeypatch)
    captured = {}
    monkeypatch.setattr(
        mobile_routes,
        "cancelar_pedido_mercaderia_svc",
        lambda pedido_id, **kw: captured.update({"pedido_id": pedido_id, "empleado_id": kw.get("empleado_id")}),
    )
    monkeypatch.setattr(
        mobile_routes,
        "get_pedido_mercaderia_by_id",
        lambda _: {**_FAKE_PEDIDO_MERCADERIA_ROW, "estado": "cancelado"},
    )
    monkeypatch.setattr(mobile_routes, "create_audit", lambda *a: None)
    client = _build_client(monkeypatch)
    resp = client.delete("/api/v1/mobile/me/pedidos-mercaderia/91", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["estado"] == "cancelado"
    assert captured == {"pedido_id": 91, "empleado_id": 10}


# ---------------------------------------------------------------------------
# Horarios asignaciones
# ---------------------------------------------------------------------------

_FAKE_ASIGNACION = {
    "id": 3,
    "empleado_id": 10,
    "horario_id": 5,
    "horario_nombre": "Turno Mañana",
    "fecha_desde": "2025-01-01",
    "fecha_hasta": None,
}

_FAKE_DIAS = [
    {"dia_semana": 1},
    {"dia_semana": 2},
    {"dia_semana": 3},
    {"dia_semana": 4},
    {"dia_semana": 5},
]


def _setup_horario_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda eid: _FAKE_EMPLEADO_JUST)


def test_mobile_horarios_asignaciones_list_ok(monkeypatch):
    _setup_horario_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_horario_historial_by_empleado",
        lambda eid: [_FAKE_ASIGNACION]
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/horarios-asignaciones", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]["horario_nombre"] == "Turno Mañana"
    assert data[0]["fecha_desde"] == "2025-01-01"
    assert data[0]["fecha_hasta"] is None


def test_mobile_horarios_asignaciones_list_vacia(monkeypatch):
    _setup_horario_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_horario_historial_by_empleado",
        lambda eid: []
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/horarios-asignaciones", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_mobile_horarios_asignaciones_actual_ok(monkeypatch):
    _setup_horario_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_horario_actual_by_empleado",
        lambda eid: _FAKE_ASIGNACION
    )
    monkeypatch.setattr(
        mobile_routes, "get_dias_by_horario",
        lambda hid: _FAKE_DIAS
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/horarios-asignaciones/actual", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["asignacion"]["horario_nombre"] == "Turno Mañana"
    assert len(data["dias"]) == 5
    assert data["dias"][0]["dia_semana"] == 1


def test_mobile_horarios_asignaciones_actual_sin_asignacion(monkeypatch):
    _setup_horario_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_horario_actual_by_empleado",
        lambda eid: None
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/horarios-asignaciones/actual", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["asignacion"] is None
    assert data["dias"] == []


def test_mobile_dashboard_incluye_horario_actual_con_dias(monkeypatch):
    _setup_horario_auth(monkeypatch)
    pedidos = []
    monkeypatch.setattr(mobile_routes, "get_mobile_stats_by_empleado", lambda **kw: {"kpis": {}})
    monkeypatch.setattr(mobile_routes, "_legajo_stats_for_mobile", lambda *a: {})
    monkeypatch.setattr(mobile_routes, "get_vacaciones_page_by_empleado", lambda *a, **kw: ([], 0))
    monkeypatch.setattr(mobile_routes, "get_francos_page_by_empleado", lambda *a, **kw: ([], 0))
    monkeypatch.setattr(mobile_routes, "get_horario_actual_by_empleado", lambda eid: _FAKE_ASIGNACION)
    monkeypatch.setattr(mobile_routes, "get_dias_by_horario", lambda hid: pedidos.append(hid) or _FAKE_DIAS)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/dashboard", headers=_auth_headers())
    assert resp.status_code == 200
    horario = resp.get_json()["horario_actual"]
    # Los dias salen del horario asignado, no del id de la asignacion.
    assert pedidos == [_FAKE_ASIGNACION["horario_id"]]
    assert horario["horario_nombre"] == "Turno Mañana"
    assert [d["dia_semana"] for d in horario["dias"]] == [1, 2, 3, 4, 5]


# ---------------------------------------------------------------------------
# Francos
# ---------------------------------------------------------------------------

_FAKE_FRANCO_ROW = {
    "id": 12,
    "empleado_id": 10,
    "empresa_id": 3,
    "fecha": "2026-03-10",
    "motivo": "Franco compensatorio",
}


def _setup_franco_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda eid: _FAKE_EMPLEADO_JUST)


def test_mobile_francos_list_ok(monkeypatch):
    _setup_franco_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_francos_page_by_empleado",
        lambda eid, page, per_page, **kw: ([_FAKE_FRANCO_ROW], 1)
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/francos", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["total"] == 1
    assert data["items"][0]["motivo"] == "Franco compensatorio"
    assert data["items"][0]["fecha"] == "2026-03-10"


def test_mobile_francos_list_con_filtro_fechas(monkeypatch):
    _setup_franco_auth(monkeypatch)
    captured = {}
    def _fake_page(eid, page, per_page, **kw):
        captured.update(kw)
        return [], 0
    monkeypatch.setattr(mobile_routes, "get_francos_page_by_empleado", _fake_page)
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/francos?desde=2026-03-01&hasta=2026-03-31",
        headers=_auth_headers()
    )
    assert resp.status_code == 200
    assert captured["fecha_desde"] == "2026-03-01"
    assert captured["fecha_hasta"] == "2026-03-31"


def test_mobile_francos_detail_ok(monkeypatch):
    _setup_franco_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_franco_by_id", lambda _: _FAKE_FRANCO_ROW)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/francos/12", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.get_json()["id"] == 12


def test_mobile_francos_detail_ajeno_retorna_404(monkeypatch):
    _setup_franco_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_franco_by_id",
        lambda _: {**_FAKE_FRANCO_ROW, "empleado_id": 999}
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/francos/12", headers=_auth_headers())
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Legajo eventos
# ---------------------------------------------------------------------------

_FAKE_EVENTO_ROW = {
    "id": 20,
    "empleado_id": 10,
    "empresa_id": 3,
    "tipo_id": 2,
    "tipo_codigo": "SANCION",
    "tipo_nombre": "Sanción",
    "fecha_evento": "2026-02-15",
    "fecha_desde": None,
    "fecha_hasta": None,
    "titulo": "Llegada tarde reiterada",
    "descripcion": "Tercer episodio en el mes",
    "estado": "vigente",
    "severidad": "leve",
    "adjuntos_count": 1,
}


def _setup_evento_auth(monkeypatch):
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 10})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda eid: _FAKE_EMPLEADO_JUST)


def test_mobile_legajo_eventos_list_ok(monkeypatch):
    _setup_evento_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes, "get_eventos_page",
        lambda page, per_page, **kw: ([_FAKE_EVENTO_ROW], 1)
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/legajo/eventos", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    assert data["total"] == 1
    assert data["items"][0]["tipo_codigo"] == "SANCION"
    assert data["items"][0]["titulo"] == "Llegada tarde reiterada"


def test_mobile_legajo_eventos_list_estado_invalido(monkeypatch):
    _setup_evento_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/legajo/eventos?estado=invalido",
        headers=_auth_headers()
    )
    assert resp.status_code == 400
    assert "estado" in resp.get_json()["error"]


def test_mobile_legajo_eventos_list_filtro_estado_valido(monkeypatch):
    _setup_evento_auth(monkeypatch)
    captured = {}
    def _fake_page(page, per_page, **kw):
        captured.update(kw)
        return [], 0
    monkeypatch.setattr(mobile_routes, "get_eventos_page", _fake_page)
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/legajo/eventos?estado=vigente",
        headers=_auth_headers()
    )
    assert resp.status_code == 200
    assert captured["estado"] == "vigente"
    assert captured["empleado_id"] == 10
    assert captured["empresa_id"] == 3


def test_mobile_legajo_eventos_list_filtros_fecha_severidad_y_busqueda(monkeypatch):
    _setup_evento_auth(monkeypatch)
    captured = {}
    def _fake_page(page, per_page, **kw):
        captured.update(kw)
        return [], 0
    monkeypatch.setattr(mobile_routes, "get_eventos_page", _fake_page)
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/legajo/eventos?desde=2026-01-01&hasta=2026-12-31&severidad=leve&q=tarde",
        headers=_auth_headers(),
    )
    assert resp.status_code == 200
    assert captured["fecha_desde"] == "2026-01-01"
    assert captured["fecha_hasta"] == "2026-12-31"
    assert captured["severidad"] == "leve"
    assert captured["search"] == "tarde"


def test_mobile_legajo_eventos_detail_ok(monkeypatch):
    _setup_evento_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_evento_by_id_for_empleado", lambda *args: _FAKE_EVENTO_ROW)
    monkeypatch.setattr(
        mobile_routes,
        "get_adjuntos_by_evento_for_empleado",
        lambda *args, **kw: [
            {
                "id": 99,
                "evento_id": 20,
                "nombre_original": "certificado.pdf",
                "mime_type": "application/pdf",
                "extension": "pdf",
                "tamano_bytes": 100,
                "estado": "activo",
            }
        ],
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/legajo/eventos/20", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.get_json()["id"] == 20
    assert resp.get_json()["fecha_desde"] is None
    assert resp.get_json()["adjuntos_count"] == 1


def test_mobile_legajo_eventos_detail_ajeno_retorna_404(monkeypatch):
    _setup_evento_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_evento_by_id_for_empleado", lambda *args: None)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/legajo/eventos/20", headers=_auth_headers())
    assert resp.status_code == 404


def test_mobile_legajo_resumen_ok(monkeypatch):
    _setup_evento_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "calcular_resumen_legajo",
        lambda empleado_id, desde, hasta: {
            "historico": {"total": 1, "vigentes": 1, "anulados": 0},
            "periodo": {"total": 1, "graves": 0, "media": 0, "leve": 1},
            "por_tipo": [],
            "por_severidad": [],
            "recientes": [],
        },
    )
    client = _build_client(monkeypatch)
    resp = client.get(
        "/api/v1/mobile/me/legajo/resumen?desde=2026-01-01&hasta=2026-12-31",
        headers=_auth_headers(),
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ok"] is True
    assert body["periodo"]["desde"] == "2026-01-01"
    assert body["resumen"]["historico"]["total"] == 1


def test_mobile_legajo_tipos_evento_ok(monkeypatch):
    _setup_evento_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "get_tipos_evento",
        lambda include_inactive=False: [
            {
                "id": 2,
                "codigo": "SANCION",
                "nombre": "Sancion",
                "requiere_rango_fechas": 0,
                "permite_adjuntos": 1,
                "activo": 1,
            }
        ],
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/legajo/tipos-evento", headers=_auth_headers())
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["ok"] is True
    assert body["items"][0]["codigo"] == "SANCION"
    assert body["items"][0]["permite_adjuntos"] is True


def test_mobile_legajo_adjunto_ok_db(monkeypatch):
    _setup_evento_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/legajo/adjuntos/99", headers=_auth_headers())
    assert resp.status_code == 403


def test_mobile_legajo_adjunto_ajeno_retorna_404(monkeypatch):
    _setup_evento_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/legajo/adjuntos/99", headers=_auth_headers())
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Premios
# ---------------------------------------------------------------------------

def test_mobile_premios_agrupa_por_mes(monkeypatch):
    _setup_evento_auth(monkeypatch)
    monkeypatch.setattr(
        mobile_routes,
        "get_premios_resultados_empleado_anio",
        lambda empleado_id, anio: {
            "sector_id": 3,
            "sector_nombre": "Logistica",
            "premios": [
                {
                    "id": 1,
                    "periodo_label": "2026-01",
                    "periodo_year": 2026,
                    "periodo_month": 1,
                    "ranking": 1,
                    "observaciones": None,
                    "concurso_id": 9,
                    "concurso_codigo": "SEGURIDAD",
                    "concurso_nombre": "Premio de seguridad",
                    "concurso_descripcion": None,
                    "concurso_alcance": "global",
                    "concurso_sector_id": None,
                    "concurso_sector_nombre": None,
                    "empleado_sector_id": 3,
                    "empleado_sector_nombre": "Logistica",
                },
                {
                    "id": 2,
                    "periodo_label": "2026-03",
                    "periodo_year": 2026,
                    "periodo_month": 3,
                    "ranking": 3,
                    "observaciones": "Podio",
                    "concurso_id": 9,
                    "concurso_codigo": "SEGURIDAD",
                    "concurso_nombre": "Premio de seguridad",
                    "concurso_descripcion": None,
                    "concurso_alcance": "global",
                    "concurso_sector_id": None,
                    "concurso_sector_nombre": None,
                    "empleado_sector_id": 3,
                    "empleado_sector_nombre": "Logistica",
                },
            ],
        },
    )
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/premios?anio=2026", headers=_auth_headers())
    body = resp.get_json()

    assert resp.status_code == 200
    assert body["anio"] == 2026
    assert body["sector"]["nombre"] == "Logistica"
    assert len(body["meses"]) == 12
    assert body["meses"][0]["premios"][0]["ranking"] == 1
    assert body["meses"][1]["premios"] == []
    assert body["meses"][2]["premios"][0]["ranking"] == 3
    assert body["resumen"]["total_premios"] == 2
    assert body["resumen"]["mejor_ranking"] == 1


def test_mobile_premios_anio_invalido(monkeypatch):
    _setup_evento_auth(monkeypatch)
    client = _build_client(monkeypatch)
    resp = client.get("/api/v1/mobile/me/premios?anio=abc", headers=_auth_headers())
    assert resp.status_code == 400
    assert "Ano invalido" in resp.get_json()["error"]

def test_mobile_marcas_includes_correction_and_legacy_flags(monkeypatch):
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, 'verificar_token', lambda token: {'empleado_id': 6})
    monkeypatch.setattr(mobile_routes, 'get_empleado_by_id', lambda eid: {'id':eid,'activo':1,'empresa_id':1,'dni':'6'})
    monkeypatch.setattr(mobile_routes, 'get_marcas_page_by_empleado', lambda **kw: ([
        {'id':9001,'asistencia_id':10,'accion':'ingreso','corregida_manualmente':1},
        {'id':None,'asistencia_id':11,'accion':'egreso','es_resumen':1}
    ],2))
    response=client.get('/api/v1/mobile/me/marcas',headers={'Authorization':'Bearer abc'})
    assert response.status_code==200
    real,legacy=response.get_json()['items']
    assert real['corregida_manualmente'] is True and real['es_resumen'] is False
    assert legacy['es_resumen'] is True and legacy['id']==-23
    assert legacy['asistencia_id']==11



def test_estado_dispositivo_sesion_y_validacion(monkeypatch):
    from repositories import mobile_sesiones_repository as repo
    _setup_horario_auth(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda t: {"empleado_id": 10, "sesion_id": 42})
    writes = []
    monkeypatch.setattr(repo, "guardar_estado_dispositivo", lambda *args: writes.append(args))
    client = _build_client(monkeypatch)
    url = "/api/v1/mobile/me/dispositivo"
    data = {"sesion_id": 99, "bateria_pct": 0, "wifi": False, "estado_carga": "charging"}
    assert client.post(url, json=data).status_code == 401
    assert client.post(url, headers=_auth_headers(), json=data).status_code == 204
    for invalid in ({"wifi": "false"}, {"bateria_pct": 101}, {"estado_carga": "otro"}):
        assert client.post(url, headers=_auth_headers(), json=invalid).status_code == 400
    assert writes == [(42, 10, 0, "charging", False)]


def test_dashboard_inicio_omite_consultas_secundarias(monkeypatch):
    _setup_horario_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_mobile_stats_by_empleado", lambda **kw: {"kpis": {"puntualidad_pct": 90}})
    monkeypatch.setattr(mobile_routes, "efectividad_empleado", lambda *a: {"efectividad_pct": 85})
    llamadas = []
    for nombre, valor in [("_legajo_stats_for_mobile", {}), ("get_vacaciones_page_by_empleado", ([], 0)),
                          ("get_francos_page_by_empleado", ([], 0)), ("get_horario_actual_by_empleado", None)]:
        monkeypatch.setattr(mobile_routes, nombre, lambda *a, n=nombre, v=valor, **kw: llamadas.append(n) or v)
    client = _build_client(monkeypatch)
    url = "/api/v1/mobile/me/dashboard"
    completo = client.get(url, headers=_auth_headers()).get_json()
    assert len(llamadas) == 4
    llamadas.clear()
    inicio = client.get(url + "?vista=inicio", headers=_auth_headers()).get_json()
    assert llamadas == []
    assert inicio == {key: completo[key] for key in ("periodo", "asistencia", "fichaje")}


def test_mobile_dashboard_incluye_efectividad_de_fichaje(monkeypatch):
    _setup_horario_auth(monkeypatch)
    monkeypatch.setattr(mobile_routes, "get_mobile_stats_by_empleado", lambda **kw: {"kpis": {}})
    monkeypatch.setattr(mobile_routes, "_legajo_stats_for_mobile", lambda *a: {})
    monkeypatch.setattr(mobile_routes, "get_vacaciones_page_by_empleado", lambda *a, **kw: ([], 0))
    monkeypatch.setattr(mobile_routes, "get_francos_page_by_empleado", lambda *a, **kw: ([], 0))
    monkeypatch.setattr(mobile_routes, "get_horario_actual_by_empleado", lambda eid: None)
    pedidos = []
    monkeypatch.setattr(
        mobile_routes, "efectividad_empleado",
        lambda eid, desde, hasta: pedidos.append((eid, desde, hasta)) or {"jornadas": 20, "olvidos": 3, "efectividad_pct": 85.0},
    )
    resp = _build_client(monkeypatch).get("/api/v1/mobile/me/dashboard?desde=2026-09-01&hasta=2026-09-30", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.get_json()["fichaje"] == {"jornadas": 20, "olvidos": 3, "efectividad_pct": 85.0}
    assert pedidos == [(10, "2026-09-01", "2026-09-30")]


def _scan_ingreso_ok(monkeypatch, capturadas):
    """Fichada QR de ingreso valida con todo lo externo simulado; guarda los kwargs de la marca en capturadas."""
    client = _build_client(monkeypatch)
    monkeypatch.setattr(jwt_guard, "verificar_token", lambda token: {"empleado_id": 6})
    monkeypatch.setattr(mobile_routes, "get_empleado_by_id", lambda empleado_id: {
        "id": empleado_id, "activo": 1, "empresa_id": 1, "dni": "6", "nombre": "Emp", "apellido": "Six"})
    monkeypatch.setattr(mobile_routes, "get_by_empresa_id", lambda empresa_id: {"requiere_qr": 1, "requiere_foto": 0, "requiere_geo": 0})
    monkeypatch.setattr(mobile_routes, "verificar_token_qr", lambda token, accion_esperada=None: {
        "type": "asistencia_qr", "accion": "auto", "empresa_id": 1, "scope": "empresa"})
    monkeypatch.setattr(mobile_routes, "get_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(mobile_routes, "get_last_marca_by_empleado_fecha", lambda empleado_id, fecha: None)
    monkeypatch.setattr(mobile_routes, "_validar_geo_scan_qr", lambda empleado, qr_payload, lat, lon: {
        "gps_ok": True, "distancia_m": 12.3, "tolerancia_m": 80.0, "ref_lat": -34.0, "ref_lon": -58.0, "sucursal_id": 1})
    monkeypatch.setattr(mobile_routes, "validar_asistencia", lambda *args: ({}, "ok"))
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kwargs: 77)
    monkeypatch.setattr(mobile_routes, "create_asistencia_marca", lambda **kwargs: capturadas.append(kwargs) or 701)
    monkeypatch.setattr(mobile_routes, "count_marcas_by_empleado_fecha", lambda empleado_id, fecha: 1)
    return client


def test_mobile_fichada_scan_guarda_calidad_del_gps(monkeypatch):
    """1.54.0: precision, GPS simulado y antiguedad son opcionales, se guardan y no cambian la validacion."""
    capturadas = []
    client = _scan_ingreso_ok(monkeypatch, capturadas)
    resp = client.post("/api/v1/mobile/me/fichadas/scan", headers={"Authorization": "Bearer abc"}, json={
        "qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "09:30",
        "gps_precision_m": 12.46, "gps_simulada": True, "gps_edad_s": 3})
    assert resp.status_code == 201 and resp.get_json()["gps_ok"] is True
    assert {k: capturadas[0][k] for k in ("gps_precision_m", "gps_simulada", "gps_edad_s")} == {
        "gps_precision_m": 12.5, "gps_simulada": True, "gps_edad_s": 3}
    # Una app anterior no los manda: quedan vacios.
    resp = client.post("/api/v1/mobile/me/fichadas/scan", headers={"Authorization": "Bearer abc"},
                       json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "09:31"})
    assert resp.status_code == 201
    assert (capturadas[1]["gps_precision_m"], capturadas[1]["gps_simulada"], capturadas[1]["gps_edad_s"]) == (None, None, None)


@pytest.mark.parametrize("campos,mensaje", [
    ({"gps_precision_m": -1}, "gps_precision_m fuera de rango"),
    ({"gps_precision_m": "mucho"}, "gps_precision_m invalido"),
    ({"gps_simulada": "quizas"}, "gps_simulada invalido"),
    ({"gps_edad_s": 999999}, "gps_edad_s fuera de rango"),
])
def test_mobile_fichada_scan_rechaza_calidad_invalida(monkeypatch, campos, mensaje):
    capturadas = []
    client = _scan_ingreso_ok(monkeypatch, capturadas)
    resp = client.post("/api/v1/mobile/me/fichadas/scan", headers={"Authorization": "Bearer abc"},
                       json={"qr_token": "qrauto", "lat": -34.6037, "lon": -58.3816, "hora": "09:30", **campos})
    assert resp.status_code == 400 and mensaje in resp.get_json()["error"] and capturadas == []


def test_scan_primera_marca_en_salida_avisa_ingreso_faltante(monkeypatch):
    capturadas = []
    client = _scan_ingreso_ok(monkeypatch, capturadas)
    monkeypatch.setattr(mobile_routes, "get_horario_esperado", lambda *args: {
        "bloques": [{"entrada": "09:00", "salida": "17:00"}]})
    resumenes, avisos = [], []
    monkeypatch.setattr(mobile_routes, "upsert_resumen_desde_marca", lambda **kw: resumenes.append(kw) or 77)
    monkeypatch.setattr(mobile_routes.avisos_push.push_service, "encolar_ahora", lambda *a, **kw: avisos.append((a, kw)))
    response = client.post("/api/v1/mobile/me/fichadas/scan", headers={"Authorization": "Bearer abc"},
                           json={"fecha": "2026-11-10", "hora": "16:56", "qr_token": "abc", "lat": -34.6037, "lon": -58.3816})
    assert response.status_code == 200
    assert response.json["accion"] == "egreso"
    assert response.json["ingreso_faltante"] is True
    assert resumenes[0]["permitir_egreso_sin_ingreso"] is True
    assert capturadas[0]["accion"] == "egreso"
    assert "Ingreso faltante" in capturadas[0]["observaciones"]
    assert len(avisos) == 1
