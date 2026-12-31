import pytest
import app as app_module
from web.auth import decorators, web_auth_routes
from web.carga import carga_routes


@pytest.fixture
def portal(monkeypatch):
    monkeypatch.setenv("APP_PORTAL", "deposito")
    monkeypatch.delenv("PORTAL_DEPOSITO_URL", raising=False)
    monkeypatch.setattr(app_module, "init_db", lambda: None)
    actor = dict(id=12, usuario="supervisor", rol="supervisor", activo=1, empresa_id=3)
    monkeypatch.setattr(decorators, "get_web_user_by_id", lambda uid: actor)
    monkeypatch.setattr(decorators, "get_user_permissions", lambda uid: {
        "clasificacion_vacios": {"ver": True, "crear": True, "editar": False, "aprobar": False},
    })
    monkeypatch.setattr(web_auth_routes, "authenticate_admin", lambda u, p: actor if (u,p)==("supervisor","clave") else None)
    app = app_module.create_app()
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return app, actor


def sign_in(client):
    return client.post("/deposito/login", data={"username":"supervisor", "password":"clave"})


def test_independent_routes_login_and_navigation(portal):
    app, actor = portal
    client = app.test_client()
    assert set(app.blueprints) == {"deposito", "web_auth", "tareas_web", "vacios_web", "carga_web"}
    assert app.config["SESSION_COOKIE_NAME"] == "fichaya_deposito_session"
    assert client.get("/clasificacion-vacios/").location.endswith("/deposito/login")
    for path in ("/empleados/", "/usuarios/", "/dashboard", "/api/v1/mobile/vacios"):
        assert client.get(path).status_code == 404
    assert client.get("/login").status_code == 200
    assert sign_in(client).location.endswith("/deposito/")
    response = client.get("/deposito/")
    assert response.status_code == 200
    assert "Clasificación de vacíos" in response.text
    assert "Depósito" in response.text
    assert b"/tareas-diarias/" not in response.data
    assert b"/empleados/" not in response.data
    assert b"panel-notifications.js" not in response.data
    assert client.post("/deposito/logout").status_code == 302
    assert client.get("/deposito/").status_code == 302


def test_permissions_inactive_users_and_company_scope(portal, monkeypatch):
    app, actor = portal
    client = app.test_client()
    sign_in(client)
    assert client.get("/tareas-diarias/").status_code == 403
    # Actual approval route stays forbidden, before any service/database write.
    rules = [r for r in app.url_map.iter_rules() if r.endpoint == "vacios_web.review"]
    assert rules
    assert client.post(str(rules[0]).replace("<int:task_id>", "99")).status_code == 403
    with app.test_request_context("/clasificacion-vacios/?empresa_id=999"):
        from flask import session
        session["user_id"] = actor["id"]
        assert carga_routes.scope() == (3, [])
    actor["activo"] = 0
    assert client.get("/deposito/").status_code == 403


def test_denied_login_and_csrf(portal, monkeypatch):
    app, actor = portal
    client = app.test_client()
    monkeypatch.setattr(decorators, "get_user_permissions", lambda uid: {"empleados":{"ver":True}})
    assert sign_in(client).status_code == 403
    with client.session_transaction() as sess:
        assert "user_id" not in sess
    app.config["WTF_CSRF_ENABLED"] = True
    assert sign_in(client).status_code == 400


def test_admin_keeps_api_and_redirects_old_links(portal, monkeypatch):
    monkeypatch.setenv("APP_PORTAL", "admin")
    monkeypatch.setenv("PORTAL_DEPOSITO_URL", "https://deposito.example.com")
    app = app_module.create_app()
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    assert "vacios_mobile" in app.blueprints
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 12
    response = client.get("/clasificacion-vacios/?desde=2026-12-31")
    assert response.location == "https://deposito.example.com/clasificacion-vacios/?desde=2026-12-31"
    assert client.post("/clasificacion-vacios/planificar", data={"x":"y"}).status_code == 409


@pytest.mark.parametrize("mode, workers, migrations", [("deposito", 1, 0), ("admin", 2, 1)])
def test_startup_owns_scheduler_only_in_admin(monkeypatch, mode, workers, migrations):
    from scripts import start_server
    monkeypatch.setenv("APP_PORTAL", mode)
    monkeypatch.setenv("WEB_CONCURRENCY", "1")
    monkeypatch.setattr(start_server, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setattr(start_server.signal, "signal", lambda *a: None)
    launches, bootstraps = [], []
    class Child:
        def poll(self): return 0
        def wait(self, **kw): return 0
    def launch(command):
        launches.append(command)
        return Child()
    monkeypatch.setattr(start_server.subprocess, "Popen", launch)
    monkeypatch.setattr(start_server.subprocess, "run", lambda *a, **kw: bootstraps.append(a))
    start_server.main()
    assert len(launches) == workers
    assert len(bootstraps) == migrations
    assert any("scripts/run_scheduler.py" in cmd for cmd in launches) == (mode == "admin")


def test_warehouse_screens_render_in_independent_shell(portal):
    from datetime import date
    from flask import render_template, session
    app, actor = portal
    with app.test_request_context("/deposito/"):
        session.update(user_id=actor["id"], web_user=actor["usuario"])
        rendered = render_template("vacios/plan.html", empresa_id=3, today=date(2026,12,31), branches=[], employees=[])
        assert "deposito-header" in rendered
        assert "cv-plan" in rendered
        assert "/empleados/" not in rendered
        assert "csrf_token" in rendered


def test_portal_does_not_require_or_touch_mobile_signing_key(portal, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "")
    def unexpected(app):
        pytest.fail("Warehouse must not update the shared mobile JWT fingerprint")
    monkeypatch.setattr(app_module, "_check_jwt_secret_integrity", unexpected)
    app = app_module.create_app()
    assert app.test_client().get("/deposito/login").status_code == 200
    assert "mobile_v1" not in app.blueprints
