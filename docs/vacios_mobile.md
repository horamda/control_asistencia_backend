# Clasificación de envases vacíos — contrato FichaYA 1.66.0

## Catálogo de envases (31/12/2026)

Ver [catálogo, anulaciones, edición de asignaciones y compatibilidad Flutter](vacios_catalogo.md). `tipos_catalogo` agrega todos los tipos activos; `tipos` conserva los códigos legacy activos para el flujo anterior por tramos.

## Avisos operativos (actualización 17/12/2026)

Ver [agrupación, recordatorios opcionales y contrato de notificaciones](avisos_operativos.md). Esta sección reemplaza el comportamiento de push descrito en versiones anteriores.

## Cambio de planificación

**El supervisor define ahora cantidad y tipo de envases desde el panel. Cada combinación de operario y tipo genera una asignación independiente.** Flutter ejecuta la asignación, sin elegir ni cambiar su tipo.

Ejemplo del mismo plan, fecha y operario:

| Asignación | Tipo | Pallets | Gestión |
|---|---|---:|---|
| 101 | propios | 1 | Cronómetro, pausas, evidencias, cierre y revisión propios |
| 102 | mixtos | 1 | Cronómetro, pausas, evidencias, cierre y revisión propios |
| 103 | competencia | 1 | Cronómetro, pausas, evidencias, cierre y revisión propios |

Son **tres tarjetas y tres IDs**, no tres tramos dentro de una tarjeta. Una cantidad de 5 pallets propios en una casilla crea una asignación de 5 pallets, no cinco asignaciones. Cada alta posterior en otro plan permite más asignaciones del mismo tipo/operario/día.

Panel: disponibilidad por tipo, distribución por operario y tipo, fecha y sucursal. El total es la suma de los tipos activos incluidos en el plan. Valida el saldo de cada tipo; no compensa exceso de propios con disponibles de competencia. Hasta 200 operarios y 600 asignaciones por plan. Ceros no generan registros. Valores enteros, 0..1000000 disponibles por tipo; asignaciones 1..1000000 pallets. El personal predeterminado sigue siendo Almacén / Operario interno.

## Despliegue y compatibilidad

Migración repetible `scripts/migrate_20261216_05_vacios_plan_tipo.py`, incluida en bootstrap, después de las anteriores. Agrega disponibilidad por tipo a cv_planes y permite una asignación por operario/tipo en cada plan. No modifica ni divide registros existentes; no inventa su planificación por tipo.

Antes de habilitar la nueva UX, actualizar Flutter para discriminar por `modo_registro`:

| modo_registro | Comportamiento |
|---|---|
| `por_tipo` | Todas las nuevas asignaciones: tipo fijo definido por supervisor; un reloj por ID; iniciar sin selección; cerrar cantidades de esa asignación |
| `tramos` | Asignaciones anteriores: conservan selección de primer tipo, cambiar_tipo y cierre con desglose de tres tipos |
| `historico` | Registros anteriores a tramos: conservan tipo único y cierre anterior |

Pendientes anteriores sin planificación por tipo conservan el flujo anterior y pasan a tramos al iniciar. El supervisor puede anularlas con motivo y crear un nuevo plan por tipo si corresponde. No se convierten ni duplican automáticamente.

El contrato anterior para los dos modos de compatibilidad está en [vacíos legacy 1.63](vacios_mobile_legacy_1_63.md). Este documento es la referencia vigente para nuevas asignaciones. **No usar el indicador global registro_por_tramos para elegir la UX: leer modo_registro de cada tarjeta.**

## Convenciones

Base `/api/v1/mobile/vacios`. Bearer de empleado activo en todas las rutas, incluidas fotos. Solo recursos propios y de su empresa. No hay endpoints mobile para planificar, repartir, cambiar tipos o anular.

- Litro retornable, 50 cajones por pallet. No asumir envases por cajón. Mixtos es un tipo asignado, no sumar sus envases otra vez a propios/competencia.
- Fechas YYYY-MM-DD; timestamps ISO 8601 con -03:00. Tiempo del servidor. No enviar horarios del teléfono ni eventos de cronómetro offline.
- Cada acción requiere envio_id UUID y revision del último detalle. Reintento idéntico conserva UUID, cuerpo, formato y archivos; no duplica nada, responde repetido=true con detalle actual. Mismo UUID y otros datos: 409.
- Errores `{error:"mensaje"}`: 400 validación, 401 sesión, 403 permisos, 404 ajeno/inexistente, 409 estado/revisión/tipo/envío, 413 tamaño. Ante 409 recargar y confirmar acción nueva con UUID nuevo.
- Respuesta de mutación `{repetido:false,asignacion:{...detalle completo...}}`. Campos desconocidos se ignoran. Métricas null no equivalen a cero.

## Configuración, listado y tarjetas

`GET /config` devuelve version_contrato=1.66.0, planificacion_por_tipo=true, registro_por_tramos=true (compatibilidad), habilitado, cajones_por_pallet=50, tipos, motivos_pausa, objetivos por tipo, objetivo_general anual, max_fotos=5, max_foto_bytes=5242880, fecha_servidor y zona_horaria=America/Argentina/Buenos_Aires. Habilitado indica alguna asignación actual o histórica. Motivos `{id,nombre,requiere_observacion:0|1}` se consultan desde servidor.

`GET /asignaciones?page=1`: `{items,total,page,per_page:30,activa_id,fecha_servidor}`. Orden fecha descendente/ID descendente. Cada item incluye id, plan_id, empleado_id, fecha, sucursal_id, pallets_asignados, estado, revision, tipo, modo_registro y **tipo_fijado**. En por_tipo, tipo_fijado=true y tipo es el código estable del catálogo, incluso pendiente; tipo_nombre contiene la etiqueta guardada.

`GET /api/v1/mobile/tareas/bandeja` conserva paginación, filtros y orden. Agrega tipo_envases, modo_registro, pallets_asignados y tipo_fijado a cada item. Para tareas generales: los tres primeros son null y tipo_fijado=false. Para vacíos por_tipo: datos de planificación y título incluyendo tipo. **En listado/detalle de vacíos el campo es tipo; en bandeja unificada es tipo_envases.** La clave de tarjeta es `(modulo,id)`.

Mostrar cada asignación por separado, incluso mismo empleado, fecha y plan. Cada tarjeta muestra fecha, tipo, cantidad, estado y su ID. No agrupar por plan, empleado/fecha ni tipo; no reutilizar un reloj entre tarjetas. Abrir tarjeta solo consulta, **no inicia**.

Solo una actividad en curso o pausada por operario, entre tareas y vacíos. Pausar no libera la actividad. La siguiente asignación se inicia después de finalizar o anular la activa. No permite iniciar fecha futura; sí una pendiente anterior. No hay cierre al cambiar de día.

## Detalle

`GET /asignaciones/{id}` conserva los campos anteriores e incluye:

- tipo_fijado=true, modo_registro=por_tipo y tipo definido por supervisor.
- tramos: se conserva por compatibilidad técnica, con **un solo tramo interno** al iniciar; Flutter no pide gestionar tramos en este modo. Antes de iniciar es [].
- tramo_activo_id: ID interno abierto o null. No necesario para reportar en por_tipo.
- desglose: tres entradas con tipo, cajones_reales, pallets_reales, tiempos, objetivo_pallets_hora, segundos_esperados, pallets_hora, rendimiento_pct, desvio_segundos y completo. Solo el tipo asignado puede tener producción/tiempos; otros son cero. Es salida del servidor, no formulario obligatorio de cierre.
- objetivos: objetivos por tipo congelados al iniciar; objetivo_general y kpi_productividad conservan el contrato 1.63, descrito más abajo.
- metricas: tiempos total/pausa/efectivo, pallets reales, cumplimiento de cantidad, pallets/h y comparación por tipo cuando existe objetivo. Pausas y reportes pertenecen exclusivamente a este ID.

Los resultados son provisionales antes del cierre. En una anulación puede quedar un tramo sin cantidad confirmada; no inventar producción cero. Cantidades confirmadas y evidencias se conservan.

## Acciones para por_tipo

Estados: pendiente → en_curso ⇄ pausada → finalizada → aprobada. Cancelada es terminal. Cerrar app no pausa: al regresar consultar activa_id/bandeja y detalle. Animar contadores desde tiempos del servidor y reloj monotónico; al pausar, solo crecen total y pausa.

### Iniciar

`POST /asignaciones/{id}/iniciar`, JSON:

```json
{"envio_id":"94869ccf-f126-41e8-9087-b533295bf967","revision":0}
```

No pedir tipo. El servidor utiliza el planificado y crea su reloj. Si se envía tipo_envases por compatibilidad, debe coincidir; otro valor devuelve 409. `cambiar_tipo` devuelve 409 en por_tipo, incluso si se intenta repetir el mismo tipo. Para otro tipo hay otra asignación.

### Pausar / reanudar

`POST /asignaciones/{id}/pausar`: envio_id, revision, motivo_id y observacion (hasta 2000 caracteres, obligatoria según motivo). Reanudar: `POST /asignaciones/{id}/reanudar` con envio_id/revision. Sin pausas superpuestas. Motivo queda preservado aunque se renombre después.

### Finalizar

`POST /asignaciones/{id}/finalizar`, JSON:

```json
{"envio_id":"20aa3d41-4331-4d88-b18d-043176360aee","revision":1,"pallets_completos":1,"cajones_adicionales":0,"observacion":""}
```

Cantidad real **de esta asignación**, en su tipo fijo. Pallets entero 0..1000000; adicionales entero 0..49. Explicación obligatoria si real difiere de asignados ×50, por exceso o defecto. Cero producción requiere explicación; observacion se reutiliza como explicación del tramo interno. Hasta 2000 caracteres. Faltantes no se descuentan automáticamente de la producción.

No pedir desglose de tres tipos ni selección de tipo. Si un cliente envía desglose, debe coincidir exactamente con esta asignación: cantidad solo en el tipo planificado, otros cero; discrepancia devuelve 400 y revierte todo. tipo_envases distinto del planificado devuelve 409. Puede finalizar pausada: servidor cierra pausa/reloj juntos. Queda finalizada para revisión administrativa.

## Dashboard administrativo

- General y por operario: pallets aprobados / horas efectivas aprobadas, semáforo con objetivo anual vinculado a KPIs.
- General por tipo y por operario/tipo: cantidades, tiempos, pausas y pallets/h sumados en cada categoría. No promediar velocidades ni asignar todo el trabajo a un tipo incorrecto.
- Asignados por tipo: nuevas asignaciones por_tipo, excluyendo anuladas. Cumplimiento de cantidad por tipo compara reales de nuevas asignaciones aprobadas contra sus pallets asignados aprobados.
- Tramos anteriores aportan producción y tiempo medidos por tipo, pero su cantidad planificada no se reparte artificialmente. Históricos sin tiempos por tipo solo aportan al total general; se identifican como tales.
- Objetivos por tipo congelados siguen disponibles para rendimiento/desvío de cada categoría. Sin objetivo configurado, la tasa real se muestra pero la comparación queda sin objetivo.
- Saldos del plan: disponibles − asignados no anulados **por tipo**. Anular propios libera propios, no altera mixtos/competencia ni sus tarjetas.

## Pruebas de aceptación Flutter

1. Plan de 1 propio + 1 mixto + 1 competencia al mismo operario: tres tarjetas/IDs, tipos visibles desde pendiente.
2. Iniciar sin tipo; intentar cambiarlo: 409. Otra tarjeta activa/pausada bloquea segundo inicio.
3. Finalizar propia sin desglose; su pausa, cantidad y evidencia no aparecen en otras tarjetas.
4. Finalizar parcial/cero sin explicación: 400; con explicación: válido. Tipo se conserva al cerrar.
5. Reportar faltante con foto sin tramo_id: válido; servidor lo vincula a esa asignación. Reporte con tramo ajeno: 404.
6. Anular una tarjeta conserva las otras pendientes. No libera ni cierra sus relojes/evidencias.
7. Mantener interfaz anterior solo para modos tramos/historico; nunca deducir el modo de plan_id o de la fecha.
8. Refrescar objetivo anual y semáforo del servidor; nunca fijar 4,5 en Dart.

## Objetivo anual y semáforo mobile (1.63.0)

Campos aditivos, sin cambios en solicitudes de acciones. Requiere migración `20261216_04_vacios_kpi`, incluida en bootstrap.

`GET /config` agrega `objetivo_general` del año actual. `GET /asignaciones/{id}` y el detalle de las respuestas de acciones agregan `objetivo_general` del año de **fecha de planificación** y `kpi_productividad`. El listado/bandeja no incluye estos objetos: consultar el detalle de cada tarjeta. No usar config actual para evaluar asignaciones de años anteriores.

Ejemplo de campos nuevos de una asignación finalizada con 9 pallets en 2 horas efectivas:

```json
{
  "objetivo_general": {
    "empresa_id": 1,
    "kpi_id": 14,
    "nombre": "CLASIFICACION DE VACIOS",
    "sector_id": 2,
    "revision": 0,
    "activo": 1,
    "tipo_acumulacion": "promedio",
    "objetivos": [{"anio": 2026, "pallets_hora": 4.5}]
  },
  "kpi_productividad": {
    "valor": 4.5,
    "objetivo": 4.5,
    "amarillo_desde": 4.05,
    "escala_max": 6.75,
    "porcentaje": 100.0,
    "estado": "verde",
    "angulo": 120.0
  }
}
```

- `revision` de objetivo_general versiona el vínculo al KPI, **no** sus valores anuales. No usarla como caché de objetivos. Refrescar al entrar/volver a primer plano y tras acciones; no hay push específico por cambio de objetivo.
- `kpi_id`, nombre y sector_id son null cuando no hay vínculo. Objetivos siempre contiene el año solicitado; pallets_hora null cuando no existe objetivo válido (ausente, inactivo, no promedio, unidad distinta de pallets/h, condición distinta de gte o valor no positivo).
- `estado`: verde, amarillo, rojo, sin_datos o sin_objetivo. Últimos dos se muestran grises y con texto. No fijar 4,5 ni recalcular el color sobre valores redondeados.
- `valor`: pallets/h de la asignación; `objetivo`: tasa anual configurada; `porcentaje`: valor/objetivo ×100; `angulo`: 0..180 para aguja con máximo de escala al 150% del objetivo. El valor no se recorta al superar la escala. Los números son JSON numéricos o null.
- Pendiente, en curso, pausada o cancelada: valor/porcentaje/ángulo null; estado sin_datos si existe objetivo, sin_objetivo en otro caso. Mantener los cronómetros en metricas; no mostrar rendimiento cero durante el trabajo.
- Finalizada o aprobada: calcula con la cantidad total y tiempo efectivo. Sin tiempo positivo: sin_datos. Si falta objetivo, puede mostrar valor real pero objetivo, porcentaje, escala y ángulo son null y estado sin_objetivo.
- Finalizada sigue pendiente de revisión: su tarjeta muestra el resultado provisional, pero no aporta al dashboard administrativo hasta aprobarse. Una anualidad puede cambiar después del cierre y actualizar este indicador; esto no modifica cantidades/tiempos ni objetivos_snapshot por tipo.

Verificar en Flutter cambio de 4,5 a 5 desde KPIs, año sin objetivo, registro de otro año, ausencia de tiempo y anulación. La consulta a una asignación de otro empleado sigue devolviendo 404.


## Faltantes, observaciones y fotografías

`POST /asignaciones/{id}/reportar`.

Permitido en en_curso, pausada o finalizada, hasta aprobación. No pausa automáticamente el reloj. Cada reporte incrementa `revision`, por lo que hay que actualizar el estado local con la respuesta.

Para fotos, usar `multipart/form-data` con campos de texto y repetir `fotos` por archivo. **No JSON base64.** No establecer manualmente Content-Type sin el boundary que genera el cliente HTTP.

| Campo | Regla |
|---|---|
| envio_id / revision | Obligatorios, mismas reglas de las demás acciones |
| tramo_id | En por_tipo se omite: el servidor lo vincula a la asignación. Si se envía debe pertenecer a ella. Obligatorio solo en modo tramos anterior |
| tipo | `faltante` u `observacion` |
| descripcion | Obligatoria, máximo 2.000 caracteres |
| cantidad | Entero positivo, obligatorio para faltante |
| unidad | `envases` o `cajones`, obligatoria para faltante |
| camion | Texto opcional, máximo 120 caracteres |
| cliente | Texto opcional, máximo 200 caracteres |
| referencia | Viaje/remito/pallet, texto opcional, máximo 120 caracteres |
| fotos | 1..5 para faltante; 0..5 para observación |

El operario identifica camión y/o cliente durante el trabajo, y detalla en `referencia` el viaje, remito o pallet donde detectó el faltante. Puede crear varios reportes con orígenes diferentes dentro de una misma asignación. Se permite procedencia desconocida: mostrar “Sin identificar”; no atribuir automáticamente responsabilidad al camión o cliente. El campo `procedencia` de la asignación se conserva por compatibilidad histórica, pero los planes nuevos lo dejan vacío y Flutter no debe tomarlo como origen del reporte. Esta versión usa referencias textuales, sin integración con catálogos de clientes/camiones.

Ejemplo de campos multipart: `envio_id=<uuid>`, `revision=4`, `tramo_id=123`, `tipo=faltante`, `descripcion=Se encontraron cajones incompletos`, `cantidad=20`, `unidad=envases`, `camion=12`, `cliente=Cliente A`, `referencia=Viaje 550 / pallet 3`, `fotos=<archivo>`.

Observaciones sin fotos también aceptan JSON con `envio_id`, `revision`, `tramo_id`, `tipo:observacion`, `descripcion` y procedencia opcional.

Límites: 5 MiB por archivo, JPG/PNG/WEBP, 20 megapíxeles. Las imágenes se validan, normalizan a JPEG de hasta 1.800 px y se eliminan metadatos EXIF. Límite total del request: 27 MiB. Configurar proxy con capacidad equivalente.

El reporte y todas sus fotos se guardan en una única transacción. No existe un faltante enviado correctamente sin evidencia: esperar respuesta del servidor antes de mostrar éxito. Si falla la red, conservar archivos y UUID para reintentar; esta versión no admite registrar eventos de cronómetro offline ni retroactivos.

Cada reporte del detalle incluye: `id`, `tarea_id`, `tramo_id`, `tipo`, `descripcion`, `cantidad`, `unidad`, `camion`, `cliente`, `referencia`, `estado`, `resolucion`, `creado_at` y `fotos:[{id,url}]`.
Los faltantes comienzan `pendiente`; administración puede dejarlos `confirmado` o `descartado`, con resolución. Las observaciones permanecen como registro informativo y no requieren resolución.

`GET /fotos/{id}` devuelve JPEG privado. Cargar la URL con Bearer, también en Flutter web (descargar bytes mediante cliente autenticado y mostrar esos bytes). No usar un `<img>` público ni pasar el token en la URL. Sin caché pública.


## Anulación administrativa (contrato 1.59.0)

El estado `cancelada` es terminal y se muestra como **Anulada**. Solo el panel puede anular una asignación pendiente, en curso, pausada o finalizada sin aprobar, con motivo obligatorio. Las aprobadas no se pueden anular.

Detalle y listado incluyen `motivo_anulacion`, `anulada_at` (ISO con zona) y `anulada_por` (usuario administrativo). Se cierra cualquier pausa abierta y el cronómetro activo; si ya había finalizado, se conserva `fin`. Si no comenzó, inicio/fin permanecen nulos. Fotos, cantidades, reportes y faltantes se conservan. La resolución administrativa de faltantes sigue disponible, pero el operario no puede ejecutar ni agregar reportes a una asignación anulada.

La anulación libera la actividad del empleado, excluye la asignación de productividad/cumplimiento y del total asignado del plan. Los pallets vuelven al saldo sin asignar del mismo plan. No existe reactivación: una nueva asignación debe tener otro ID. Flutter debe deshabilitar las acciones, mostrar el motivo y refrescar al recibir 409 o una notificación `vacios_asignacion` con `accion:cancelada`, `asignacion_id` y `ruta:/vacios/{id}`. La bandeja unificada también devuelve `cancelada`.

Requiere migración `scripts/migrate_20261215_04_anular_asignaciones.py`, incluida en bootstrap.

En modo tramos, anular cierra también el tramo abierto sin inventar su cantidad. Se conservan los tramos cerrados y las cantidades ya confirmadas. No se calculan rendimientos de anuladas.

### Cantidades y unidades

Las asignaciones incorporan `unidad_asignacion` (`pallets` / `cajones`), `cantidad_asignada` en esa unidad y `cajones_asignados`. `pallets_asignados` conserva su significado y ahora puede ser decimal: no truncarlo a entero. `metricas.cajones_hora`, `kpi_productividad.cajones_hora` y `objetivo_cajones_hora` son alternativas a los campos existentes. Config incluye `unidades_carga` y `unidades_kpi`.

Para finalizar en cajones: `{revision, envio_id, cantidad: 75, unidad_carga: "cajones", observacion: "..."}`. En pallets, `cantidad: 1.5, unidad_carga: "pallets"` representa los mismos 75 cajones. No combinar estos campos con `pallets_completos/cajones_adicionales`. La cantidad debe equivaler a cajones enteros; se mantienen validaciones de discrepancias, revisión, estado, permisos y desglose de tramos.
