import app as app_module
import datetime
import sqlite3
import pytest
import routes.external_api_routes as external_routes
from werkzeug.security import generate_password_hash


@pytest.mark.parametrize("path", ["dias-no-laborables", "feriados"])
def test_external_calendario_auth_filters_and_dates(monkeypatch, path):
    client = _build_client(monkeypatch)
    url = "/api/v1/external/" + path
    calls = []
    monkeypatch.setattr(external_routes, "list_dias_no_laborables_external", lambda **kw: calls.append(kw) or ([{
        "id": 1, "fecha": datetime.date(2026, 12, 25), "motivo": "Navidad",
        "empresa_id": 0, "sucursal_id": 0, "sector_id": 0,
    }], 1))
    assert client.get(url).status_code == 401
    headers = {"X-API-Key": "secret-api-key"}
    for query in ("empresa_id=0", "sucursal_id=-1", "sector_id=no", "fecha_desde=bad",
                  "fecha_hasta=2026-02-30", "fecha_desde=2026-12-31&fecha_hasta=2026-12-01",
                  "page=0", "per_page=no"):
        assert client.get(url + "?" + query, headers=headers).status_code == 400
    assert calls == []
    response = client.get(url + "?empresa_id=1&sucursal_id=2&sector_id=3&fecha_desde=2026-12-01&fecha_hasta=2026-12-31", headers=headers)
    assert response.status_code == 200
    assert response.json["data"][0]["fecha"] == "2026-12-25"
    assert response.json["pagination"] == {"page": 1, "per_page": 100, "total": 1, "pages": 1}
    assert calls == [dict(empresa_id=1, sucursal_id=2, sector_id=3, fecha_desde="2026-12-01",
                          fecha_hasta="2026-12-31", page=1, per_page=100)]


def test_external_calendario_repository_scopes_dates_pagination(monkeypatch):
    from repositories import external_api_repository as repo
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("CREATE TABLE asistencia_dias_no_laborables (id INTEGER, fecha TEXT, motivo TEXT, empresa_id INTEGER, sucursal_id INTEGER, sector_id INTEGER)")
    connection.executemany("INSERT INTO asistencia_dias_no_laborables VALUES (?, ?, ?, ?, ?, ?)", [
        (1, "2026-12-25", "Navidad", 0, 0, 0),
        (2, "2026-12-25", None, 1, 0, 0),
        (3, "2026-12-26", "Sucursal", 1, 2, 0),
        (4, "2026-12-26", "Sector", 1, 0, 3),
        (5, "2026-12-27", "Combinado", 1, 2, 3),
        (6, "2026-12-25", "Otra empresa", 9, 0, 0),
        (7, "2026-12-25", "Otra sucursal", 1, 9, 0),
        (8, "2026-12-25", "Otro sector", 1, 0, 9),
        (9, "2027-01-01", "Fuera de rango", 0, 0, 0),
    ])

    class Cursor:
        def __init__(self):
            self.cursor = connection.cursor()

        def execute(self, sql, params):
            self.cursor.execute(sql.replace("%s", "?"), params)

        def fetchall(self):
            return [dict(row) for row in self.cursor.fetchall()]

        def fetchone(self):
            return dict(self.cursor.fetchone())

        def close(self):
            self.cursor.close()

    class Database:
        def cursor(self, **kwargs):
            return Cursor()

        def close(self):
            pass

    monkeypatch.setattr(repo, "get_db", Database)
    try:
        filters = dict(empresa_id=1, sucursal_id=2, sector_id=3,
                       fecha_desde="2026-12-25", fecha_hasta="2026-12-27")
        rows, total = repo.list_dias_no_laborables(**filters)
        assert [row["id"] for row in rows] == [1, 2, 3, 4, 5]
        assert total == 5
        rows, total = repo.list_dias_no_laborables(**filters, page=2, per_page=2)
        assert [row["id"] for row in rows] == [3, 4]
        assert total == 5
        assert repo.list_dias_no_laborables(**filters, page=4, per_page=2) == ([], 5)
        assert repo.list_dias_no_laborables()[1] == 9
        assert repo.list_dias_no_laborables(fecha_desde="2028-01-01") == ([], 0)
    finally:
        connection.close()


def test_external_horas_auth_validation_and_response(monkeypatch):
    client = _build_client(monkeypatch)
    url = "/api/v1/external/horas-extras"
    headers = {"X-API-Key": "secret-api-key"}
    assert client.get(url).status_code == 401
    for query in ("", "?empresa_id=1", "?empresa_id=0&fecha_desde=2026-12-01&fecha_hasta=2026-12-02",
                  "?empresa_id=1&fecha_desde=bad&fecha_hasta=2026-12-02",
                  "?empresa_id=1&fecha_desde=2026-12-03&fecha_hasta=2026-12-02",
                  "?empresa_id=1&fecha_desde=2026-01-01&fecha_hasta=2026-12-02"):
        assert client.get(url + query, headers=headers).status_code == 400
    calls = []
    monkeypatch.setattr(external_routes, "consultar_horas_extras",
                        lambda **kw: calls.append(kw) or {"data": [], "count": 0})
    response = client.get(url + "?empresa_id=1&fecha_desde=2026-12-01&fecha_hasta=2026-12-02", headers=headers)
    assert response.status_code == 200
    assert response.get_json() == {"data": [], "count": 0}
    assert response.cache_control.no_store
    assert calls[0]["empresa_id"] == 1


def _build_client(monkeypatch, api_key="secret-api-key"):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    if api_key is None:
        monkeypatch.delenv("EXTERNAL_API_ALLOW_STATIC_KEY", raising=False)
        monkeypatch.delenv("EXTERNAL_API_KEY", raising=False)
        monkeypatch.delenv("INTEGRATION_API_KEY", raising=False)
    else:
        monkeypatch.setenv("EXTERNAL_API_ALLOW_STATIC_KEY", "1")
        monkeypatch.setenv("EXTERNAL_API_KEY", api_key)
    monkeypatch.setattr(app_module, "init_db", lambda: None)
    app = app_module.create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    return app.test_client()


def _configure_token_auth(monkeypatch, *, username="reportes", password="clave-segura"):
    monkeypatch.setenv("EXTERNAL_API_USERNAME", username)
    monkeypatch.setenv("EXTERNAL_API_PASSWORD_HASH", generate_password_hash(password))
    monkeypatch.setenv("EXTERNAL_API_JWT_SECRET", "e" * 48)
    monkeypatch.setenv("EXTERNAL_API_TOKEN_TTL_MINUTES", "60")


def _kpi_token_client(monkeypatch, enabled=True):
    _configure_token_auth(monkeypatch)
    monkeypatch.setenv("EXTERNAL_API_KPI_WRITE_ENABLED", "1" if enabled else "0")
    client = _build_client(monkeypatch, api_key=None)
    response = client.post("/api/v1/external/auth/token", json={"username": "reportes", "password": "clave-segura"})
    assert response.status_code == 200
    token = response.get_json()["access_token"]
    return client, {"Authorization": f"Bearer {token}"}


def test_external_kpi_write_accepts_scoped_token(monkeypatch):
    client, headers = _kpi_token_client(monkeypatch)
    client.application.config["WTF_CSRF_ENABLED"] = True
    saved = []
    monkeypatch.setattr(external_routes, "guardar_resultados_kpi", lambda data: saved.append(data) or {"guardados": 1, "empresa_id": 1})
    payload = {"empresa_id": 1, "resultados": [{"legajo": "001", "fecha": "2026-01-01", "codigo_kpi": "BULTOS", "valor": 125}]}
    response = client.post("/api/v1/external/kpis/resultados", headers=headers, json=payload)
    assert response.status_code == 200
    assert saved == [payload]


@pytest.mark.parametrize("mode", ["missing", "static", "read_only", "disabled"])
def test_external_kpi_write_rejects_unauthorized_access(monkeypatch, mode):
    if mode in {"missing", "static"}:
        client = _build_client(monkeypatch)
        monkeypatch.setenv("EXTERNAL_API_KPI_WRITE_ENABLED", "1")
        headers = {} if mode == "missing" else {"X-API-Key": "secret-api-key"}
    else:
        client, headers = _kpi_token_client(monkeypatch, enabled=mode == "disabled")
        monkeypatch.setenv("EXTERNAL_API_KPI_WRITE_ENABLED", "1" if mode == "read_only" else "0")
    def unexpected(data):
        pytest.fail("Unauthorized write reached the service")
    monkeypatch.setattr(external_routes, "guardar_resultados_kpi", unexpected)
    response = client.post("/api/v1/external/kpis/resultados", headers=headers, json={})
    assert response.status_code == (401 if mode == "missing" else 403)


def test_external_kpi_validation_and_content_type(monkeypatch):
    client, headers = _kpi_token_client(monkeypatch)
    response = client.post("/api/v1/external/kpis/resultados", headers=headers, data="text")
    assert response.status_code == 415
    response = client.post("/api/v1/external/kpis/resultados", headers=headers, data="{bad", content_type="application/json")
    assert response.status_code == 400
    def invalid(data):
        raise external_routes.KpiBatchError("Lote rechazado", errors=[{"fila": 2, "error": "KPI invalido"}], status=422)
    monkeypatch.setattr(external_routes, "guardar_resultados_kpi", invalid)
    response = client.post("/api/v1/external/kpis/resultados", headers=headers, json={})
    assert response.status_code == 422
    assert response.get_json()["guardados"] == 0
    assert response.get_json()["detalle_errores"][0]["fila"] == 2


def test_external_kpi_database_error_hides_details(monkeypatch):
    client, headers = _kpi_token_client(monkeypatch)
    def failing(data):
        raise RuntimeError("private database details")
    monkeypatch.setattr(external_routes, "guardar_resultados_kpi", failing)
    response = client.post("/api/v1/external/kpis/resultados", headers=headers, json={})
    assert response.status_code == 500
    assert b"private database details" not in response.data


def test_external_api_requires_configured_key(monkeypatch):
    client = _build_client(monkeypatch, api_key=None)

    resp = client.get("/api/v1/external/empresas")

    assert resp.status_code == 503
    assert "EXTERNAL_API_KEY" in resp.get_json()["error"]


def test_external_api_rejects_missing_key(monkeypatch):
    client = _build_client(monkeypatch)

    resp = client.get("/api/v1/external/empresas")

    assert resp.status_code == 401
    assert resp.get_json()["error"] == "API key invalida o ausente."
    assert resp.headers["WWW-Authenticate"] == 'ApiKey realm="external"'


def test_external_api_static_key_is_disabled_by_default(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    monkeypatch.setenv("EXTERNAL_API_KEY", "secret-api-key")
    monkeypatch.delenv("EXTERNAL_API_ALLOW_STATIC_KEY", raising=False)
    monkeypatch.setattr(app_module, "init_db", lambda: None)
    app = app_module.create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    client = app.test_client()

    resp = client.get(
        "/api/v1/external/empresas",
        headers={"X-API-Key": "secret-api-key"},
    )

    assert resp.status_code == 503
    assert "credenciales de API externa" in resp.get_json()["error"]


def test_external_auth_token_accepts_configured_credentials(monkeypatch):
    _configure_token_auth(monkeypatch)
    client = _build_client(monkeypatch, api_key=None)

    resp = client.post(
        "/api/v1/external/auth/token",
        json={"username": "reportes", "password": "clave-segura"},
    )
    body = resp.get_json()

    assert resp.status_code == 200
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == 3600
    assert "external:read" in body["scope"]
    assert body["access_token"].count(".") == 2
    assert resp.headers["Cache-Control"] == "no-store"


def test_external_auth_token_rejects_invalid_credentials(monkeypatch):
    _configure_token_auth(monkeypatch)
    client = _build_client(monkeypatch, api_key=None)

    resp = client.post(
        "/api/v1/external/auth/token",
        json={"username": "reportes", "password": "incorrecta"},
    )

    assert resp.status_code == 401
    assert resp.get_json()["error"] == "Credenciales invalidas."


def test_external_asistencia_report_accepts_bearer_token(monkeypatch):
    _configure_token_auth(monkeypatch)
    client = _build_client(monkeypatch, api_key=None)
    captured = {}

    def _fake_export(**kwargs):
        captured.update(kwargs)
        return [
            {
                "empleado_id": 10,
                "fecha": "2026-06-11",
                "hora": "13:50:00",
                "accion": "ingreso",
                "legajo": "58",
                "apellido": "Pereyra",
                "nombre": "Gabriel",
                "sucursal_nombre": "Porton Lateral",
                "sector_nombre": "Reparto",
            }
        ]

    monkeypatch.setattr(external_routes, "get_marcas_admin_export", _fake_export)
    token_resp = client.post(
        "/api/v1/external/auth/token",
        json={"username": "reportes", "password": "clave-segura"},
    )
    token = token_resp.get_json()["access_token"]

    resp = client.get(
        "/api/v1/external/reportes/asistencia.csv"
        "?empresa_id=1&fecha_desde=2026-06-11&fecha_hasta=2026-06-11",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert "text/csv" in resp.headers["Content-Type"]
    assert resp.headers["X-Report-Row-Count"] == "1"
    assert captured["empresa_id"] == 1
    assert captured["fecha_desde"] == "2026-06-11"
    assert captured["fecha_hasta"] == "2026-06-11"
    assert captured["activo"] == 1
    assert captured["estados"] is None
    assert captured["order_asc"] is True
    lines = resp.data.decode("utf-8-sig").splitlines()
    assert lines[0] == "MES,FECHA,HORA,PUERTA,TIPO MOV,CODIGO,NOMBRE,SECTOR"
    assert lines[1] == "6,11/6/2026,13:50,Porton Lateral,Entrada,58,PEREYRA GABRIEL,Reparto"


def test_external_asistencia_report_accepts_estado_activo_filter(monkeypatch):
    _configure_token_auth(monkeypatch)
    client = _build_client(monkeypatch, api_key=None)
    captured = {}

    monkeypatch.setattr(
        external_routes,
        "get_marcas_admin_export",
        lambda **kwargs: captured.update(kwargs) or [],
    )
    token_resp = client.post(
        "/api/v1/external/auth/token",
        json={"username": "reportes", "password": "clave-segura"},
    )
    token = token_resp.get_json()["access_token"]

    resp = client.get(
        "/api/v1/external/reportes/asistencia.csv?estado=activo",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
    assert captured["estados"] == ["activo"]
    assert captured["activo"] is None


def test_external_asistencia_report_rejects_invalid_date_range(monkeypatch):
    _configure_token_auth(monkeypatch)
    client = _build_client(monkeypatch, api_key=None)
    token_resp = client.post(
        "/api/v1/external/auth/token",
        json={"username": "reportes", "password": "clave-segura"},
    )
    token = token_resp.get_json()["access_token"]

    resp = client.get(
        "/api/v1/external/reportes/asistencia.csv"
        "?fecha_desde=2026-06-12&fecha_hasta=2026-06-11",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 400
    assert "fecha_desde" in resp.get_json()["error"]


def test_external_empresas_accepts_bearer_key(monkeypatch):
    client = _build_client(monkeypatch)
    captured = {}

    def _fake_get_empresas(activa=1):
        captured["activa"] = activa
        return [
            {
                "id": 1,
                "razon_social": "Transporte SA",
                "nombre_fantasia": "Transporte",
                "cuit": "30-00000000-1",
                "email": "info@example.com",
                "telefono": "123",
                "direccion": "Calle 1",
                "activa": 1,
            }
        ]

    monkeypatch.setattr(
        external_routes,
        "get_empresas_external",
        _fake_get_empresas,
    )

    resp = client.get(
        "/api/v1/external/empresas",
        headers={"Authorization": "Bearer secret-api-key"},
    )
    body = resp.get_json()

    assert resp.status_code == 200
    assert captured["activa"] == 1
    assert body["count"] == 1
    assert body["data"][0]["activa"] is True


def test_external_catalogo_parses_employee_filters(monkeypatch):
    client = _build_client(monkeypatch)
    captured = {}

    monkeypatch.setattr(
        external_routes,
        "get_empresas_external",
        lambda activa=1: [{"id": 1, "razon_social": "Empresa A", "activa": 1}],
    )
    monkeypatch.setattr(
        external_routes,
        "get_sucursales_external",
        lambda empresa_id=None, activa=1: [
            {
                "id": 10,
                "empresa_id": empresa_id,
                "empresa_nombre": "Empresa A",
                "nombre": "Dolores",
                "activa": activa,
            }
        ],
    )

    def _fake_list_empleados(**kwargs):
        captured.update(kwargs)
        return (
            [
                {
                    "id": 7,
                    "empresa_id": 1,
                    "empresa_nombre": "Empresa A",
                    "sucursal_id": 10,
                    "sucursal_nombre": "Dolores",
                    "puesto_id": 2,
                    "puesto_nombre": "Chofer",
                    "puestos_adicionales_ids": "3",
                    "puestos_adicionales_nombres": "Ayudante",
                    "apellido": "Perez",
                    "nombre": "Juan",
                    "dni": "30123456",
                    "estado": "activo",
                    "activo": 1,
                }
            ],
            1,
        )

    monkeypatch.setattr(external_routes, "list_empleados_external", _fake_list_empleados)

    resp = client.get(
        "/api/v1/external/catalogo"
        "?empresa_id=1"
        "&sucursal=Dolores"
        "&sucursal=Casa%20Central"
        "&tipo_empleado=choferes,ayudantes"
        "&estado=activo"
        "&per_page=50",
        headers={"X-API-Key": "secret-api-key"},
    )
    body = resp.get_json()

    assert resp.status_code == 200
    assert captured["empresa_id"] == 1
    assert captured["sucursal_nombres"] == ["Dolores", "Casa Central"]
    assert captured["puesto_nombres"] == ["choferes", "ayudantes"]
    assert captured["estados"] == ["activo"]
    assert captured["activo"] is None
    assert captured["page"] == 1
    assert captured["per_page"] == 50
    assert body["counts"]["empleados"] == 1
    assert body["empleados"][0]["activo"] is True
    assert body["empleados"][0]["puestos_adicionales_ids"] == [3]
    assert body["empleados"][0]["puestos_adicionales_nombres"] == ["Ayudante"]


def test_external_empleados_supports_id_filters_and_all_active(monkeypatch):
    client = _build_client(monkeypatch)
    captured = {}
    monkeypatch.setattr(
        external_routes,
        "list_empleados_external",
        lambda **kwargs: captured.update(kwargs) or ([], 0),
    )

    resp = client.get(
        "/api/v1/external/empleados"
        "?sucursal_id=10,11"
        "&puesto_id=2,3"
        "&activo=all"
        "&limit=25",
        headers={"X-API-Key": "secret-api-key"},
    )
    body = resp.get_json()

    assert resp.status_code == 200
    assert captured["sucursal_ids"] == [10, 11]
    assert captured["puesto_ids"] == [2, 3]
    assert captured["activo"] is None
    assert body["pagination"]["per_page"] == 25


def test_external_empleados_rejects_invalid_estado(monkeypatch):
    client = _build_client(monkeypatch)

    resp = client.get(
        "/api/v1/external/empleados?estado=borrado",
        headers={"X-API-Key": "secret-api-key"},
    )

    assert resp.status_code == 400
    assert "estado invalido" in resp.get_json()["error"]


def test_external_justificaciones_filters_and_serializes(monkeypatch):
    client = _build_client(monkeypatch)
    captured = {}

    def _fake_list_justificaciones(**kwargs):
        captured.update(kwargs)
        return (
            [
                {
                    "id": 5,
                    "empleado_id": 10,
                    "empresa_id": 1,
                    "fecha_desde": "2026-07-01",
                    "fecha_hasta": "2026-07-02",
                    "motivo": "Medico",
                    "estado": "aprobada",
                    "adjuntos_count": 1,
                }
            ],
            1,
        )

    monkeypatch.setattr(external_routes, "list_justificaciones_external", _fake_list_justificaciones)

    resp = client.get(
        "/api/v1/external/justificaciones"
        "?empresa_id=1&empleado_id=10&sucursal_id=2&sector_id=3"
        "&fecha_desde=2026-07-01&fecha_hasta=2026-07-31"
        "&estado=aprobada&q=medico&limit=25",
        headers={"X-API-Key": "secret-api-key"},
    )
    body = resp.get_json()

    assert resp.status_code == 200
    assert captured == {
        "page": 1,
        "per_page": 25,
        "empresa_id": 1,
        "empleado_id": 10,
        "sucursal_id": 2,
        "sector_id": 3,
        "fecha_desde": "2026-07-01",
        "fecha_hasta": "2026-07-31",
        "search": "medico",
        "estado": "aprobada",
    }
    assert body["data"][0]["estado"] == "aprobada"
    assert body["pagination"]["total"] == 1


def test_external_justificaciones_rejects_invalid_estado(monkeypatch):
    client = _build_client(monkeypatch)

    resp = client.get(
        "/api/v1/external/justificaciones?estado=borrada",
        headers={"X-API-Key": "secret-api-key"},
    )

    assert resp.status_code == 400
    assert "estado invalido" in resp.get_json()["error"]


def test_external_vacaciones_movimientos_filters(monkeypatch):
    client = _build_client(monkeypatch)
    captured = {}

    def _fake_list_vacaciones(**kwargs):
        captured.update(kwargs)
        return (
            [
                {
                    "id": 9,
                    "empleado_id": 10,
                    "empresa_id": 1,
                    "anio": 2026,
                    "tipo": "tomado",
                    "dias": 5,
                    "fecha_desde": "2026-01-10",
                    "fecha_hasta": "2026-01-14",
                    "estado": "aprobado",
                }
            ],
            1,
        )

    monkeypatch.setattr(external_routes, "list_vacaciones_external", _fake_list_vacaciones)

    resp = client.get(
        "/api/v1/external/vacaciones/movimientos"
        "?empresa_id=1&empleado_id=10&sucursal_id=2&sector_id=3"
        "&anio=2026&mes=1&estado=aprobado&tipo=tomado&q=ana&page=2&per_page=25",
        headers={"X-API-Key": "secret-api-key"},
    )
    body = resp.get_json()

    assert resp.status_code == 200
    assert captured == {
        "page": 2,
        "per_page": 25,
        "empresa_id": 1,
        "empleado_id": 10,
        "sucursal_id": 2,
        "sector_id": 3,
        "fecha_desde": None,
        "fecha_hasta": None,
        "search": "ana",
        "anio": 2026,
        "mes": 1,
        "estado": "aprobado",
        "tipo": "tomado",
    }
    assert body["data"][0]["tipo"] == "tomado"
    assert body["pagination"]["page"] == 2


def test_external_vacaciones_movimientos_requires_anio_for_mes(monkeypatch):
    client = _build_client(monkeypatch)

    resp = client.get(
        "/api/v1/external/vacaciones/movimientos?mes=1",
        headers={"X-API-Key": "secret-api-key"},
    )

    assert resp.status_code == 400
    assert "anio requerido" in resp.get_json()["error"]
