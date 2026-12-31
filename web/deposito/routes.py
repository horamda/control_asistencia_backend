"""Independent warehouse presentation; operations reuse the existing services."""
from flask import Blueprint, abort, current_app, redirect, render_template, request, session, url_for
from web.auth.decorators import can_access_module, _cached_web_user


deposito_bp = Blueprint("deposito", __name__, url_prefix="/deposito")
MODULES = (
    ("clasificacion_vacios", "Clasificación de vacíos", "Asigná pallets, revisá avances y aprobá la producción.", "vacios_web.index"),
    ("tareas_diarias", "Tareas diarias", "Planificá el trabajo y consultá tiempos y evidencias.", "tareas_web.index"),
    ("validacion_carga", "Validación de carga", "Revisá controles, fotos y resultados de cada carga.", "carga_web.index"),
)
WAREHOUSE_BLUEPRINTS = {"deposito", "vacios_web", "tareas_web", "carga_web"}


def portal_request():
    return current_app.config.get("APP_PORTAL") == "deposito" or request.blueprint in WAREHOUSE_BLUEPRINTS


def allowed(user_id):
    return any(can_access_module(user_id, code) for code, *_ in MODULES)


@deposito_bp.app_context_processor
def context():
    if not portal_request():
        return {}
    return {"deposito_portal": True, "deposito_modules": MODULES}


@deposito_bp.before_app_request
def warehouse_login_required():
    if current_app.config.get("APP_PORTAL") == "admin" and current_app.config.get("PORTAL_DEPOSITO_URL"):
        return
    if request.blueprint not in WAREHOUSE_BLUEPRINTS or request.endpoint in {"deposito.login", "deposito.logout"}:
        return
    if not session.get("user_id"):
        return redirect(url_for("deposito.login"))
    user = _cached_web_user(session["user_id"])
    if not user or not user.get("activo") or not allowed(user["id"]):
        abort(403)


@deposito_bp.get("/")
def home():
    return render_template("deposito/index.html")


@deposito_bp.route("/login", methods=["GET", "POST"])
def login():
    from web.auth.web_auth_routes import login as shared_login
    return shared_login(warehouse=True)


@deposito_bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("deposito.login"))
