# Tareas diarias — contrato 1.60.0

## Periodicidad ampliada (1.60.0)

El catálogo administrativo acepta `diaria`, `semanal`, `quincenal`, `mensual`, `bimestral`, `trimestral`, `semestral` y `anual`. La quincenal y las frecuencias mayores a un mes requieren `fecha_referencia` (fecha del primer ciclo). La mensual conserva `dia_mes` (1..31). Bimestral/trimestral/semestral/anual toman el día de la fecha de referencia y repiten cada 2/3/6/12 meses calendario; si falta ese día, usan el último del mes, sin arrastrar ese ajuste al siguiente ciclo.

Quincenal significa cada 15 días desde la referencia. Solo se programa de lunes a sábado: un vencimiento nominal en domingo se traslada al lunes siguiente. La próxima quincena sigue calculándose desde la referencia original, no desde la fecha trasladada. Ejemplo: referencia 18/12/2026 → 02/01/2027 (sábado) → 18/01/2027 (el nominal 17/01 es domingo) → 01/02/2027. Esta regla de domingo aplica a la periodicidad quincenal; las demás conservan sus reglas de calendario.

La fecha de referencia se persiste en `td_catalogo` y `td_filas`. Cada fila existente conserva la periodicidad y referencia con que se creó; las nuevas filas/copias usan el catálogo actualizado. El planificador solo habilita fechas correspondientes al ciclo. Copiar o repetir conserva filas en semanas sin vencimiento, sin crear asignaciones en ellas, y no reinicia el ciclo.

Flutter no calcula estas recurrencias: consume las asignaciones concretas del servidor. No cambian endpoints, estados ni JSON de ejecución. Migración: `scripts/migrate_20261216_01_tareas_periodicidad.py`, incluida en bootstrap.

## Anulación administrativa (1.59.0)

El panel permite **Anular asignación** con motivo obligatorio y permiso `editar`, desde pendiente, en curso, pausada, devuelta o finalizada sin aprobar. Una aprobada no se anula. La acción registra responsable, fecha, estado anterior y motivo; cierra la pausa y el cronómetro activos, conservando todos los intentos, fotos, observaciones y cantidades. Si estaba finalizada conserva su hora de cierre original; si nunca comenzó, inicio/fin siguen nulos.

El detalle y listado incluyen `estado:cancelada`, `motivo_anulacion` (texto), `anulada_at` (fecha ISO con zona) y `anulada_por` (ID del usuario administrativo). Los registros históricos cancelados antes de esta migración pueden tener estos campos nulos. Flutter debe mostrar **Anulada**, el motivo y los tiempos congelados; deshabilitar ejecución y refrescar al recibir un 409 o la notificación `tarea_diaria` con `accion:cancelada`. La API mobile no permite anular.

La anulación es definitiva, excluida del cumplimiento del empleado; el historial sigue visible. Para reasignar, crear otra asignación con ID nuevo. Guardar la semana no reactiva anuladas. Anular desde el detalle afecta solo esa ocurrencia y conserva los días de la recurrencia. Desmarcar o quitar pendientes en el planificador requiere un motivo común para ese guardado y modifica los días del plan. Los cambios concurrentes de la semana producen 409.

Aplicar `scripts/migrate_20261215_04_anular_asignaciones.py` antes del despliegue (incluida también en bootstrap).

El panel administra catálogo, planificación y revisión. Flutter implementará la recepción y ejecución; este cambio no modifica la aplicación Flutter.

## Panel y persistencia

Menú **Almacén → Tareas diarias**: seguimiento, planificador semanal y catálogo. Permiso `tareas_diarias`, disponible por defecto para administrador y supervisor. Las asignaciones se crean exclusivamente desde el panel o su repetición programada.

El catálogo permite crear, editar y desactivar tareas, instrucciones, prioridad, unidad de producción opcional y foto obligatoria. Desactivar conserva el historial. Frecuencias:

- Diaria: marcar los días de trabajo deseados.
- Semanal: un día por fila y semana.
- Quincenal: cada 15 días desde la referencia, trasladando domingos al lunes siguiente.
- Mensual: elegir día del mes; si no existe, se utiliza el último día del mes.
- Bimestral, trimestral, semestral y anual: cada 2, 3, 6 y 12 meses desde la referencia, respectivamente.

Cada fila del plan identifica empleado, tarea, lugar y cantidad opcional. Cada casilla marcada genera una asignación independiente con ID propio. Se permiten varias filas y tareas por empleado/día. Guardar nuevamente no duplica registros. No se crean asignaciones en fechas pasadas ni se reactivan anuladas. Quitar una casilla anula la asignación pendiente con motivo obligatorio; las iniciadas o revisadas conservan su registro y se anulan individualmente desde el detalle, salvo las aprobadas. Los cambios usan revisión optimista: si otra persona guardó, recargar.

La opción repetir genera la semana actual y la siguiente desde la última planificación, mediante el proceso existente `scripts/run_scheduler.py`. No reemplaza semanas ya guardadas. Para detenerla, desmarcar repetir en la última semana generada; revisar también las asignaciones futuras ya creadas. Copiar semana anterior prepara una propuesta que se confirma al guardar. Las copias excluyen empleados inactivos o trasladados y tareas inactivas. Las tareas mensuales se ubican en su fecha correspondiente; una semana sin esa fecha conserva la fila sin asignaciones.

Tablas `td_catalogo`, `td_planes`, `td_filas`, `td_asignaciones`, `td_pausas`, `td_evidencias`, `td_fotos`, `td_auditoria`. Fotografías privadas en DB; no hay enlaces públicos. Se conservan instrucciones, nombre y requisitos de cada asignación, tiempos, pausas, resultados, revisiones y evidencias por intento.

## API

Base `/api/v1/mobile/tareas`. Autenticación Bearer habitual; el servidor determina empresa y empleado. No se admite asignar trabajo desde mobile.

| Método y ruta | Uso |
| --- | --- |
| GET `/config` | `habilitado`, `motivos_pausa`, límites de fotos, fecha del servidor |
| GET `/asignaciones?page=1&desde=YYYY-MM-DD&hasta=YYYY-MM-DD` | `items`, `total`, `page`, `per_page:30`, `activa_id`, `vacios_activa_id` |
| GET `/bandeja?page=1&desde=YYYY-MM-DD&hasta=YYYY-MM-DD` | Bandeja unificada de tareas y vacíos |
| GET `/asignaciones/{id}` | Detalle, revisión, pausas, evidencias, tiempos |
| POST `/asignaciones/{id}/{accion}` | Ejecutar una acción |
| GET `/fotos/{id}` | JPEG privado del empleado asignado |

La bandeja combina `modulo` (`tareas` o `vacios`), `id`, `titulo`, `fecha`, `estado`, `revision`, `url`. Usar **modulo + id** como identidad; los IDs pueden coincidir. Devuelve `activa:{id,modulo}` o null. Fechas predeterminadas: últimos 30 días hasta los próximos 14; diferencia máxima 366 días. Cada módulo mantiene su contrato de ejecución.

## Ejecución y cronómetro

Estados: `pendiente → en_curso ↔ pausada → finalizada → aprobada`. El supervisor puede devolver una finalizada (`devuelta`) para otro intento. `cancelada` conserva el registro.

Cada POST requiere `envio_id` UUID estable y `revision` del último detalle. Reintentar exactamente el mismo envío con el mismo UUID devuelve `repetido:true`; un contenido diferente o revisión desactualizada devuelve 409. Ante conflicto, consultar el detalle. Respuesta correcta: `{repetido:false, asignacion:{...}}` con nueva revisión.

```json
{"envio_id":"f806ef82-81f5-46ca-b59e-1f09ec531fc4","revision":0}
```

| Acción | Datos adicionales y condiciones |
| --- | --- |
| `ver` | Registra primera apertura, sin iniciar tiempo |
| `iniciar` | Pendiente/devuelta, a partir del día asignado |
| `pausar` | `motivo_id`, `observacion` obligatoria si lo exige el motivo |
| `reanudar` | Cierra la pausa abierta |
| `evidencia` | `observacion` y/o `fotos` durante ejecución o pausa |
| `finalizar` | `resultado`: completa (predeterminado), incompleta o no_realizada; `observacion`, `cantidad_real` si tiene unidad, `fotos` opcionales |
| `no_realizar` | Explicación obligatoria; permite informar impedimento aun sin iniciar |

Flutter debe presentar la acción de inicio al abrir una tarea pendiente y enviar `iniciar` cuando el empleado comience. Abrir el detalle mediante GET o `ver` no altera el cronómetro. El servidor conserva los tiempos aunque se cierre la app; no enviar duraciones calculadas por el dispositivo. No se puede iniciar una tarea futura ni mantener dos actividades en curso/pausadas, incluyendo clasificación de vacíos.

Una tarea completa exige foto del intento actual cuando `foto_requerida` está activo. Incompleta/no realizada exige explicación; una diferencia con cantidad planificada también. `cantidad_real` es entero no negativo. Finalizar cierra cualquier pausa abierta. La revisión administrativa aprueba o devuelve con explicación; al devolver se acumulan tiempos anteriores y se inicia otro intento, conservando las fotos previas sin que sustituyan la evidencia del nuevo intento.

JSON sin fotos o multipart con campos de texto y hasta 5 archivos bajo `fotos`, máximo 5 MiB cada uno, 27 MiB total. Se validan y normalizan las imágenes; sólo `evidencia` y `finalizar` reciben fotos. Usar las URLs entregadas por el detalle con autenticación. Errores: 400 validación, 401 autenticación, 404 recurso ajeno/inexistente, 409 estado/revisión, 413 tamaño.

## Notificaciones y despliegue

Tipo `tarea_diaria`, datos `asignacion_id`, `ruta:/tareas/{id}`, `accion`. Se persiste en la bandeja de notificaciones y se encola push cuando está habilitado: asignación, actualización, cancelación, aprobación y devolución. Flutter debe reconocer el tipo y consultar el detalle; recibir un aviso no inicia la tarea.

Aplicar `scripts/migrate_20261215_03_tareas_diarias.py` antes de desplegar: la exclusión de actividad de vacíos consulta también las tablas de tareas. El bootstrap registra esta migración y sus dependencias. Mantener activo el proceso scheduler para repetición semanal. La migración crea cuatro tareas de ejemplo por empresa; no asigna trabajo a empleados reales.
