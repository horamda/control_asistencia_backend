# Avisos de cumpleaños

A las **08:00 de Argentina**, todos los empleados activos de la misma empresa
reciben un aviso por cada compañero que cumple años, incluido el propio cumpleañero.
Se usa la **fecha de nacimiento** cargada en Empleados; no hace falta crear un
comunicado. Solo participan cumpleañeros activos con fecha cargada.

El aviso se guarda en la campana de la app, dentro de Comunicados, y llega por push
a los dispositivos registrados con notificaciones habilitadas. No se publica edad
ni año de nacimiento. Al tocarlo se abre la bandeja de notificaciones.

La regla **Cumpleaños**, en **Comunicados → Configuración** (`/comunicados/configuracion`), permite
desactivar el aviso o cambiar la hora (0 a 23). Está activa por defecto a las 8.
El push respeta el horario de silencio y vence al terminar el día; la campana
conserva el saludo aunque Firebase no esté configurado.

El scheduler comprueba los cumpleaños cada cinco minutos y al iniciar. Si se
reinicia después de las 8, recupera los de ese mismo día. Las claves por fecha,
cumpleañero y destinatario evitan duplicados; nunca recupera cumpleaños de ayer.
Los nacidos el 29 de febrero se avisan el 28 en años no bisiestos.

No requiere migración ni una nueva versión de la app. Requiere desplegar el
backend y su proceso scheduler, que ya se inicia con `scripts/start_server.py`.
Las pruebas no envían mensajes a empleados reales.
