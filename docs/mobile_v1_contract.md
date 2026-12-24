# Contrato API Mobile v1

Version de contrato: 1.65.1

- **Actualización documental (1.65.1, 23/12/2026):** se documenta `POST /me/dispositivo`, que la app ya usa, y el OpenAPI incorpora esa ruta y `GET /me/compromiso`. No cambian rutas, campos ni validaciones: Flutter no requiere adaptación. Ver [estado del dispositivo](#37c-post-apiv1mobilemedispositivo).

- **Tareas diarias sin fecha de fin (1.65.0, 19/12/2026):** se programan de lunes a sábado y continúan automáticamente, sin activar la repetición de otras frecuencias. Flutter consume las ejecuciones concretas del servidor; no genera recurrencias ni descarta registros históricos de domingos. No cambian endpoints ni campos JSON. Ver [contrato de tareas](tareas_diarias_mobile.md#repetición-diaria-sin-fecha-de-fin-1650).

- **Planificación de vacíos por tipo (1.64.0):** supervisor define cantidad/tipo/operario. Cada combinación genera otra asignación con `modo_registro:por_tipo` y `tipo_fijado:true`. Iniciar sin selección; finalizar sin desglose. La bandeja agrega tipo y cantidad para mostrar tarjetas independientes. Flujo anterior solo para registros anteriores. Ver [contrato vigente](vacios_mobile.md).

- **Objetivos de vacíos desde KPIs (1.63.0):** `/vacios/config` agrega `objetivo_general`; el detalle y respuestas de acciones agregan `objetivo_general` y `kpi_productividad`. Flutter utiliza el objetivo anual y semáforo del servidor, sin fijar 4,5. Ver [contrato de vacíos](vacios_mobile.md#objetivo-anual-y-semáforo-mobile-1630).

- **Vacíos por tramos (1.62.0):** cantidades y tiempos por propios, competencia y mixtos; objetivos versionados; nueva acción `cambiar_tipo`, cierre con `desglose` obligatorio y reportes con `tramo_id`. Una tarjeta por asignación. Requiere adaptar solicitudes Flutter; ver [contrato vigente](vacios_mobile.md).

- **Varias ejecuciones diarias por horario (1.61.0):** cada horario de una tarea genera una asignación independiente. Listado, detalle y bandeja unificada incorporan `hora_programada`, `programada_at` y `atrasada`. Las tareas sin horario siguen vigentes. El cronómetro se inicia con la acción del empleado. Ver [guía Flutter](fichaya_almacen_flutter.md#horarios-y-varias-ejecuciones-del-mismo-día-1610).

- **Periodicidad de tareas (1.60.0):** diaria, semanal, quincenal, mensual, bimestral, trimestral, semestral y anual. Quincenal: cada 15 días; domingo pasa al lunes siguiente, conservando la fecha de referencia. La planificación se calcula en el servidor; Flutter sigue recibiendo asignaciones concretas, sin nuevos endpoints de ejecución. Ver [guía de entrega](fichaya_almacen_flutter.md).

**Entrega para Flutter — Almacén:** [guía de implementación y verificación](fichaya_almacen_flutter.md), [tareas diarias](tareas_diarias_mobile.md), [clasificación de vacíos](vacios_mobile.md). Estos documentos cubren el contrato de Almacén; no asumir que sus rutas están incluidas en el OpenAPI general de versiones anteriores.

- **Anulación de asignaciones (1.59.0):** tareas y vacíos incorporan estado terminal `cancelada`, `motivo_anulacion`, `anulada_at` y `anulada_por`. Solo el panel puede anular; Flutter muestra el motivo y bloquea la ejecución. Requiere migración `20261215_04_anular_asignaciones`. Ver [tareas](tareas_diarias_mobile.md) y [vacíos](vacios_mobile.md).

- **Tareas diarias (1.58.0):** catálogo, planificador semanal administrativo, frecuencias diaria/semanal/mensual, tiempos, pausas y evidencias. API `/api/v1/mobile/tareas` y bandeja unificada con vacíos. Ver [contrato e integración Flutter](tareas_diarias_mobile.md). Flutter se implementa por separado.

- **Tipo de envases informado por el operario (1.57.0):** el supervisor solo asigna pallets totales. Cada asignación comienza con `tipo:null`; `POST /vacios/asignaciones/{id}/iniciar` requiere `tipo_envases` (`propios`, `competencia`, `mixtos`). En 1.62.0 esta regla solo aplica a registros históricos; los nuevos usan tramos. Requiere migración `20261215_02_vacios_tipo_operario`. Ver [contrato FichaYA](vacios_mobile.md).

- **Clasificación de vacíos (1.56.0):** asignaciones del supervisor, cronómetro persistente, pausas con motivos, cierre de cantidades reales y reportes con fotos obligatorias para faltantes. Nueva API `/api/v1/mobile/vacios`. Ver [contrato e integración FichaYA](vacios_mobile.md). Requiere migración del backend antes de habilitar el acceso en Flutter.

- **Índice de compromiso (1.55.0):** `GET /me/compromiso?anio=` con el índice del área (sector en su sucursal), de su sucursal y de su empresa, más el año anterior. Ver [compromiso](#37b-get-apiv1mobilemecompromisoanioyyyy).
- **Aviso de ingreso sin fichar (1.54.0):** push `ingreso_pendiente` al empleado e `ingreso_equipo` a su jefe directo. Ver [push](push_mobile.md#contenido-de-cada-aviso).
- **Calidad de la ubicación al fichar (1.54.0):** `POST /me/fichadas/scan`, `/entrada` y `/salida` aceptan tres campos opcionales, `gps_precision_m`, `gps_simulada` y `gps_edad_s`. Se guardan con la fichada para el control en el panel y no cambian la validación del radio. Ver [scan](#10-post-apiv1mobilemefichadasscan).
- **Vacaciones por semanas y Mi equipo (1.53.0):** semanas completas con la regla del lunes feriado, solicitudes con varias tandas, cancelaciones con aprobación y vista de jefes y dueños. Ver [vacaciones](vacaciones_mobile.md).
- **Mis reuniones: calendario, dashboard y evolución (1.52.0):** `/reuniones/calendario?mes=`, `/reuniones/estadisticas?mes=` y `/reuniones/estadisticas/evolucion`; `/reuniones/proximas` con `semanas`, `proxima` y `hay_proximas`. Ver [reuniones](reuniones_mobile.md).
- **Bandeja de notificaciones (1.51.0):** campana persistente en `/me/notificaciones` (listado, resumen, detalle, leer y leer-todas con corte) y `data.notificacion_id` en el push. Reemplaza las alertas calculadas en la app. Ver [contrato](notificaciones_mobile.md).
- **Vibración y canal de urgentes (1.50.0):** patrón de vibración propio y canal `fichaya_urgente` para salida sin fichar y reunión por empezar. Ver [push](push_mobile.md#vibración-y-canal-de-urgentes-1500).

- **Seguridad e Higiene y configuración de avisos (1.49.0):** push al responsable de SH por reportes nuevos, a quien reportó con el resultado y al responsable de cada acción correctiva. Los avisos pueden salir en resúmenes (`data.cantidad`) o al terminar el horario de silencio de la empresa. Ver [push](push_mobile.md#configuración-por-empresa-y-resúmenes-1490).

- **Todos los avisos por push (1.48.0):** justificaciones, vacaciones, feedback y trivias se suman a la cola de push, y RR. HH. recibe `revision_pendiente` cuando un empleado envía una solicitud que puede aprobar. Ver [tipos de aviso](push_mobile.md#contenido-de-cada-aviso).

- **Acuses de push (1.47.0):** la app confirma con `POST /push/acuse` cuando el aviso llega y cuando lo tocan. Ver [push](push_mobile.md#acuses-recibido-y-abierto-1470).

- **Sonido propio en los push (1.46.0):** canal Android `fichaya` con el tono de FichaYa. Ver [push](push_mobile.md#sonido-propio-de-fichaya-146).

- **Comunicados con imagen (1.45.0):** `imagen_url` en la bandeja y el detalle, `GET /comunicados/{id}/imagen` y la imagen dentro de la notificación push. Ver [contrato](comunicados_mobile.md) y [push con imagen](push_mobile.md#notificaciones-con-imagen).

- **Comunicados y más avisos push (1.44.0):** bandeja de comunicados del panel en `/comunicados` (ver [contrato](comunicados_mobile.md)) y avisos push nuevos: salida sin fichar, EPP, viáticos, adelantos y pedidos de mercadería resueltos, recordatorio de viáticos del día 5. Ver [tipos de aviso](push_mobile.md#contenido-de-cada-aviso).

- **Push activo en producción (1.43.1):** Firebase configurado; `GET /push/config` ya devuelve `activo: true`. La app tiene que registrar el token (`POST /push/dispositivo`) y no duplicar el recordatorio local de 30 min. Ver [contrato push](push_mobile.md#estado-1431-activo-en-producción).

- **Notificaciones push (1.43.0):** Android y web con Firebase. Rutas `/api/v1/mobile/push` (config, registrar y quitar dispositivo) y avisos de reuniones. Ver [contrato push](push_mobile.md).

- **Reuniones superpuestas (1.42.0):** `/reuniones/proximas` indica en cada reunión con cuáles se pisa (`superpuesta_con`) y al asistir a una, la otra queda justificada. Ver [contrato](reuniones_mobile.md#reuniones-superpuestas-1420).

- **Reuniones: resumen semanal (1.41.0):** `/reuniones/proximas?semana=actual` trae `resumen` (reuniones, horas, registradas, pendientes, ausentes, canceladas) y `/reuniones/estadisticas` agrega `horas_asistidas`. Ver [contrato](reuniones_mobile.md#2-get-reunionesproximassemanaactual--dias7).

- **Reuniones y días no laborables (1.40.0 / 1.40.1):** las fechas que caen en un día no laborable (el calendario del reporte mensual) se posponen al siguiente día hábil u omiten, según la reunión; `/reuniones/proximas` trae `fecha_original` y `motivo_cambio` listo para mostrar. Ver [contrato](reuniones_mobile.md#días-no-laborables-1400-textos-1401).

- **Reuniones por sucursal (1.39.0):** una reunión puede hacerse en varias sucursales con lugar, hora y QR propios; las respuestas traen `sucursal_id`/`sucursal_nombre`. Ver [contrato](reuniones_mobile.md#sucursales-1390).

- **Reuniones (1.38.0):** reuniones recurrentes (diarias, semanales, mensuales) con convocados obligatorios, asistencia por QR fijo o dinámico, próximas reuniones para recordatorios y estadísticas propias. [Contrato Flutter](reuniones_mobile.md), [OpenAPI](reuniones_mobile_openapi.yaml).

- **Egreso automatico y efectividad de fichaje (1.37.0):** campos aditivos en `me/marcas`, `me/asistencias` y `me/dashboard`. Ver [seccion](#asistencias-egreso-automatico-y-efectividad-de-fichaje-1370).

Actualización documental del 08/10/2026: [selector de conceptos de viáticos](reintegros_mobile.md#catálogo-de-conceptos-integración-del-selector), manejo de conceptos desactivados e históricos. El CRUD es administrativo; mobile consume `/reintegros/config`. Sin cambios incompatibles ni nuevas rutas.

- **EPP y vestimenta:** catálogo con imágenes, talles propios, pedidos, entregas y resumen anual. [Contrato Flutter](epp_mobile.md), [OpenAPI](epp_mobile_openapi.yaml).

- Seguridad e Higiene: selección múltiple de externos registrados y nuevos, combinable con empleados. Ver [guía para web y Flutter](seguridad_higiene.md#seleccion-multiple-de-externos).

- **Viáticos y reintegros mensuales (1.35.0):** un período por empleado/mes, habilitación por sector, kilómetros informativos, odómetro opcional, conceptos del panel, comprobantes, cierre del día 15, reaperturas y recordatorios del día 5. Conserva aprobación y pago. Integración web/Flutter: [contrato completo y ejemplos](reintegros_mobile.md). OpenAPI específico: [reintegros_mobile_openapi.yaml](reintegros_mobile_openapi.yaml).

- Dashboard mobile de Seguridad e Higiene: resumen propio por tipo, comparativos anuales, días sin accidentes por empresa/sucursal/empleado y rankings con posición propia. Ver [contrato 1.33.2](seguridad_mobile_dashboard.md).
Fecha de corte: 2026-10-08
Base URL local: `http://localhost:5000`
Base URL produccion: `https://control-asistencia.up.railway.app`
Prefijo principal: `/api/v1/mobile`
Prefijos moviles complementarios: `/api/v1/feedback`, `/api/skap`

Este documento fija el contrato compartido para frontend web de empleados, Flutter web y Flutter nativo.
Fuente tecnica: `routes/mobile_v1_routes.py`, `routes/feedback_routes.py`, `routes/skap_routes.py`, `routes/carga_routes.py`, `routes/seguridad_routes.py`, `routes/reintegro_routes.py`.

## Resumen rapido

- Seguridad e Higiene admite personas externas: solo `nombre` obligatorio para una persona nueva; `empresa` opcional. Enviar `externos: [{"nombre":"Visitante"}]` o `externos: [{"id":7}]`, junto a `involucrados: []` si no hay empleados. Configuración, detalle y rankings agregan externos. Ver [contrato y ejemplos](seguridad_higiene.md#personas-externas-api-1320).

- Nuevo módulo **Seguridad e Higiene**: `/api/v1/mobile/seguridad`. Contrato, permisos, importación y Flutter en [seguridad_higiene.md](seguridad_higiene.md). Extensión aditiva sin cambios a rutas anteriores.

- Autenticacion: `Bearer JWT` en todos los endpoints salvo `POST /auth/login` y `GET /api/v1/mobile/version`.
- Las rutas de foto por DNI (`/empleados/imagen/<dni>` y `/media/empleados/foto/<dni>`) son publicas.
- Prefijo core: `/api/v1/mobile`.
- Prefijos complementarios: `/api/v1/feedback` y `/api/skap`.
- La campana de **Alertas** en el home agrupa adelantos, pedidos de mercaderia y feedback para mostrar novedades o aprobaciones pendientes.

## Autenticacion

- Tipo: `Bearer JWT`
- Header: `Authorization: Bearer <token>`
- Login: `POST /auth/login`
- Refresh: `POST /auth/refresh`

---

## Endpoints

### Validación de carga (v1.30)

Módulo `/api/v1/mobile/cargas`: configuración, alta multipart/JSON, historial propio paginado, detalle y fotos privadas. **Contrato completo de integración:** [Validación de carga para web y Flutter](validacion_carga_frontend.md), con campos, tipos, respuestas completas, ejemplos JavaScript/Dart, horarios, idempotencia y errores. Para migración y administración consultar [validacion_carga.md](validacion_carga.md).

| Método | Endpoint | Uso |
|---|---|---|
| GET | `/api/v1/mobile/cargas/config` | Habilitación, camiones y horarios vigentes |
| POST | `/api/v1/mobile/cargas` | Alta con JSON o multipart; 201 nuevo, 200 reintento idéntico |
| GET | `/api/v1/mobile/cargas?page=1` | Historial propio, 30 registros por página |
| GET | `/api/v1/mobile/cargas/{id}` | Detalle histórico propio con IDs de fotos |
| GET | `/api/v1/mobile/cargas/fotos/{id}` | JPEG privado con JWT |

Mostrar el módulo cuando `habilitado` o `tiene_historial` sean true; permitir crear solo con `habilitado`. Los campos `valida`, `en_horario` y `tiene_inicial` de las respuestas son enteros `0/1`; las banderas de configuración y `repetido` son booleanos. Legajo, sucursales y fecha/hora los guarda el servidor. Los horarios se consultan en config (prioridad de sucursal del camión sobre empresa), no se fijan en el frontend. La revisión 1.30.1 es documental y compatible con 1.30.0.

### VersiÃ³n de la app

#### 0. `GET /api/v1/mobile/version?platform=android`
- PÃºblico â€” **no requiere token**.
- Devuelve la versiÃ³n mÃ­nima y recomendada de la app para la plataforma dada.
- `platform`: `"android"` o `"ios"` (default `"android"` si se omite o es invÃ¡lido).
- Response 200:
```json
{
  "ok": true,
  "platform": "android",
  "version_minima": "1.19.0",
  "version_recomendada": "1.20.4",
  "url_descarga": "https://play.google.com/store/apps/details?id=com.example.app",
  "mensaje": null
}
```
- `version_minima`: versiÃ³n por debajo de la cual la app debe bloquearse y forzar actualizaciÃ³n.
- `version_recomendada`: versiÃ³n sugerida; la app puede mostrar un banner no bloqueante.
- `url_descarga`: URL de la tienda, o `null` si no estÃ¡ configurado.
- `mensaje`: texto libre opcional para mostrar al usuario (novedad, aviso de mantenimiento, etc.), o `null`.
- Si no hay configuraciÃ³n en base para la plataforma, devuelve `version_minima: "1.0.0"`, `version_recomendada: "1.0.0"` y el resto `null`.

---

### Auth

#### 1. `POST /api/v1/mobile/auth/login`
- Request â€” campos obligatorios + campos opcionales de telemetrÃ­a:
```json
{
  "dni": "30111222",
  "password": "secreta123",
  "platform": "android",
  "device_model": "Samsung Galaxy A54",
  "app_version": "1.20.4"
}
```
  | Campo | Tipo | Requerido | Notas |
  |---|---|---|---|
  | `dni` | string | SÃ­ | |
  | `password` | string | SÃ­ | |
  | `platform` | string | No | `"android"` o `"ios"`. Si se omite se guarda como nulo. |
  | `device_model` | string | No | Modelo del dispositivo (ej. `"Samsung Galaxy A54"`). |
  | `app_version` | string | No | VersiÃ³n instalada de la app (ej. `"1.20.4"`). |

- Response 200:
```json
{
  "token": "<jwt>",
  "empleado": {
    "id": 12,
    "dni": "30111222",
    "nombre": "Ana",
    "apellido": "Lopez",
    "empresa_id": 1,
    "foto": "https://.../30111222.jpg",
    "imagen_version": "1709294400"
  }
}
```
- El JWT incluye internamente `sesion_id` para tracking de Ãºltimo request. Flutter no necesita leerlo.

#### 2. `POST /api/v1/mobile/auth/refresh`
- Requiere el Bearer JWT mobile de la sesion a renovar; no es un endpoint publico.
- Actualiza `fecha_ultimo_request` de la sesiÃ³n en curso (si el token tiene `sesion_id`).
- No requiere body.
- Response 200:
```json
{"token": "<jwt>"}
```
- El nuevo token mantiene el mismo `sesion_id` de la sesiÃ³n original.

#### Flujo recomendado Flutter â€” Login con telemetrÃ­a

```dart
import 'package:device_info_plus/device_info_plus.dart';
import 'package:package_info_plus/package_info_plus.dart';
import 'dart:io' show Platform;

Future<Map<String, String>> buildLoginExtras() async {
  final pkg = await PackageInfo.fromPlatform();
  final deviceInfo = DeviceInfoPlugin();
  String model = '';
  if (Platform.isAndroid) {
    final info = await deviceInfo.androidInfo;
    model = '${info.brand} ${info.model}';
  } else if (Platform.isIOS) {
    final info = await deviceInfo.iosInfo;
    model = info.utsname.machine;
  }
  return {
    'platform': Platform.isAndroid ? 'android' : 'ios',
    'device_model': model,
    'app_version': pkg.version,
  };
}

// En el servicio de auth, agregar los extras al body del login:
final extras = await buildLoginExtras();
final body = {'dni': dni, 'password': password, ...extras};
```
- `device_info_plus` ya estÃ¡ disponible si usÃ¡s `package_info_plus`. Verificar en `pubspec.yaml`.

---

### Perfil

#### 3. `GET /api/v1/mobile/me`
- Response 200: perfil completo del empleado autenticado (incluye `imagen_version` para cache busting de foto).

#### 4. `GET /api/v1/mobile/me/config-asistencia`
- Response 200:
```json
{
  "empresa_id":1,
  "requiere_qr":false,
  "requiere_foto":false,
  "requiere_geo":false,
  "tolerancia_global":5,
  "cooldown_scan_segundos":60,
  "intervalo_minimo_fichadas_minutos":60,
  "metodos_habilitados":["qr","manual","facial"]
}
```

#### 5. `PUT /api/v1/mobile/me/perfil`
- Request JSON (compatible):
```json
{"telefono":"1133344455","direccion":"Calle 123","foto":"https://.../foto.jpg"}
```
- Para quitar foto via JSON tambien puede enviarse:
```json
{"foto":null}
```
- Request multipart/form-data (recomendado para subir imagen):
  - `telefono` (opcional)
  - `direccion` (opcional)
  - `foto` (opcional, URL manual)
  - `foto_file` (opcional, binario JPG/PNG/WEBP)
    - Compatibilidad: tambien se acepta archivo en campo `foto`.
  - `eliminar_foto` (opcional, `true/false`; si es `true` elimina foto actual)
- Restricciones:
  - No se permite enviar `foto_file` junto con `eliminar_foto=true`.
- Reglas de `foto_file`:
  - Tipo permitido: JPG, PNG, WEBP
  - Tamano maximo: `FOTO_MAX_BYTES` (default `5242880`, 5 MB)
- Response 200:
```json
{"id":12,"telefono":"1133344455","direccion":"Calle 123","foto":"https://.../foto.jpg","imagen_version":"1709294400"}
```

#### 6. `DELETE /api/v1/mobile/me/perfil/foto`
- Elimina la foto de perfil actual del empleado.
- Response 200:
```json
{"ok":true,"foto":null,"imagen_version":null}
```

#### 7. `GET /empleados/imagen/<dni>?v=<version>`
- Devuelve la imagen de perfil por DNI.
- Compatibilidad: se mantiene tambien `GET /media/empleados/foto/<dni>`.
- Cache: responde `ETag`. Si cliente envia `If-None-Match` sin cambios reales, responde `304 Not Modified`.
- El query param `v` se usa como cache busting cliente (recomendado: `v=<imagen_version>`).

#### 8. `PUT /api/v1/mobile/me/password`
- Request:
```json
{"password_actual":"secreta123","password_nueva":"nueva1234"}
```
- Response 200:
```json
{"ok":true}
```

---

### Fichadas

#### 9. `POST /api/v1/mobile/me/qr`
- Genera un QR de fichada.
- Request:
```json
{"accion":"auto","scope":"empresa","tipo_marca":"jornada","vigencia_segundos":2592000}
```
- `accion`: `ingreso`, `egreso` o `auto` (recomendado para QR unico de puerta).
- `scope`:
  - `empresa`: QR general para todos los empleados de la empresa (default)
  - `empleado`: QR exclusivo para el empleado autenticado
- `tipo_marca`: `jornada` (default), `desayuno`, `almuerzo`, `merienda`, `otro`
- `vigencia_segundos`: 30 a 315360000 (hasta 10 anios). Default: `2592000` (30 dias).
- Response 200:
```json
{
  "accion":"auto",
  "scope":"empresa",
  "tipo_marca":"jornada",
  "empresa_id":1,
  "empleado_id":null,
  "vigencia_segundos":2592000,
  "expira_at":"2026-02-16T15:02:00Z",
  "qr_token":"<jwt_qr>",
  "qr_png_base64":"data:image/png;base64,iVBORw0K..."
}
```

#### 10. `POST /api/v1/mobile/me/fichadas/scan`
- Endpoint principal. Backend detecta ingreso/egreso automaticamente.
- Valida geocerca GPS contra la ubicacion del QR (o sucursal asignada).
- Desde el 20/10/2026, si el QR indica su sucursal, la referencia es la ubicacion y el radio **actuales** de esa
  sucursal (no las coordenadas guardadas en el QR al generarlo). El request y la respuesta no cambian.
- Fuera del radio **no se bloquea**: la fichada se registra y queda marcada como alerta de fraude. La respuesta trae
  `gps_ok: false`, `alerta_fraude: true` y el `evento_id` del evento de seguridad, que se revisa en el panel.
- Request:
```json
{
  "qr_token":"<jwt_qr_auto>",
  "fecha":"2026-02-14",
  "hora":"08:03",
  "tipo_marca":"almuerzo",
  "lat":-34.6037,
  "lon":-58.3816
}
```
- `lat` y `lon` son obligatorios.
- Desde 1.54.0, opcionales: calidad de la ubicación. Las versiones anteriores de la app no los mandan y todo sigue
  igual.
  - `gps_precision_m`: precisión en metros que informa el teléfono (`Position.accuracy`), de 0 a 100000.
  - `gps_simulada`: `true` si el sistema marcó la posición como simulada (`Position.isMocked` en Android). Si la
    plataforma no lo informa, no se manda.
  - `gps_edad_s`: segundos que tenía la posición al fichar, de 0 a 604800. Por ejemplo, si se usó la última posición
    conocida.
  - **Uso:** se guardan con la marca para el Mapa de fichadas del panel. **No cambian** la validación del radio ni la
    respuesta.
  - **Fuera de rango o con formato inválido:** responden 400. Por ejemplo, `"gps_precision_m fuera de rango."`.
- `qr_token` acepta JWT directo, `Bearer <jwt>`, URL con query `qr_token`/`token` o JSON con `qr_token`.
- `tipo_marca` es opcional; si el QR lo incluye, prevalece el del QR.
- Response 201 (ingreso):
```json
{"id":15,"marca_id":1201,"accion":"ingreso","tipo_marca":"almuerzo","estado":"ok","gps_ok":true,"distancia_m":12.4,"tolerancia_m":80.0,"alerta_fraude":false,"evento_id":null,"total_marcas_dia":1}
```
- Response 200 (egreso):
```json
{"id":15,"marca_id":1202,"accion":"egreso","tipo_marca":"almuerzo","estado":"ok","gps_ok":true,"distancia_m":9.8,"tolerancia_m":80.0,"alerta_fraude":false,"evento_id":null,"total_marcas_dia":2}
```
- Response 403 (fuera de geocerca):
```json
{
  "error":"Ubicacion fuera del rango permitido para fichar.",
  "gps_ok":false,
  "distancia_m":315.2,
  "tolerancia_m":80.0,
  "alerta_fraude":true,
  "evento_id":901
}
```
- Response 409 (cooldown anti duplicado):
```json
{
  "error":"Escaneo duplicado detectado. Espere 42 segundos para volver a fichar.",
  "code":"scan_cooldown",
  "cooldown_segundos_restantes":42
}
```
- Response 400 (QR invalido, vencido o de otro ambiente):
```json
{"error":"QR invalido o generado en otro ambiente. Genere un QR nuevo desde este sistema.","code":"qr_token_invalid_signature"}
```
- Codigos QR posibles: `qr_token_required`, `qr_token_malformed`, `qr_token_invalid`, `qr_token_invalid_signature`, `qr_token_expired`, `qr_token_wrong_type`, `qr_token_missing_empresa`, `qr_token_wrong_action`, `qr_not_registered`, `qr_inactive`, `qr_wrong_empresa`, `qr_wrong_empleado`.

#### 11. `POST /api/v1/mobile/me/fichadas/entrada` (deprecated)
- Para nuevas integraciones usar `POST /api/v1/mobile/me/fichadas/scan`.
- Request:
```json
{"fecha":"2026-02-14","metodo":"qr","qr_token":"<jwt_qr_ingreso>","hora_entrada":"08:03","lat":-34.6037,"lon":-58.3816,"foto":null,"observaciones":"Ingreso principal"}
```
- Response 201:
```json
{"id": 15, "estado":"ok"}
```

#### 12. `POST /api/v1/mobile/me/fichadas/salida` (deprecated)
- Para nuevas integraciones usar `POST /api/v1/mobile/me/fichadas/scan`.
- Request:
```json
{"fecha":"2026-02-14","metodo":"qr","qr_token":"<jwt_qr_egreso>","hora_salida":"16:02","lat":-34.6037,"lon":-58.3816}
```
- Response 200:
```json
{"id": 15, "estado":"ok"}
```

---

### Asistencias

#### 13. `GET /api/v1/mobile/me/horario-esperado?fecha=YYYY-MM-DD`
- Response 200:
```json
{
  "tiene_excepcion": false,
  "bloques":[{"entrada":"08:00","salida":"16:00"}],
  "tolerancia": 5
}
```
- Response 404: `{"error":"sin horario esperado"}`

#### 14. `GET /api/v1/mobile/me/asistencias?desde=&hasta=&page=&per=`
- Lista paginada de resumen diario de asistencias.
- Response 200:
```json
{
  "items":[
    {
      "id":1,
      "fecha":"2026-02-14",
      "hora_entrada":"08:01",
      "hora_salida":"16:04",
      "metodo_entrada":"qr",
      "metodo_salida":"qr",
      "estado":"ok",
      "observaciones":null,
      "gps_ok_entrada":true,
      "gps_ok_salida":true,
      "gps_distancia_entrada_m":12.4,
      "gps_distancia_salida_m":9.8,
      "gps_tolerancia_entrada_m":80.0,
      "gps_tolerancia_salida_m":80.0,
      "egreso_automatico":false
    }
  ],
  "page":1,
  "per_page":20,
  "total":1
}
```

#### 15. `GET /api/v1/mobile/me/marcas?desde=&hasta=&page=&per=`
- Lista paginada de marcas atomicas (ingreso/egreso individuales).
- Response 200:
```json
{
  "items":[
    {
      "id":1201,
      "asistencia_id":15,
      "fecha":"2026-02-14",
      "hora":"08:03",
      "accion":"ingreso",
      "metodo":"qr",
      "tipo_marca":"almuerzo",
      "estado":"ok",
      "observaciones":"Ingreso principal",
      "lat":-34.6037,
      "lon":-58.3816,
      "gps_ok":true,
      "gps_distancia_m":12.4,
      "gps_tolerancia_m":80.0,
      "fecha_creacion":"2026-02-14T08:03:10",
      "es_automatica":false
    }
  ],
  "page":1,
  "per_page":20,
  "total":1
}
```

---

### Estadisticas y Dashboard

#### 16. `GET /api/v1/mobile/me/estadisticas?desde=&hasta=`
- KPIs agregados del empleado para un rango de fechas.
- Defaults: `hasta` = hoy, `desde` = hoy - 29 dias.
- Restricciones: sin fechas futuras, `desde <= hasta`, maximo 366 dias.
- Response 200:
```json
{
  "periodo":{"desde":"2026-02-01","hasta":"2026-02-27","dias":27},
  "totales":{"registros":20,"ok":14,"tarde":3,"ausente":2,"salida_anticipada":1,"sin_estado":0},
  "kpis":{
    "puntualidad_pct":70.0,
    "ausentismo_pct":10.0,
    "cumplimiento_jornada_pct":88.9,
    "no_show_pct":50.0,
    "tasa_salida_anticipada_pct":5.0,
    "adherencia_pct":92.3,
    "horas_promedio":7.82,
    "horas_totales":125.1,
    "gps_incidencias":2,
    "dias_laborables":21,
    "dias_con_registro":19,
    "racha_ok":5
  },
  "jornadas":{"completas":16,"con_marca":18,"incompletas":2},
  "justificaciones":{"total":4,"pendientes":1,"aprobadas":2,"rechazadas":1,"tasa_aprobacion_pct":50.0,"tasa_justificacion_pct":100.0},
  "vacaciones":{"eventos":1,"dias":5},
  "ausencias":{"total":2,"sin_justificacion":1},
  "series":{
    "diaria":[{"fecha":"2026-02-01","registros":1,"ok":1,"tarde":0,"ausente":0,"salida_anticipada":0,"puntualidad_pct":100.0,"ausentismo_pct":0.0}],
    "semanal":[{"desde":"2026-02-03","hasta":"2026-02-07","registros":5,"ok":4,"tarde":1,"ausente":0,"salida_anticipada":0,"puntualidad_pct":80.0}]
  }
}
```
- Campos `kpis` nuevos vs 1.10.0:
  - `adherencia_pct`: % de dias laborables con al menos una marca
  - `horas_promedio`: horas promedio por jornada completa
  - `horas_totales`: horas trabajadas totales en el periodo
  - `gps_incidencias`: cantidad de marcas con GPS rechazado
  - `dias_laborables`: dias habiles (lun-vie) en el rango
  - `dias_con_registro`: dias con al menos una marca
  - `racha_ok`: dias consecutivos con estado ok (desde hoy hacia atras)
- Campo nuevo en `justificaciones`: `tasa_justificacion_pct` (aprobadas / ausentes * 100)
- Campo nuevo en `series`: `semanal` (resumen por semana ISO)
- Response 400: `{"error":"No se permiten fechas futuras en estadisticas."}`
- Response 500: `{"error":"No se pudieron obtener estadisticas."}`

#### 17. `GET /api/v1/mobile/me/dashboard?periodo=&desde=&hasta=`
- Dashboard consolidado para pantalla principal de la app.
- Query params:
  - `periodo`: `7d` | `30d` (default) | `mes_actual` | `90d`
  - `desde` + `hasta`: override custom (ISO date); ignora `periodo` si se envian.
- Restricciones: sin fechas futuras, maximo 366 dias.
- Response 200:
```json
{
  "periodo":{
    "desde":"2026-02-25",
    "hasta":"2026-03-26",
    "preset":"30d",
    "dias_habiles":21
  },
  "asistencia":{
    "totales":{"registros":20,"ok":14,"tarde":3,"ausente":2,"salida_anticipada":1,"sin_estado":0},
    "kpis":{
      "puntualidad_pct":70.0,
      "ausentismo_pct":10.0,
      "cumplimiento_jornada_pct":88.9,
      "no_show_pct":50.0,
      "tasa_salida_anticipada_pct":5.0,
      "adherencia_pct":92.3,
      "horas_promedio":7.82,
      "horas_totales":125.1,
      "gps_incidencias":2,
      "dias_laborables":21,
      "dias_con_registro":19,
      "racha_ok":5
    },
    "jornadas":{"completas":16,"con_marca":18,"incompletas":2},
    "justificaciones":{"total":4,"pendientes":1,"aprobadas":2,"rechazadas":1,"tasa_aprobacion_pct":50.0,"tasa_justificacion_pct":100.0},
    "vacaciones":{"eventos":1,"dias":5},
    "ausencias":{"total":2,"sin_justificacion":1},
    "series":{
      "diaria":[{"fecha":"2026-02-25","registros":1,"ok":1,"tarde":0,"ausente":0,"salida_anticipada":0,"puntualidad_pct":100.0,"ausentismo_pct":0.0}],
      "semanal":[{"desde":"2026-02-24","hasta":"2026-02-28","registros":5,"ok":4,"tarde":1,"ausente":0,"salida_anticipada":0,"puntualidad_pct":80.0}]
    }
  },
  "legajo":{
    "historico":{"total":12,"vigentes":10,"anulados":2},
    "periodo":{
      "total":3,
      "graves":1,
      "media":1,
      "leve":1
    },
    "por_tipo":[{"label":"Llamado de atencion","total":2,"pct":66.7}],
    "por_severidad":[{"severidad":"grave","total":1,"pct":33.3}],
    "recientes":[
      {
        "id":45,
        "empresa_id":3,
        "empleado_id":12,
        "tipo_id":3,
        "tipo_codigo":"llamado_atencion",
        "tipo_nombre":"Llamado de atencion",
        "fecha_evento":"2026-03-10",
        "fecha_desde":null,
        "fecha_hasta":null,
        "titulo":"Llegada tarde reiterada",
        "descripcion":"Tercer llamado en el mes",
        "estado":"vigente",
        "severidad":"grave",
        "justificacion_id":null,
        "created_at":"2026-03-10T09:00:00",
        "updated_at":"2026-03-10T09:00:00"
      }
    ]
  },
  "vacaciones_activas":[
    {"id":7,"empleado_id":12,"fecha_desde":"2026-04-06","fecha_hasta":"2026-04-19","observaciones":"Vacaciones anuales"}
  ],
  "francos_proximos":[
    {"id":3,"empleado_id":12,"fecha":"2026-03-28","motivo":"Franco compensatorio"}
  ],
  "horario_actual":{
    "id":5,
    "horario_id":2,
    "horario_nombre":"Turno maÃ±ana",
    "fecha_desde":"2026-01-01",
    "fecha_hasta":null,
    "dias":[{"dia_semana":1},{"dia_semana":2},{"dia_semana":3},{"dia_semana":4},{"dia_semana":5}]
  }
}
```
- Response 400: `{"error":"Rango de fechas invalido"}`
- Response 500: `{"error":"No se pudo calcular el dashboard."}`

---

### Justificaciones

#### 18. `GET /api/v1/mobile/me/justificaciones?desde=&hasta=&estado=&page=&per=`
- Lista paginada de justificaciones del empleado.
- `estado`: `pendiente` | `aprobada` | `rechazada` (opcional)
- Response 200:
```json
{
  "items":[
    {
      "id":10,
      "fecha":"2026-02-14",
      "asistencia_id":1,
      "asistencia_fecha":"2026-02-14",
      "motivo":"Enfermedad con certificado medico",
      "archivo":"https://.../cert.pdf",
      "legajo_evento_id":99,
      "adjuntos_count":2,
      "adjuntos_max":10,
      "adjuntos_disponibles":8,
      "adjuntos":[
        {
          "id":88,
          "evento_id":99,
          "nombre_original":"certificado.pdf",
          "mime_type":"application/pdf",
          "extension":"pdf",
          "tamano_bytes":1234,
          "estado":"activo",
          "created_at":"2026-02-15T09:00:00",
          "download_url":"/api/v1/mobile/me/justificaciones/10/adjuntos/88"
        }
      ],
      "estado":"aprobada",
      "resuelto_at":"2026-02-16T11:30:00",
      "resuelto_by_usuario_id":99,
      "resuelto_by_usuario":"rrhh",
      "comentario_resolucion":"Certificado validado.",
      "motivo_rechazo":null,
      "notificado_empleado_at":"2026-02-16T11:30:00",
      "visto_por_empleado_at":null,
      "tiene_novedad":true,
      "created_at":"2026-02-15T09:00:00"
    }
  ],
  "page":1,
  "per_page":20,
  "total":1
}
```

#### 19. `GET /api/v1/mobile/me/justificaciones/<id>`
- Response 200: objeto justificacion (mismo esquema que items arriba, incluyendo `adjuntos` y `adjuntos_count`).
- Response 404: `{"error":"Justificacion no encontrada"}`

#### 20. `POST /api/v1/mobile/me/justificaciones`
- Request JSON:
```json
{"fecha_desde":"2026-02-14","fecha_hasta":"2026-02-16","motivo":"Enfermedad con certificado medico","archivo":"https://.../cert.pdf"}
```
- Request multipart/form-data:
  - `fecha_desde` obligatoria (`YYYY-MM-DD`).
  - `fecha_hasta` obligatoria (`YYYY-MM-DD`) y no puede ser anterior a `fecha_desde`.
  - `asistencia_id` opcional.
  - `motivo` obligatorio.
  - `archivo` opcional; URL legacy.
  - `adjuntos` opcional; hasta 10 archivos totales (`image/jpeg`, `image/png`, `image/webp`, `application/pdf`).
- `asistencia_id`: opcional; si es null, la justificacion no tiene asistencia asociada.
- `archivo`: opcional; URL al documento adjunto.
- Los archivos subidos se normalizan y se guardan en la base de datos a traves del modulo de legajos.
- Estado inicial siempre: `pendiente`.
- Response 201: objeto justificacion creada.
- Response 400: `{"error":"motivo es requerido"}`
- Campos de resolucion devueltos cuando RRHH/admin actua:
  - `resuelto_at`: fecha/hora de aprobacion o rechazo.
  - `resuelto_by_usuario_id` y `resuelto_by_usuario`: usuario del panel que resolvio.
  - `comentario_resolucion`: comentario opcional al aprobar.
  - `motivo_rechazo`: motivo obligatorio cuando se rechaza.
  - `tiene_novedad`: `true` cuando la justificacion ya fue aprobada/rechazada y el empleado todavia no marco esa resolucion como vista.

#### 21. `PUT /api/v1/mobile/me/justificaciones/<id>`
- Solo permite editar justificaciones en estado `pendiente`.
- Request JSON:
```json
{"fecha_desde":"2026-02-15","fecha_hasta":"2026-02-18","motivo":"Motivo actualizado","archivo":null}
```
- Request multipart/form-data:
  - mismos campos que `POST`
  - `adjuntos` permite agregar nuevas evidencias
- Response 200: objeto justificacion actualizada.
- Response 404: `{"error":"Justificacion no encontrada"}`
- Response 409: `{"error":"Solo se puede editar una justificacion pendiente (estado actual: 'aprobada')"}`

#### 22. `DELETE /api/v1/mobile/me/justificaciones/<id>`
- Solo permite retirar justificaciones en estado `pendiente`.
- Response 200: `{"ok":true}`
- Response 404: `{"error":"Justificacion no encontrada"}`
- Response 409: `{"error":"Solo se puede retirar una justificacion pendiente (estado actual: 'aprobada')"}`

#### 22A. `GET /api/v1/mobile/me/justificaciones/<id>/adjuntos`
- Lista los adjuntos de una justificacion propia.
- Response 200:
```json
{
  "items":[
    {
      "id":88,
      "evento_id":99,
      "nombre_original":"certificado.pdf",
      "mime_type":"application/pdf",
      "extension":"pdf",
      "tamano_bytes":1234,
      "estado":"activo",
      "created_at":"2026-02-15T09:00:00",
      "download_url":"/api/v1/mobile/me/justificaciones/10/adjuntos/88"
    }
  ],
  "total":1
}
```
- Response 404: `{"error":"Justificacion no encontrada"}`

#### 22B. `GET /api/v1/mobile/me/justificaciones/<id>/adjuntos/<adjunto_id>`
- Devuelve el archivo adjunto de una justificacion propia.
- `download=true` fuerza descarga como attachment.
- Response 200: binario del archivo normalizado (`application/pdf` en la practica).
- Response 404: `{"error":"Adjunto no encontrado"}`

#### 22C. `DELETE /api/v1/mobile/me/justificaciones/<id>/adjuntos/<adjunto_id>`
- Elimina individualmente un adjunto propio.
- Solo se permite mientras la justificacion este `pendiente`.
- Response 200: `{"ok":true}`
- Response 404: justificacion o adjunto no encontrado.
- Response 409: la justificacion ya fue aprobada o rechazada.

#### 22D. `POST /api/v1/mobile/me/justificaciones/<id>/marcar-vista`
- Marca como vista una justificacion propia ya resuelta (`aprobada` o `rechazada`).
- Flutter debe llamarlo despues de mostrarle al empleado el resultado de una justificacion con `tiene_novedad=true`.
- Response 200:
```json
{
  "ok": true,
  "justificacion": {
    "id": 10,
    "estado": "aprobada",
    "tiene_novedad": false,
    "visto_por_empleado_at": "2026-02-16T12:05:00"
  }
}
```
- Response 404: `{"error":"Justificacion no encontrada"}`
- Response 409: `{"error":"La justificacion aun no fue resuelta."}`

---

### Vacaciones

> Desde 1.53.0, el flujo recomendado es `/me/vacaciones/semanas` y `/me/vacaciones/solicitudes`. Las rutas anteriores siguen disponibles, pero exigen semanas completas y las vacaciones aprobadas requieren autorizaci?n de cancelaci?n. Ver `vacaciones_mobile.md`. `/vacaciones/resumen` y `/vacaciones/movimientos` conservan la consulta de saldos y movimientos.

#### 23. `GET /api/v1/mobile/me/vacaciones?desde=&hasta=&page=&per_page=`
- Lista paginada de periodos de vacaciones.
- Response 200:
```json
{
  "items":[
    {"id":7,"empleado_id":12,"fecha_desde":"2026-04-06","fecha_hasta":"2026-04-19","observaciones":"Vacaciones anuales"}
  ],
  "total":1,
  "page":1,
  "per_page":20
}
```

#### 24. `GET /api/v1/mobile/me/vacaciones/<id>`
- Response 200: objeto vacacion.
- Response 404: `{"error":"Vacacion no encontrada"}`

#### 25. `POST /api/v1/mobile/me/vacaciones`
- Request:
```json
{"fecha_desde":"2026-04-06","fecha_hasta":"2026-04-19","observaciones":"Vacaciones anuales"}
```
- `fecha_desde` y `fecha_hasta` son obligatorios.
- Response 201: objeto vacacion creada.
- Response 400: `{"error":"fecha_desde y fecha_hasta son requeridos"}`

#### 26. `PUT /api/v1/mobile/me/vacaciones/<id>`
- Request: mismo esquema que POST.
- Response 200: objeto vacacion actualizada.
- Response 404: `{"error":"Vacacion no encontrada"}`

#### 27. `DELETE /api/v1/mobile/me/vacaciones/<id>`
- Desde 1.53.0: una pendiente se cancela; una aprobada sin empezar solicita cancelaci?n al jefe o RR. HH.
- Response 200: `{"ok":true,"cancelacion_pedida":false,"mensaje":"Solicitud cancelada."}` o `{"ok":true,"cancelacion_pedida":true,"mensaje":"Pedido de cancelaci?n enviado a tu jefe."}`
- Response 404: `{"error":"Vacacion no encontrada"}`

#### 27A. `GET /api/v1/mobile/vacaciones/resumen?anio=YYYY`
- Resumen de saldo de vacaciones del empleado autenticado para el anio solicitado.
- `anio`: opcional; default = anio actual del servidor.
- Validacion de `anio`: entero entre 2000 y 2100.

**Logica de calculo:**
- `dias_base`: dias por antiguedad al 31/12 segun LCT Art. 150 (14 / 21 / 28 / 35 dias).
- `dias_compensatorios`: dias extra acreditados por RRHH (ej. feriados trabajados, beneficios). Se cargan desde el panel web por empleado o por sector. Son adicionales al saldo base.
- `dias_ajustes`: correcciones manuales positivas o negativas.
- `dias_corresponden = dias_base + dias_compensatorios + dias_ajustes` â† total disponible del anio.
- `dias_tomados`: dias ya aprobados como tomados.
- `dias_pendientes`: solicitudes aun sin resolver.
- `dias_disponibles = dias_corresponden - dias_tomados`
- `dias_disponibles_con_pendientes = dias_disponibles - dias_pendientes` â† saldo real para solicitar.

**Ejemplo:** base=28, compensatorios=2 â†’ corresponden=30. Toma 15 â†’ disponibles=15.

**Regla proporcional (nuevos ingresos):** si `aplica_control_proporcional=true` (antiguedad < 1 anio al 31/12) y el empleado trabajo menos de la mitad de los dias habiles de su propio periodo de empleo, `dias_base` se recalcula como `dias_trabajados_anio // 20`.

- Response 200:
```json
{
  "ok":true,
  "anio":2026,
  "empleado":{"id":12,"dni":"30111222","nombre":"Ana Lopez"},
  "vacaciones":{
    "fecha_ingreso":"2020-08-10",
    "antiguedad_al_31_12":6,
    "dias_habiles_anio":261,
    "dias_habiles_anio_total":261,
    "dias_habiles_evaluados":261,
    "dias_trabajados_anio":220,
    "dias_trabajados_porcentaje":84.3,
    "umbral_proporcional_pct":50.0,
    "fecha_evaluacion_trabajo":"2026-12-31",
    "aplica_control_proporcional":false,
    "calculo_proporcional":false,
    "dias_base":21,
    "dias_compensatorios":2,
    "dias_ajustes":0,
    "dias_tomados":5,
    "dias_pendientes":3,
    "dias_corresponden":23,
    "dias_disponibles":18,
    "dias_disponibles_con_pendientes":15,
    "desglose_corresponde":[
      {"concepto":"Base LCT","dias":21},
      {"concepto":"Compensatorios","dias":2}
    ]
  }
}
```

**Referencia completa de campos `vacaciones`:**
| campo | descripcion |
|---|---|
| `dias_base` | Dias base LCT por antiguedad (Art. 150). |
| `dias_compensatorios` | Dias extra acreditados por RRHH (feriados trabajados, beneficios, etc.). |
| `dias_ajustes` | Correcciones manuales positivas o negativas. |
| `dias_corresponden` | Total = `dias_base + dias_compensatorios + dias_ajustes`. |
| `dias_tomados` | Dias aprobados ya consumidos. |
| `dias_pendientes` | Solicitudes aun sin resolver. |
| `dias_disponibles` | `dias_corresponden - dias_tomados`. |
| `dias_disponibles_con_pendientes` | Saldo real para solicitar (`dias_disponibles - dias_pendientes`). |
| `desglose_corresponde` | Array con cada concepto que compone `dias_corresponden`. Mostrar como "21 base + 2 comp. = 23 dÃ­as". Solo incluye conceptos con valor > 0. |
| `dias_trabajados_anio` | Dias efectivamente trabajados en el periodo evaluado. |
| `dias_trabajados_porcentaje` | `dias_trabajados_anio / dias_habiles_anio * 100`. Para mostrar como "66 de 102 dÃ­as hÃ¡biles (64.7%)". |
| `umbral_proporcional_pct` | Siempre `50.0`. El empleado necesita superar este porcentaje para no sufrir reduccion proporcional. |
| `aplica_control_proporcional` | `true` si tiene < 1 anio de antiguedad al 31/12 (unico caso en que puede activarse la regla). |
| `calculo_proporcional` | `true` si efectivamente se aplicÃ³ reduccion. Cuando es `true`, `dias_base` ya refleja el valor reducido. |
| `dias_habiles_anio_total` | Dias habiles del anio completo (261 aprox). Referencia. |
| `dias_habiles_evaluados` | Dias habiles desde la fecha de ingreso hasta `fecha_evaluacion_trabajo`. |
| `fecha_evaluacion_trabajo` | Hasta que fecha se evaluo asistencia (hoy si el anio es el actual). |
| `antiguedad_al_31_12` | Anios completos de antiguedad al 31/12 del anio consultado. |

**Flujo recomendado en Flutter:**
```
GET /vacaciones/resumen?anio=YYYY

1. KPIs: mostrar cards con dias_disponibles_con_pendientes, dias_pendientes,
         dias_tomados, dias_corresponden.

2. Desglose "Corresponde": iterar desglose_corresponde y mostrar cada concepto:
   "21 Base LCT  +  2 Compensatorios  =  23 dÃ­as"

3. Dias trabajados: mostrar como
   "${dias_trabajados_anio} de ${dias_habiles_anio} dÃ­as hÃ¡biles (${dias_trabajados_porcentaje}%)"
   Si aplica_control_proporcional=true, agregar nota sobre la regla proporcional.
   Si calculo_proporcional=true, mostrar aviso "Vacaciones calculadas proporcionalmente".

4. Movimientos rechazados: usar el campo afecta_saldo=false de /vacaciones/movimientos
   para mostrarlos visualmente atenuados o con tachado, dejando claro que no impactan el saldo.
```

- Response 400:
```json
{"ok":false,"error":"Anio invalido."}
```
- Response 500:
```json
{"ok":false,"error":"No se pudo calcular el resumen de vacaciones."}
```

#### 27B. `GET /api/v1/mobile/vacaciones/movimientos?anio=YYYY`
- Lista movimientos de vacaciones del empleado autenticado para un anio.
- `anio`: opcional; default = anio actual del servidor.
- `tipo`: `tomado` | `compensatorio` | `ajuste`.
- `estado`: `pendiente` | `aprobado` | `rechazado`.
- Response 200:
```json
{
  "ok":true,
  "anio":2026,
  "movimientos":[
    {
      "id":1,
      "tipo":"tomado",
      "dias":13,
      "fecha_desde":"2026-07-27",
      "fecha_hasta":"2026-08-08",
      "estado":"aprobado",
      "observacion":null,
      "es_reversion":false,
      "afecta_saldo":true
    },
    {
      "id":2,
      "tipo":"tomado",
      "dias":4,
      "fecha_desde":"2026-09-27",
      "fecha_hasta":"2026-09-30",
      "estado":"rechazado",
      "observacion":null,
      "es_reversion":false,
      "afecta_saldo":false
    },
    {
      "id":3,
      "tipo":"ajuste",
      "dias":13,
      "fecha_desde":null,
      "fecha_hasta":null,
      "estado":"aprobado",
      "observacion":"Reversion movimiento #1",
      "es_reversion":true,
      "afecta_saldo":false
    }
  ]
}
```

**Estructura de la respuesta:**
| campo raÃ­z | descripcion |
|---|---|
| `ok` | `true` si la solicitud fue exitosa. |
| `anio` | AÃ±o consultado (entero). |
| `movimientos` | Array de objetos movimiento (puede ser vacÃ­o). |

**Campos de cada movimiento:**
| campo | descripcion |
|---|---|
| `id` | Identificador del movimiento. |
| `tipo` | `tomado` \| `compensatorio` \| `ajuste`. |
| `dias` | Cantidad de dÃ­as del movimiento (entero o decimal). |
| `fecha_desde` | Fecha de inicio (`YYYY-MM-DD`) o `null` para ajustes sin rango. |
| `fecha_hasta` | Fecha de fin (`YYYY-MM-DD`) o `null` para ajustes sin rango. |
| `estado` | `pendiente` \| `aprobado` \| `rechazado`. |
| `observacion` | Texto libre o `null`. |
| `es_reversion` | `true` si el movimiento fue generado para revertir otro. Mostrar con estilo atenuado / tachado. |
| `afecta_saldo` | `false` para rechazados y reversiones. Cuando es `false` el movimiento se muestra a modo de historial pero **no impacta el saldo**. Usar para acompaÃ±ar el nÃºmero con un aviso tipo "Este movimiento no afecta tu saldo". |

**UX recomendada para movimientos:**
- `afecta_saldo=true` â†’ estilo normal con chip de estado (verde/azul/naranja).
- `afecta_saldo=false, estado="rechazado"` â†’ chip rojo "Rechazado", texto atenuado (opacity 0.6), agregar tooltip "No afecta tu saldo".
- `afecta_saldo=false, es_reversion=true` â†’ fila gris/punteada, icono de reversiÃ³n, sin chip de estado principal.
- Agregar padding inferior de al menos 80px a la lista de movimientos para que el FAB flotante no tape el Ãºltimo item.

- Response 400:
```json
{"ok":false,"error":"Anio invalido."}
```
- Response 500:
```json
{"ok":false,"error":"No se pudieron obtener los movimientos de vacaciones."}
```

#### 27C. `POST /api/v1/mobile/vacaciones/solicitar`
- Desde 1.53.0 solo acepta semanas completas, con inicio ajustado por el servidor cuando el lunes es no laborable; de lo contrario devuelve 400. Para nuevas integraciones usar `/me/vacaciones/semanas`.
- Crea una solicitud de vacaciones como movimiento `tipo="tomado"` en estado `pendiente`.
- Valida saldo disponible usando `dias_disponibles_con_pendientes`.
- `fecha_desde` y `fecha_hasta` deben pertenecer al mismo anio.
- `dias_solicitados` se calcula como dias calendario inclusivos (`fecha_hasta - fecha_desde + 1`).
- Request:
```json
{"fecha_desde":"2026-01-05","fecha_hasta":"2026-01-11","observacion":"Solicitud vacaciones"}
```
- Response 201:
```json
{
  "ok":true,
  "message":"Solicitud de vacaciones registrada correctamente",
  "solicitud":{
    "id":33,
    "dias_solicitados":7,
    "estado":"pendiente",
    "fecha_desde":"2026-01-05",
    "fecha_hasta":"2026-01-11"
  }
}
```
- Response 400:
```json
{"ok":false,"error":"fecha_desde es requerida."}
```
- Response 409:
```json
{"ok":false,"error":"Saldo de vacaciones insuficiente."}
```
- Response 500:
```json
{"ok":false,"error":"No se pudo registrar la solicitud de vacaciones."}
```

---

### Adelantos

#### 27D. `GET /api/v1/mobile/me/adelantos/resumen`
- Resumen para la pantalla inicial de adelantos.
- Devuelve estado del mes actual, ultimo adelanto y contadores del historial.
- Response 200:
```json
{
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "ya_solicitado":true,
  "adelanto_mes_actual":{
    "id":81,
    "periodo":"2026-04",
    "periodo_year":2026,
    "periodo_month":4,
    "fecha_solicitud":"2026-04-17",
    "estado":"pendiente",
    "created_at":"2026-04-17T09:30:00",
    "resuelto_at":null,
    "resuelto_by_usuario":null
  },
  "ultimo_adelanto":{
    "id":71,
    "periodo":"2026-03",
    "periodo_year":2026,
    "periodo_month":3,
    "fecha_solicitud":"2026-03-14",
    "estado":"aprobado",
    "created_at":"2026-03-14T08:45:00",
    "resuelto_at":"2026-03-15T11:00:00",
    "resuelto_by_usuario":"rrhh"
  },
  "total_historial":2,
  "pendientes_total":1
}
```

#### 27E. `GET /api/v1/mobile/me/adelantos/estado`
- Devuelve el estado del adelanto para el mes calendario actual del servidor.
- `adelanto` usa el mismo esquema que los endpoints de historial, detalle y alta.
- Response 200:
```json
{
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "ya_solicitado":true,
  "adelanto":{
    "id":81,
    "periodo":"2026-04",
    "periodo_year":2026,
    "periodo_month":4,
    "fecha_solicitud":"2026-04-17",
    "estado":"pendiente",
    "created_at":"2026-04-17T09:30:00",
    "resuelto_at":null,
    "resuelto_by_usuario":null
  }
}
```
- Si todavia no hubo solicitud en el mes: `ya_solicitado=false` y `adelanto=null`.

#### 27F. `GET /api/v1/mobile/me/adelantos?page=&per_page=&estado=`
- Lista paginada del historial de adelantos del empleado autenticado.
- `estado`: `pendiente` | `aprobado` | `rechazado` | `cancelado` (opcional)
- Response 200:
```json
{
  "items":[
    {
      "id":81,
      "periodo":"2026-04",
      "periodo_year":2026,
      "periodo_month":4,
      "fecha_solicitud":"2026-04-17",
      "estado":"aprobado",
      "created_at":"2026-04-17T09:30:00",
      "resuelto_at":"2026-04-18T11:10:00",
      "resuelto_by_usuario":"rrhh"
    }
  ],
  "total":1,
  "page":1,
  "per_page":20
}
```
- Response 400: `{"error":"estado invalido. Valores: pendiente, aprobado, rechazado, cancelado"}`

#### 27G. `GET /api/v1/mobile/me/adelantos/<id>`
- Devuelve el detalle de un adelanto propio.
- Response 200:
```json
{
  "id":81,
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "fecha_solicitud":"2026-04-17",
  "estado":"aprobado",
  "created_at":"2026-04-17T09:30:00",
  "resuelto_at":"2026-04-18T11:10:00",
  "resuelto_by_usuario":"rrhh"
}
```
- Response 404: `{"error":"Adelanto no encontrado"}`

#### 27H. `POST /api/v1/mobile/me/adelantos`
- No requiere body.
- Crea una solicitud de adelanto para el mes calendario actual.
- Estado inicial siempre: `pendiente`.
- Response 201:
```json
{
  "id":81,
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "fecha_solicitud":"2026-04-17",
  "estado":"pendiente",
  "created_at":"2026-04-17T09:30:00",
  "resuelto_at":null,
  "resuelto_by_usuario":null
}
```
- Response 409: `{"error":"Ya solicitaste un adelanto en este mes."}`

---

### Pedidos de mercaderia

#### Esquema `PedidoMercaderiaItem`
- Campos principales:
  - `id`
  - `periodo`, `periodo_year`, `periodo_month`
  - `fecha_pedido`
  - `estado`: `pendiente` | `aprobado` | `rechazado` | `cancelado`
  - `cantidad_items`
  - `total_bultos`
  - `total_unidades`: suma de las unidades equivalentes de todos los items
  - `motivo_rechazo`
  - `created_at`
  - `resuelto_at`
  - `resuelto_by_usuario`
  - `items[]`
- Cada item dentro de `items[]` expone:
  - `id`
  - `articulo_id`
  - `codigo_articulo`
  - `descripcion`
  - `unidades_por_bulto`
  - `cantidad_bultos`
  - `cantidad_unidades`: unidades sueltas adicionales
  - `total_unidades`: `cantidad_bultos * unidades_por_bulto + cantidad_unidades`

`cantidad_bultos` y `cantidad_unidades` pueden combinarse. Si un campo no se
envia se interpreta como `0`; al menos uno de los dos debe ser mayor que cero.
Los clientes anteriores que solo envian `cantidad_bultos` siguen siendo compatibles.

#### Flujo recomendado para Flutter
1. Llamar `GET /api/v1/mobile/me/pedidos-mercaderia/resumen` al abrir la pantalla.
2. Si `ya_solicitado=false`, cargar el catalogo con `GET /api/v1/mobile/me/pedidos-mercaderia/articulos`.
3. Crear con `POST /api/v1/mobile/me/pedidos-mercaderia`.
4. Si el pedido sigue `pendiente`, actualizar con `PUT /api/v1/mobile/me/pedidos-mercaderia/<id>` o cancelar con `DELETE /api/v1/mobile/me/pedidos-mercaderia/<id>`.
5. Para historial aprobado, usar `GET /api/v1/mobile/me/pedidos-mercaderia?estado=aprobado`.

#### 27I. `GET /api/v1/mobile/me/pedidos-mercaderia/resumen`
- Resumen para la pantalla inicial de pedidos de mercaderia.
- Devuelve estado del mes actual, ultimo pedido, ultimo aprobado y contadores.
- Response 200:
```json
{
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "ya_solicitado":true,
  "pedido_mes_actual":{
    "id":91,
    "periodo":"2026-04",
    "periodo_year":2026,
    "periodo_month":4,
    "fecha_pedido":"2026-04-18",
    "estado":"pendiente",
    "cantidad_items":2,
    "total_bultos":3,
    "total_unidades":31,
    "motivo_rechazo":null,
    "created_at":"2026-04-18T09:30:00",
    "resuelto_at":null,
    "resuelto_by_usuario":null,
    "items":[
      {
        "id":1,
        "articulo_id":5,
        "codigo_articulo":"A1",
        "descripcion":"Gaseosa",
        "unidades_por_bulto":8,
        "cantidad_bultos":2,
        "cantidad_unidades":3,
        "total_unidades":19
      }
    ]
  },
  "ultimo_pedido":{
    "id":91,
    "periodo":"2026-04",
    "periodo_year":2026,
    "periodo_month":4,
    "fecha_pedido":"2026-04-18",
    "estado":"pendiente",
    "cantidad_items":2,
    "total_bultos":3,
    "total_unidades":31,
    "motivo_rechazo":null,
    "created_at":"2026-04-18T09:30:00",
    "resuelto_at":null,
    "resuelto_by_usuario":null,
    "items":[]
  },
  "ultimo_pedido_aprobado":{
    "id":81,
    "periodo":"2026-03",
    "periodo_year":2026,
    "periodo_month":3,
    "fecha_pedido":"2026-03-14",
    "estado":"aprobado",
    "cantidad_items":1,
    "total_bultos":2,
    "total_unidades":16,
    "motivo_rechazo":null,
    "created_at":"2026-03-14T08:45:00",
    "resuelto_at":"2026-03-15T11:00:00",
    "resuelto_by_usuario":"rrhh",
    "items":[]
  },
  "total_historial":2,
  "historial_aprobados_total":1,
  "pendientes_total":1
}
```

#### 27J. `GET /api/v1/mobile/me/pedidos-mercaderia/estado`
- Devuelve el estado del pedido del mes calendario actual del servidor.
- `pedido` usa el mismo esquema que detalle, alta y actualizacion.
- Response 200:
```json
{
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "ya_solicitado":true,
  "pedido":{
    "id":91,
    "periodo":"2026-04",
    "periodo_year":2026,
    "periodo_month":4,
    "fecha_pedido":"2026-04-18",
    "estado":"pendiente",
    "cantidad_items":2,
    "total_bultos":3,
    "total_unidades":31,
    "motivo_rechazo":null,
    "created_at":"2026-04-18T09:30:00",
    "resuelto_at":null,
    "resuelto_by_usuario":null,
    "items":[
      {
        "id":1,
        "articulo_id":5,
        "codigo_articulo":"A1",
        "descripcion":"Gaseosa",
        "unidades_por_bulto":8,
        "cantidad_bultos":2,
        "cantidad_unidades":3,
        "total_unidades":19
      }
    ]
  }
}
```
- Si todavia no hubo pedido en el mes: `ya_solicitado=false` y `pedido=null`.

#### 27K. `GET /api/v1/mobile/me/pedidos-mercaderia/articulos?q=&page=&per_page=`
- Catalogo paginado de articulos habilitados para pedido.
- `q` es opcional, admite varias palabras y busca por codigo, descripcion, marca, familia, sabor, division, codigos de barras, presentaciones y tipo de producto.
- Solo expone articulos importados desde CSV con:
  - `Activo = SI`
  - `Anulado = NO`
  - `Usado en dispositivo movil = SI`
  - `TIPO DE PRODUCTO = MERCADERIA`
- Response 200:
```json
{
  "items":[
    {
      "id":5,
      "codigo_articulo":"A1",
      "descripcion":"Gaseosa",
      "unidades_por_bulto":8,
      "bultos_por_pallet":72,
      "marca":"Marca",
      "familia":"Familia",
      "sabor":"Cola",
      "division":"Bebidas"
    }
  ],
  "total":1,
  "page":1,
  "per_page":20
}
```

#### 27L. `GET /api/v1/mobile/me/pedidos-mercaderia?page=&per_page=&estado=`
- Lista paginada del historial de pedidos del empleado autenticado.
- `estado`: `pendiente` | `aprobado` | `rechazado` | `cancelado` (opcional)
- Para historial de aprobados usar `estado=aprobado`.
- Response 200:
```json
{
  "items":[
    {
      "id":91,
      "periodo":"2026-04",
      "periodo_year":2026,
      "periodo_month":4,
      "fecha_pedido":"2026-04-18",
      "estado":"pendiente",
      "cantidad_items":2,
      "total_bultos":3,
      "total_unidades":31,
      "motivo_rechazo":null,
      "created_at":"2026-04-18T09:30:00",
      "resuelto_at":null,
      "resuelto_by_usuario":null,
      "items":[
        {
          "id":1,
          "articulo_id":5,
          "codigo_articulo":"A1",
          "descripcion":"Gaseosa",
          "unidades_por_bulto":8,
          "cantidad_bultos":2,
          "cantidad_unidades":3,
          "total_unidades":19
        }
      ]
    }
  ],
  "total":1,
  "page":1,
  "per_page":20
}
```
- Response 400: `{"error":"estado invalido. Valores: pendiente, aprobado, rechazado, cancelado"}`

#### 27M. `GET /api/v1/mobile/me/pedidos-mercaderia/<id>`
- Devuelve el detalle de un pedido propio.
- Response 200:
```json
{
  "id":91,
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "fecha_pedido":"2026-04-18",
  "estado":"aprobado",
  "cantidad_items":2,
  "total_bultos":3,
  "total_unidades":31,
  "motivo_rechazo":null,
  "created_at":"2026-04-18T09:30:00",
  "resuelto_at":"2026-04-19T11:10:00",
  "resuelto_by_usuario":"rrhh",
  "items":[
    {
      "id":1,
      "articulo_id":5,
      "codigo_articulo":"A1",
      "descripcion":"Gaseosa",
      "unidades_por_bulto":8,
      "cantidad_bultos":2,
      "cantidad_unidades":3,
      "total_unidades":19
    }
  ]
}
```
- Response 404: `{"error":"Pedido no encontrado"}`

#### 27N. `POST /api/v1/mobile/me/pedidos-mercaderia`
- Crea el pedido del mes actual.
- Solo se permite un pedido por empleado por mes.
- Validaciones:
  - `items` es obligatorio
  - no se permite repetir el mismo `articulo_id` dentro del mismo pedido
  - `cantidad_bultos` es opcional, debe ser entero mayor o igual a cero y por defecto vale `0`
  - `cantidad_unidades` es opcional, representa unidades sueltas adicionales, debe ser entero mayor o igual a cero y por defecto vale `0`
  - por cada item, al menos uno entre `cantidad_bultos` y `cantidad_unidades` debe ser mayor que cero
  - el articulo debe existir y estar habilitado para pedido
- Request body:
```json
{
  "items":[
    {"articulo_id":5, "cantidad_bultos":2, "cantidad_unidades":3},
    {"articulo_id":6, "cantidad_bultos":0, "cantidad_unidades":5}
  ]
}
```
- Response 201:
```json
{
  "id":91,
  "periodo":"2026-04",
  "periodo_year":2026,
  "periodo_month":4,
  "fecha_pedido":"2026-04-18",
  "estado":"pendiente",
  "cantidad_items":2,
  "total_bultos":3,
  "total_unidades":31,
  "motivo_rechazo":null,
  "created_at":"2026-04-18T09:30:00",
  "resuelto_at":null,
  "resuelto_by_usuario":null,
  "items":[
    {
      "id":1,
      "articulo_id":5,
      "codigo_articulo":"A1",
      "descripcion":"Gaseosa",
      "unidades_por_bulto":8,
      "cantidad_bultos":2,
      "cantidad_unidades":3,
      "total_unidades":19
    }
  ]
}
```
- Response 400: `{"error":"Debe enviar al menos un articulo."}`
- Response 409: `{"error":"Ya registraste un pedido de mercaderia en este mes."}`

#### 27O. `PUT /api/v1/mobile/me/pedidos-mercaderia/<id>`
- Reemplaza los items de un pedido propio.
- Solo disponible en estado `pendiente`.
- Request body:
```json
{
  "items":[
    {"articulo_id":5, "cantidad_bultos":4, "cantidad_unidades":2}
  ]
}
```
- Response 200: mismo esquema que `GET /api/v1/mobile/me/pedidos-mercaderia/<id>`
- Response 400: `{"error":"No se puede editar un pedido en estado 'aprobado'."}`
- Response 404: `{"error":"Pedido no encontrado"}`

#### 27P. `DELETE /api/v1/mobile/me/pedidos-mercaderia/<id>`
- Cancela el pedido del mes.
- No elimina fisicamente el registro.
- Solo disponible en estado `pendiente`.
- Response 200: mismo esquema que `GET /api/v1/mobile/me/pedidos-mercaderia/<id>`, con `estado="cancelado"`.
- Response 400: `{"error":"No se puede cancelar un pedido en estado 'aprobado'."}`
- Response 404: `{"error":"Pedido no encontrado"}`

---

### Horarios

#### 28. `GET /api/v1/mobile/me/horarios-asignaciones`
- Lista historial completo de asignaciones de horario del empleado.
- Response 200 (array):
```json
[
  {
    "id":5,
    "horario_id":2,
    "horario_nombre":"Turno maÃ±ana",
    "fecha_desde":"2026-01-01",
    "fecha_hasta":null
  }
]
```

#### 29. `GET /api/v1/mobile/me/horarios-asignaciones/actual`
- Asignacion de horario vigente a la fecha actual con detalle de dias.
- Response 200 (con horario asignado):
```json
{
  "asignacion":{"id":5,"horario_id":2,"horario_nombre":"Turno maÃ±ana","fecha_desde":"2026-01-01","fecha_hasta":null},
  "dias":[{"dia_semana":1},{"dia_semana":2},{"dia_semana":3},{"dia_semana":4},{"dia_semana":5}]
}
```
- `dia_semana`: 1=Lunes ... 7=Domingo (ISO week day)
- Response 200 (sin horario asignado):
```json
{"asignacion":null,"dias":[]}
```

---

### Francos

#### 30. `GET /api/v1/mobile/me/francos?desde=&hasta=&page=&per_page=`
- Lista paginada de francos (dias libres) del empleado.
- Response 200:
```json
{
  "items":[
    {"id":3,"empleado_id":12,"fecha":"2026-03-28","motivo":"Franco compensatorio"}
  ],
  "total":1,
  "page":1,
  "per_page":20
}
```

#### 31. `GET /api/v1/mobile/me/francos/<id>`
- Response 200: objeto franco.
- Response 404: `{"error":"Franco no encontrado"}`

---

### Legajo

#### 32. `GET /api/v1/mobile/me/legajo/resumen?periodo=&desde=&hasta=`
- Resumen del legajo del empleado autenticado.
- `periodo`: `7d` | `30d` | `90d` | `mes_actual` | `anio_actual` | `custom`. Default: `anio_actual`.
- `desde` / `hasta`: fechas ISO `YYYY-MM-DD`. Si se informan, fuerzan `periodo=custom`.
- Response 200:
```json
{
  "ok": true,
  "periodo": {
    "desde": "2026-01-01",
    "hasta": "2026-05-16",
    "preset": "anio_actual"
  },
  "resumen": {
    "historico": {"total": 8, "vigentes": 7, "anulados": 1},
    "periodo": {"total": 3, "graves": 0, "media": 1, "leve": 2, "sin_severidad": 0},
    "por_tipo": [{"label": "Llamado de atencion", "total": 2, "pct": 66.7}],
    "por_severidad": [{"severidad": "leve", "total": 2, "pct": 66.7}],
    "recientes": []
  }
}
```
- Response 400: `{"ok":false,"error":"El rango de fechas es invalido (desde > hasta)."}`

#### 33. `GET /api/v1/mobile/me/legajo/tipos-evento`
- Tipos de evento activos para renderizar filtros/formularios mobile.
- Response 200:
```json
{
  "ok": true,
  "items": [
    {
      "id": 3,
      "codigo": "llamado_atencion",
      "nombre": "Llamado de atencion",
      "requiere_rango_fechas": false,
      "permite_adjuntos": true,
      "habilitado_mobile": false,
      "activo": true
    }
  ],
  "total": 1
}
```

#### 34. `GET /api/v1/mobile/me/legajo/eventos?tipo_id=&estado=&severidad=&desde=&hasta=&q=&page=&per_page=`
- Lista paginada de eventos del legajo del empleado.
- `estado`: `vigente` | `anulado` | `all` (opcional)
- `severidad`: `leve` | `media` | `grave` | `all` (opcional)
- `desde` / `hasta`: filtran por `fecha_evento`.
- `q`: busca por titulo, descripcion o datos del empleado.
- Response 200:
```json
{
  "ok": true,
  "items":[
    {
      "id":45,
      "empresa_id": 3,
      "empleado_id": 12,
      "tipo_id":3,
      "tipo_codigo":"llamado_atencion",
      "tipo_nombre":"Llamado de atencion",
      "fecha_evento":"2026-03-10",
      "fecha_desde":null,
      "fecha_hasta":null,
      "titulo":"Llegada tarde reiterada",
      "descripcion":"Tercer llamado en el mes",
      "estado":"vigente",
      "severidad":"grave",
      "justificacion_id": null,
      "created_at": "2026-03-10T09:00:00",
      "updated_at": "2026-03-10T09:00:00"
    }
  ],
  "total":1,
  "page":1,
  "per_page":20,
  "pagination": {"page":1, "per_page":20, "total":1, "has_more":false}
}
```
- Response 400: `{"ok":false,"error":"estado debe ser 'vigente' o 'anulado'"}`

#### 35. `GET /api/v1/mobile/me/legajo/eventos/<id>`
- Detalle de un evento del legajo. No incluye documentacion adjunta.
- Response 200:
```json
{
  "ok": true,
  "id": 45,
  "empresa_id": 3,
  "empleado_id": 12,
  "tipo_id": 3,
  "tipo_codigo": "llamado_atencion",
  "tipo_nombre": "Llamado de atencion",
  "fecha_evento": "2026-03-10",
  "fecha_desde": null,
  "fecha_hasta": null,
  "titulo": "Llegada tarde reiterada",
  "descripcion": "Tercer llamado en el mes",
  "estado": "vigente",
  "severidad": "grave",
  "justificacion_id": null,
  "created_at": "2026-03-10T09:00:00",
  "updated_at": "2026-03-10T09:00:00"
}
```
- Response 404: `{"ok":false,"error":"Evento no encontrado"}`

#### 36. `GET /api/v1/mobile/me/legajo/adjuntos/<id>` â€” BLOQUEADO
- Acceso a documentacion deshabilitado para empleados.
- Response 403: `{"ok":false,"error":"No autorizado"}`

#### 36A. `GET /api/v1/mobile/me/legajo/eventos-admin/permisos`
- Indica si el empleado autenticado puede cargar eventos de legajo sobre otros empleados desde mobile.
- Permiso requerido en backend: `legajos.eventos.mobile.create`.
- Alcances posibles: `global`, `empresa`, `sucursal`, `sector`, `equipo`, `propio`.
- Response 200:
```json
{
  "ok": true,
  "puede_cargar": true,
  "permiso": "legajos.eventos.mobile.create",
  "alcance": "sector"
}
```

#### 36B. `GET /api/v1/mobile/me/legajo/eventos-admin/empleados?q=&page=&per_page=`
- Busca empleados activos visibles segun el alcance del permiso mobile.
- Response 200:
```json
{
  "ok": true,
  "items": [
    {
      "id": 20,
      "empresa_id": 3,
      "legajo": "L-20",
      "dni": "30111222",
      "apellido": "Perez",
      "nombre": "Ana",
      "display_name": "Perez Ana",
      "empresa_nombre": "Empresa A",
      "sucursal_id": 4,
      "sucursal_nombre": "Centro",
      "sector_id": 5,
      "sector_nombre": "Operaciones"
    }
  ],
  "total": 1,
  "page": 1,
  "per_page": 20,
  "alcance": "sector"
}
```
- Response 403: `{"ok":false,"error":"No tiene permisos para cargar eventos de legajo."}`

#### 36C. `GET /api/v1/mobile/me/legajo/eventos-admin/tipos`
- Devuelve solo tipos de evento activos con `habilitado_mobile = 1`.
- Response 200:
```json
{
  "ok": true,
  "items": [
    {
      "id": 3,
      "codigo": "observacion",
      "nombre": "Observacion",
      "requiere_rango_fechas": false,
      "permite_adjuntos": true,
      "habilitado_mobile": true,
      "activo": true
    }
  ],
  "total": 1
}
```

#### 36D. `POST /api/v1/mobile/me/legajo/eventos-admin`
- Crea un evento de legajo sobre un empleado visible segun el alcance del permiso.
- Acepta `application/json` o `multipart/form-data`.
- Campos:
  - `empleado_id` obligatorio.
  - `tipo_id` obligatorio; el tipo debe estar activo y `habilitado_mobile = 1`.
  - `fecha_evento` obligatorio, formato `YYYY-MM-DD`.
  - `fecha_desde` / `fecha_hasta` obligatorios solo si el tipo requiere rango.
  - `titulo` opcional.
  - `descripcion` obligatoria.
  - `severidad`: `leve`, `media`, `grave` u omitido.
  - Adjuntos opcionales en campos `adjuntos`, `adjunto`, `archivo` o `evidencia`, si el tipo permite adjuntos.
- Response 201:
```json
{
  "ok": true,
  "evento": {
    "id": 77,
    "empresa_id": 3,
    "empleado_id": 20,
    "tipo_id": 3,
    "tipo_nombre": "Observacion",
    "fecha_evento": "2026-07-29",
    "fecha_desde": null,
    "fecha_hasta": null,
    "titulo": "Observacion operativa",
    "descripcion": "Detalle cargado desde mobile",
    "estado": "vigente",
    "severidad": "leve"
  },
  "adjuntos_guardados": 1
}
```
- Response 400: validacion de campos, tipo no habilitado o adjuntos no permitidos.
- Response 403: sin permiso o empleado fuera de alcance.

#### 36E. `GET /api/v1/mobile/me/legajo/historial-por-tipo`
- Devuelve todos los tipos de evento activos con la cantidad total de eventos y eventos vigentes del empleado autenticado.
- Util para mostrar un resumen tipo tarjeta por categoria en la pantalla de legajo.
- Incluye tipos con `total: 0` para que Flutter pueda pintar todas las categorias.
- Ordenado por `total` descendente, luego nombre.
- Response 200:
```json
{
  "ok": true,
  "total_tipos": 4,
  "items": [
    {
      "tipo_id": 3,
      "codigo": "llamado_atencion",
      "nombre": "Llamado de atencion",
      "total": 5,
      "vigentes": 4,
      "ultima_fecha": "2026-03-10"
    },
    {
      "tipo_id": 1,
      "codigo": "felicitacion",
      "nombre": "Felicitacion",
      "total": 2,
      "vigentes": 2,
      "ultima_fecha": "2025-08-01"
    },
    {
      "tipo_id": 5,
      "codigo": "capacitacion",
      "nombre": "Capacitacion",
      "total": 0,
      "vigentes": 0,
      "ultima_fecha": null
    }
  ]
}
```
- Campos:
  - `total`: eventos del empleado en este tipo (vigentes + anulados)
  - `vigentes`: solo eventos en estado `vigente`
  - `ultima_fecha`: fecha del evento mas reciente (`null` si no tiene ninguno)
- Response 500: `{"ok":false,"error":"No se pudo obtener el historial por tipo."}`

---

### KPIs Sectoriales

#### 37. `GET /api/v1/mobile/me/kpis-sector?anio=YYYY`
- KPIs del sector del empleado autenticado para el aÃ±o solicitado.
- `anio`: aÃ±o a consultar (opcional, default = aÃ±o actual del servidor).
- Para cada KPI muestra resultado acumulado vs objetivo anual del sector, con semaforo y recomendacion.
- Fuente de datos: resultados cargados por CSV desde el panel web. Los codigos KPI se interpretan dentro del sector actual del empleado.
- Regla de refresco de datos: si una importacion web contiene filas del mes actual del servidor, backend reemplaza ese mes solo para los empleados incluidos en el CSV antes de insertar los nuevos datos. Los meses historicos no se borran masivamente; se insertan/actualizan registros coincidentes.
- Response 200:
```json
{
  "anio": 2026,
  "sector": {
    "id": 3,
    "nombre": "Entrega"
  },
  "kpis": [
    {
      "kpi_id": 1,
      "codigo": "BULTOS_ENT",
      "nombre": "Bultos entregados",
      "unidad": "bultos",
      "tipo_acumulacion": "suma",
      "mayor_es_mejor": true,
      "condicion": "gte",
      "condicion_simbolo": "â‰¥",
      "objetivo_anual": 1200.0,
      "valor_min": null,
      "valor_max": null,
      "resultado_acumulado": 450.0,
      "progreso_pct": 37.5,
      "progreso_esperado_pct": 30.0,
      "semaforo": "verde",
      "recomendacion": "En camino al objetivo anual."
    },
    {
      "kpi_id": 2,
      "codigo": "DISPERSION_KM",
      "nombre": "Dispersion de recorrido",
      "unidad": "km",
      "tipo_acumulacion": "promedio",
      "mayor_es_mejor": false,
      "condicion": "between",
      "condicion_simbolo": "entre",
      "objetivo_anual": 0.0,
      "valor_min": 8.0,
      "valor_max": 12.0,
      "resultado_acumulado": 10.3,
      "progreso_pct": 0.0,
      "progreso_esperado_pct": 100.0,
      "semaforo": "verde",
      "recomendacion": "Dentro del rango objetivo (8.0 â€“ 12.0)."
    }
  ]
}
```
- Campos del KPI:
  - `tipo_acumulacion`: `suma` | `promedio` | `ultimo`
    - `suma`: `resultado_acumulado` = suma de todos los registros diarios del aÃ±o. Ideal para conteos (bultos, entregas).
    - `promedio`: `resultado_acumulado` = promedio de todos los registros del aÃ±o. Ideal para tasas o porcentajes (satisfaccion, calidad).
    - `ultimo`: `resultado_acumulado` = el valor mas reciente cargado en el aÃ±o (por fecha). Ideal para indicadores tipo snapshot que se reemplazan al cambiar (NPS, stock, tasas que no se promedian).
  - `mayor_es_mejor`: `true` si mayor valor es mejor resultado
  - `condicion`: `gte` | `lte` | `eq` | `between`
  - `condicion_simbolo`: `â‰¥` | `â‰¤` | `=` | `entre`
  - `objetivo_anual`: objetivo simple del sector (0 si condicion es `between` o no configurado)
  - `valor_min` / `valor_max`: limites del rango (`null` salvo condicion `between`)
  - `resultado_acumulado`: valor acumulado del empleado en el aÃ±o segun `tipo_acumulacion` (ver arriba)
  - `progreso_pct`: porcentaje del objetivo cubierto (`resultado / objetivo * 100`); 0 para `between`
  - `progreso_esperado_pct`: porcentaje del aÃ±o transcurrido (ritmo lineal); 100 para `promedio`/`ultimo`/`between`
  - `semaforo`: `verde` | `amarillo` | `rojo` | `gris`
    - `gris`: sin objetivo definido
    - Condicion `gte`: verde â‰¥90% ritmo, amarillo 70-90%, rojo <70%
    - Condicion `lte`: verde â‰¤110% del limite, amarillo â‰¤130%, rojo >130%
    - Condicion `eq`: verde Â±10%, amarillo Â±25%, rojo fuera
    - Condicion `between`: verde dentro del rango, amarillo â‰¤10% del margen exterior, rojo fuera
  - `recomendacion`: texto corto para mostrar al empleado
- Si el empleado no tiene sector asignado, `sector.id` es `null` y `kpis` es `[]`.
- Response 400: `{"error":"Ano invalido."}`
- Response 500: `{"error":"No se pudieron obtener los KPIs."}`

#### 37A. `GET /api/v1/mobile/me/kpis-sector/resumen?anio=YYYY&limit_meses=N&include_series=true&series_dias=60`
- Vista ampliada de KPIs del sector del empleado autenticado.
- Mantiene la vista actual dentro de `vista_actual.kpis` y agrega:
  - `ultimo_cargado`: ultimo resultado de KPI cargado para el empleado en el anio consultado.
  - `meses_cerrados`: KPIs agrupados por meses calendario cerrados.
  - `series_diaria` *(opcional)*: serie diaria de resultados por KPI con acumulados y semaforos por punto.
- Usa la misma fuente y regla de refresco de datos que `GET /me/kpis-sector`.
- `anio`: anio a consultar (opcional, default = anio actual del servidor).
- `limit_meses`: cantidad de meses cerrados a devolver, entero entre 1 y 12 (opcional, default = 6).
- `include_series`: `true` o `1` para incluir `series_diaria` en la respuesta (opcional, default omitido â†’ no se incluye).
- `series_dias`: cantidad de dias de historia a mostrar en `series_diaria`, entero entre 1 y 365 (opcional, default = 60). Solo aplica si `include_series=true`.
- Un mes cerrado es un mes calendario completo anterior al mes actual del servidor. Ejemplo: si hoy es 2026-05-28, el ultimo mes cerrado es 2026-04.
- `meses_cerrados` se devuelve de mas reciente a mas antiguo.
- Response 200 (sin `include_series`):
```json
{
  "anio": 2026,
  "sector": {
    "id": 3,
    "nombre": "Entrega"
  },
  "vista_actual": {
    "kpis": [
      {
        "kpi_id": 1,
        "codigo": "BULTOS_ENT",
        "nombre": "Bultos entregados",
        "unidad": "bultos",
        "tipo_acumulacion": "suma",
        "mayor_es_mejor": true,
        "condicion": "gte",
        "condicion_simbolo": ">=",
        "objetivo_anual": 1200.0,
        "valor_min": null,
        "valor_max": null,
        "resultado_acumulado": 450.0,
        "progreso_pct": 37.5,
        "progreso_esperado_pct": 30.0,
        "semaforo": "verde",
        "recomendacion": "En camino al objetivo anual."
      }
    ]
  },
  "ultimo_cargado": {
    "kpi_id": 1,
    "codigo": "BULTOS_ENT",
    "nombre": "Bultos entregados",
    "unidad": "bultos",
    "tipo_acumulacion": "suma",
    "mayor_es_mejor": true,
    "condicion": "gte",
    "condicion_simbolo": ">=",
    "objetivo_anual": 1200.0,
    "objetivo_periodo": 3.2877,
    "valor_min": null,
    "valor_max": null,
    "resultado": 38.0,
    "valor": 38.0,
    "progreso_pct": 1155.8,
    "semaforo": "verde",
    "recomendacion": "En camino al objetivo anual.",
    "fecha_resultado": "2026-04-30",
    "cargado_at": "2026-05-01T08:15:00"
  },
  "meses_cerrados": [
    {
      "periodo": "2026-04",
      "periodo_year": 2026,
      "periodo_month": 4,
      "mes_nombre": "Abril",
      "desde": "2026-04-01",
      "hasta": "2026-04-30",
      "cerrado": true,
      "resumen": {
        "total": 1,
        "verde": 1,
        "amarillo": 0,
        "rojo": 0,
        "gris": 0
      },
      "kpis": [
        {
          "kpi_id": 1,
          "codigo": "BULTOS_ENT",
          "nombre": "Bultos entregados",
          "unidad": "bultos",
          "tipo_acumulacion": "suma",
          "mayor_es_mejor": true,
          "condicion": "gte",
          "condicion_simbolo": ">=",
          "objetivo_anual": 1200.0,
          "objetivo_mes": 98.6301,
          "valor_min": null,
          "valor_max": null,
          "resultado_mes": 120.0,
          "progreso_pct": 121.7,
          "semaforo": "verde",
          "recomendacion": "En camino al objetivo anual.",
          "registros": 20,
          "fecha_ultimo_resultado": "2026-04-30"
        }
      ]
    }
  ],
  "meta": {
    "limit_meses": 6,
    "include_series": false,
    "series_dias": null
  }
}
```
- Response 200 con `include_series=true` â€” agrega el campo `series_diaria` y actualiza `meta`:
```json
{
  "meta": {
    "limit_meses": 6,
    "include_series": true,
    "series_dias": 60
  },
  "series_diaria": [
    {
      "kpi_id": 1,
      "codigo": "BULTOS_ENT",
      "nombre": "Bultos entregados",
      "unidad": "bultos",
      "tipo_acumulacion": "suma",
      "condicion": "gte",
      "condicion_simbolo": "â‰¥",
      "objetivo_anual": 1200.0,
      "valor_min": null,
      "valor_max": null,
      "periodo_desde": "2026-03-29",
      "periodo_hasta": "2026-05-28",
      "puntos": [
        {
          "fecha": "2026-05-27",
          "resultado_dia": 38.0,
          "objetivo_dia": 3.2877,
          "resultado_acumulado_a_fecha": 420.0,
          "objetivo_acumulado_a_fecha": 405.0,
          "progreso_dia_pct": 115.6,
          "progreso_acumulado_pct": 103.7,
          "semaforo_dia": "verde",
          "semaforo_acumulado": "verde"
        }
      ]
    }
  ]
}
```

##### Reglas de `series_diaria`

- Solo se incluye si `include_series=true`. Si no se pide, la clave `series_diaria` no existe en el payload (Flutter debe ignorar campos desconocidos).
- `puntos` solo contiene fechas con resultado real cargado. Los dias sin dato no se incluyen (no se rellena con 0).
- `periodo_desde` / `periodo_hasta`: ventana de display = `[hoy - series_dias + 1, hoy]`, acotada al inicio del anio.
- Los `resultado_acumulado_a_fecha` se calculan desde el inicio del anio, no solo desde `periodo_desde`. Esto garantiza que el acumulado sea correcto aunque el primer punto visible no sea el primero del anio.
- `objetivo_dia` y `objetivo_acumulado_a_fecha` por tipo:
  | tipo_acumulacion | condicion | objetivo_dia | objetivo_acumulado_a_fecha |
  |---|---|---|---|
  | `suma` | cualquiera menos `between` | `objetivo_anual / dias_en_aÃ±o` | `objetivo_anual Ã— (dia_del_aÃ±o / total_dias)` |
  | `promedio` | cualquiera menos `between` | `objetivo_anual` | `objetivo_anual` |
  | `ultimo` | cualquiera menos `between` | `objetivo_anual` | `objetivo_anual` |
  | cualquiera | `between` | `null` | `null` (usar `valor_min`/`valor_max`) |
- Para `ultimo`: cada `resultado_dia` es el valor del registro de esa fecha; `resultado_acumulado_a_fecha` es el ultimo valor cargado hasta esa fecha (equivale al valor del punto mas reciente en la ventana, no un promedio ni una suma).
- Para `ultimo` en `meses_cerrados`: `resultado_mes` es el valor del ultimo registro del mes (el mas reciente por fecha dentro del mes), no el promedio ni la suma.
- `semaforo_dia` y `semaforo_acumulado`: mismas reglas que el semaforo de `vista_actual` (verde/amarillo/rojo/gris).
- `puntos: []` si el KPI no tiene resultados en el anio (el KPI igual aparece en la lista con su definicion).

- `ultimo_cargado` es `null` si el empleado no tiene resultados cargados en el anio.
- `fecha_resultado`: fecha operativa del KPI informada en el CSV.
- `cargado_at`: fecha tecnica de insercion o ultima actualizacion en backend.
- Para meses sin datos en un KPI, `resultado_mes` es `null`, `registros` es `0` y `semaforo` es `"gris"`.
- Si el empleado no tiene sector asignado, `sector.id` es `null`, `vista_actual.kpis` es `[]`, `ultimo_cargado` es `null`, `meses_cerrados` es `[]` y `series_diaria` es `[]`.
- Response 400:
  - `{"error":"Ano invalido."}`
  - `{"error":"limit_meses invalido. Use un entero entre 1 y 12."}`
  - `{"error":"series_dias invalido. Use un entero entre 1 y 365."}`
- Response 500: `{"error":"No se pudieron obtener las vistas de KPIs."}`

#### 37B. `GET /api/v1/mobile/me/kpis-sector/dia?fecha=YYYY-MM-DD`
- Snapshot de todos los KPIs activos del sector del empleado autenticado para una fecha concreta.
- `fecha`: requerido, formato `YYYY-MM-DD`. No puede ser futura.
- Siempre devuelve una fila por KPI, haya o no resultado cargado para ese dÃ­a exacto.
- El acumulado se calcula desde el 1 de enero del aÃ±o de la fecha consultada.
- Response 200:
```json
{
  "fecha": "2026-05-27",
  "sector": {
    "id": 3,
    "nombre": "Entrega"
  },
  "kpis": [
    {
      "kpi_id": 1,
      "codigo": "BULTOS_ENT",
      "nombre": "Bultos entregados",
      "unidad": "bultos",
      "tipo_acumulacion": "suma",
      "mayor_es_mejor": true,
      "condicion": "gte",
      "condicion_simbolo": "â‰¥",
      "objetivo_anual": 1200.0,
      "valor_min": null,
      "valor_max": null,
      "tiene_resultado": true,
      "resultado_dia": 38.0,
      "objetivo_dia": 3.2877,
      "resultado_acumulado_a_fecha": 420.0,
      "objetivo_acumulado_a_fecha": 405.0,
      "progreso_dia_pct": 115.6,
      "progreso_acumulado_pct": 103.7,
      "semaforo_dia": "verde",
      "semaforo_acumulado": "verde"
    },
    {
      "kpi_id": 2,
      "codigo": "DISPERSION_KM",
      "nombre": "Dispersion de recorrido",
      "unidad": "km",
      "tipo_acumulacion": "promedio",
      "mayor_es_mejor": false,
      "condicion": "between",
      "condicion_simbolo": "entre",
      "objetivo_anual": 0.0,
      "valor_min": 8.0,
      "valor_max": 12.0,
      "tiene_resultado": false,
      "resultado_dia": null,
      "objetivo_dia": null,
      "resultado_acumulado_a_fecha": 10.3,
      "objetivo_acumulado_a_fecha": null,
      "progreso_dia_pct": 0.0,
      "progreso_acumulado_pct": 0.0,
      "semaforo_dia": "gris",
      "semaforo_acumulado": "verde"
    }
  ]
}
```
- Campos del KPI:
  - `tiene_resultado`: `true` si hay un valor cargado para esa fecha exacta.
  - `resultado_dia`: valor del dia (`null` si `tiene_resultado` es `false`).
  - `objetivo_dia`: objetivo del dia. Para `suma`: `objetivo_anual / dias_en_anio` (proporcional). Para `promedio`/`ultimo`: `objetivo_anual` (fijo â€” no se proratea). Para `between`: `null`.
  - `resultado_acumulado_a_fecha`: acumulado del empleado desde el 1 de enero hasta la fecha (segun `tipo_acumulacion`). `null` si no hay ningun resultado en el periodo.
  - `objetivo_acumulado_a_fecha`: objetivo proporcional acumulado hasta la fecha. `null` para `between`.
  - `semaforo_dia`: `"gris"` si `tiene_resultado` es `false`.
  - `semaforo_acumulado`: `"gris"` si `resultado_acumulado_a_fecha` es `null`.
- Si el empleado no tiene sector asignado, `sector.id` es `null` y `kpis` es `[]`.
- Response 400:
  - `{"error":"El parametro fecha es obligatorio (YYYY-MM-DD)."}`
  - `{"error":"Fecha invalida. Use formato YYYY-MM-DD."}`
  - `{"error":"La fecha no puede ser futura."}`
- Response 500: `{"error":"No se pudieron obtener los KPIs del dia."}`

---

### Premios y concursos

#### 37b. `GET /api/v1/mobile/me/compromiso?anio=YYYY`
- Índice de compromiso (engagement) del empleado autenticado: su **área** (su sector en su sucursal), su **sucursal** y
  su **empresa**, con el valor del año anterior y la variación. Lo carga RR. HH. en el panel (Gestión → Compromiso).
- `anio`: opcional. Sin él, el último año con datos de su empresa (o el año actual si no hay ninguno). Fuera de 2000 a
  2100 responde 400.
- Cada nivel trae `indice` (0 a 100, un decimal) o `null` si no hay dato. `calculado: true` indica que no se cargó un
  total y es el promedio simple de las áreas (sucursal) o de todas las áreas (empresa). `anterior` es el del año
  anterior y `variacion` la diferencia en puntos (o `null` si falta alguno).
- Response 200:
```json
{
  "anio": 2026,
  "anios_disponibles": [2026, 2025],
  "area": {"nombre": "Entrega", "indice": 72.0, "calculado": false, "anterior": 60.0, "variacion": 12.0},
  "sucursal": {"nombre": "Casa Central", "indice": 76.0, "calculado": true, "anterior": 65.0, "variacion": 11.0},
  "empresa": {"nombre": "Distribuidora Sur S.A.", "indice": 67.3, "calculado": true, "anterior": 65.0, "variacion": 2.3}
}
```
- Sin datos para su empresa: `anios_disponibles: []` y los tres `indice` en `null`. La app muestra "Todavía no hay
  datos" en lugar de ceros.

#### 37c. `POST /api/v1/mobile/me/dispositivo`
- Informa batería y conexión del teléfono para la sesión móvil actual. Requiere Bearer.
- Body: objeto JSON con tres campos opcionales.

  | Campo | Tipo | Valores |
  |---|---|---|
  | `bateria_pct` | integer o null | 0 a 100, sin decimales |
  | `estado_carga` | string o null | `charging`, `full`, `discharging`, `connectedNotCharging` |
  | `wifi` | boolean o null | `true` si está conectado por wifi |

- Si al menos uno tiene valor, se reemplazan los tres: enviar siempre los disponibles, porque un campo omitido o `null`
  borra el dato anterior. Si los tres faltan o son `null`, no se guarda nada y también responde 204.
- Ejemplo: `{"bateria_pct": 82, "estado_carga": "discharging", "wifi": true}`
- Response 204: sin body.
- 400 `Estado invalido`: el body no es un objeto JSON o un valor no es válido. 401: JWT ausente o inválido.
  403 `Sesion movil no disponible`: el token no tiene una sesión móvil asociada o el empleado está inactivo.

#### 38. `GET /api/v1/mobile/me/premios?anio=YYYY`
- Premios/rankings mensuales obtenidos por el empleado autenticado.
- `anio`: ano a consultar (opcional, default = ano actual del servidor).
- Devuelve siempre los 12 meses del ano para que Flutter pueda pintar tarjetas mes por mes.
- Response 200:
```json
{
  "anio": 2026,
  "sector": {
    "id": 3,
    "nombre": "Logistica"
  },
  "resumen": {
    "total_premios": 3,
    "mejor_ranking": 1,
    "primeros_puestos": 1,
    "podios": 2
  },
  "meses": [
    {
      "mes": 1,
      "nombre": "Enero",
      "premios": [
        {
          "id": 15,
          "periodo": "2026-01",
          "periodo_year": 2026,
          "periodo_month": 1,
          "mes_nombre": "Enero",
          "ranking": 1,
          "observaciones": null,
          "concurso": {
            "id": 2,
            "codigo": "SEGURIDAD",
            "nombre": "Premio de seguridad",
            "descripcion": null,
            "alcance": "global",
            "sector": null
          },
          "sector_empleado": {
            "id": 3,
            "nombre": "Logistica"
          }
        }
      ]
    },
    {
      "mes": 2,
      "nombre": "Febrero",
      "premios": []
    }
  ]
}
```
- `concurso.alcance`:
  - `global`: concurso comun a todos los sectores, por ejemplo Seguridad.
  - `sector`: concurso propio de un sector.
- Si el empleado salio 1ro en enero, 3ro en marzo y 4to en abril, esos tres meses tienen un item en `premios`; los meses sin premio devuelven `premios: []`.
- Response 400: `{"error":"Ano invalido."}`
- Response 500: `{"error":"No se pudieron obtener los premios."}`

---

### Seguridad

#### 39. `GET /api/v1/mobile/me/eventos-seguridad?page=&per=&tipo_evento=`
- Lista paginada de eventos de seguridad (ej. QR fuera de geocerca).
- Response 200:
```json
{
  "items":[
    {
      "id":901,
      "tipo_evento":"qr_geo_fuera_rango",
      "severidad":"alta",
      "alerta_fraude":true,
      "fecha":"2026-02-18T15:24:10",
      "fecha_operacion":"2026-02-18",
      "hora_operacion":"15:24",
      "lat":-34.6037,
      "lon":-58.3816,
      "ref_lat":-34.6020,
      "ref_lon":-58.3800,
      "distancia_m":315.2,
      "tolerancia_m":80.0,
      "sucursal_id":3
    }
  ],
  "page":1,
  "per_page":20,
  "total":1
}
```

---

### Trivia Operativa

Prefijo: `/api/v1/trivia`
Auth: Bearer JWT (mismo token mobile).

Respuestas exitosas: `{"success": true, "data": ...}`
Respuestas de error: `{"success": false, "error": "mensaje"}`

---

#### 40. `GET /api/v1/trivia/estado`
- Estado general del mÃ³dulo trivia para el empleado autenticado.
- Indica si hay trivia activa, si ya participÃ³ o tiene una participaciÃ³n en progreso, y los datos de su Ãºltima participaciÃ³n.
- Response 200 (sin trivia activa):
```json
{
  "success": true,
  "data": {
    "hay_trivia_activa": false,
    "trivia": null,
    "ya_participo": false,
    "participacion": null
  }
}
```
- Response 200 (con trivia activa, sin participar aÃºn):
```json
{
  "success": true,
  "data": {
    "hay_trivia_activa": true,
    "trivia": {
      "id": 3,
      "titulo": "Trivia Mayo 2026",
      "descripcion": "Preguntas de logÃ­stica y seguridad.",
      "fecha_inicio": "2026-05-24T08:00:00",
      "fecha_fin": "2026-05-31T23:59:00",
      "estado": "activa",
      "premio": "Vale de consumo $5000",
      "mensaje_ganador": "Â¡Sos el campeÃ³n del mes!",
      "anio": 2026
    },
    "ya_participo": false,
    "en_progreso": false,
    "participacion": null
  }
}
```
- Response 200 (ya completÃ³):
```json
{
  "success": true,
  "data": {
    "hay_trivia_activa": true,
    "trivia": {"id": 3, "titulo": "Trivia Mayo 2026", "...": "..."},
    "ya_participo": true,
    "en_progreso": false,
    "participacion": {
      "estado_resultado": "completado",
      "puntos_total": 80,
      "correctas": 8,
      "incorrectas": 2,
      "tiempo_total_segundos": 142,
      "posicion": null,
      "es_ganador": false
    }
  }
}
```

---

#### 41. `GET /api/v1/trivia/activa`
- Devuelve los datos de la trivia activa para el empleado (sin preguntas).
- Response 200:
```json
{
  "success": true,
  "data": {
    "id": 3,
    "titulo": "Trivia Mayo 2026",
    "descripcion": "Preguntas de logÃ­stica y seguridad.",
    "fecha_inicio": "2026-05-24T08:00:00",
    "fecha_fin": "2026-05-31T23:59:00",
    "estado": "activa",
    "premio": "Vale de consumo $5000",
    "mensaje_ganador": "Â¡Sos el campeÃ³n del mes!",
    "anio": 2026
  }
}
```
- Response 404: `{"success":false,"error":"No hay trivia activa."}`

---

#### 42. `POST /api/v1/trivia/iniciar`
- Registra el inicio de la participaciÃ³n del empleado y devuelve las preguntas.
- **Las respuestas correctas NO se incluyen en la respuesta.**
- No requiere body.
- Response 200:
```json
{
  "success": true,
  "data": {
    "trivia_id": 3,
    "titulo": "Trivia Mayo 2026",
    "descripcion": "Preguntas de logÃ­stica y seguridad.",
    "fecha_fin": "2026-05-31T23:59:00",
    "preguntas": [
      {
        "id": 101,
        "trivia_id": 3,
        "texto": "Â¿CuÃ¡ntos bultos caben en un pallet estÃ¡ndar?",
        "opcion_a": "60",
        "opcion_b": "72",
        "opcion_c": "80",
        "opcion_d": "48",
        "puntos": 10,
        "orden": 0
      },
      {
        "id": 102,
        "trivia_id": 3,
        "texto": "Â¿CuÃ¡l es el EPP obligatorio en almacÃ©n?",
        "opcion_a": "Guantes",
        "opcion_b": "Casco",
        "opcion_c": "Casco y calzado de seguridad",
        "opcion_d": "Ninguno",
        "puntos": 15,
        "orden": 1
      }
    ]
  }
}
```
- Response 200 (participaciÃ³n en progreso ya existente â€” Flutter debe reanudar):
```json
{
  "success": true,
  "en_progreso": true,
  "message": "TenÃ©s una participaciÃ³n en progreso para esta trivia.",
  "data": {
    "trivia_id": 3,
    "titulo": "Trivia Mayo 2026",
    "preguntas": ["..."]
  }
}
```
- Response 404: `{"success":false,"error":"No hay trivia activa disponible para vos."}`
- Response 409 (ya completÃ³): `{"success":false,"error":"Ya participaste en esta trivia."}`
- Nota: la respuesta correcta (`respuesta_correcta`) nunca se incluye en `preguntas`.

---

#### 43. `POST /api/v1/trivia/finalizar`
- EnvÃ­a todas las respuestas del empleado. El backend calcula puntaje, correctas, incorrectas y tiempo.
- Request:
```json
{
  "trivia_id": 3,
  "respuestas": [
    {
      "pregunta_id": 101,
      "respuesta": "B",
      "tiempo_respuesta_segundos": 8
    },
    {
      "pregunta_id": 102,
      "respuesta": "C",
      "tiempo_respuesta_segundos": 12
    }
  ]
}
```
- `respuesta`: `"A"` | `"B"` | `"C"` | `"D"` (mayÃºscula).
- `tiempo_respuesta_segundos`: opcional; segundos que tardÃ³ el empleado en responder esa pregunta.
- Response 200:
```json
{
  "success": true,
  "data": {
    "trivia_id": 3,
    "puntos_total": 25,
    "correctas": 2,
    "incorrectas": 0,
    "tiempo_total_segundos": 142,
    "total_preguntas": 2
  }
}
```
- Response 400: `{"success":false,"error":"trivia_id requerido."}`
- Response 404: `{"success":false,"error":"No iniciaste la participaciÃ³n en esta trivia."}`
- Response 409: `{"success":false,"error":"Ya enviaste tus respuestas para esta trivia."}`
- Response 410: `{"success":false,"error":"Esta trivia ya fue finalizada."}`
- Importante: el backend valida las respuestas contra las preguntas activas de la trivia. Si el empleado omite una pregunta, se cuenta como incorrecta.

---

#### 44. `GET /api/v1/trivia/ranking/<trivia_id>`
- Ranking de una trivia. Disponible para trivias activas y finalizadas.
- Orden: mayor puntaje â†’ menor tiempo â†’ inicio mÃ¡s temprano â†’ fin mÃ¡s temprano.
- Response 200:
```json
{
  "success": true,
  "data": {
    "trivia": {
      "id": 3,
      "titulo": "Trivia Mayo 2026",
      "estado": "finalizada",
      "premio": "Vale de consumo $5000",
      "anio": 2026
    },
    "ranking": [
      {
        "posicion": 1,
        "empleado_id": 12,
        "empleado_dni": "30111222",
        "empleado_nombre": "Lopez Ana",
        "puntos_total": 80,
        "correctas": 8,
        "incorrectas": 2,
        "tiempo_total_segundos": 98,
        "es_ganador": true
      },
      {
        "posicion": 2,
        "empleado_id": 15,
        "empleado_dni": "25333444",
        "empleado_nombre": "Gomez Carlos",
        "puntos_total": 80,
        "correctas": 8,
        "incorrectas": 2,
        "tiempo_total_segundos": 120,
        "es_ganador": false
      }
    ]
  }
}
```
- Response 404: `{"success":false,"error":"Trivia no encontrada."}`

---

#### 45. `GET /api/v1/trivia/historial?page=1&per_page=10`
- Lista de trivias finalizadas con datos del ganador de cada una.
- Response 200:
```json
{
  "success": true,
  "data": [
    {
      "id": 3,
      "titulo": "Trivia Mayo 2026",
      "descripcion": "Preguntas de logÃ­stica y seguridad.",
      "fecha_inicio": "2026-05-24T08:00:00",
      "fecha_fin": "2026-05-31T23:59:00",
      "estado": "finalizada",
      "premio": "Vale de consumo $5000",
      "mensaje_ganador": "Â¡Sos el campeÃ³n del mes!",
      "anio": 2026,
      "ganador_nombre": "Lopez Ana",
      "ganador_dni": "30111222",
      "ganador_puntos": 80
    }
  ],
  "total": 1,
  "page": 1,
  "per_page": 10
}
```

---

#### 46. `GET /api/v1/trivia/mi-historial`
- Historial completo de participaciones del empleado autenticado.
- Response 200:
```json
{
  "success": true,
  "data": [
    {
      "trivia_id": 3,
      "titulo": "Trivia Mayo 2026",
      "estado_trivia": "finalizada",
      "fecha_inicio": "2026-05-24T08:00:00",
      "fecha_fin": "2026-05-31T23:59:00",
      "premio": "Vale de consumo $5000",
      "puntos_total": 80,
      "correctas": 8,
      "incorrectas": 2,
      "tiempo_total_segundos": 142,
      "posicion": 1,
      "es_ganador": true,
      "estado_resultado": "completado",
      "fecha_inicio_participacion": "2026-05-25T09:14:00",
      "fecha_finalizacion": "2026-05-25T09:16:22"
    }
  ]
}
```

---

#### 47. `GET /api/v1/trivia/ganador/<trivia_id>`
- Ganador oficial de una trivia finalizada.
- Response 200:
```json
{
  "success": true,
  "data": {
    "trivia_id": 3,
    "titulo": "Trivia Mayo 2026",
    "premio": "Vale de consumo $5000",
    "mensaje_ganador": "Â¡Sos el campeÃ³n del mes!",
    "empleado_id": 12,
    "empleado_dni": "30111222",
    "empleado_nombre": "Lopez Ana",
    "puntos_total": 80,
    "tiempo_total_segundos": 98,
    "fecha_registro": "2026-06-01T00:01:00"
  }
}
```
- Response 404: `{"success":false,"error":"Ganador no disponible aÃºn."}`

---

#### 48. `GET /api/v1/trivia/ranking-anual/<anio>`
- Ranking anual acumulado de todos los empleados.
- Orden: mayor puntos acumulados â†’ mÃ¡s trivias ganadas â†’ mÃ¡s correctas â†’ menor tiempo â†’ mÃ¡s participaciones.
- Response 200:
```json
{
  "success": true,
  "anio": 2026,
  "data": [
    {
      "id": 1,
      "anio": 2026,
      "empleado_id": 12,
      "empleado_dni": "30111222",
      "empleado_nombre": "Lopez Ana",
      "puntos_anuales": 240,
      "trivias_participadas": 3,
      "trivias_ganadas": 2,
      "correctas_totales": 26,
      "incorrectas_totales": 4,
      "tiempo_total_anual": 380,
      "posicion": 1,
      "es_ganador_anual": false
    }
  ]
}
```

---

#### 49. `GET /api/v1/trivia/ganador-anual/<anio>`
- Ganador anual definitivo del aÃ±o indicado.
- Response 200:
```json
{
  "success": true,
  "data": {
    "id": 1,
    "anio": 2026,
    "empleado_id": 12,
    "empleado_dni": "30111222",
    "empleado_nombre": "Lopez Ana",
    "puntos_anuales": 240,
    "trivias_participadas": 3,
    "trivias_ganadas": 2,
    "correctas_totales": 26,
    "incorrectas_totales": 4,
    "tiempo_total_anual": 380,
    "posicion": 1,
    "es_ganador_anual": true
  }
}
```
- Response 404: `{"success":false,"error":"Ganador anual 2026 no disponible aÃºn."}`

---

#### 50. `GET /api/v1/trivia/notificaciones`
- Devuelve las notificaciones de trivia no leÃ­das del empleado.
- DiseÃ±ado para polling desde Flutter (no usa push).
- Response 200:
```json
{
  "success": true,
  "data": [
    {
      "id": 7,
      "trivia_id": 3,
      "trivia_titulo": "Trivia Mayo 2026",
      "tipo": "recordatorio_2h",
      "mensaje": "Â¡Quedan solo 2 horas para participar en 'Trivia Mayo 2026'! No te lo pierdas.",
      "enviada_en": "2026-05-31T21:59:00",
      "fecha_fin_trivia": "2026-05-31T23:59:00"
    }
  ]
}
```
- `tipo`: `recordatorio_24h` | `recordatorio_2h`

---

#### 51. `POST /api/v1/trivia/notificaciones/<id>/leer`
- Marca una notificaciÃ³n puntual como leÃ­da.
- No requiere body.
- Response 200: `{"success":true,"data":{"marcada":true}}`

---

#### 52. `POST /api/v1/trivia/notificaciones/leer-todas`
- Marca todas las notificaciones del empleado como leÃ­das.
- No requiere body.
- Response 200: `{"success":true,"data":{"marcadas":true}}`

---

### CalificaciÃ³n de la app

#### 53. `POST /api/v1/mobile/calificar-app`
- EnvÃ­a la valoraciÃ³n del empleado autenticado sobre la experiencia de uso de la app.
- Un empleado solo puede calificar **una vez por versiÃ³n**. Si envÃ­a `version_app: null` o lo omite, solo puede calificar una vez con versiÃ³n nula.
- Request:
```json
{
  "puntuacion": 4,
  "comentario": "Muy fÃ¡cil de usar, solo falta el modo oscuro",
  "pantalla": "asistencia",
  "version_app": "1.20.3"
}
```
  | Campo | Tipo | Requerido | Notas |
  |---|---|---|---|
  | `puntuacion` | int | SÃ­ | Entero entre 1 y 5 |
  | `comentario` | string | No | Texto libre, mÃ¡x. recomendado 500 chars |
  | `pantalla` | string | No | Nombre de la pantalla o secciÃ³n desde donde se lanzÃ³ el diÃ¡logo |
  | `version_app` | string | No | VersiÃ³n de la app instalada. Si se omite se registra como nula |

- Response 201:
```json
{"ok": true, "id": 42}
```
- Response 400 (puntuacion fuera de rango o ausente):
```json
{"ok": false, "error": "puntuacion debe ser un entero entre 1 y 5"}
```
- Response 409 (ya calificÃ³ esa versiÃ³n):
```json
{"ok": false, "error": "Ya calificaste esta versiÃ³n de la app"}
```

#### Flujo recomendado Flutter â€” CalificaciÃ³n de la app

Implementado via `AppRatingService` + `FlutterSecureStorage` (con `encryptedSharedPreferences: true` en Android).

**Claves de storage por versiÃ³n (`version` = valor de `PackageInfo.version`):**
| Clave | Descripcion |
|---|---|
| `rating_sessions_{version}` | Contador de sesiones acumuladas para esta versiÃ³n |
| `rating_rated_{version}` | `"1"` si el usuario ya calificÃ³ esta versiÃ³n |
| `rating_dismissals_{version}` | Contador de veces que el usuario descartÃ³ el diÃ¡logo |

**LÃ³gica `shouldShowDialog()`:**
1. Si `rating_rated_{version} == "1"` â†’ no mostrar.
2. Si `rating_dismissals_{version} >= maxDismissals` (default 2) â†’ no mostrar.
3. Incrementar `rating_sessions_{version}`; si el nuevo valor >= `minSessions` (default 3) â†’ mostrar.

**Al enviar calificaciÃ³n (`submitRating`):**
- Obtiene versiÃ³n actual via `PackageInfo.fromPlatform()` y llama `POST /calificar-app` con `version_app`.
- Si `ok: true` â†’ escribe `rating_rated_{version} = "1"` en storage.
- Si `409` â†’ el backend ya tiene la calificaciÃ³n; marcar igualmente `rating_rated_{version} = "1"`.

**Al descartar (`markDismissed`):**
- Incrementa `rating_dismissals_{version}`. Cuando llega a `maxDismissals`, no se vuelve a mostrar para esta versiÃ³n.

---

#### Flujo recomendado Flutter â€” Trivia

1. Al abrir el mÃ³dulo: `GET /api/v1/trivia/estado`
   - Si `hay_trivia_activa=false` â†’ mostrar pantalla de "sin trivia disponible".
   - Si `ya_participo=true` â†’ mostrar resultado previo y ranking.
   - Si `en_progreso=true` â†’ ir directamente a `POST /iniciar` para recuperar preguntas.
   - Si ninguna de las anteriores â†’ mostrar botÃ³n "Jugar".
2. Al tocar "Jugar": `POST /api/v1/trivia/iniciar`
   - Guardar localmente el `trivia_id` y `fecha_fin`.
3. El empleado responde todas las preguntas.
4. Al finalizar: `POST /api/v1/trivia/finalizar` con todas las respuestas.
5. Mostrar resultado (`puntos_total`, `correctas`, `incorrectas`).
6. Opcional: `GET /api/v1/trivia/ranking/<trivia_id>` para ver la posiciÃ³n en tiempo real.
7. Para notificaciones: polling periÃ³dico a `GET /api/v1/trivia/notificaciones` y marcar leÃ­das.

#### Reglas de negocio â€” Trivia

- Un empleado solo puede participar **una vez** por trivia. El backend valida esto independientemente del frontend.
- Las preguntas se entregan **sin la respuesta correcta**. Nunca se expone `respuesta_correcta` en respuestas de la API.
- Solo se puede responder una trivia mientras su estado sea `activa` y estÃ© dentro del horario `fecha_inicio` â€“ `fecha_fin`.
- Si el empleado omite una pregunta en el body de `/finalizar`, se cuenta como incorrecta con 0 puntos.
- El ranking definitivo se calcula automÃ¡ticamente cuando la trivia finaliza (scheduler o finalizaciÃ³n manual desde el panel admin).

---

### Feedback de calle

Prefijo: `/api/v1/feedback`
Auth: `Bearer JWT` mobile.

Uso funcional: el empleado carga problemas surgidos en la calle, seleccionando cliente y motivo. El backend determina automaticamente el sector de origen desde el empleado autenticado, toma el sector responsable configurado en el motivo y asigna el feedback al responsable vigente de ese sector.

Estados:
- `estado`: `pendiente` | `resuelto`
- `estado_actual`: `pendiente` | `resuelto`
- `condicion_temporal`: `pendiente_en_termino` | `pendiente_vencido` | `resuelto_en_termino` | `resuelto_fuera_termino`
- El vencimiento se calcula comparando `fecha_limite` contra la fecha/hora actual o `resuelto_at`. No se usa un estado persistido `vencido`.

Modelo base `FeedbackItem`:
```json
{
  "id": 123,
  "numero": "FB-00000123",
  "empresa_id": 1,
  "estado": "pendiente",
  "estado_actual": "pendiente",
  "condicion_temporal": "pendiente_en_termino",
  "descripcion": "Cliente sin material POP y demora en entrega.",
  "fecha_vencimiento": "2026-06-11",
  "fecha_limite": "2026-06-11 10:30",
  "created_at": "2026-06-08 10:30",
  "updated_at": "2026-06-08 10:30",
  "resuelto_at": null,
  "resuelto_en_sla": null,
  "resolucion_descripcion": null,
  "evidencia": {
    "filename": "foto_cliente.png",
    "mime_type": "image/png",
    "size_bytes": 245120,
    "url": "/media/feedback/evidencias/123"
  },
  "dias_restantes": 3,
  "minutos_restantes": 4320,
  "sector_origen": {"id": 7, "nombre": "Operaciones"},
  "sucursal": {"id": 2, "nombre": "Suc. Dolores"},
  "sector_responsable": {"id": 4, "nombre": "Logistica"},
  "responsable": {"id": 2, "nombre": "Maria Gomez", "legajo": "2001", "dni": "28999888"},
  "empleado": {"id": 10, "nombre": "Juan Perez", "legajo": "1020", "dni": "30111222"},
  "jefe_directo": {"id": 2, "nombre": "Maria Gomez", "legajo": "2001", "dni": "28999888"},
  "cliente": {"id": 55, "codigo": "CLI-001", "razon_social": "Cliente SA", "nombre_fantasia": "Cliente Centro", "tipo": "Minorista"},
  "motivo": {"id": 4, "nombre": "Entrega"},
  "resuelto_por": null
}
```

#### 54A. `GET /api/v1/feedback/motivos`
- Devuelve motivos activos para cargar feedback. La administracion de motivos se hace en el panel web.
- Cada motivo define el sector responsable, el plazo maximo y si foto/observacion son obligatorias.
- Flutter no debe enviar sector responsable ni responsable asignado al crear feedback. El backend lo calcula.
- Response 200:
```json
{
  "items": [
    {
      "id": 1,
      "nombre": "Cliente cerrado",
      "descripcion": "El local no pudo ser atendido.",
      "sector_responsable_id": 4,
      "sector_responsable_nombre": "Logistica",
      "tiempo_resolucion_valor": 48,
      "tiempo_resolucion_unidad": "HORAS",
      "sla_dias": 2,
      "requiere_foto": false,
      "requiere_observacion": true
    }
  ],
  "total": 1
}
```

---

#### 54B. `GET /api/v1/feedback/clientes?q=&page=&per_page=`
- Devuelve clientes activos importados por CSV desde el panel web.
- El frontend debe enviar en `q` el texto ingresado por el usuario. El mismo campo
  permite encontrar al cliente por nombre del negocio, razon social, direccion o codigo.
- Query:
  | Campo | Tipo | Default | Notas |
  |---|---|---|---|
  | `q` | string | null | Busca por id, sucursal, codigo, razon social, nombre de fantasia/negocio, telefonos, movil, email, domicilio/direccion, localidad, provincia o tipo |
  | `search` | string | null | Alias de `q` |
  | `query` | string | null | Alias de `q` |
  | `cliente_q` | string | null | Alias de `q`, usado tambien por el panel web |
  | `page` | int | 1 | Pagina |
  | `per_page` | int | 20 | Maximo 200 |

- `sucursal_origen` es el codigo numerico de la sucursal original del CSV.
- Mapeo para la interfaz:
  - nombre del negocio -> `nombre_fantasia`
  - razon social -> `razon_social`
  - direccion -> `domicilio`
  - codigo del cliente -> `codigo`
- La busqueda es parcial, no distingue mayusculas/minusculas y admite varias
  palabras. Cada palabra debe coincidir en alguno de los campos buscables.
- Prioridad de resultados: codigo o id exacto; codigo o id que comienza con el
  texto; razon social o fantasia exacta; razon social o fantasia que comienza
  con el texto; coincidencia parcial; domicilio y demas campos.
- Solo se devuelven clientes con `activo=1`.
- Ejemplos:
  - `GET /api/v1/feedback/clientes?q=CLI-001`
  - `GET /api/v1/feedback/clientes?q=Cliente Centro`
  - `GET /api/v1/feedback/clientes?q=Distribuidora SA`
  - `GET /api/v1/feedback/clientes?q=Siempre Viva 123`
- Presentacion recomendada en Flutter: mostrar `nombre_fantasia` como titulo
  cuando exista, y debajo `razon_social`, `codigo` y `domicilio` para evitar
  seleccionar un comercio equivocado.

- Response 200:
```json
{
  "items": [
    {
      "id": 55,
      "codigo": "CLI-001",
      "sucursal_origen": 1,
      "razon_social": "Cliente SA",
      "nombre_fantasia": "Cliente Centro",
      "telefonos": "1122334455",
      "movil": "1199998888",
      "email": "contacto@cliente.com",
      "domicilio": "Av. Siempre Viva 123",
      "localidad": "CABA",
      "provincia": "Buenos Aires",
      "tipo": "Minorista"
    }
  ],
  "page": 1,
  "per_page": 20,
  "total": 1
}
```

---

#### 54C. `GET /api/v1/feedback/historial?page=&per_page=&estado=&q=`
- Historial visible para el empleado autenticado: devuelve todos los feedbacks originados en su sector, no solamente los cargados por el empleado.
- `estado`: opcional. Usar `pendiente`, `resuelto` o `vencido`. `vencido` es alias de `condicion_temporal=pendiente_vencido`.
- `q`: busqueda por cliente, motivo, descripcion, resolucion, estado o nombres/legajos de participantes.
- Admite varias palabras; cada palabra debe coincidir con algun campo para que el resultado entre.
- Response 200:
```json
{"items":[{"id":123,"estado":"pendiente","estado_actual":"pendiente","...":"..."}],"page":1,"per_page":20,"total":1}
```

---

#### 54D. `GET /api/v1/feedback/bandeja?page=&per_page=&estado=&q=`
- Bandeja del responsable autenticado. Devuelve los feedbacks donde el empleado autenticado es el jefe directo/responsable asignado (`jefe_directo_id` o `responsable_id`).
- Mismos filtros y paginacion que historial.
- `q` usa la misma logica de busqueda por multiples palabras que historial.
- Response 200:
```json
{"items":[{"id":123,"estado":"pendiente","responsable":{"id":2,"nombre":"Maria Gomez"},"sector_responsable":{"id":4,"nombre":"Logistica"},"...":"..."}],"page":1,"per_page":20,"total":1}
```

---

#### 54E. `GET /api/v1/feedback/dashboard`
- Dashboard del empleado autenticado dentro del alcance de su empresa y sector asignado.
- Incluye totales, feedback resueltos, vencidos, motivos principales, ranking de carga y posicion personal contra el resto del personal.
- Response 200:
```json
{
  "resumen": {
    "total": 42,
    "resueltos": 20,
    "pendientes": 12,
    "en_proceso": 0,
    "vencidos": 4,
    "resueltos_en_sla": 18,
    "resueltos_fuera_sla": 2,
    "motivos_distintos": 5,
    "clientes_distintos": 30,
    "empleados_con_carga": 8
  },
  "top_motivos": [{"motivo_id": 1, "motivo_nombre": "Entrega", "total": 12, "resueltos": 8}],
  "ranking": [{"empleado_id": 10, "legajo": "1020", "apellido": "Perez", "nombre": "Juan", "total": 7}],
  "personal": {
    "empleado_id": 10,
    "total_cargados": 7,
    "posicion_ranking": 3,
    "total_personal_activo": 25,
    "promedio_por_empleado": 1.68,
    "porcentaje_sobre_total": 16.7
  },
  "totales": {"empleados_activos": 25, "empleados_con_carga": 8},
  "empleado": {"id": 10, "nombre": "Juan", "apellido": "Perez", "legajo": "1020", "empresa_id": 1}
}
```

---

#### 54F. `POST /api/v1/feedback`
- Crea un feedback para el empleado autenticado.
- Content-Type soportados:
  - `application/json`: para crear feedback sin foto.
  - `multipart/form-data`: para crear feedback con o sin foto.
- Request JSON:
```json
{
  "cliente_id": 55,
  "motivo_id": 1,
  "descripcion": "Cliente informa falta de producto y demora en reposicion."
}
```
- Request multipart/form-data:

| Campo | Tipo | Requerido | Notas |
|---|---|---|---|
| `cliente_id` | int/string | Si | Cliente activo importado por CSV |
| `motivo_id` | int/string | Si | Motivo activo con plazo mayor a 0 |
| `descripcion` | string | Condicional | Obligatoria solo si el motivo tiene `requiere_observacion=true` |
| `foto` | file | Condicional | Obligatoria solo si el motivo tiene `requiere_foto=true`. Tambien se aceptan los nombres `evidencia_file`, `evidencia` o `foto_file` |

- Evidencia opcional:
  - Formatos permitidos: JPG, PNG o WebP.
  - Tamano maximo: 8 MB.
  - Si se adjunta evidencia, el `feedback` devuelto incluye `evidencia.filename`, `evidencia.mime_type`, `evidencia.size_bytes` y `evidencia.url`.
  - Para descargar/ver la imagen se usa `GET <evidencia.url>` con la misma sesion web autorizada del panel; para mobile se debe tratar como referencia de evidencia guardada, no como URL publica anonima.
- Validaciones:
  | Campo | Requerido | Notas |
  |---|---|---|
  | `cliente_id` | Si | Cliente activo importado por CSV |
  | `motivo_id` | Si | Motivo activo con plazo mayor a 0 |
  | `descripcion` | Segun motivo | Obligatoria si `requiere_observacion=true` |
  | `foto` / `evidencia_file` / `evidencia` / `foto_file` | Segun motivo | Obligatoria si `requiere_foto=true`; imagen JPG, PNG o WebP, maximo 8 MB |
- Response 201:
```json
{"ok": true, "feedback": {"id": 123, "estado": "pendiente", "estado_actual": "pendiente", "...": "..."}}
```
- Response 400: `{"error":"Cliente es requerido."}` / `{"error":"La descripcion es obligatoria para este motivo."}` / `{"error":"La evidencia fotografica es obligatoria para este motivo."}`
- Response 400 por evidencia invalida: `{"error":"La evidencia debe ser una imagen JPG, PNG o WebP."}` / `{"error":"La evidencia supera el maximo permitido de 8 MB."}`
- Response 403: empleado sin permisos.
- Response 400 si no hay configuracion suficiente: empleado sin sector, motivo sin sector responsable o sector responsable sin jefe asignado.

---

#### 54G. `GET /api/v1/feedback/<feedback_id>`
- Detalle de un feedback.
- Permiso: lo puede ver cualquier empleado del sector de origen o el responsable asignado del sector responsable.
- Response 200:
```json
{"feedback": {"id": 123, "estado": "pendiente", "estado_actual": "pendiente", "...": "..."}}
```
- Response 403: `{"error":"No tiene permisos para ver este feedback."}`
- Response 404: `{"error":"Feedback no encontrado."}`

---

#### 54H. `POST /api/v1/feedback/<feedback_id>/tomar`
- Endpoint legacy compatible. Valida permisos pero ya no cambia el estado, porque el contrato vigente solo usa `pendiente` y `resuelto`.
- Permiso: solo el responsable asignado.
- No requiere body.
- Response 200:
```json
{"ok": true, "feedback": {"id": 123, "estado": "pendiente", "estado_actual": "pendiente", "...": "..."}}
```

---

#### 54I. `POST /api/v1/feedback/<feedback_id>/resolver`
- Resuelve el feedback. Guarda fecha de resolucion, descripcion de lo gestionado y si se resolvio dentro del plazo.
- Permiso: solo el responsable asignado.
- Request:
```json
{"resolucion_descripcion": "Se coordino reposicion con deposito y se informo al cliente."}
```
- Response 200:
```json
{
  "ok": true,
  "feedback": {
    "id": 123,
    "estado": "resuelto",
    "estado_actual": "resuelto",
    "resuelto_at": "2026-06-09 12:20",
    "resuelto_en_sla": true,
    "resolucion_descripcion": "Se coordino reposicion con deposito y se informo al cliente.",
    "...": "..."
  }
}
```
- Response 400: `{"error":"La descripcion de resolucion es obligatoria."}`

#### Flujo recomendado Flutter - Feedback

1. Al abrir el modulo: `GET /api/v1/feedback/dashboard` para KPIs, ranking y posicion personal.
2. Para crear: cargar motivos con `GET /api/v1/feedback/motivos` y buscar cliente con `GET /api/v1/feedback/clientes?q=...`.
3. Validar en Flutter `requiere_foto` y `requiere_observacion` antes de enviar.
4. Enviar `POST /api/v1/feedback` con `cliente_id`, `motivo_id`, `descripcion` cuando corresponda y `foto` si corresponde. Si hay archivo, usar `multipart/form-data`.
5. Mostrar historial con `GET /api/v1/feedback/historial`; representa el sector origen del empleado.
6. Si el empleado es responsable de algun sector, mostrar bandeja con `GET /api/v1/feedback/bandeja`.
7. En bandeja, permitir resolver con `POST /resolver`; `POST /tomar` queda solo por compatibilidad y no debe ser usado como accion principal nueva.

---

### SKAP - Mi Desarrollo

Prefijo: `/api/skap`
Auth: `Bearer JWT` mobile.

Uso funcional: consulta personal de matrices operativas importadas (`operativa_0_4`) y del historico SKAP 1?5. Cada empleado consulta solo sus evaluaciones, sin rankings ni edicion de planes desde la app. Los endpoints historicos conservan su escala; no convertir ni mezclar ambas escalas.

Envelope de respuesta:
```json
{"success": true, "data": {}, "message": "Opcional"}
```
Errores:
```json
{"success": false, "error": "mensaje"}
```

Categorias del historico 1?5:
- `S`: Skills
- `K`: Knowledge
- `A`: Attitude
- `P`: Performance

Escala de puntaje: enteros/decimales de `1` a `5`.

Niveles:
- `4.50` a `5.00`: `Excelente`
- `4.00` a `4.49`: `Destacado`
- `3.00` a `3.99`: `Cumple`
- `2.00` a `2.99`: `Necesita Desarrollo`
- `0.00` a `1.99`: `Critico`

Badges: `Oro`, `Plata`, `Bronce` o `null`.

#### 55A. `GET /api/skap/preguntas?sector_id=&empleado_id=&categoria=&activo=`
- Devuelve el catalogo historico del empleado autenticado.
- `empleado_id`, `sector_id` y `puesto_id`, si se envian, deben coincidir con los propios; un valor distinto devuelve 403. Omitirlos para usar el perfil del JWT.
- Query:
  | Campo | Tipo | Default | Notas |
  |---|---|---|---|
  | `sector_id` | int | null | Sector propio |
  | `empleado_id` | int | null | Empleado autenticado |
  | `categoria` | string | null | `S`, `K`, `A` o `P` |
  | `activo` | bool | `1` | `1/true/si` o `0/false/no` |
- Response 200:
```json
{
  "success": true,
  "data": {
    "sector_id": 3,
    "items": [
      {
        "id": 10,
        "sector_id": 3,
        "sector_nombre": "Ventas",
        "categoria": "S",
        "categoria_label": "Skills",
        "descripcion": "Gestiona objeciones del cliente.",
        "peso": 1.0,
        "puntaje_esperado": 4.0,
        "requiere_observacion": false,
        "requiere_evidencia": false,
        "activo": true,
        "created_at": "2026-06-08 10:00",
        "updated_at": "2026-06-08 10:00"
      }
    ],
    "total": 1
  }
}
```

---

#### 55B. `POST /api/skap/evaluacion`
- Crea una evaluacion anual SKAP y genera/actualiza su PDP inicial.
- Si `empleado_id` se omite, evalua al empleado autenticado.
- Request:
```json
{
  "empleado_id": 10,
  "anio": 2026,
  "observaciones_generales": "Buen desempeno general.",
  "respuestas": [
    {"pregunta_id": 10, "puntaje": 4, "observacion": "Resuelve objeciones.", "evidencia": "Visita supervisada"}
  ]
}
```
- `puntaje` tambien acepta alias `score`.
- Response 200:
```json
{
  "success": true,
  "data": {
    "evaluacion": {"id": 77, "anio": 2026, "promedios": {"general": 4.1}, "nivel": "Destacado", "...": "..."},
    "plan": {"id": 30, "evaluacion_id": 77, "acciones": [], "...": "..."}
  },
  "message": "Evaluacion creada correctamente."
}
```
- Response 409: ya existe evaluacion del empleado para ese anio.

---

#### 55C. `GET /api/skap/evaluacion/<evaluacion_id>`
- Detalle de evaluacion con detalles por pregunta y plan asociado.
- Permiso de lectura: solo el empleado evaluado y su misma empresa; otro titular devuelve 403 y un ID inexistente 404.
- Response 200:
```json
{"success": true, "data": {"evaluacion": {"id": 77, "detalles": [], "categoria_cards": []}, "plan": {"id": 30, "acciones": []}}}
```

---

#### 55D. `GET /api/skap/mi_desarrollo?anio=YYYY`
- Vista del historico 1?5 para el empleado autenticado. No incluye el campo `ranking`.
- Response 200:
```json
{
  "success": true,
  "data": {
    "empleado": {"id": 10, "legajo": "1020", "dni": "30111222", "nombre": "Juan Perez"},
    "anio_evaluado": 2026,
    "evaluacion": {"id": 77, "promedios": {"general": 4.1}, "nivel": "Destacado"},
    "categoria_cards": [{"categoria": "S", "label": "Skills", "promedio": 4.2, "esperado": 4.0, "nivel": "Destacado", "respuestas": 5, "badge": "Plata"}],
    "historial": [],
    "plan": {"id": 30, "acciones": []},
    "badge": "Plata"
  }
}
```

---

#### 55E. `GET /api/skap/ranking?anio=YYYY` (deshabilitado)
- Con sesion valida devuelve 403: `{"success": false, "error": "Los rankings no están disponibles en la consulta personal."}`.
- Flutter no debe llamar este endpoint ni mostrar comparaciones entre empleados.

---

#### 55F. `GET /api/skap/planes?anio=YYYY`
- Historial de planes PDP del empleado autenticado.
- Response 200:
```json
{"success": true, "data": {"anio_seleccionado": 2026, "total": 1, "items": [{"id": 30, "acciones": []}], "current": {"id": 30, "acciones": []}}}
```

---

#### 55G. `POST /api/skap/planes` (deshabilitado)
- Con sesion valida devuelve 403: `{"success": false, "error": "El plan es de consulta. Su responsable gestiona el seguimiento desde el panel."}`.
- No crea ni modifica acciones. La app presenta el seguimiento en modo lectura.

#### 55H. `GET /api/skap/matrices?anio=YYYY`
- Lista todas las matrices operativas propias; sin paginacion. `anio` es opcional; si no se puede convertir a entero, se omite el filtro.
- Empleado y empresa se obtienen del JWT y del legajo activo. No se admite seleccionar a otra persona; parametros como `empleado_id` no cambian el alcance.
- Orden: anio descendente y rol. Puede haber varias evaluaciones por anio, puesto y sucursal historica.
- Response 200 (sin evaluaciones: `items: []`):
```json
{"success": true, "data": {"items": [{"id": 1, "rol": "Autoelevadorista", "anio": 2025, "sucursal_nombre": "Dolores", "escala": "operativa_0_4", "resumen": {"total": 1, "evaluadas": 1, "no_aplica": 0, "faltantes": 0, "obtenido": 2, "esperado": 4, "cumplimiento_pct": 50, "parcial_pct": 50, "brechas": 1, "criticidad_sin_definir": 0, "criticas": {"total": 1, "evaluadas": 1, "no_aplica": 0, "faltantes": 0, "obtenido": 2, "esperado": 4, "cumplimiento_pct": 50, "parcial_pct": 50, "brechas": 1}, "bloques": {"Operacion": {"total": 1, "evaluadas": 1, "no_aplica": 0, "faltantes": 0, "obtenido": 2, "esperado": 4, "cumplimiento_pct": 50, "parcial_pct": 50, "brechas": 1}}}}]}}
```

#### 55I. `GET /api/skap/matrices/<evaluation_id>`
- Detalle propio, solo lectura. Response 404 tanto para ID inexistente como para evaluaciones ajenas o de otra empresa.
- `data` contiene: `id`, `rol`, `anio`, `sucursal` (nombre historico; en el listado se llama `sucursal_nombre`), `escala`, `fecha_evaluacion` (fecha ISO o null), `resumen`, `respuestas` y `acciones`.
- `resumen` tiene la misma estructura del listado.
- Cada respuesta contiene `fila` (entero), `celda`, `competencia`, `bloque`, `criticidad` (`A`, `B`, `C` o null), `estandar` (entero 0?4), `valor_original` (string o null), `estado` y `puntaje` (entero 0?4 o null).
- Estados: `evaluado` tiene puntaje numerico (0 es valido); `no_aplica` corresponde a NA; `sin_evaluar` es un dato ausente. Estos dos ultimos tienen puntaje null.
- Cada accion contiene `id`, `accion`, `estado` (`propuesta`, `pendiente`, `en_proceso`, `completado`, `cancelado`), `progreso` (entero 0?100), `responsable` (nombre o null), `fecha_inicio`, `fecha_fin` (fechas ISO o null) y `comentarios` (string o null). Sin acciones: `[]`.
- Las acciones generadas son propuestas; no implican capacitacion realizada. Fechas y responsables pueden estar pendientes.
- Ambos endpoints requieren sesion mobile vigente y legajo activo; sesion invalida devuelve 401. El guard de autenticacion puede devolver `error` sin el envelope `success`.

#### Interpretacion de resultados operativos

- `cumplimiento_pct` = suma de minimo(puntaje, estandar) / suma de estandares de respuestas numericas × 100. NA se excluye de ambas sumas.
- Con faltantes, el cumplimiento definitivo es null; `parcial_pct` informa el calculo disponible. Si el denominador es cero, ambos son null. No reemplazar null por cero.
- `criticas` considera solamente criticidad A; si hay criticidad sin definir, su cumplimiento definitivo es null.
- `bloques` es un mapa de nombres de bloque a metricas, sin categorias fijas S/K/A/P. Los porcentajes van de 0 a 100; los excedentes no compensan brechas. `acreditado` contiene la suma limitada por competencia, `obtenido` conserva la suma original y `expertas` cuenta puntajes 4. Esta regla 1.27.0 se aplica tambien a evaluaciones ya importadas al consultarlas.
- La sucursal corresponde al momento de la evaluacion y puede diferir de la sucursal actual del legajo.

#### Flujo recomendado Flutter - SKAP

1. Pantalla "Mis evaluaciones": cargar `GET /api/skap/matrices` con el JWT, sin enviar empleado ni empresa.
2. Abrir cada detalle por su ID con `GET /api/skap/matrices/<evaluation_id>`; mostrar resultados y acciones en lectura.
3. Diferenciar visualmente cero, NA y sin evaluar; indicar resultados incompletos cuando corresponda.
4. Acceso separado al historico 1?5: `mi_desarrollo`, `planes` (GET) y `evaluacion/<id>` propios. No mezclar IDs ni escalas con las matrices.
5. No mostrar ranking ni editor de planes. `POST /evaluacion` sigue siendo una operacion historica sujeta a permisos del evaluador; no importa matrices operativas.
6. Contemplar carga, lista vacia, error con reintento y sesion vencida. Un 404 del detalle no autoriza buscar otro empleado.

Cambio 1.26.0: incorpora matrices operativas y documenta las restricciones de privacidad del backend. Desplegar backend actualizado antes de publicar Flutter que use estas rutas; el contrato no implica que el despliegue ya se haya realizado.

---

## Errores estandar

- `400`: validacion de payload/formato
- `401`: login/token invalido o vencido
- `403`: fuera de geocerca o usuario no permitido
- `404`: recurso no encontrado
- `409`: conflicto (ej. salida ya registrada, cooldown por doble scan, edicion de justificacion no pendiente)
- `500`: error interno inesperado

Formato base:
```json
{"error":"mensaje"}
```
Formato recomendado para cooldown scan:
```json
{"error":"...","code":"scan_cooldown","cooldown_segundos_restantes":42}
```

## Regla de compatibilidad

Desde esta fecha, Flutter debe integrarse solo con este contrato.
Si cambia una clave o status code, subir version (`v2`) o registrar change log explicito.

---
## Change log

Historial completo: [mobile_v1_changelog.md](mobile_v1_changelog.md)


### Trivias: participacion sin ranking (1.28.0)

La administracion puede configurar personas fuera de competencia **por trivia**.
Pueden responder y conservar sus respuestas, puntaje e historial personal.
Sus resultados de esa trivia no participan del ranking ni del ganador de la trivia,
ni suman al ranking anual. Las demas trivias siguen contando normalmente.
Esta opcion no reemplaza los bloqueos de participacion ni los requisitos de sector.

Campo aditivo `fuera_ranking` (boolean, valor predeterminado `false` para clientes anteriores):
- `GET /api/v1/trivia/estado`: dentro de `participacion`, cuando existe.
- `POST /api/v1/trivia/finalizar`: dentro del resultado `data`.
- `GET /api/v1/trivia/mi-historial`: en cada item.

Flutter debe mostrar "Participacion sin ranking" y conservar el puntaje personal.
Al excluir una participacion se limpia su posicion y condicion de ganador;
al volver a incluirla se recalculan los rankings. La eliminacion completa de una
trivia borra tambien sus respuestas y resultados personales y recalcula el anual.
Los enlaces guardados hacia una trivia eliminada dejan de estar disponibles.


### Asistencias: correcciones y registros historicos (1.29.0)

`GET /api/v1/mobile/me/marcas` incorpora campos booleanos aditivos:
- `corregida_manualmente`: la marca fue corregida desde el panel; conserva su metodo original.
- `es_resumen`: movimiento calculado a partir de un resumen historico sin marcas reales ese dia.

Ambos campos valen `false` cuando no vienen en versiones anteriores.
Para movimientos de resumen, `id` es un entero negativo estable de solo lectura;
`asistencia_id` identifica el resumen real. No debe enviarse ese ID virtual a rutas
que modifican marcas. Los IDs de marcas reales siguen siendo positivos.
Las correcciones recalculan los horarios y estado del resumen, por lo que
`me/asistencias` y `me/estadisticas` reflejan el cambio al volver a consultar.
Las paginas abiertas y archivos ya descargados deben refrescarse o regenerarse.


### Asistencias: egreso automatico y efectividad de fichaje (1.37.0)

Cuando un empleado ficha el ingreso y olvida el egreso, el backend cierra la jornada
de forma automatica (todas las noches a las 03:30, hora Argentina, y a demanda desde el
panel en Asistencia > Egresos automaticos). Solo se cierran jornadas de dias anteriores:
la del dia en curso sigue abierta y el empleado puede fichar el egreso normalmente.

- Hora de egreso: fin del bloque del horario asignado que contiene el ingreso; si no hay
  horario, ingreso + horas configuradas por empresa (por defecto 8). Nunca pasa de las 23:59.
- Las horas cargadas cuentan para `horas_totales` y `horas_promedio` como cualquier jornada.
- La jornada cerrada queda marcada como automatica y baja la efectividad de fichaje.

Cambios aditivos (no rompen clientes anteriores):

| Endpoint | Campo | Tipo | Descripcion |
|---|---|---|---|
| `GET /me/marcas` | `metodo` | string | Puede valer `"automatico"` en marcas de egreso generadas por el sistema. |
| `GET /me/marcas` | `es_automatica` | boolean | `true` si la marca la genero el sistema por olvido de fichada. |
| `GET /me/asistencias` | `metodo_salida` | string | Puede valer `"automatico"`. |
| `GET /me/asistencias` | `egreso_automatico` | boolean | `true` si el egreso lo cargo el sistema. |
| `GET /me/dashboard` | `fichaje` | object | Efectividad de fichaje del periodo consultado. |

Ejemplo de marca automatica en `GET /me/marcas`:
```json
{
  "id":5310,
  "asistencia_id":812,
  "fecha":"2026-10-13",
  "hora":"16:00",
  "accion":"egreso",
  "metodo":"automatico",
  "tipo_marca":"jornada",
  "estado":null,
  "observaciones":"Egreso automatico por olvido de fichada (segun horario asignado).",
  "lat":null,
  "lon":null,
  "gps_ok":null,
  "corregida_manualmente":false,
  "es_resumen":false,
  "es_automatica":true
}
```

Objeto `fichaje` en `GET /me/dashboard` (mismo periodo que el resto del dashboard):
```json
"fichaje":{"jornadas":21,"olvidos":2,"efectividad_pct":90.5}
```
- `jornadas`: jornadas cerradas del periodo (con ingreso y egreso).
- `olvidos`: cuantas de ellas tuvieron egreso automatico.
- `efectividad_pct`: `(jornadas - olvidos) / jornadas * 100`, un decimal. `null` si no hay jornadas.
- Si el calculo falla, el dashboard responde igual con `{"jornadas":0,"olvidos":0,"efectividad_pct":null}`.

Indicaciones para Flutter / web:
- Leer `es_automatica` y `egreso_automatico` con default `false` (backends anteriores no los envian).
- Tratar `metodo: "automatico"` como valor conocido (no como metodo invalido ni "desconocido").
- En el historial, mostrar la marca automatica diferenciada (por ejemplo, color de advertencia
  y titulo "Egreso automatico") y aclarar que fue cargada por olvido de fichada.
- En el home, mostrar la efectividad (`fichaje.efectividad_pct`) solo si no es `null`;
  sugerido: verde desde 95 %, amarillo desde 80 %, rojo por debajo de 80 %.
- Las marcas automaticas no se editan desde la app; las corrige RR. HH. desde el panel.


## Viáticos y reintegros mensuales — API 1.35.0

Una rendición por empleado y mes. Kilómetros informativos y odómetro opcional; el total monetario solo suma gastos. Conceptos administrables y habilitación por sector. Cierre el día 15 del mes siguiente, reapertura administrativa con motivo/plazo y recordatorio dentro de la app el día 5. Se conservan aprobación, devolución, rechazo y pago.

Nuevas altas requieren `periodo: "AAAA-MM"`. Hasta 50 gastos; permite borrador incompleto o envío sin gastos. Los importes iguales no son duplicados. Cada gasto admite número de comprobante, emisor y `fotos_existentes` para conservar fotos al editar. El empleado ve su historial aunque se deshabilite su sector.

| Método | Ruta bajo `/api/v1/mobile/reintegros` | Uso |
|---|---|---|
| GET | `/config` | Habilitación, conceptos, períodos, límites y avisos |
| GET / POST | `/solicitudes` | Historial propio / crear período |
| GET / PUT | `/solicitudes/{id}` | Detalle / reemplazar borrador o devuelta |
| POST | `/solicitudes/{id}/acciones` | Cancelar con revisión vigente |
| GET | `/fotos/{id}` | Comprobante privado |
| GET | `/odometro/{id}` | Odómetro privado |
| GET | `/recordatorios` | Avisos propios no leídos |
| POST | `/recordatorios/{id}/leido` | Marcar aviso como leído |

Todas requieren Bearer. El listado admite filtro `periodo=AAAA-MM`. Detalle agrega plazo, permisos de edición, kilómetros y advertencias. El frontend debe implementar las pantallas y mostrar los avisos; no se entrega push.

Panel: CRUD de rendiciones/conceptos, sectores habilitados, reaperturas y reporte mensual CSV con una fila por empleado, incluyendo Sin cargar y Borrador. La migración no habilita sectores automáticamente.

- [Contrato detallado y reglas de integración](reintegros_mobile.md).
- [OpenAPI del módulo](reintegros_mobile_openapi.yaml), referenciado desde el principal.
- Nueva migración: `scripts/migrate_20261008_01_reintegros_mensuales.py`; conservar la migración inicial. Reiniciar backend tras instalar. Históricos sin mes no se fusionan ni se reasignan.
