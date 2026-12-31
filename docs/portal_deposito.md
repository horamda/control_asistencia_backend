# Portal de Depósito

El mismo repositorio puede iniciar dos servicios: administración/API (predeterminado) y Depósito (`APP_PORTAL=deposito`). Ambos usan la misma base y los mismos servicios de negocio. No se copian empleados, asignaciones, aprobaciones ni fotos (estas evidencias se leen de la base).

## Accesos y alcance

- `/deposito/`: inicio propio; `/deposito/login`: ingreso; POST `/deposito/logout`: salida con CSRF.
- Clasificación de vacíos, tareas diarias y validación de carga conservan sus URLs y reglas.
- El servicio Depósito solo registra esos tres módulos, autenticación, portada y rutas técnicas de salud. No registra administración de empleados, usuarios ni APIs móviles.
- Usa usuarios de la tabla `usuarios` y permisos existentes por módulo/acción. Un usuario sin ningún permiso de lectura de Almacén no puede iniciar sesión en este portal. No se otorgan permisos nuevos automáticamente.
- Los supervisores conservan el alcance de su empresa; un administrador mantiene su selector de empresas. Esta versión no agrega restricciones por sucursal: los filtros de sucursal no equivalen a permisos. Para restringir supervisores a depósitos específicos se requiere modelar y aplicar esa autorización en consultas y operaciones.
- Validación de carga requiere su permiso específico; no se concede por ser supervisor.
- La cookie independiente se llama `fichaya_deposito_session`, es host-only y conserva la política segura/HTTP-only de la aplicación.

## Despliegue desde el mismo repositorio

1. Crear un segundo servicio con el mismo repo, rama, directorio raíz del repo (este repositorio ya contiene el backend en su raíz), Dockerfile y comando predeterminado (`python scripts/start_server.py`).
2. Definir `APP_PORTAL=deposito` en ese servicio. Conectar las mismas variables de base del backend. Configurar una `SECRET_KEY` propia y las variables requeridas por la configuración existente (entorno y conexión). No publicar secretos en el repositorio. El portal no requiere `JWT_SECRET` ni modifica la huella de la clave móvil.
3. Usar HTTPS y `SESSION_COOKIE_SECURE=1` en producción. Asignar dominio propio al servicio. Si se usan varios workers, mantener el almacenamiento compartido del rate limit. Revisar el presupuesto de conexiones MySQL para ambos servicios.
4. El proceso Depósito no ejecuta migraciones de arranque ni inicia schedulers. Esas tareas continúan exclusivamente en el backend principal. Desplegar primero el backend cuando existan cambios de esquema.
5. Verificar `/healthz`, login y una operación completa con un supervisor autorizado. La app Flutter conserva la URL de API actual.
6. En el backend principal, definir `PORTAL_DEPOSITO_URL=https://dominio-del-deposito` (origen sin barra final). El menú ofrece un único acceso al portal. Los enlaces GET antiguos conservan ruta y filtros y redirigen; los POST antiguos se rechazan, sin reenviar formularios o tokens CSRF entre dominios.

Sin `PORTAL_DEPOSITO_URL`, `/deposito/` funciona en el servicio actual con presentación propia y sesión compartida con el panel. Esto permite probar antes de separar el despliegue. La independencia de proceso y cookie se activa en el segundo servicio con `APP_PORTAL=deposito`.

## Verificación

`venv/Scripts/python.exe -m pytest tests/test_deposito_portal.py tests/test_app_security.py tests/test_web_permission_decorators.py tests/test_web_permissions_service.py`

Las pruebas usan dobles de autenticación y base: no modifican producción. Cubren aislamiento de rutas, CSRF, usuarios inactivos, permisos de aprobación, alcance de empresa y redirección de accesos anteriores.


## Servicio de producción

Proyecto: `AppAsistenciaPersonal`, entorno `production`.
Servicio: `fichaya-deposito`, conectado a `horamda/control_asistencia_backend`, rama `main`.
URL: https://fichaya-deposito-production.up.railway.app

Las variables DB y Firebase referencian el servicio `control-asistencia-backend`; la clave de sesión es propia del portal. Flutter continúa usando el backend original.
