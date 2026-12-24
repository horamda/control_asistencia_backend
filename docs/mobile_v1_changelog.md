## 1.65.1 — 2026-12-23

- Solo documentación: se agrega `POST /me/dispositivo` (batería, carga y wifi de la sesión), ya usado por la app.
- El OpenAPI general pasa de 1.54.0 a 1.65.1 e incorpora `/me/dispositivo` y `/me/compromiso`. Tareas y Vacíos siguen en sus [guías](fichaya_almacen_flutter.md).
- Mobile: sin cambios en rutas, campos ni validaciones; Flutter no requiere adaptación.

## 1.65.0 — 2026-12-19

- Tareas diarias: lunes a sábado, sin domingos nuevos y sin fecha de fin. Se repiten aunque el plan no active la repetición de otras frecuencias.
- El scheduler genera la semana actual y siguiente sin sobrescribir semanas guardadas; conserva horarios y evita duplicados. Los días elegidos como excepción solo afectan esa semana.
- Filas nuevas sin días: se usan los días laborables restantes. Las filas antiguas vacías se completan en el planificador y requieren guardar para aplicar a esa semana.
- Para detener la continuidad diaria, quitar la fila del último plan y guardar; anular una ejecución no detiene la serie. Se preservan historial y domingos antiguos.
- Mobile: sin cambios en endpoints, estados ni JSON. Una tarjeta por ejecución; no calcular ni crear tareas futuras en Flutter. Ver [contrato](tareas_diarias_mobile.md#repetición-diaria-sin-fecha-de-fin-1650).
- Planificador web en tarjetas con semana completa y horarios desplegables. Sin migración de base de datos.

## 1.64.0 — 2026-12-16

- Planificador con disponibles por tipo y cantidades por operario/tipo: una asignación independiente por casilla positiva.
- Nuevas asignaciones `por_tipo`, tipo fijo desde pendiente, sin cambiar_tipo, inicio sin tipo y cierre sin desglose. Reportes sin tramo_id se vinculan automáticamente.
- Bandeja unificada incorpora tipo_envases, modo_registro, pallets_asignados y tipo_fijado. Listado/detalle de vacíos incorporan tipo_fijado y conservan tipo.
- Dashboard general por tipo y por operario/tipo; saldos por tipo. Historial no convertido ni dividido.
- Migración `20261216_05_vacios_plan_tipo`, repetible e incluida en bootstrap. Flutter debe distinguir modos de registro; [contrato](vacios_mobile.md).

## 1.63.0 — 2026-12-16

- Objetivo general de vacíos vinculado al KPI sectorial existente, por empresa/sector/año; misma tasa en todos los meses. Se elimina el valor fijo del código.
- Config mobile agrega `objetivo_general`; detalle y acciones agregan también `kpi_productividad`, con objetivo, porcentaje, semáforo y escala dinámica. Campos aditivos; solicitudes de ejecución sin cambios.
- Sin objetivo válido o sin datos: gris; no asumir 4,5. Migra `20261216_04_vacios_kpi` y conserva objetivos existentes.

## 1.62.0 — 2026-12-16

- Clasificación por tramos con tiempos, pausas y cantidades por tipo. Cierre exige resumen de los tres tipos, incluidos ceros.
- `cambiar_tipo` cierra/abre atómicamente; reportes con `tramo_id`; objetivos por empresa versionados y congelados al iniciar.
- Dashboard desglosado, tiempo esperado ponderado, rendimiento y desvío. Históricos sin desglose inventado.
- Una tarjeta por asignación; clave `(modulo,id)` en bandeja. Flutter pendiente: adaptar flujo antes de habilitar.
- Migración repetible `20261216_03_vacios_tramos`, registrada en bootstrap.

## 1.61.0 — 2026-12-16

- Horarios opcionales en catálogo y planificador: hasta 24 horarios por fila, modificables por el supervisor; una asignación por fecha y horario, sin duplicar al guardar otra vez.
- Las filas pueden repartir distintos horarios entre empleados y conservan sus horarios al copiar/repetir. Cada ejecución tiene su propio tiempo, pausas, evidencias, cierre, revisión y anulación.
- Campos mobile aditivos: `hora_programada` (`HH:MM` o null), `programada_at` (ISO con zona o null), `atrasada` (boolean). Listado y bandeja ordenan fecha descendente y horas ascendentes, sin horario al final del día.
- Cambiar/quitar un horario pendiente anula el anterior con motivo y crea un ID nuevo; una ejecución iniciada no se reprograma. Anular una ejecución no anula otras horas.
- Migración `scripts/migrate_20261216_02_tareas_horarios.py`, integrada al bootstrap, preserva asignaciones históricas como sin horario.

## 1.60.0 — 2026-12-16

- Catálogo y planificador de tareas: ocho periodicidades, incluyendo quincenal, bimestral, trimestral, semestral y anual.
- Quincenal cada 15 días desde una fecha de referencia; lunes a sábado habilitados, domingo trasladado al lunes siguiente sin desplazar el ciclo posterior.
- Bimestral/trimestral/semestral/anual cada 2/3/6/12 meses desde la fecha de referencia, ajustando días inexistentes al último del mes y recuperando el día original en los meses siguientes.
- La referencia se guarda en catálogo y como copia en cada fila del plan. Semanas sin vencimiento no crean asignaciones; las existentes conservan su calendario. Sin cambios de endpoints mobile.
- Migración repetible `scripts/migrate_20261216_01_tareas_periodicidad.py`, incorporada al bootstrap.

## 1.59.0 — 2026-12-15

- Anular asignaciones de tareas y vacíos desde el panel, con motivo obligatorio, responsable, fecha y revisión optimista. Cierra pausas y cronómetros, conserva evidencias y no altera tareas aprobadas.
- Anulación terminal: no se reactiva al guardar la semana. Al quitar pendientes desde el planificador se exige motivo; una anulación individual conserva la recurrencia de otras fechas.
- Las anuladas quedan fuera de cumplimiento/productividad. Vacíos libera los pallets asignados en el saldo del plan.
- API: estado `cancelada`, campos `motivo_anulacion`, `anulada_at`, `anulada_por`; notificación `vacios_asignacion` y `tarea_diaria` con `accion:cancelada`.
- Migración repetible `scripts/migrate_20261215_04_anular_asignaciones.py` integrada al bootstrap.

## 1.58.0 — 2026-12-15

- Tareas diarias: catálogo, planificador semanal, repetición, seguimiento y revisión administrativa; persistencia completa en ocho tablas.
- API mobile de asignaciones, tiempos, pausas, evidencias privadas y bandeja unificada con vacíos; exclusión de actividades simultáneas entre módulos.
- Notificaciones `tarea_diaria`. [Contrato Flutter](tareas_diarias_mobile.md); requiere migración `20261215_03_tareas_diarias`.
- Motivos de pausa en lista compacta con un único editor lateral para alta y modificación.

## 1.57.0 — 2026-12-15

- Clasificación: planificación administrativa sin tipo de envases; solo pallets totales y operarios.
- El operario informa `tipo_envases` al iniciar y puede corregirlo al cerrar. La API devuelve `tipo:null` hasta que sea informado; no asumir propios.
- Tipo guardado por asignación y utilizado en productividad. Se conserva el tipo histórico de trabajos iniciados antes de esta migración.
- Ejecutar `scripts/migrate_20261215_02_vacios_tipo_operario.py` antes del despliegue. [Contrato](vacios_mobile.md).

## 1.56.0 — 2026-12-15

- Nuevo módulo **Clasificación de vacíos**: planificación del supervisor, asignaciones individuales y dashboard administrativo por operario/tipo.
- API `/api/v1/mobile/vacios`: configuración, bandeja paginada, detalle, iniciar/pausar/reanudar/finalizar y reportes con fotografías privadas.
- Cronómetro persistente con horas del servidor, una tarea activa por empleado, pausas con motivos configurables y cierre en pallets + cajones (50 cajones/pallet).
- Faltantes con foto obligatoria; observaciones con fotos opcionales. Revisión administrativa de faltantes y aprobación de producción.
- Mutaciones con UUID de envío, control de revisión y protección contra reintentos duplicados.
- [Contrato para implementar en FichaYA](vacios_mobile.md), con ejemplos, límites, estados y pasos de despliegue. Requiere migración `20261215_01_clasificacion_vacios`; Flutter se implementa por separado.

## 1.55.0 — 2026-10-23

- **Índice de compromiso** (aditivo): `GET /api/v1/mobile/me/compromiso?anio=` devuelve el índice del área del
  empleado (su sector en su sucursal), de su sucursal y de su empresa, con el año anterior y la variación. Sin `anio`,
  el último año con datos. Ver el [contrato](mobile_v1_contract.md#37b-get-apiv1mobilemecompromisoanioyyyy).
- **Panel:** Gestión → Compromiso. Carga por planilla (.xlsx o .csv: Año, Sucursal, Área, Índice) o a mano. Área
  vacía = total de la sucursal; sucursal vacía = total de la empresa; si no se cargan, se calculan como promedio.

## 1.54.0 — 2026-10-19

- **Calidad de la ubicación al fichar** (aditivo, opcional): `POST /me/fichadas/scan`, `/me/fichadas/entrada` y
  `/me/fichadas/salida` aceptan tres campos.
  - `gps_precision_m`: precisión en metros.
  - `gps_simulada`: posición simulada o GPS falso.
  - `gps_edad_s`: antigüedad de la posición, en segundos.
- **Uso:** se guardan con la marca y se ven en el Mapa de fichadas del panel. No cambian la validación del radio ni las
  respuestas.
- **Valores inválidos:** responden 400.
- **Push nuevos (solo push, sin bandeja):** regla "Ingreso sin fichar" en la configuración de avisos.
  - `ingreso_pendiente` al empleado: tiene horario y no fichó el ingreso pasada la hora prevista (15 min por defecto).
  - `ingreso_equipo` a su jefe directo.
  - Una vez por día, sin licencia, vacaciones, franco ni feriado.
  - **App (20/10/2026):** los suma a `pushTypes` y al canal de urgentes, así se ven también con la app abierta. Al
    tocarlos, como "Salida sin fichar", vuelve a la pantalla principal (la de fichar) en lugar de abrir la bandeja,
    donde estos avisos no quedan.
- **App (20/10/2026):** manda los tres campos en `/me/fichadas/scan`, también en las fichadas guardadas sin conexión.
  - La antigüedad se mide contra la hora de la fichada, no la del envío.
  - Solo manda valores dentro de rango y omite el resto, así nunca provoca un 400.
  - En la versión web no manda `gps_simulada`.
  - Las fichadas que ya estaban en la cola sin conexión se envían como antes, sin estos campos.

## 1.53.0 — 2026-10-18

- **Vacaciones por semanas completas,** de lunes a domingo, corridas o no.
  - Nuevas rutas: `GET/POST /me/vacaciones/semanas`, `GET /me/vacaciones/solicitudes[/{id}]` y `POST /me/vacaciones/solicitudes/{id}/cancelar`.
  - Si el lunes es feriado (calendario de días no laborables del panel), la tanda empieza el primer día hábil siguiente y dura los mismos 7 días corridos.
  - No supera el saldo. Una tanda descuenta del año en que empieza.
- **Mi equipo** para jefes (toda su cadena; aprueban a sus directos) y dueños (toda la empresa):
  - `GET /me/equipo/vacaciones`, `/calendario` y `/saldos`.
  - Aprobar y rechazar, y aceptar o rechazar cancelaciones.
- **Cambios en las rutas existentes:**
  - `POST /me/vacaciones`, `POST /vacaciones/solicitar` y `PUT /me/vacaciones/{id}` solo aceptan rangos de semanas completas (400 si no).
  - `DELETE /me/vacaciones/{id}` sobre unas vacaciones aprobadas ahora **pide** la cancelación (`cancelacion_pedida: true`) en lugar de cancelarlas.
  - `GET /me/vacaciones` suma `solicitud_id`, `estado` y `cancelacion_pedida`.
- **Push:**
  - Un aviso por solicitud, con `data.solicitud_id`, `data.evento` y rutas `/vacaciones/{id}` y `/equipo/vacaciones/{id}`.
  - Tipos nuevos solo push: `vacaciones_inicio` y `vacaciones_equipo`.
  - Escalamiento de solicitudes sin resolver.
  - Al resolverse una solicitud se limpian los avisos "para revisar".
- Guía: `vacaciones_mobile.md`.

## 1.52.0 — 2026-10-17

- Mis reuniones:
  - `GET /reuniones/calendario?mes=AAAA-MM`: calendario mensual con todas las ocurrencias, sin paginar.
  - `GET /reuniones/estadisticas?mes=AAAA-MM`: dashboard del mes, con planificadas, realizadas, próximas, asistidas, ausencias definitivas y provisorias, justificadas, canceladas, porcentajes y minutos u horas planificados, realizados y asistidos.
  - `GET /reuniones/estadisticas/evolucion`: serie mensual de hasta 12 meses.
- `/reuniones/proximas`:
  - Acepta `semanas=N` (1 a 8) y `dias` hasta 62.
  - Trae `proxima` y `hay_proximas`, para distinguir "no hay esta semana" de "no hay próximas".
  - Cada ocurrencia trae `id` estable, `ocurrencia_id`, `duracion_min`, `definitivo`, `puede_registrar`, `reprogramada` y `observaciones`.
- El detalle de una reunión agrega `proximas_ocurrencias`.
- Las horas son la duración programada (sin permanencia real): una llegada tarde suma la reunión completa. Las futuras no son ausencias.
- Todo es aditivo: `/estadisticas` sin `mes` responde igual que antes. Guía: `reuniones_mobile.md`.

## 1.51.0 — 2026-10-17

- Bandeja de notificaciones persistente para la campana: `GET /me/notificaciones` (paginado por cursor, filtros `estado` y `modulo`, `no_leidas` y `corte`), `GET /me/notificaciones/resumen`, `GET /me/notificaciones/{id}` (con `referencia.disponible`), `POST /me/notificaciones/{id}/leer` (idempotente) y `POST /me/notificaciones/leer-todas` con `hasta_id` (no marca lo que llegó después). Cada novedad queda guardada aunque el push falle; los recordatorios siguen solo por push.
- Push: los avisos con notificación traen `data.notificacion_id`. Recibir el push no marca como leído.
- Comunicados: misma lectura en `/comunicados` y en la bandeja (en los dos sentidos). Sin cambios de rutas. Reemplaza las alertas calculadas en la app. Guía: `notificaciones_mobile.md`.

## 1.50.0 — 2026-10-17

- Vibración propia: canal `fichaya` con dos pulsos cortos y canal nuevo `fichaya_urgente` (importancia máxima, tres pulsos largos) para `salida_pendiente` y `recordatorio`. `GET /push/config` agrega `canal_android_urgente`. Para Android 7 o anterior el push trae `vibrate_timings`. Aditivo. Guía: `push_mobile.md#vibración-y-canal-de-urgentes-1500`.

## 1.49.0 — 2026-10-17

- Push de Seguridad e Higiene: `revision_pendiente` con `modulo = seguridad_higiene` (reporte nuevo, al responsable de SH), `seguridad_resultado` (a quien reportó) y `seguridad_accion` (acción correctiva asignada, por vencer y vencida, al responsable).
- Configuración de avisos por empresa en el panel: activos, destinatarios (jefe directo, RR. HH., responsable de SH), resumen a horarios fijos y horario de silencio. Un resumen llega como un solo push con `data.cantidad`. Sin cambios de rutas. Guía: `push_mobile.md#configuración-por-empresa-y-resúmenes-1490`.

## 1.48.0 — 2026-10-16

- Todos los avisos al empleado por push (cambios aditivos, tipos nuevos): `justificacion` y `vacaciones` (aprobada o rechazada, con motivo), `feedback_asignado` (al responsable) y `feedback_resuelto` (al que lo cargó), `trivia_nueva` y `trivia_recordatorio` (24 h y 2 h antes del cierre, a quien no jugó) y `revision_pendiente` (a RR. HH. con permiso de aprobar, cuando un empleado envía una solicitud). `/trivia/notificaciones` sigue igual. Guía: `push_mobile.md`.

## 1.47.0 — 2026-10-16

- Acuses de push: cada aviso trae `data.envio_id` y `data.acuse`. Nueva `POST /push/acuse` (sin JWT) con `evento` = `recibido` (al llegar, también en segundo plano) o `abierto` (al tocarla). El panel muestra Recibido / Abierto en Avisos automáticos y en cada comunicado. Cambios aditivos. Guía: `push_mobile.md#acuses-recibido-y-abierto-1470`.

## 1.46.0 — 2026-10-16

- Push con sonido propio de FichaYa: el backend usa el canal Android `fichaya` (antes `reuniones`) y `sound: "fichaya"`. `GET /push/config` devuelve `canal_android: "fichaya"`. La app crea ese canal con el tono `res/raw/fichaya`. Una app vieja sin el canal sigue recibiendo los avisos con el sonido del sistema. En web suena el sonido del navegador. Guía: `push_mobile.md#sonido-propio-de-fichaya-146`.
- Imagen de comunicados: la de la app (`imagen_url`) se ajusta al celular (hasta 1080 × 1920, sin recortar) y la del push es una versión 2:1 (1024 × 512) con la imagen entera sobre un fondo desenfocado, para que Android no la recorte. Sin cambios de campos.

## 1.45.0 — 2026-10-16

- Comunicados con imagen (opcional, una por comunicado): `imagen_url` en `GET /comunicados` y `GET /comunicados/{id}` (`null` si no tiene) y nueva `GET /comunicados/{id}/imagen` (JPEG, con JWT). El push `comunicado` trae la imagen en `notification.image` (miniatura que se agranda al expandir en Android; grande en web) y en `data.imagen` (link firmado, vence a los 7 días). Cambios aditivos. Guía: `comunicados_mobile.md` y `push_mobile.md#notificaciones-con-imagen`.

## 1.44.0 — 2026-10-16

- Comunicados: `GET /comunicados` (bandeja con `no_leidos`), `GET /comunicados/{id}` (lo marca leído), `POST /comunicados/{id}/leido` y `POST /comunicados/leer-todos`. RR. HH. los envía desde el panel; llegan por push (`tipo: comunicado`). Guía: `comunicados_mobile.md`.
- Push, tipos nuevos (aditivos; un tipo desconocido se ignora): `salida_pendiente` (jornada abierta 30 min después de la salida prevista), `epp_resuelto`, `epp_entregado`, `reintegro` (aprobada, rechazada, devuelta, pagada), `reintegro_recordatorio` (día 5), `adelanto` y `pedido_mercaderia` (aprobado o rechazado). Cada uno trae `ruta` y el id del registro. Guía: `push_mobile.md`.

## 1.43.1 — 2026-10-16

- Notificaciones push **activas en producción**: Firebase configurado (proyecto `fichaya-917d5`). `GET /push/config` devuelve `activo: true`, la configuración web y la clave VAPID; el servidor ya envía avisos de reuniones y el recordatorio de 30 min. Sin cambios de rutas ni campos. OpenAPI: se documentan `GET /push/config` y `POST`/`DELETE /push/dispositivo`. La app debe registrar el token y, con push activo, dejar de programar el recordatorio local de 30 min. Guía: `push_mobile.md`.

## 1.43.0 — 2026-10-16

- Notificaciones push con Firebase (Android y web): `GET /push/config`, `POST` y `DELETE /push/dispositivo`. Avisos de reuniones (nueva, cambio, fecha cancelada/reactivada, horario de una fecha) y recordatorio 30 min antes enviado por el servidor. Inactivo hasta configurar Firebase en el servidor. Guía: `push_mobile.md`.

## 1.42.1 — 2026-10-16

- Reuniones: el panel puede cambiar el horario de una sola fecha. `/reuniones/proximas` ya devuelve la hora nueva ese día y `motivo_cambio` = "Horario cambiado a las HH:MM (habitual HH:MM).". Sin campos nuevos.

## 1.42.0 — 2026-10-16

- Reuniones superpuestas: `/reuniones/proximas` agrega `superpuesta_con` en cada item y `resumen.superpuestas`. Si el empleado asiste a una de dos reuniones que se pisan, la otra queda justificada ("Asistió a … (superpuesta)"), también si esa otra ya había cerrado como ausente.
- Panel: aviso al guardar una reunión que se superpone con otra (convocados en común, próximos 60 días), sección en el detalle y marca en el listado. Cambios aditivos.

## 1.41.0 — 2026-10-16

- `/reuniones/proximas`: nuevo `?semana=actual` (lunes a domingo, incluye las ya pasadas) y bloque `resumen` con reuniones, horas/minutos, registradas, tarde, pendientes, ausentes, justificadas y canceladas.
- `/reuniones/estadisticas` y estadísticas de cada reunión: `minutos_asistidos` y `horas_asistidas`.
- Cambios aditivos: los clientes actuales siguen funcionando.

## 1.40.1 — 2026-10-16

- Reuniones: los días no laborables salen del calendario del reporte mensual de asistencia (único calendario; se quitó la pantalla aparte de Feriados del panel). Sin cambios en rutas ni campos.
- Textos de `motivo_cambio`, `motivo_cancelacion` y del 409 de `/registrar`: "día no laborable" (con el nombre entre paréntesis si el día lo tiene), p. ej. `"Pospuesta del lunes 12/10 por día no laborable."`.

## 1.40.0 — 2026-10-16

- Calendario de feriados en el panel (Horarios → Feriados): importa los nacionales del año desde argentinadatos.com (sin puentes turísticos) y permite cargar feriados propios o de una sucursal.
- Reuniones: si una fecha cae en feriado se pospone al siguiente día hábil (por defecto), se omite o se mantiene (`feriado_accion`). Sin duplicar si el día siguiente ya tiene la misma reunión.
- API: `fecha_original` y `motivo_cambio` en `/reuniones/proximas`; `fecha_original` en `/historial`; `feriado_accion` en las reuniones; 409 con la fecha nueva al escanear en un feriado. Cambios aditivos.
- Migración `20261016_03_feriados` (se aplica sola al iniciar).

## 1.39.0 — 2026-10-16

- Reuniones por sucursal: una reunión puede hacerse en varias sucursales (sedes), cada una con lugar y hora opcionales y su propio QR. Cada empleado va a la sede de su sucursal; sin sedes sigue siendo una sola reunión.
- API: `sucursal_id` y `sucursal_nombre` en `/reuniones`, `/proximas`, `/registrar`, `/historial` y el detalle. Hora, lugar y ventanas ya vienen resueltos para la sede del empleado. Nuevo 409 al escanear el QR de otra sede. Los QR impresos antes de este cambio siguen valiendo para la sede del empleado.
- Panel: sección Sucursales en el formulario, filtros y tablas por sucursal, una hoja de QR por sede, QR dinámico por sede y cancelación de una fecha en una o en todas las sucursales.
- Migración `20261016_02_reuniones_sucursales` (se aplica sola al iniciar). Cambios aditivos.

## 1.38.0 — 2026-10-16

- Nuevo módulo Reuniones. Rutas `/api/v1/mobile/reuniones`: listado de mis reuniones, `proximas` (inicio y recordatorios locales), `registrar` (QR escaneado), `historial`, `estadisticas` y detalle `/{id}`. Guía: `reuniones_mobile.md`; definición: `reuniones_mobile_openapi.yaml`.
- QR con prefijo `fichaya://reunion?`: el escáner de la app debe derivarlo a `POST /reuniones/registrar`; el resto de los QR siguen el flujo de fichada. Fijo (impreso, regenerable) o dinámico (proyectado, 45 s).
- Panel: Asistencia → Reuniones (alta/edición con convocados por empresa, sector, puesto o persona; QR para imprimir y proyectar; detalle por fecha con corrección manual y cancelación; estadísticas y CSV). Permiso nuevo `reuniones`.
- El servidor cierra cada reunión al terminar su registro (cada 10 min): ausentes para quien no escaneó y justificados por vacaciones o franco. Migración `20261016_01_reuniones` (se aplica sola al iniciar).
- Cambios aditivos: no modifica rutas existentes. Notificaciones push pendientes para una versión posterior.

## 1.37.0 — 2026-10-15

- Egreso automático por olvido de fichada: el backend cierra cada noche (03:30) las jornadas de días anteriores sin egreso, con la hora del horario asignado o ingreso + horas configuradas (tope 23:59). Las horas cuentan.
- `me/marcas`: `metodo` puede valer `"automatico"` y se agrega `es_automatica`. `me/asistencias`: `metodo_salida` puede valer `"automatico"` y se agrega `egreso_automatico`. `me/dashboard`: nuevo objeto `fichaje` con `jornadas`, `olvidos` y `efectividad_pct`.
- Cambios aditivos: los clientes anteriores siguen funcionando. Flutter debe leer los booleanos con default `false` y mostrar la efectividad solo si no es `null`.
- Panel: Asistencia > Egresos automáticos (simulación, ejecución manual, historial). Migraciones `20261015_egreso_automatico`, `20261016_egreso_automatico_metodo` y `20261016_egreso_automatico_ejecuciones` (se aplican solas al iniciar; ya aplicadas en producción).

## 1.36.0 — 2026-10-08

- EPP: catálogo con imágenes, talles, pedidos, edición/cancelación y resumen anual. Panel con aprobación por jefe directo o Seguridad e Higiene, entregas parciales, PDF y firma adjunta. Requiere migración 20261008_02_epp y configuración de permisos/artículos.

## 1.35.0 — 2026-10-08

- Catálogo de viáticos: documentado selector desde `conceptos`, alias `categorias`, refresco, catálogo vacío, desactivación durante edición y nombre histórico `categoria_nombre`. CRUD reservado al panel administrativo; no cambia la API Bearer ni su versión.

- Entrega a frontend: resumen principal sincronizado, ejemplos completos de borrador y PUT conservando comprobantes, y tabla de controles según habilitación/estado/plazo. Mantiene la versión publicada por `/reintegros/config`.

- Viáticos mensuales: período obligatorio para nuevas altas, único por empleado/empresa/mes. Mantiene estados de aprobación/pago y preserva históricos sin período.
- Habilitación por sector, cierre inclusivo del día 15, reapertura administrativa con motivo y plazo, historial consultable para sectores deshabilitados.
- Kilómetros informativos, odómetro opcional privado, hasta 50 gastos, borradores incompletos y envío sin gastos. Conceptos seleccionables, número/emisor del comprobante y advertencias de duplicados.
- PUT permite conservar fotos existentes; config agrega reglas mensuales y recordatorios. Nuevas rutas de odómetro y avisos/lectura; generación automática el día 5 dentro de la app.
- Panel: configuración de sectores, reporte mensual y CSV con Sin cargar/Borrador. Requiere migración 20261008_01_reintegros_mensuales, reiniciar backend y configurar sectores/conceptos. Frontend móvil debe adaptar el alta y los avisos.

## 1.34.1 — 2026-10-08

- Seguridad e Higiene: documentada la selección de varios externos registrados por ID y nuevos junto con empleados, hasta 100 personas por evento; ejemplos JSON/multipart e indicaciones para frontend.
- Viáticos y reintegros: índice de rutas de API en el contrato principal y guía de integración enlazada. Se mantienen las rutas y reglas de 1.34.0.
- Seguridad e Higiene: actualización documental, sin cambios de backend. Viáticos incorpora CRUD administrativo con permisos crear/editar/eliminar, conservación de comprobantes e historial crear_admin/editar_admin. Mantiene las rutas móviles y el esquema de base de datos.

## 1.34.0 — 2026-10-07

- Reintegros en ARS: configuración, solicitudes propias, alta multipart con UUID idempotente, edición completa de borradores/devueltas, cancelación y comprobantes privados. Importes como strings decimales; total calculado en backend.
- Panel `/reintegros/`: revisión única por jefe directo actual o RR. HH., aprobación por gasto, devolución, rechazo y registro del pago por RR. HH./Administración con permisos. Categorías editables, filtros, totales, CSV e historial.
- Guía y ejemplos en `reintegros_mobile.md`; definición en `reintegros_mobile_openapi.yaml`, referenciada desde OpenAPI principal. Requiere migración `20261007_02_reintegros`. Frontend móvil pendiente de integración.

## 1.33.2 — 2026-10-06

- Informes, rankings, filtros y exportaciones de Seguridad e Higiene usan nombre, legajo, puesto, sector y sucursal actuales de empleados de FichaYa, vinculados por ID y empresa. Los indicadores de accidentes por sucursal usan también la asignación actual. El detalle original del evento conserva su snapshot. No se excluyen empleados inactivos con participaciones. Externos separados.

## 1.33.1 — 2026-10-06

- Indicadores de días sin accidentes: último accidente pendiente o aprobado por alcance/sucursal histórica, sin exigir inicio configurado si existe un accidente. Excluye rechazados y anulados; el récord requiere cobertura confiable. No cambia los totales ni rankings de aprobados.

﻿# Change log

### 1.33.0 (2026-10-05)
- Nuevos GET `/seguridad/resumen` y `/seguridad/indicadores`: historial propio aprobado, series por tipo y año e indicadores de empresa, sucursal actual y empleado autenticado.
- Ranking agrega alcance empresa/sucursal y `mi_posicion`; mantiene los campos existentes y separa seguros e inseguros.
- Config agrega capacidades del dashboard. El historial mobile restringe filtros a los documentados; no permite consultar identidades u organizaciones ajenas.
- Indicadores no disponibles se devuelven como null con motivo; requiere migración `20261005_02_seguridad_dashboard` y configurar cobertura en el panel.
- Contrato completo para web y Flutter: `seguridad_mobile_dashboard.md`. La UI Flutter nueva no forma parte de este cambio de API.


### 1.32.0 (2026-10-05)
- Seguridad e Higiene: empleados y externos en un mismo evento; nombre obligatorio y empresa/procedencia opcional para externos nuevos, o selección de un externo existente por ID.
- Configuración y detalle agregan externos; ranking separado de empleados. El reportante sigue siendo el empleado autenticado, sin ampliar el acceso a reportes ajenos.
- Panel con administración e historial de externos, Flutter con selección/alta y ranking. Excel v2 distingue empleado/externo/mixto/pendiente y conserva compatibilidad con v1.
- Requiere migración `20261005_01_seguridad_externos` antes de publicar backend y app. No clasifica automáticamente el histórico ni cambia los identificadores ya importados.

### 1.31.0 (2026-10-02)
- Seguridad e Higiene: configuración, reportes con varios involucrados y fotos privadas, historial propio/enviados y rankings mensuales/anuales separados.
- Panel con permisos de aprobación, catálogos, acciones correctivas, exportación e importador XLSX con conservación de originales y resolución de filas.
- Nuevo acceso Flutter. Requiere migración `20261002_01_seguridad_higiene` y backend publicado antes del cliente. Ver `seguridad_higiene.md`.

### 1.30.2 (2026-09-29)
- Sincronizacion documental del OpenAPI con rutas existentes; no cambia la API ni requiere actualizar Flutter.
- Agrega version, calificacion de app, premios, KPIs diarios, historial de legajo por tipo y fotos publicas por DNI con ETag/304.
- Completa las 13 rutas de trivia, parametros, payloads, respuestas y errores, incluidos 409/410 de finalizar.
- Documenta telemetria opcional del login y corrige la autenticacion de refresh: requiere Bearer JWT.

### 1.30.1 (2026-09-29)
- Revision documental compatible con 1.30.0; no modifica la API ni requiere incrementar la version de Flutter.
- Contrato completo de cargas para web de empleados, Flutter web y Flutter nativo en `validacion_carga_frontend.md`.
- OpenAPI con schemas reutilizables de configuracion, alta y errores; respuestas 200/201 tipadas e `inicial_fecha` documentado.
- Ejemplos JSON/multipart, JavaScript y Dart; fotos privadas, reintentos con UUID, paginacion, tipos 0/1, horarios y permisos.
- Distingue API Bearer de empleados de rutas HTML/CSRF del panel administrativo.

### 1.30.0 — 2026-09-29

- Validación de carga: API `/api/v1/mobile/cargas` con config, alta idempotente, historial propio, detalle y fotos privadas.
- Panel `/validacion-carga/` con permisos, consultas, CSV y CRUD de camiones y horarios; puestos habilitados y auditoría.
- Una inicial por camión/día y recargas desde horario configurable, snapshots de empleado/sucursales/vehículo/regla y evidencias transaccionales.
- Ver `docs/validacion_carga.md` para migración y puesta en marcha.

### 1.26.0 (2026-07-29)
- Feedback: la bandeja de respuesta pasa a usar el jefe directo/responsable asignado del feedback, no el responsable del sector del motivo. Se agrega migracion historica `20260729_02_feedback_jefe_directo_historico.sql`.
- Nuevo flujo mobile **Eventos de legajo administrados**:
  - `GET /me/legajo/eventos-admin/permisos` informa si el empleado autenticado puede cargar eventos y con que alcance.
  - `GET /me/legajo/eventos-admin/empleados` busca empleados visibles segun alcance.
  - `GET /me/legajo/eventos-admin/tipos` devuelve solo tipos activos con `habilitado_mobile = 1`.
  - `POST /me/legajo/eventos-admin` crea eventos de legajo sobre empleados visibles y admite adjuntos si el tipo lo permite.
- Nueva tabla `empleado_mobile_permisos` con permiso `legajos.eventos.mobile.create`.
- `legajo_tipos_evento` agrega `habilitado_mobile` para controlar que tipos se pueden cargar desde Flutter.

### 1.25.0 (2026-07-27)
- Feedback mobile pasa a **Feedback por Sector**:
  - Los motivos exponen `sector_responsable_id`, `sector_responsable_nombre`, `tiempo_resolucion_valor`, `tiempo_resolucion_unidad`, `requiere_foto` y `requiere_observacion`.
  - Al crear feedback, Flutter solo envia `cliente_id`, `motivo_id`, `descripcion` y/o `foto`; el backend calcula sector origen, sucursal, sector responsable, responsable asignado, numero y `fecha_limite`.
  - Estados vigentes: `pendiente` y `resuelto`. La condicion temporal queda en `condicion_temporal`: `pendiente_en_termino`, `pendiente_vencido`, `resuelto_en_termino`, `resuelto_fuera_termino`.
  - `GET /api/v1/feedback/historial` devuelve feedbacks originados en el sector del empleado autenticado, no solo los creados por el.
  - `GET /api/v1/feedback/bandeja` devuelve feedbacks donde el empleado autenticado es el jefe directo/responsable asignado.
  - `POST /api/v1/feedback/{id}/tomar` queda como endpoint legacy compatible; ya no cambia estado a `en_proceso`.

### 1.24.3 (2026-07-23)
- Feedback clientes: `GET /api/v1/feedback/clientes` mantiene `q` como
  parametro recomendado y acepta aliases `search`, `query` y `cliente_q`.
- La busqueda de clientes se normaliza en SQL con `LOWER/TRIM/COALESCE` para
  evitar fallas por mayusculas/minusculas o campos nulos.
- Panel web de feedback usa la misma logica de aliases para buscar clientes.

### 1.24.2 (2026-07-23)
- Justificaciones mobile ahora exponen datos de resolucion:
  - `resuelto_at`, `resuelto_by_usuario_id`, `resuelto_by_usuario`,
    `comentario_resolucion`, `motivo_rechazo`, `notificado_empleado_at`,
    `visto_por_empleado_at` y `tiene_novedad`.
- Nuevo endpoint `POST /me/justificaciones/{id}/marcar-vista` para que Flutter
  marque como vista una justificacion aprobada o rechazada.
- Panel web de justificaciones guarda usuario/fecha de resolucion y exige motivo
  al rechazar.
- Las justificaciones resueltas ya no se eliminan desde el panel; quedan
  conservadas para auditoria.

### 1.24.1 (2026-07-23)
- Feedback mobile `POST /api/v1/feedback` ahora documenta dos formatos de request:
  - `application/json` para carga sin evidencia.
  - `multipart/form-data` para carga con o sin foto.
- Evidencia opcional en feedback:
  - Campo recomendado Flutter: `foto`.
  - Alias aceptados por backend: `evidencia_file`, `evidencia`, `foto_file`.
  - Formatos permitidos: JPG, PNG o WebP.
  - Tamano maximo: 8 MB.
- `FeedbackItem` documenta el objeto `evidencia` con `filename`, `mime_type`,
  `size_bytes` y `url` cuando existe una imagen asociada.
- Correccion backend asociada: busqueda de clientes de feedback ya no falla por
  desbalance entre placeholders SQL y parametros.

### 1.24.0 (2026-07-14)
- Justificaciones requieren `fecha_desde`, `fecha_hasta` y `motivo` al crear.
- Web y Flutter admiten hasta 10 fotos o PDFs por justificacion.
- Todas las altas quedan inicialmente en estado `pendiente`.
- Nuevo `DELETE /me/justificaciones/{id}/adjuntos/{adjunto_id}` para quitar
  evidencias individuales mientras la justificacion siga pendiente.
- Si falla el guardado de evidencias durante el alta, el backend revierte la
  justificacion para evitar registros parciales.

### 1.23.1 (2026-07-14)
- Se explicita el contrato de busqueda de clientes para cargar feedback:
  - `q` busca por nombre del negocio (`nombre_fantasia`), razon social,
    direccion (`domicilio`) y codigo, ademas de otros datos del cliente.
  - Se documentan coincidencia parcial, busqueda de varias palabras, prioridad
    de resultados y presentacion recomendada para Flutter.
- OpenAPI corrige `per_page` maximo a 200, elimina una descripcion duplicada de
  `q` y agrega un ejemplo de busqueda por direccion.
- Sin cambios de comportamiento ni ruptura de compatibilidad.

### 1.23.0 (2026-07-14)
- Pedidos de mercaderia ahora admiten cantidades mixtas por articulo:
  - `cantidad_bultos`: bultos completos, entero mayor o igual a cero.
  - `cantidad_unidades`: unidades sueltas adicionales, entero mayor o igual a cero.
  - Al menos uno de los dos valores debe ser mayor que cero.
- Los items de respuesta agregan `cantidad_unidades` y `total_unidades`.
- Los pedidos agregan `total_unidades`, calculado como la suma de
  `cantidad_bultos * unidades_por_bulto + cantidad_unidades` de todos sus items.
- Cambio retrocompatible: omitir `cantidad_unidades` equivale a enviar `0`.

### 1.22.0 (2026-06-08)
- Nuevo modulo mobile complementario **Feedback de calle** bajo `/api/v1/feedback`:
  - Motivos, clientes importados por CSV, carga de feedback, historial, bandeja del jefe directo, toma/resolucion y dashboard.
  - La resolucion guarda fecha, descripcion gestionada y `resuelto_en_sla`.
  - El dashboard incluye totales, motivos principales, ranking de carga y posicion personal contra el resto del personal.
- Nuevo modulo mobile complementario **SKAP - Mi Desarrollo** bajo `/api/skap`:
  - Preguntas por sector, evaluacion anual, detalle de evaluacion, mi desarrollo, ranking personal y planes PDP.
  - Usa el mismo Bearer JWT mobile que `/api/v1/mobile`, pero mantiene envelope `{"success":true,"data":...}` propio.

### 1.21.5 (2026-05-28)
- Flutter â€” nueva solapa **"Mes en curso"** en `KpisSectorPage`:
  - Se agrega una segunda pestaÃ±a ("Mes en curso") junto a la existente ("Resumen"). El contenido de "Resumen" queda intacto.
  - Muestra un **calendario mensual del mes en curso** (semana lunesâ€“domingo). Los dÃ­as pasados y hoy son tapeables; los dÃ­as futuros estÃ¡n deshabilitados.
  - **Dots de datos sin llamada extra**: los dÃ­as que ya tienen al menos un resultado cargado muestran un punto debajo del nÃºmero. Se derivan de `series_diaria[].puntos[].resultado_dia` ya cargados en la llamada a endpoint 37A (`GET /me/kpis-sector/resumen?include_series=true`), sin llamadas adicionales.
  - **Tap en un dÃ­a**: llama al endpoint 37B (`GET /me/kpis-sector/dia?fecha=YYYY-MM-DD`) y muestra las tarjetas de KPI para esa fecha. Las respuestas se cachean en memoria durante la sesiÃ³n â€” tocar un dÃ­a ya consultado no genera nueva llamada a la red.
  - Cada tarjeta de KPI muestra: nombre, cÃ³digo, semaforo, `resultado_dia`, `objetivo_dia` y `resultado_acumulado_a_fecha`.
  - Si el dÃ­a no tiene ningÃºn registro (`tiene_resultado = false` para todos los KPIs), se muestra un estado vacÃ­o "Sin registros para este dÃ­a."
  - Sin cambios de payload ni status codes en el backend.

### 1.21.4 (2026-05-28)
- Documentacion explicita de `tipo_acumulacion = "ultimo"` en endpoints 37, 37A y 37B:
  - `resultado_acumulado` / `resultado_mes` para `ultimo` es el **valor mas reciente por fecha**, no un promedio ni una suma.
  - Ideal para indicadores tipo snapshot que se reemplazan al cambiar (NPS, stock, tasas).
  - `objetivo_dia` para `ultimo` es `objetivo_anual` (fijo, igual que `promedio`); no se proratea.
  - Sin cambio de payload ni status codes â€” solo aclaracion semantica y de negocio.
- Panel web: formulario de KPI actualizado con descripciones claras por tipo de acumulacion e indicaciones de uso (NPS â†’ Ultimo, satisfaccion â†’ Promedio, bultos â†’ Suma).
- Panel web: listado de KPIs ahora muestra el tipo de acumulacion con badge de color (azul=suma, naranja=promedio, verde=ultimo) para facilitar la revision de configuracion.

### 1.21.3 (2026-05-28)
- Nuevo endpoint `GET /me/kpis-sector/dia?fecha=YYYY-MM-DD` (endpoint 37B):
  - Snapshot de todos los KPIs activos del sector para una fecha concreta.
  - Siempre devuelve una fila por KPI aunque no haya resultado ese dÃ­a exacto.
  - Cada fila incluye: `tiene_resultado`, `resultado_dia`, `objetivo_dia`, `resultado_acumulado_a_fecha`, `objetivo_acumulado_a_fecha`, `progreso_dia_pct`, `progreso_acumulado_pct`, `semaforo_dia`, `semaforo_acumulado`.
  - Acumulado calculado desde el 1 de enero del aÃ±o de la fecha consultada.
  - `fecha` requerida, no puede ser futura. 400 si falta, es invÃ¡lida o es futura.

### 1.21.2 (2026-05-28)
- `GET /me/kpis-sector/resumen` â€” nueva serie diaria opcional:
  - Params opcionales: `include_series=true` y `series_dias=N` (1â€“365, default 60).
  - Si `include_series=true`, el payload incluye `series_diaria`: lista de KPIs del sector con campo `puntos` (una entrada por dia con resultado real).
  - Cada punto expone: `resultado_dia`, `objetivo_dia`, `resultado_acumulado_a_fecha`, `objetivo_acumulado_a_fecha`, `progreso_dia_pct`, `progreso_acumulado_pct`, `semaforo_dia`, `semaforo_acumulado`.
  - Los acumulados se computan desde el inicio del anio aunque la ventana de display sea menor.
  - Para KPIs `between`, `objetivo_dia` y `objetivo_acumulado_a_fecha` son `null`; se usa `valor_min`/`valor_max`.
  - `meta` ahora incluye siempre `include_series` (bool) y `series_dias` (int o null).
  - Sin `include_series`, el payload es identico al de 1.21.1 (compatible).
  - Nuevo 400: `{"error":"series_dias invalido. Use un entero entre 1 y 365."}`.

### 1.21.1 (2026-05-28)
- Aclaracion de contrato para KPIs mobile:
  - Los resultados provienen de importaciones CSV del panel web.
  - `codigo_kpi` se resuelve por el sector del empleado.
  - Al importar datos del mes actual, backend reemplaza ese mes para los empleados incluidos en el CSV antes de insertar los nuevos datos.
  - Los meses historicos no se limpian masivamente; solo se insertan/actualizan registros coincidentes.
- No cambia el payload ni los status codes de `GET /me/kpis-sector` ni `GET /me/kpis-sector/resumen`.

### 1.21.0 (2026-05-28)
- Nuevo endpoint mobile de KPIs sectoriales enriquecidos:
  - `GET /me/kpis-sector/resumen?anio=YYYY&limit_meses=N`
- No modifica el endpoint existente `GET /me/kpis-sector`.
- Agrega vistas para Flutter:
  - `vista_actual.kpis`: misma informacion de la vista anual actual.
  - `ultimo_cargado`: ultimo resultado de KPI cargado, con `fecha_resultado` y `cargado_at`.
  - `meses_cerrados`: resultados por KPI agrupados por meses calendario cerrados.
- `limit_meses` permite pedir de 1 a 12 meses cerrados; default 6.

### 1.20.5 (2026-05-25)
- **CorrecciÃ³n de flujo calificaciÃ³n (endpoint 53):** el flujo recomendado ahora describe la implementaciÃ³n real con `AppRatingService` + `FlutterSecureStorage`. Se documentan las claves de storage, la lÃ³gica de `shouldShowDialog` (`minSessions=3`, `maxDismissals=2`) y el comportamiento ante `409`.
- **Panel web:** secciÃ³n "Pedidos Empleados" separada del grupo "Asistencia" en la navegaciÃ³n lateral. Incluye Adelantos, Pedidos mercaderÃ­a e Importar catÃ¡logo.

### 1.20.4 (2026-05-24)
- **TelemetrÃ­a de sesiones mobile** â€” registro automÃ¡tico de cada login en tabla `mobile_sesiones`.
  - `POST /auth/login` acepta 3 campos opcionales nuevos: `platform`, `device_model`, `app_version`. Totalmente retrocompatible â€” si Flutter no los envÃ­a, funciona igual y se guardan como nulos.
  - `POST /auth/refresh` actualiza `fecha_ultimo_request` de la sesiÃ³n en curso (sin cambios en la respuesta).
  - El JWT ahora incluye `sesion_id` internamente. Flutter no necesita leerlo.
  - Panel admin web en `/mobile-stats/` (solo admin): KPIs de sesiones hoy/7d/30d, distribuciÃ³n Android/iOS, versiones activas y grÃ¡fico de actividad diaria.
  - Requiere `device_info_plus` en Flutter para enviar modelo del dispositivo. Ver flujo recomendado en endpoint 1.

### 1.20.3 (2026-05-24)
- **Nuevo mÃ³dulo: CalificaciÃ³n de la app** â€” endpoint 53.
  - `POST /api/v1/mobile/calificar-app` â€” envÃ­a puntuaciÃ³n 1â€“5, comentario opcional, pantalla y versiÃ³n de la app.
  - Un empleado puede calificar una vez por versiÃ³n de app (`version_app` nullable; la unicidad por NULL se controla a nivel aplicaciÃ³n).
  - Panel admin web en `/admin/calificaciones-app/` con KPIs, barra de distribuciÃ³n de estrellas y tabla filtrable por fecha, versiÃ³n, puntuaciÃ³n y sector.
  - Tabla MySQL: `app_calificaciones` (migraciÃ³n `20260524_03`).

### 1.20.2 (2026-05-24)
- Changelog reorganizado: entrada 1.20.2 ya documentada â€” ver abajo.

### 1.20.0 (2026-05-24)
- **Nuevo mÃ³dulo: Trivia Operativa** â€” prefijo `/api/v1/trivia/`
- Nuevos endpoints (40â€“52):
  - `GET /trivia/estado` â€” estado general para el empleado (hay trivia, ya participÃ³, resultado propio).
  - `GET /trivia/activa` â€” datos de la trivia activa disponible.
  - `POST /trivia/iniciar` â€” registra inicio de participaciÃ³n; devuelve preguntas sin respuesta correcta.
  - `POST /trivia/finalizar` â€” recibe todas las respuestas, calcula puntaje, correctas, tiempo.
  - `GET /trivia/ranking/<trivia_id>` â€” ranking en tiempo real de una trivia.
  - `GET /trivia/historial` â€” trivias finalizadas con ganador (paginado).
  - `GET /trivia/mi-historial` â€” historial de participaciones del empleado autenticado.
  - `GET /trivia/ganador/<trivia_id>` â€” ganador oficial de una trivia.
  - `GET /trivia/ranking-anual/<anio>` â€” ranking anual acumulado.
  - `GET /trivia/ganador-anual/<anio>` â€” ganador anual definitivo.
  - `GET /trivia/notificaciones` â€” notificaciones no leÃ­das (polling Flutter).
  - `POST /trivia/notificaciones/<id>/leer` â€” marca una notificaciÃ³n como leÃ­da.
  - `POST /trivia/notificaciones/leer-todas` â€” marca todas como leÃ­das.
- Reglas de negocio:
  - Un empleado solo puede participar una vez por trivia (validaciÃ³n backend con UNIQUE constraint).
  - La respuesta correcta nunca se expone en la API.
  - Solo se puede jugar dentro del horario `fecha_inicio`â€“`fecha_fin` con estado `activa`.
  - Preguntas omitidas en `/finalizar` se cuentan como incorrectas.
  - Ranking definitivo: mayor puntaje â†’ menor tiempo â†’ inicio mÃ¡s temprano â†’ fin mÃ¡s temprano.
  - Ranking anual: mayor puntaje acumulado â†’ mÃ¡s trivias ganadas â†’ mÃ¡s correctas â†’ menor tiempo â†’ mÃ¡s participaciones.
- Scheduler automÃ¡tico (APScheduler):
  - Activa trivias cuya `fecha_inicio` llegÃ³ (cada 2 minutos).
  - Finaliza trivias vencidas y calcula ranking definitivo (cada 2 minutos).
  - Genera notificaciones a empleados sin participar: recordatorio 24h y 2h antes del fin (cada 1 hora).
- Panel admin web: `/admin/trivias/` con CRUD de trivias, preguntas, visualizaciÃ³n de ranking y finalizaciÃ³n manual.

### 1.19.0 (2026-05-18)
- **Legajo â€” documentacion bloqueada para empleados:**
  - `GET /me/legajo/adjuntos/<id>` siempre devuelve `403 No autorizado`. Los empleados no pueden descargar documentacion.
  - `GET /me/legajo/eventos` y `GET /me/legajo/eventos/<id>`: se mantiene `adjuntos_count` para mostrar trazabilidad, pero `adjuntos` sigue bloqueado para empleados.
  - `legajo.recientes` dentro de `GET /me/dashboard` actualizado con el mismo esquema reducido.
- **Nuevo endpoint `GET /me/legajo/historial-por-tipo`:**
  - Devuelve todos los tipos de evento activos con `total`, `vigentes` y `ultima_fecha` para el empleado autenticado.
  - Incluye tipos con `total: 0`.
  - Ordenado por total descendente, luego nombre.

### 1.18.0 (2026-05-16)
- Se completa el contrato mobile de legajo:
  - `GET /me/legajo/resumen`
  - `GET /me/legajo/tipos-evento`
  - `GET /me/legajo/eventos` con filtros `desde`, `hasta`, `severidad`, `q`, `tipo_id`, `estado`
  - `GET /me/legajo/eventos/<id>` con adjuntos
  - `GET /me/legajo/adjuntos/<id>` para descarga con Bearer JWT
- Las respuestas nuevas de legajo usan `ok` y errores JSON con `ok=false`.
- Los adjuntos mobile quedan scoped al empleado autenticado.

### 1.20.2 (2026-05-24)
- `GET /vacaciones/resumen` â€” campos nuevos:
  - `desglose_corresponde`: array `[{concepto, dias}]` listo para renderizar cada componente de `dias_corresponden`. Solo incluye conceptos con valor > 0. Soluciona el problema de mostrar "48 dÃ­as" sin contexto; el app puede armar "35 Base LCT + 13 Compensatorios = 48 dÃ­as".
  - `dias_trabajados_porcentaje`: porcentaje de dias trabajados sobre el total habil del periodo. Para mostrar "66 de 102 dÃ­as hÃ¡biles (64.7%)" en lugar de la fraccion cruda.
  - `umbral_proporcional_pct`: siempre `50.0`. Indica el minimo % para no sufrir reduccion proporcional. Util para mostrar un indicador de progreso en la pantalla de saldo.
- `GET /vacaciones/movimientos` â€” campos nuevos por movimiento:
  - `es_reversion`: `true` si el movimiento revierte otro (no afecta saldo, mostrar atenuado).
  - `afecta_saldo`: `false` para rechazados y reversiones. Cuando es `false`, el item debe mostrarse como historial, sin impactar el saldo visible. Incluye aviso UX recomendado.
- Documentacion UX recomendada: padding inferior minimo de 80px en la lista de movimientos para evitar que el FAB flotante tape el ultimo item.
- Tabla completa de referencia de todos los campos de `vacaciones` en el resumen.

### 1.20.1 (2026-05-24)
- `GET /vacaciones/resumen`: respuesta completa documentada con todos los campos devueltos (`dias_habiles_anio_total`, `dias_habiles_evaluados`, `fecha_evaluacion_trabajo`, `aplica_control_proporcional`).
- Se documenta la logica de `dias_compensatorios`: dias extra acreditados por RRHH por sector o empleado, independientes de las vacaciones base. Se suman a `dias_corresponden`.
- Formula explicita: `dias_corresponden = dias_base + dias_compensatorios + dias_ajustes`. Tomar vacaciones descuenta de este total indiferentemente de su origen.
- Flujo Flutter recomendado para pantalla de saldo de vacaciones incluido.
- Correccion del calculo proporcional para nuevos ingresos: el denominador ahora usa los dias habiles desde la fecha de ingreso (no desde el 1 de enero), evitando penalizar incorrectamente a empleados con ingreso posterior a enero.

### 1.17.0 (2026-05-15)
- Nuevos endpoints mobile para vacaciones con saldo LCT:
  - `GET /vacaciones/resumen?anio=YYYY`
  - `GET /vacaciones/movimientos?anio=YYYY`
  - `POST /vacaciones/solicitar`
- `POST /vacaciones/solicitar` valida saldo disponible contra `dias_disponibles_con_pendientes` y crea un movimiento `tomado` en estado `pendiente`.
- Se documenta que `/me/vacaciones*` queda como compatibilidad sobre movimientos, mientras el flujo mobile recomendado usa los endpoints de saldo/movimientos.

### 1.16.1 (2026-05-13)
- `POST /me/fichadas/scan`: `qr_token` acepta JWT directo, `Bearer`, URL con query o JSON con `qr_token`.
- `POST /me/fichadas/scan`: errores QR devuelven `code` especifico (`qr_token_invalid_signature`, `qr_token_expired`, `qr_inactive`, etc.).
- `POST /me/qr`: default real de `vigencia_segundos` alineado al contrato (`2592000`, 30 dias).
- QR puerta: los QRs generados desde el panel quedan registrados y pueden inactivarse; un QR inactivo se rechaza en mobile.

### 1.15.0 (2026-04-20)
- `GET /me/kpis-sector`: nuevos campos por KPI: `condicion`, `condicion_simbolo`, `valor_min`, `valor_max`.
- Soporte condicion `between`: el semaforo evalua si el resultado cae dentro del rango [valor_min, valor_max].
- Semaforo `between`: verde=dentro del rango, amarillo=dentro del 10% del margen exterior, rojo=fuera.
- Para KPIs `promedio`/`ultimo`, el ritmo esperado ya no aplica fraccion anual (siempre compara contra el objetivo completo).

### 1.14.0 (2026-04-19)
- Nuevo endpoint KPIs sectoriales:
  - `GET /me/kpis-sector?anio=YYYY`
- Devuelve por KPI: objetivo anual del sector, resultado acumulado del empleado, semaforo y recomendacion.
- Semaforo: `verde` / `amarillo` / `rojo` basado en ritmo esperado lineal vs real.
- Los resultados se cargan diariamente via CSV en el panel web.

### 1.13.1 (2026-04-19)
- Se completa el contrato mobile de pedidos de mercaderia con:
  - esquema explicito de `PedidoMercaderiaItem`
  - flujo recomendado para Flutter
  - validaciones de alta
  - respuestas de error para edicion y cancelacion

### 1.13.0 (2026-04-18)
- Nuevos endpoints de pedidos de mercaderia para mobile:
  - `GET /me/pedidos-mercaderia/resumen`
  - `GET /me/pedidos-mercaderia/estado`
  - `GET /me/pedidos-mercaderia/articulos`
  - `GET /me/pedidos-mercaderia`
  - `GET /me/pedidos-mercaderia/<id>`
  - `POST /me/pedidos-mercaderia`
  - `PUT /me/pedidos-mercaderia/<id>`
  - `DELETE /me/pedidos-mercaderia/<id>`
- Reglas nuevas de negocio:
  - solo se permite un pedido de mercaderia por empleado por mes calendario
  - un pedido `pendiente` puede editarse o cancelarse
  - las cantidades se informan solo en `bultos`
- `GET /me/pedidos-mercaderia/articulos` expone solo articulos importados con:
  - `Activo = SI`
  - `Anulado = NO`
  - `Usado en dispositivo movil = SI`
  - `TIPO DE PRODUCTO = MERCADERIA`

### 1.12.3 (2026-04-18)
- Nuevo endpoint mobile de resumen para la pantalla inicial:
  - `GET /me/adelantos/resumen`
- Devuelve:
  - `adelanto_mes_actual`
  - `ultimo_adelanto`
  - `total_historial`
  - `pendientes_total`

### 1.12.2 (2026-04-18)
- Nuevo endpoint mobile de detalle de adelanto:
  - `GET /me/adelantos/<id>`

### 1.12.1 (2026-04-18)
- Nuevo endpoint mobile de historial de adelantos:
  - `GET /me/adelantos` (lista paginada con filtro opcional `estado`)
- `AdelantoItem` ahora puede incluir:
  - `resuelto_at`
  - `resuelto_by_usuario`

### 1.12.0 (2026-04-17)
- Nuevos endpoints de adelantos para mobile:
  - `GET /me/adelantos/estado` (consulta si ya existe solicitud en el mes actual)
  - `POST /me/adelantos` (crea la solicitud del mes actual)
- Regla nueva de negocio:
  - solo se permite un adelanto por empleado por mes calendario

### 1.11.0 (2026-03-26)
- Nuevos endpoints: CRUD completo de justificaciones:
  - `GET /me/justificaciones` (lista paginada con filtros `desde`, `hasta`, `estado`)
  - `GET /me/justificaciones/<id>`
  - `POST /me/justificaciones`
  - `PUT /me/justificaciones/<id>` (solo estado `pendiente`)
  - `DELETE /me/justificaciones/<id>` (solo estado `pendiente`)
- Justificaciones: ahora aceptan una `fecha` operativa propia para poder registrar una justificacion aunque no exista `asistencia_id` para ese dia.
- Nuevos endpoints: CRUD completo de vacaciones:
  - `GET /me/vacaciones`, `GET /me/vacaciones/<id>`
  - `POST /me/vacaciones`, `PUT /me/vacaciones/<id>`, `DELETE /me/vacaciones/<id>`
- Nuevos endpoints: horarios asignaciones:
  - `GET /me/horarios-asignaciones` (historial)
  - `GET /me/horarios-asignaciones/actual` (con dias de la semana)
- Nuevos endpoints: francos:
  - `GET /me/francos`, `GET /me/francos/<id>`
- Nuevos endpoints: legajo:
  - `GET /me/legajo/eventos` (con filtros `tipo_id`, `estado`)
  - `GET /me/legajo/eventos/<id>`
- Nuevo endpoint dashboard consolidado: `GET /me/dashboard`
  - Combina estadisticas de asistencia + eventos de legajo + vacaciones activas + francos proximos + horario actual
  - Params: `periodo` (`7d`|`30d`|`mes_actual`|`90d`) + override `desde`/`hasta`
- `GET /me/estadisticas` ampliado:
  - 7 nuevos campos en `kpis`: `adherencia_pct`, `horas_promedio`, `horas_totales`, `gps_incidencias`, `dias_laborables`, `dias_con_registro`, `racha_ok`
  - Nuevo campo en `justificaciones`: `tasa_justificacion_pct`
  - Nueva serie en `series`: `semanal` (resumen por semana ISO)

### 1.10.0 (2026-03-09)
- `POST /api/v1/mobile/auth/login` agrega `empleado.imagen_version`.
- `GET /api/v1/mobile/me` agrega `imagen_version`.
- `PUT /api/v1/mobile/me/perfil` agrega `imagen_version` en response.
- `DELETE /api/v1/mobile/me/perfil/foto` agrega `imagen_version` en response (`null`).
- Nuevo endpoint de imagen para cliente mobile: `GET /empleados/imagen/<dni>?v=<imagen_version>` con soporte `ETag/304`.

### 1.9.0 (2026-02-28)
- `PUT /api/v1/mobile/me/perfil` agrega `eliminar_foto=true` para baja de foto.
- Nuevo endpoint `DELETE /api/v1/mobile/me/perfil/foto`.

### 1.8.0 (2026-02-28)
- `PUT /api/v1/mobile/me/perfil` soporta `multipart/form-data` con `foto_file`.

### 1.7.0 (2026-02-27)
- Nuevo endpoint: `GET /api/v1/mobile/me/estadisticas`.

### 1.6.0 (2026-02-25)
- `GET /api/v1/mobile/me/config-asistencia` agrega `cooldown_scan_segundos` e `intervalo_minimo_fichadas_minutos`.
- `POST /api/v1/mobile/me/fichadas/scan` agrega `code` y `cooldown_segundos_restantes` en 409 por doble scan.

### 1.5.0 (2026-02-24)
- Se mantiene `POST /api/v1/mobile/me/fichadas/scan` como endpoint recomendado.
- Se marcan `deprecated`: `/fichadas/entrada` y `/fichadas/salida`.
- Se agrega base URL de produccion.
