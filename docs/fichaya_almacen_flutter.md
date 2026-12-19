# FichaYA — entrega del módulo Almacén a Flutter

Contrato **1.65.0**, 19/12/2026. Este documento reúne el alcance de la integración. Los contratos detallados son [Tareas diarias](tareas_diarias_mobile.md), [Clasificación de vacíos](vacios_mobile.md), [Notificaciones](notificaciones_mobile.md) y [Push](push_mobile.md). El [contrato general](mobile_v1_contract.md) y su [changelog](mobile_v1_changelog.md) incorporan esta versión.

## Bandeja operativa

Usar [Pendientes e historial](tareas_diarias_mobile.md#pendientes-e-historial) por módulo. Pendientes muestra siete días desde hoy, más atrasadas y actividades iniciadas. Conservar las páginas cargadas al actualizar los colores de urgencia.

## Diarias de lunes a sábado sin fecha de fin (1.65.0)

El backend mantiene la repetición diaria automáticamente, independiente de la casilla que repite otras frecuencias. Genera la semana actual y siguiente, conserva semanas guardadas y excluye domingos nuevos. No se generan fechas pasadas; los domingos históricos siguen visibles. Los días modificados son excepciones de esa semana. Para detener la continuidad se quita la fila del último plan, no se anula una sola ejecución.

Flutter no necesita nuevos campos ni endpoints: consulta las asignaciones concretas, conserva una tarjeta por `(modulo,id)` y muestra `hora_programada`. No calcula recurrencias ni descarta registros según el día de la semana. Dos horarios diarios equivalen a 12 ejecuciones en una semana completa; cada una tiene su estado, evidencia y revisión. Los filtros y la paginación pueden mostrar solo una parte de ellas. Ver [reglas y verificación](tareas_diarias_mobile.md#repetición-diaria-sin-fecha-de-fin-1650).

## Responsabilidades

| Panel administrativo | App del empleado |
| --- | --- |
| Catálogo de tareas: nombre, instrucciones, periodicidad, día del mes o fecha de referencia, prioridad, unidad y foto requerida | Consulta sus asignaciones e instrucciones |
| Planificador semanal por empleado, tarea, días y horarios; cada combinación día/hora crea su propio registro | Ve varias ejecuciones de una tarea el mismo día, cada una con su ID |
| Planificación de vacíos: fecha, disponibles por tipo y cantidades por operario/tipo; una asignación por casilla | Ejecuta cada tarjeta con su tipo fijo y registra cantidad real y reportes de origen/faltantes |
| CRUD de motivos de pausa compartidos | Selecciona motivo y escribe observación cuando se requiere |
| Seguimiento, productividad, aprobación, devolución de tareas y anulación con motivo | Inicia, pausa, reanuda, adjunta evidencia y finaliza |

No implementar altas, asignaciones, cambios de fecha/responsable, aprobación o anulación en Flutter. Catálogos y planificación se administran exclusivamente en web. La frecuencia pertenece al plan: Flutter recibe ocurrencias concretas con fecha; no genera tareas diarias ni semanales por su cuenta.

Periodicidades: diaria, semanal, quincenal, mensual, bimestral, trimestral, semestral y anual. Quincenal repite cada 15 días desde la referencia; si cae domingo, se traslada al lunes siguiente (lunes a sábado habilitados), manteniendo el ciclo original. Los intervalos largos repiten cada 2/3/6/12 meses; fechas inexistentes usan el último día del mes. El backend decide qué fecha corresponde: Flutter no debe sumar intervalos ni desplazar asignaciones localmente. Esta ampliación no cambia el contrato de ejecución.

## Pantallas y navegación

1. **Almacén / Mis tareas:** consumir la bandeja unificada. Mostrar módulo, ID, título, fecha y estado; destacar la actividad en curso aunque quede fuera de la página o del rango consultado.
2. **Detalle de tarea:** instrucciones, empleado, fecha, prioridad, lugar, cantidad/unidad si corresponde, requisito de foto, tiempos, pausas, observaciones, evidencia y motivo de devolución/anulación.
3. **Detalle de vacíos:** pallets y tipo asignados por supervisor, tiempos, pausas, cantidades reales y reportes de cada tarjeta. Son envases de litro retornable y **50 cajones por pallet**. No asumir cuántos envases contiene un cajón.
4. **Pausa:** elegir motivo de la API y pedir observación según `requiere_observacion`. Confirmar antes de ejecutar la pausa.
5. **Evidencia / reporte:** formulario y cámara/galería con las validaciones de cada módulo.
6. **Cierre:** cantidades reales/resultado y observación; reemplazar el estado local con la respuesta del servidor.

Usar identidad compuesta `(modulo,id)`, nunca empleado+fecha ni solamente ID en la bandeja unificada. Una tarea y una clasificación pueden tener el mismo número. Mantener el diseño y la paleta de la app Flutter existente.

## Horarios y varias ejecuciones del mismo día (1.61.0)

Una tarea puede asignarse a las 10:00, 15:00 y 18:00 del mismo día. Flutter recibirá tres IDs independientes; no debe crear esas ejecuciones por su cuenta ni compartir entre ellas el cronómetro, los adjuntos o el resultado. El supervisor establece los horarios en el panel y puede repartirlos entre empleados.

Los listados de tareas, sus detalles y la bandeja unificada incluyen `hora_programada` (`HH:MM`/null), `programada_at` (ISO con zona/null) y `atrasada` (boolean). Ejemplo abreviado a las 12:00:

```json
[
  {"id": 101, "modulo": "tareas", "titulo": "Limpieza de baños", "fecha": "2026-12-16", "hora_programada": "10:00", "programada_at": "2026-12-16T10:00:00-03:00", "estado": "pendiente", "atrasada": true},
  {"id": 102, "modulo": "tareas", "titulo": "Limpieza de baños", "fecha": "2026-12-16", "hora_programada": "15:00", "programada_at": "2026-12-16T15:00:00-03:00", "estado": "pendiente", "atrasada": false},
  {"id": 103, "modulo": "tareas", "titulo": "Limpieza de baños", "fecha": "2026-12-16", "hora_programada": "18:00", "programada_at": "2026-12-16T18:00:00-03:00", "estado": "pendiente", "atrasada": false}
]
```

Mostrar la hora programada junto al nombre/fecha y separada de los horarios reales. Sin hora, mostrar **Sin horario**. Sin vista, el orden del servidor es fecha descendente, horas ascendentes dentro de cada fecha y sin horario al final. Los totales cuentan ejecuciones. `atrasada` solo indica pendiente/devuelta cuya hora ya pasó; no es un estado ni una sanción automática.

El empleado inicia explícitamente; llegar a la hora no inicia el reloj. Se permite comenzar antes de la hora dentro del día asignado, manteniendo la exclusión de una sola actividad activa/pausada entre tareas y vacíos. No se agregan recordatorios automáticos por horario.

Una anulación o devolución aplica a una ejecución, no al conjunto del día. Cambiar un horario pendiente desde web anula el anterior y crea un nuevo ID; Flutter debe refrescar la bandeja y no trasladar archivos/reintentos al nuevo registro. Las fotos de la ejecución de las 10:00 no cumplen la evidencia exigida a las 15:00. Los registros históricos siguen vigentes con hora null.

La notificación `tarea_diaria` incorpora `hora_programada` como string (`""` si no tiene horario). Usar siempre `asignacion_id` para abrir el detalle. Vacíos no agrega horarios: sus ítems de bandeja unificada muestran hora y fecha programada null, atraso false.

## Endpoints

Todas las rutas requieren Bearer del empleado activo; los recursos de otro empleado o empresa devuelven 404. Las fotos también requieren autenticación.

| Método / ruta completa | Respuesta o acción |
| --- | --- |
| GET `/api/v1/mobile/tareas/bandeja` | Bandeja combinada: `items,total,page,per_page,activa,fecha_servidor` |
| GET `/api/v1/mobile/tareas/config` | Habilitación, motivos de pausa, límites y hora del servidor |
| GET `/api/v1/mobile/vacios/config` | Lo anterior, además tipos permitidos y cajones por pallet |
| GET `/api/v1/mobile/tareas/asignaciones` | Tareas paginadas; `activa_id` y `vacios_activa_id` |
| GET `/api/v1/mobile/vacios/asignaciones` | Clasificaciones paginadas; `activa_id` |
| GET `/api/v1/mobile/tareas/asignaciones/{id}` | Detalle completo de tarea |
| GET `/api/v1/mobile/vacios/asignaciones/{id}` | Detalle completo de clasificación |
| POST `/api/v1/mobile/tareas/asignaciones/{id}/{accion}` | `ver`, `iniciar`, `pausar`, `reanudar`, `evidencia`, `finalizar`, `no_realizar` |
| POST `/api/v1/mobile/vacios/asignaciones/{id}/{accion}` | `iniciar`, `pausar`, `reanudar`, `reportar`, `finalizar`; `cambiar_tipo` solo en modo tramos anterior |
| GET `/api/v1/mobile/tareas/fotos/{id}` | Imagen JPEG privada |
| GET `/api/v1/mobile/vacios/fotos/{id}` | Imagen JPEG privada |

`page` empieza en 1, tamaño fijo 30. Tareas y bandeja unificada aceptan `desde`/`hasta` (`YYYY-MM-DD`); el listado de vacíos no filtra por fechas. Sin el parámetro `vista`, la bandeja unificada usa por defecto hoy−30 a hoy+14, máximo 366 días de diferencia; devuelve `activa:{id,modulo}` o null, y cada ítem contiene `id,modulo,titulo,fecha,estado,revision,url`. La URL del ítem permite recuperar el detalle correcto.

`config.habilitado` significa que existen asignaciones actuales o históricas. Refrescar al entrar y al recibir una asignación; no interpretar una bandeja vacía en un rango como falta de habilitación.

## Estados y acciones

| Estado API | Texto sugerido | Acciones del empleado |
| --- | --- | --- |
| `pendiente` | Pendiente | Iniciar a partir de su fecha; en tareas también informar No realizada |
| `en_curso` | En curso | Pausar, evidencia/reporte, finalizar; en tareas también No realizada |
| `pausada` | En pausa | Reanudar, evidencia/reporte, finalizar; en tareas también No realizada |
| `finalizada` | Pendiente de revisión | Consulta; en vacíos todavía permite reportes hasta aprobación o anulación |
| `aprobada` | Aprobada | Solo consulta |
| `devuelta` | Devuelta para rehacer | Solo tareas: mostrar `revision_nota`, iniciar nuevo intento o informar No realizada |
| `cancelada` | Anulada | Solo consulta; mostrar motivo y congelar el cronómetro |

`ver` solo existe en tareas: registra la primera apertura y aumenta la revisión; no inicia el reloj. GET no modifica el trabajo. **Iniciar es una acción explícita**: abrir un detalle o tocar una notificación no debe iniciar automáticamente el cronómetro.

Solo puede existir una actividad en curso o pausada por empleado **entre ambos módulos**, incluso entre fechas distintas. Una pausa no libera esa exclusión. Finalizar, informar No realizada o anular desde web sí la libera. No hay cierre automático al cambiar de día.

## Tiempo, revisión y reintentos

El servidor registra todos los horarios. Fechas `YYYY-MM-DD`, timestamps ISO 8601 con zona `-03:00`, duraciones en segundos (`metricas.segundos_totales`, `segundos_pausa`, `segundos_efectivos`). Valores nulos son desconocidos/no calculables, no cero.

Para animar el reloj usar las métricas recibidas más tiempo monotónico local: en curso aumentan total y efectivo; en pausa aumentan total y pausas. En estados cerrados no aumentan. Cerrar la app o bloquear el teléfono no pausa. Refrescar al recuperar conexión/primer plano, después de cada acción y al recibir una notificación. Mientras esté visible una actividad, reconsultar periódicamente para detectar cambios administrativos aunque no llegue el push. No enviar tiempos del dispositivo.

Cada POST necesita `envio_id` UUID y `revision` del último detalle. Guardar UUID, cuerpo, formato y archivos originales hasta conocer el resultado. Reintento idéntico conserva todos ellos. Respuesta correcta: `{repetido:false,asignacion:{...}}`, o `repetido:true` sin duplicar. El detalle retornado siempre es el estado actual, incluso si otra persona lo anuló tras la acción original.

Ante 409 consultar detalle y actualizar la pantalla; no incrementar revisión a mano ni reenviar automáticamente con otro UUID. Una anulación concurrente debe dejar al empleado en una pantalla de solo consulta. Los comandos nuevos rechazados no modifican tiempos ni evidencias. No se admite registrar trabajo offline con horarios retroactivos.

## Campos particulares de tareas

Ejemplo abreviado de detalle en curso:

```json
{
  "id": 81,
  "empleado_id": 10,
  "empleado_nombre": "Pérez Juan",
  "tarea_nombre": "Reempaque de productos",
  "instrucciones": "Reempacar y adjuntar evidencia al finalizar.",
  "fecha": "2026-12-15",
  "lugar": "Depósito",
  "cantidad": 30,
  "cantidad_real": null,
  "unidad": "cajas",
  "foto_requerida": 1,
  "prioridad": "normal",
  "estado": "en_curso",
  "visto_at": "2026-12-15T08:00:00-03:00",
  "inicio": "2026-12-15T08:00:00-03:00",
  "fin": null,
  "intento": 1,
  "revision": 1,
  "resultado": null,
  "observacion_cierre": null,
  "revision_nota": null,
  "motivo_anulacion": null,
  "anulada_at": null,
  "anulada_por": null,
  "pausas": [],
  "evidencias": [],
  "metricas": {"segundos_totales": 600, "segundos_pausa": 0, "segundos_efectivos": 600},
  "fecha_servidor": "2026-12-15T08:10:00-03:00"
}
```

Las pausas incluyen `id,asignacion_id,intento,motivo_id,motivo_nombre,observacion,inicio,fin`. Las evidencias incluyen `id,asignacion_id,intento,observacion,creado_at,fotos:[{id,url}]`. La devolución aumenta `intento`, limpia el cierre actual y conserva tiempos acumulados, pausas y fotos anteriores. La foto requerida para completar debe corresponder al intento actual.

- `pausar`: `motivo_id` y `observacion` según configuración.
- `evidencia`: observación y/o fotos; al menos uno.
- `finalizar`: `resultado` = `completa` (predeterminado), `incompleta` o `no_realizada`; `cantidad_real` entero 0..1.000.000 cuando hay unidad y no es no_realizada; observación obligatoria si es incompleta/no realizada o difiere de la cantidad objetivo. Foto del intento actual obligatoria para completa cuando `foto_requerida=1`.
- `no_realizar`: observación obligatoria, permite cerrar incluso sin iniciar; no equivale a anulación administrativa y queda sujeto a revisión.

Ejemplo de cierre sin archivos, si ya adjuntó la evidencia requerida:

```json
{"envio_id":"8f0c1ad7-4e72-4f89-a8cd-8c513d2d388a","revision":3,"resultado":"completa","cantidad_real":30,"observacion":""}
```

## Campos particulares de vacíos

Desde 1.64.0 el supervisor planifica cantidades por tipo (propios, mixtos, competencia) y operario. Cada casilla positiva genera una asignación independiente con `modo_registro:por_tipo`, `tipo_fijado:true` y `tipo` definido incluso pendiente. Ejemplo 1+1+1 = tres tarjetas y tres relojes, no tres tramos de una tarjeta.

En `por_tipo`, Flutter inicia con UUID/revision sin pedir tipo, no muestra cambiar_tipo, y finaliza con pallets_completos/cajones_adicionales de esa asignación y observacion si difiere de lo asignado. No requiere desglose ni tramo_id para reportes; la evidencia se vincula automáticamente. No se pueden cambiar tipos desde mobile.

La bandeja unificada agrega `tipo_envases`, `modo_registro`, `pallets_asignados` y `tipo_fijado`; en listado/detalle de vacíos el campo se llama `tipo`. Identificar por `(modulo,id)`, sin agrupar por empleado, día, plan o tipo. Abrir no inicia. Se mantiene una actividad en curso o pausada por operario. Anular una tarjeta no modifica las otras.

Conservar el flujo anterior solo para asignaciones existentes `tramos`/`historico`. Ver [contrato vigente 1.64](vacios_mobile.md) y [compatibilidad](vacios_mobile_legacy_1_63.md). El backend y la DB están preparados; implementar Flutter por separado.

## Fotografías

Multipart con campos de texto y archivos repetidos bajo `fotos`; no base64. Hasta 5 fotos por envío, 5 MiB cada una, máximo 27 MiB total. JPG, PNG o WEBP de hasta 20 megapíxeles; convertir HEIC antes de enviar. El servidor normaliza orientación y tamaño y entrega JPEG privado. No fijar manualmente Content-Type sin el boundary del cliente HTTP.

Tareas admite fotos en `evidencia` y `finalizar`; vacíos solo en `reportar`. Una foto en otro comando se rechaza. Incluir Bearer al consultar las URLs de evidencia y no compartirlas como enlaces públicos. Un reporte fallido no deja fotos parciales.

## Anulación y notificaciones

La anulación administrativa registra `motivo_anulacion`, `anulada_at`, `anulada_por` y estado `cancelada`. Congela el reloj y cierra pausas; mantiene el fin original de tareas ya finalizadas y deja inicio/fin nulos si nunca comenzaron. Se conservan fotos, observaciones, cantidades y todos los intentos. Queda fuera del cumplimiento del empleado y no se reactiva; reasignar implica un registro nuevo. En tareas, la anulación individual no cancela otras ocurrencias futuras de la recurrencia.

| `data.tipo` | Acciones notificadas | Datos de navegación |
| --- | --- | --- |
| `tarea_diaria` | `asignada`, `actualizada`, `cancelada`, `aprobada`, `devuelta` | `asignacion_id`, `ruta:/tareas/{id}`, `accion` |
| `vacios_asignacion` | `cancelada` | `asignacion_id`, `ruta:/vacios/{id}`, `accion` |

No asumir que vacíos envía push de nuevas asignaciones: en esta versión ese tipo avisa anulaciones. Refrescar su bandeja al entrar. Las notificaciones se guardan en la bandeja persistente; push depende de la configuración existente. Los valores FCM en `data` son strings: convertir IDs. Reutilizar los acuses y lectura de notificaciones del contrato general. Nunca iniciar trabajo desde un aviso.

## Errores y aceptación

Errores `{"error":"mensaje"}`: 400 validación, 401 sesión inválida, 403 no habilitado, 404 inexistente/ajeno/acción desconocida, 409 revisión o estado, 413 límite de archivos. Ignorar campos adicionales desconocidos y representar estados desconocidos en modo consulta hasta actualizar la app.

Antes de publicar Flutter comprobar:

- Varias asignaciones del mismo empleado/día y coincidencia de IDs entre módulos sin sobrescritura.
- Tres horarios de la misma tarea en el día, orden correcto, evidencias y cierres independientes, indicador de atraso y compatibilidad con tareas sin horario.
- Inicio bloqueado para fechas futuras y para una segunda actividad mientras otra esté activa/pausada.
- Motivo obligatorio, observación condicional, recuperación del reloj al cerrar/reabrir la app.
- Faltantes con foto, observaciones opcionalmente fotografiadas y orígenes diferentes por reporte.
- Tareas completas con foto requerida, incompletas/no realizadas con explicación y devolución con nuevo intento.
- Reintentos de JSON y multipart sin duplicados; conflicto 409 y refresco.
- Anulación desde web durante ejecución o pausa: desaparecen controles, aparece motivo y no aumenta el tiempo.
- Estado anulado visible en historial, fotos preservadas, ausencia de acciones de anulación o asignación en mobile.
- Navegación desde ambas notificaciones y consultas de fotos privadas con sesión vigente.

Backend: migraciones `20261215_01`, `_02`, `_03`, `_04`, `20261216_01_tareas_periodicidad` y `20261216_02_tareas_horarios` aplicadas antes de habilitar la funcionalidad en Flutter; bootstrap las integra. El proceso scheduler debe estar activo para generar semanas recurrentes. No crear asignaciones duplicadas desde Flutter como alternativa al scheduler.


## Objetivos configurables y semáforo (1.63.0)

Leer `objetivo_general` desde `/vacios/config` y desde cada detalle. El de config corresponde al año actual; el del detalle al año de la fecha de asignación. No reemplazar uno por otro ni fijar 4,5 en Dart. Los valores se cargan en KPIs → Objetivos; Clasificación → Objetivos permite vincular el KPI y abrir su edición.

Cada tarjeta mantiene su ID independiente. Mostrar `kpi_productividad` del detalle/respuesta de acción: valor, objetivo, porcentaje, estado, escala_max y angulo. `sin_objetivo` y `sin_datos` se muestran grises con texto. No interpretar ausencia como cero. Refrescar al abrir tarjeta, volver a primer plano y completar una acción, porque el objetivo anual puede cambiar en administración. No hay push específico por cambio de objetivo. Ver [esquema y ejemplo](vacios_mobile.md#objetivo-anual-y-semáforo-mobile-1630).
