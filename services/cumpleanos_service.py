"""Cumpleaños: una notificación por homenajeado, destinatario y fecha, sin publicar edad."""
import calendar
import datetime as dt

from repositories import carga_repository as db
from services import push_reglas_service as reglas
from services import push_service
from services.carga_service import now_local


def avisar(ahora=None):
    ahora = ahora or now_local()
    hoy = ahora.date()
    # El 29 de febrero se celebra el 28 en los años no bisiestos.
    dias = [hoy.day]
    if hoy.month == 2 and hoy.day == 28 and not calendar.isleap(hoy.year):
        dias.append(29)
    placeholders = ','.join(['%s'] * len(dias))
    with db.transaction(read_only=True) as c:
        cumpleaneros = db.all_rows(c, f'''SELECT id, empresa_id, nombre, apellido
            FROM empleados WHERE activo=1 AND fecha_nacimiento IS NOT NULL
            AND MONTH(fecha_nacimiento)=%s AND DAY(fecha_nacimiento) IN ({placeholders})
            ORDER BY empresa_id, id''', (hoy.month, *dias))
    nuevos = 0
    for persona in cumpleaneros:
        empresa = persona['empresa_id']
        regla = reglas.regla(empresa, 'cumpleanos')
        if not regla['activo'] or 'empresa' not in regla['destinatarios']:
            continue
        hora = regla['parametro'] if regla['parametro'] is not None else 8
        if ahora.hour < hora:
            continue
        clave = f"cumpleanos:{empresa}:{hoy.isoformat()}:{persona['id']}"
        nombre = ' '.join(str(persona.get(campo) or '').strip() for campo in ('nombre', 'apellido')).strip()
        cuerpo = f'Hoy es el cumpleaños de {nombre}. ¡Feliz cumpleaños!'
        with db.transaction() as c:
            destinatarios = db.all_rows(c, '''SELECT e.id FROM empleados e
                WHERE e.empresa_id=%s AND e.activo=1 AND NOT EXISTS (
                    SELECT 1 FROM empleado_notificaciones n
                    WHERE n.empresa_id=e.empresa_id AND n.empleado_id=e.id AND n.clave=%s)
                ORDER BY e.id''', (empresa, clave))
            nuevos += push_service.encolar(c, empresa, [e['id'] for e in destinatarios],
                'cumpleanos', 'Cumpleaños de hoy', cuerpo,
                {'fecha': hoy.isoformat(), 'ruta': '/notificaciones',
                 'vence_at': dt.datetime.combine(hoy + dt.timedelta(days=1), dt.time()).isoformat()},
                clave)
    return nuevos
