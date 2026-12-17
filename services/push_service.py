"""Notificaciones push con Firebase Cloud Messaging (API HTTP v1), para Android y la app web.

Configuracion (sin credenciales no se encola push; la bandeja funciona igualmente):
  FIREBASE_SERVICE_ACCOUNT      JSON de la cuenta de servicio (o FIREBASE_SERVICE_ACCOUNT_B64 en base64)
  FIREBASE_WEB_CONFIG           JSON de configuracion web de Firebase (apiKey, projectId, ...), publico
  FIREBASE_WEB_VAPID_KEY        clave publica VAPID para web push, publica
  FRONTEND_WEB_URL              URL de la app web, para abrir la pantalla al tocar la notificacion

Flujo: el panel encola (push_envios) y el scheduler envia cada minuto, asi las pantallas no esperan a
Firebase. Los tokens que Firebase da por invalidos se desactivan solos."""

import base64
import datetime as dt
import hashlib
import hmac
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

import jwt

from repositories import carga_repository as db
from services import notificaciones_service as notificaciones
from services import push_reglas_service as reglas_push
from services.carga_service import CargaError as Error, now_local

logger = logging.getLogger(__name__)

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
PLATAFORMAS = ("android", "web")
MAX_INTENTOS = 3
# Canal con el sonido propio de FichaYa (res/raw/fichaya en la app). En Android 8+ el sonido es del canal y
# no se puede cambiar en uno ya creado: por eso es un canal nuevo. Una app vieja sin este canal usa el canal
# por defecto del manifest y el sonido del sistema.
CANAL_ANDROID = "fichaya"
SONIDO_ANDROID = "fichaya"
# Urgentes (salida sin fichar, reunion por empezar): canal aparte con prioridad maxima y vibracion mas larga.
# Los tipos salen de las reglas marcadas como urgentes (push_reglas_service).
CANAL_ANDROID_URGENTE = "fichaya_urgente"
TIPOS_URGENTES = frozenset(tipo for tipo, regla in reglas_push.TIPO_REGLA.items()
                           if reglas_push.POR_CLAVE[regla]["urgente"])
# Vibracion propia para Android 7 o anterior (en 8+ la define el canal que crea la app; mismos valores).
VIBRACION = ["0s", "0.18s", "0.12s", "0.18s"]
VIBRACION_URGENTE = ["0s", "0.45s", "0.2s", "0.45s", "0.2s", "0.45s"]
_token_cache = {"valor": None, "vence": 0.0}
_lock = threading.Lock()


# --- Configuracion -----------------------------------------------------------------------------

def credenciales():
    raw = os.getenv("FIREBASE_SERVICE_ACCOUNT", "").strip()
    if not raw and os.getenv("FIREBASE_SERVICE_ACCOUNT_B64", "").strip():
        try:
            raw = base64.b64decode(os.environ["FIREBASE_SERVICE_ACCOUNT_B64"]).decode("utf-8")
        except ValueError:
            logger.error("push_config_b64_invalida")
            return None
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        logger.error("push_config_json_invalido")
        return None
    if not all(data.get(k) for k in ("project_id", "client_email", "private_key")):
        logger.error("push_config_incompleta")
        return None
    return data


def activo():
    return credenciales() is not None


def config_web():
    """Datos publicos para que la app web se registre (no incluye secretos)."""
    try:
        web = json.loads(os.getenv("FIREBASE_WEB_CONFIG", "") or "null")
    except ValueError:
        web = None
    return dict(activo=activo(), web=web if isinstance(web, dict) else None,
                vapid_key=os.getenv("FIREBASE_WEB_VAPID_KEY") or None, canal_android=CANAL_ANDROID,
                canal_android_urgente=CANAL_ANDROID_URGENTE)


# --- Dispositivos ------------------------------------------------------------------------------

def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def registrar_dispositivo(empleado, token, plataforma, app_version=None):
    """Alta o actualizacion del token del dispositivo. Si el token estaba a nombre de otro empleado
    (telefono compartido o cambio de sesion), pasa al empleado actual."""
    token = str(token or "").strip()
    if not 20 <= len(token) <= 1024:
        raise Error("Token de notificaciones inválido.")
    plataforma = str(plataforma or "").strip().lower()
    if plataforma not in PLATAFORMAS:
        raise Error("Plataforma inválida (android o web).")
    ahora = now_local()
    with db.transaction() as c:
        c.execute(
            """INSERT INTO push_dispositivos (empresa_id, empleado_id, token, token_hash, plataforma, app_version,
                                              activo, creado_at, ultimo_uso_at)
               VALUES (%s,%s,%s,%s,%s,%s,1,%s,%s)
               ON DUPLICATE KEY UPDATE empresa_id=VALUES(empresa_id), empleado_id=VALUES(empleado_id),
                 plataforma=VALUES(plataforma), app_version=VALUES(app_version), activo=1, error=NULL,
                 ultimo_uso_at=VALUES(ultimo_uso_at)""",
            (empleado["empresa_id"], empleado["id"], token, _hash(token), plataforma,
             (str(app_version)[:40] if app_version else None), ahora, ahora))
    return dict(registrado=True, activo=activo())


def quitar_dispositivo(empleado, token):
    """Al cerrar sesion: el dispositivo deja de recibir avisos de este empleado."""
    with db.transaction() as c:
        c.execute("UPDATE push_dispositivos SET activo=0 WHERE token_hash=%s AND empleado_id=%s",
                  (_hash(str(token or "").strip()), empleado["id"]))
        return c.rowcount > 0


# --- Cola ----------------------------------------------------------------------------------------

def encolar(c, empresa_id, empleado_ids, tipo, titulo, cuerpo, datos=None, clave=None, regla=None, bandeja=None, *, push=True):
    """Registra el aviso dentro de la transaccion del llamador: la notificacion de la bandeja (si el tipo va a la
    bandeja; notificaciones_service) y, con Firebase configurado, el push en la cola con su notificacion_id.
    clave evita duplicados en los dos (se le suma el empleado). Devuelve cuantos avisos nuevos registro.

    La regla de la empresa (push_reglas_service; por defecto la del tipo) decide si el aviso esta activo (si no lo
    esta, no hay push ni bandeja) y si el push sale ahora, al terminar el horario de silencio o en el proximo
    resumen (lote). La bandeja se actualiza siempre al momento. bandeja=False: solo push (recordatorios).
    Para tareas y vacíos la regla silencia solo el push: conserva su bandeja. push=False: solo bandeja."""
    ids = sorted({int(i) for i in empleado_ids or [] if i})
    if not ids:
        return 0
    clave_regla = regla or reglas_push.TIPO_REGLA.get(tipo)
    enviar, programado, lote = reglas_push.planificar(empresa_id, clave_regla) if clave_regla else (True, None, None)
    # Operational inbox entries survive muted pushes; the app reads current state
    # independently of delivery. Other modules retain their existing semantics.
    operativo = tipo in ('tarea_diaria', 'vacios_asignacion')
    if not enviar and not operativo:
        return 0
    if operativo:
        datos = dict(datos or {})
        datos.setdefault('vence_at', (now_local() + dt.timedelta(days=1)).isoformat())
    guardar = notificaciones.en_bandeja(tipo) if bandeja is None else bandeja
    notificacion_de, nuevas = (notificaciones.guardar(c, empresa_id, ids, tipo, titulo, cuerpo, datos, clave)
                               if guardar else ({}, 0))
    if not push or not enviar or not activo():
        return nuevas
    ahora = now_local()
    base = {k: str(v) for k, v in (datos or {}).items() if v is not None}
    nuevos = 0
    for eid in ids:
        datos_empleado = dict(base, notificacion_id=str(notificacion_de[eid])) if eid in notificacion_de else base
        c.execute("""INSERT IGNORE INTO push_envios (empresa_id, empleado_id, tipo, clave, titulo, cuerpo, datos,
                                                    estado, creado_at, programado_para, lote)
                     VALUES (%s,%s,%s,%s,%s,%s,%s,'pendiente',%s,%s,%s)""",
                  (empresa_id, eid, tipo, f"{clave}:{eid}"[:150] if clave else None, titulo[:120], cuerpo[:500],
                   json.dumps(datos_empleado, ensure_ascii=False), ahora, programado, lote))
        nuevos += c.rowcount
    return max(nuevos, nuevas)


def encolar_ahora(empresa_id, empleado_ids, tipo, titulo, cuerpo, datos=None, clave=None, regla=None, bandeja=None):
    """Igual que encolar, en su propia transaccion. Un error nunca rompe la accion del panel o la app.
    Corre aunque Firebase no este configurado: la bandeja no depende del push."""
    try:
        with db.transaction() as c:
            return encolar(c, empresa_id, empleado_ids, tipo, titulo, cuerpo, datos, clave, regla, bandeja)
    except Exception:
        logger.warning("push_encolar_error", exc_info=True, extra={"extra": {"tipo": tipo}})
        return 0


# --- Acuses: la app confirma recibido / abierto -------------------------------------------------------

ACUSE_EVENTOS = ("recibido", "abierto")


def firma_acuse(envio_id):
    """Firma que viaja en el push (data.acuse). La app la devuelve sin JWT: asi confirma aunque este cerrada
    o con la sesion vencida, y nadie puede marcar envios ajenos. Usa SECRET_KEY porque el scheduler que envia
    no corre dentro de Flask."""
    clave = str(os.getenv("SECRET_KEY") or "").encode()
    if not clave:
        return None
    return hmac.new(clave, f"push-acuse:{int(envio_id)}".encode(), hashlib.sha256).hexdigest()[:32]


def registrar_acuse(envio_id, firma, evento):
    """Marca la primera vez que el aviso llego al celular o que lo tocaron (abierto implica recibido)."""
    if evento not in ACUSE_EVENTOS:
        raise Error("Evento inválido (recibido o abierto).")
    try:
        envio_id = int(envio_id)
    except (TypeError, ValueError):
        raise Error("Acuse inválido.") from None
    esperada = firma_acuse(envio_id)
    if not esperada or not hmac.compare_digest(str(firma or ""), esperada):
        raise Error("Acuse inválido.", 403)
    ahora = now_local().replace(microsecond=0)
    with db.transaction() as c:
        fila = db.one(c, "SELECT lote, empleado_id FROM push_envios WHERE id=%s", (envio_id,))
        if not fila:
            return {"ok": True}
        # Un resumen salio como un solo aviso: el acuse vale para todos los envios que junto.
        donde, args = "id=%s", [envio_id]
        if fila["lote"]:
            donde, args = "(id=%s OR (lote=%s AND empleado_id=%s))", [envio_id, fila["lote"], fila["empleado_id"]]
        if evento == "abierto":
            c.execute(f"""UPDATE push_envios SET recibido_at=COALESCE(recibido_at, %s), abierto_at=COALESCE(abierto_at, %s)
                          WHERE {donde}""", (ahora, ahora, *args))
        else:
            c.execute(f"UPDATE push_envios SET recibido_at=COALESCE(recibido_at, %s) WHERE {donde}", (ahora, *args))
    return {"ok": True}


# --- Envio (FCM HTTP v1) ---------------------------------------------------------------------------

def _post(url, data, headers, timeout=10):
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (URLs de Google fijas)
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            cuerpo = json.loads(exc.read().decode("utf-8") or "{}")
        except ValueError:
            cuerpo = {}
        return exc.code, cuerpo


def _access_token(cred):
    """Token OAuth de la cuenta de servicio (JWT RS256 firmado), cacheado hasta 5 min antes de vencer."""
    with _lock:
        if _token_cache["valor"] and _token_cache["vence"] > time.time() + 300:
            return _token_cache["valor"]
        ahora = int(time.time())
        token_uri = cred.get("token_uri") or "https://oauth2.googleapis.com/token"
        assertion = jwt.encode({"iss": cred["client_email"], "scope": SCOPE, "aud": token_uri, "iat": ahora,
                                "exp": ahora + 3600}, cred["private_key"], algorithm="RS256")
        status, data = _post(token_uri, urllib.parse.urlencode(
            {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}).encode(),
            {"Content-Type": "application/x-www-form-urlencoded"})
        if status != 200 or not data.get("access_token"):
            raise RuntimeError(f"No se pudo autenticar con Firebase ({status}): {data.get('error_description') or data.get('error')}")
        _token_cache.update(valor=data["access_token"], vence=time.time() + int(data.get("expires_in", 3600)))
        return _token_cache["valor"]


def _mensaje(token, titulo, cuerpo, datos):
    urgente = datos.get("tipo") in TIPOS_URGENTES
    notificacion_android = {
        "channel_id": CANAL_ANDROID_URGENTE if urgente else CANAL_ANDROID,
        "sound": SONIDO_ANDROID,
        "default_vibrate_timings": False,
        "vibrate_timings": VIBRACION_URGENTE if urgente else VIBRACION,
    }
    if urgente:
        notificacion_android["notification_priority"] = "PRIORITY_MAX"
    mensaje = {
        "token": token,
        "notification": {"title": titulo, "body": cuerpo},
        "data": datos,
        "android": {"priority": "HIGH", "notification": notificacion_android},
    }
    imagen = datos.get("imagen") or ""
    if imagen.startswith("https://"):
        # Android: miniatura a la derecha y la imagen grande al expandir. Web: imagen grande.
        mensaje["notification"]["image"] = imagen
    base = (os.getenv("FRONTEND_WEB_URL") or "").rstrip("/")
    if base.startswith("https://"):
        mensaje["webpush"] = {"fcm_options": {"link": base + datos.get("ruta", "/")}}
    if datos.get('vence_at'):
        ttl = max(0, min(2419200, int((dt.datetime.fromisoformat(datos['vence_at']) - now_local()).total_seconds())))
        mensaje['android']['ttl'] = f'{ttl}s'
        mensaje.setdefault('webpush', {})['headers'] = {'TTL': str(ttl)}
    return {"message": mensaje}


def enviar_a_token(cred, token, titulo, cuerpo, datos):
    """Devuelve (ok, error, invalido). invalido=True si Firebase indica que el token ya no sirve."""
    if datos.get('vence_at') and dt.datetime.fromisoformat(datos['vence_at']) <= now_local():
        return False, 'Aviso vencido', False
    status, data = _post(
        f"https://fcm.googleapis.com/v1/projects/{cred['project_id']}/messages:send",
        json.dumps(_mensaje(token, titulo, cuerpo, datos)).encode("utf-8"),
        {"Authorization": f"Bearer {_access_token(cred)}", "Content-Type": "application/json; charset=utf-8"})
    if status == 200:
        return True, None, False
    error = data.get("error") or {}
    codigos = {d.get("errorCode") for d in error.get("details") or [] if isinstance(d, dict)}
    invalido = status == 404 or "UNREGISTERED" in codigos or (status == 400 and "INVALID_ARGUMENT" in codigos)
    return False, f"{status} {error.get('status') or ''} {error.get('message') or ''}".strip()[:255], invalido


def _grupos(pendientes):
    """Los envios de un mismo resumen (lote) y empleado salen juntos, en un solo aviso."""
    grupos, por_lote = [], {}
    for envio in pendientes:
        if not envio.get("lote"):
            grupos.append([envio])
            continue
        clave = (envio["empleado_id"], envio["lote"])
        if clave not in por_lote:
            por_lote[clave] = []
            grupos.append(por_lote[clave])
        por_lote[clave].append(envio)
    return grupos


def _contenido(envios):
    """(titulo, cuerpo, datos) del aviso. Varios del mismo resumen se cuentan por tipo en uno solo."""
    primero = envios[0]
    try:
        datos = json.loads(primero["datos"] or "{}")
    except ValueError:
        datos = {}
    datos = dict(datos, tipo=primero["tipo"])
    if len(envios) == 1:
        return primero["titulo"], primero["cuerpo"], datos
    cantidad = len(envios)
    # Un resumen junta varias notificaciones: sin notificacion_id, la app abre la bandeja (o data.ruta).
    datos.pop("notificacion_id", None)
    revisiones = all(e["tipo"] == "revision_pendiente" for e in envios)
    titulo = f"Tenés {cantidad} solicitudes para revisar" if revisiones else f"Tenés {cantidad} avisos nuevos"
    cuerpo = ", ".join(f"{t} ({n})" if n > 1 else t for t, n in Counter(e["titulo"] for e in envios).items())
    datos["cantidad"] = cantidad
    return titulo, cuerpo[:500], datos


def procesar_cola(limite=200, *, enviar=None):
    """Envia los avisos pendientes cuya hora llego (programado_para). Llamado por el scheduler cada minuto."""
    enviar = enviar or enviar_a_token  # se resuelve al llamar (no al definir la funcion)
    cred = credenciales()
    if not cred:
        return dict(enviados=0, errores=0, sin_dispositivo=0)
    resumen = dict(enviados=0, errores=0, sin_dispositivo=0)
    ahora = now_local()
    with db.transaction() as c:
        # Un envio que quedo 'enviando' (proceso cortado a mitad) vuelve a la cola.
        c.execute("""UPDATE push_envios SET estado='reintentar'
                     WHERE estado='enviando' AND COALESCE(programado_para, creado_at) < %s""",
                  (ahora - dt.timedelta(minutes=10),))
        pendientes = db.all_rows(c, """SELECT * FROM push_envios
                                       WHERE estado IN ('pendiente','reintentar') AND intentos < %s
                                         AND (programado_para IS NULL OR programado_para <= %s)
                                       ORDER BY id LIMIT %s""", (MAX_INTENTOS, ahora, int(limite)))
    for grupo in _grupos(pendientes):
        # Reserva atomica: si otro proceso (scheduler / boton de prueba) ya lo tomo, se saltea.
        reservados = []
        for candidato in grupo:
            with db.transaction() as c:
                c.execute("UPDATE push_envios SET estado='enviando' WHERE id=%s AND estado IN ('pendiente','reintentar')",
                          (candidato["id"],))
                if c.rowcount:
                    from services.operaciones_avisos_service import preparar_envio
                    replacement, reason, deferred = preparar_envio(c, candidato, now_local())
                    if reason:
                        c.execute("UPDATE push_envios SET estado='descartado',error=%s WHERE id=%s", (reason, candidato['id']))
                    elif deferred:
                        c.execute("UPDATE push_envios SET estado='pendiente',programado_para=%s WHERE id=%s", (deferred, candidato['id']))
                    else:
                        reservados.append(replacement or candidato)
        if not reservados:
            continue
        envio = reservados[0]
        with db.transaction(read_only=True) as c:
            dispositivos = db.all_rows(c, "SELECT id, token FROM push_dispositivos WHERE empresa_id=%s AND empleado_id=%s AND activo=1",
                                       (envio["empresa_id"], envio["empleado_id"]))
        if not dispositivos:
            estado, error, ok = "sin_dispositivo", None, 0
            resumen["sin_dispositivo"] += 1
        else:
            titulo, cuerpo, datos = _contenido(reservados)
            datos = {str(k): str(v) for k, v in datos.items()}
            firma = firma_acuse(envio["id"])
            if firma:
                datos.update(envio_id=str(envio["id"]), acuse=firma)
            ok, errores = 0, []
            for d in dispositivos:
                try:
                    exito, error, invalido = enviar(cred, d["token"], titulo, cuerpo, datos)
                except Exception as exc:  # red, autenticacion
                    exito, error, invalido = False, str(exc)[:255], False
                if exito:
                    ok += 1
                else:
                    errores.append(error)
                    if invalido:
                        with db.transaction() as c:
                            c.execute("UPDATE push_dispositivos SET activo=0, error=%s WHERE id=%s", (error, d["id"]))
            if ok:
                estado, error = "enviado", None
                resumen["enviados"] += 1
            else:
                estado = "reintentar" if envio["intentos"] + 1 < MAX_INTENTOS else "error"
                error = (errores[0] if errores else None)
                resumen["errores"] += 1
        with db.transaction() as c:
            for fila in reservados:
                c.execute("""UPDATE push_envios SET estado=%s, error=%s, intentos=intentos+1, dispositivos=%s,
                             enviado_at=%s WHERE id=%s""",
                          (estado, error, ok, now_local() if estado == "enviado" else None, fila["id"]))
    if any(resumen.values()):
        logger.info("push_cola", extra={"extra": resumen})
    return resumen


# --- Panel ------------------------------------------------------------------------------------------

def estado_panel(who):
    cred = credenciales()
    with db.transaction(read_only=True) as c:
        dispositivos = db.all_rows(c, """SELECT plataforma, COUNT(*) AS n, COUNT(DISTINCT empleado_id) AS empleados
                                         FROM push_dispositivos WHERE empresa_id=%s AND activo=1 GROUP BY plataforma""",
                                   (who["empresa_id"],))
        envios = db.all_rows(c, """SELECT p.*, e.apellido, e.nombre FROM push_envios p
                                   LEFT JOIN empleados e ON e.id = p.empleado_id
                                   WHERE p.empresa_id=%s ORDER BY p.id DESC LIMIT 30""", (who["empresa_id"],))
        resumen = {row["estado"]: int(row["n"]) for row in db.all_rows(
            c, """SELECT estado, COUNT(*) AS n FROM push_envios WHERE empresa_id=%s AND creado_at >= %s GROUP BY estado""",
            (who["empresa_id"], now_local() - dt.timedelta(days=7)))}
        con_dispositivo = db.all_rows(c, """SELECT DISTINCT e.id, e.apellido, e.nombre, e.legajo FROM empleados e
                                            JOIN push_dispositivos d ON d.empleado_id = e.id AND d.activo = 1
                                            WHERE e.empresa_id=%s ORDER BY e.apellido, e.nombre""", (who["empresa_id"],))
    web = config_web()
    return dict(activo=cred is not None, project_id=cred.get("project_id") if cred else None,
                web_configurada=bool(web["web"] and web["vapid_key"]), frontend_url=os.getenv("FRONTEND_WEB_URL") or None,
                dispositivos=dispositivos, envios=envios, resumen=resumen, con_dispositivo=con_dispositivo)


def enviar_prueba(who, empleado_id):
    if not activo():
        raise Error("Firebase no está configurado.")
    with db.transaction() as c:
        empleado = db.one(c, "SELECT id FROM empleados WHERE id=%s AND empresa_id=%s", (int(empleado_id), who["empresa_id"]))
        if not empleado:
            raise Error("Empleado inválido.")
        encolar(c, who["empresa_id"], [empleado["id"]], "prueba", "Notificación de prueba",
                "Si ves este mensaje, las notificaciones de FichaYa funcionan en este dispositivo.", {"ruta": "/"})
    return procesar_cola(limite=50)
