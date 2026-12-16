> Archivo de compatibilidad. Solo para asignaciones anteriores con modo_registro tramos o historico. Para nuevas asignaciones por tipo, usar [contrato vigente](vacios_mobile.md). Las instrucciones de planificación de este archivo ya no aplican a nuevas altas.

# Clasificación de envases vacíos — contrato FichaYA 1.63.0

## Alcance y despliegue

Backend y panel implementan tramos por tipo; Flutter se implementa por separado. Ejecutar `python scripts/migrate_20261216_03_vacios_tramos.py` después de migraciones previas de vacíos y anulaciones. Es repetible e incluida en bootstrap. Agrega `cv_tramos`, `cv_objetivos`, modo de registro, copia de objetivos y vínculos desde pausas/reportes. Incluir estas tablas y fotos en backups.

El supervisor asigna **solo pallets totales**, empleado y fecha. Puede haber varias asignaciones por empleado y día. Cada una tiene su propio ID, cronómetro, pausas, evidencias, cantidades, revisión y anulación. Flutter muestra **una tarjeta independiente por asignación**, nunca agrupa por empleado/fecha/tipo. En bandeja unificada la clave es `(modulo,id)`: tareas y vacíos pueden compartir ID numérico.

El operario selecciona tipo al iniciar y registra cambios durante el trabajo. Cada tramo procesa `propios`, `competencia` o `mixtos`. Mixtos identifica pallets con material mezclado: no volver a contar sus envases dentro de propios/competencia. Unidad fija: litro retornable, **50 cajones por pallet**. No se asume cantidad de envases por cajón.

Panel `/clasificacion-vacios/`: permisos `ver`, `crear` (planes/motivos), `editar` (objetivos, motivos, pausas y anulaciones), `aprobar` (producción/faltantes). Inicios, cambios de tipo y cierres nuevos corresponden al operario; el panel puede pausar/reanudar con auditoría del usuario administrativo. Se conserva el cierre administrativo anterior solo para históricas ya iniciadas con tipo conocido. Sin altas/asignaciones mobile, edición retroactiva de tramos ni cronometraje offline.

### Compatibilidad

**Actualizar el flujo Flutter antes de habilitarlo: las solicitudes de cierre/reporte cambian.**

- Todas las pendientes, incluidas anteriores a la migración, pasan a `modo_registro:"tramos"` al iniciar. No se puede optar por el flujo anterior.
- Ya iniciadas/finalizadas/aprobadas conservan `modo_registro:"historico"`, tipo, tiempos y cantidades. No se fabrican tramos ni objetivos históricos.
- En modo tramos, `asignacion.tipo` permanece null: leer `tramos[].tipo`. No interpretar ese null como falta de selección después de iniciar.
- Solo históricas activas usan cierre anterior: pallets_completos, cajones_adicionales, tipo_envases opcional si conocido y observacion cuando difiere de lo asignado. No admiten cambiar_tipo; reportes pueden omitir tramo_id.

## Convenciones

Base `/api/v1/mobile/vacios`. Bearer de empleado activo en todas las rutas, incluidas fotos. Solo recursos propios y de su empresa.

- Fechas `YYYY-MM-DD`; timestamps ISO 8601 con `-03:00`. Tiempo del servidor, no enviar horarios del teléfono.
- Errores `{"error":"mensaje"}`: 400 validación, 401 sesión, 403 permisos, 404 recurso ajeno/inexistente, 409 estado/revisión/envío, 413 tamaño.
- Mutaciones requieren `envio_id` UUID y `revision` del último detalle. Reintentar con mismo UUID, cuerpo, formato y archivos. UUID usado con otros datos: 409. Reintento idéntico: `repetido:true`, sin duplicados, con detalle **actual**.
- Ante 409, recargar y confirmar nueva acción con UUID nuevo. No reintentar automáticamente una acción distinta.
- Respuesta de acciones: `{"repetido":false,"asignacion":{...detalle completo...}}`. Ignorar campos desconocidos. Métricas null significan no calculables, no cero.

## Configuración y tarjetas

`GET /config` devuelve habilitado, `version_contrato:"1.63.0"`, `registro_por_tramos:true`, cajones_por_pallet=50, tipos, objetivos, motivos_pausa, max_fotos=5, max_foto_bytes=5242880, fecha_servidor y zona_horaria=America/Argentina/Buenos_Aires.

`objetivos`: tres `{tipo,id,pallets_hora}`, con id/pallets_hora nullable. Son los vigentes, no los de asignaciones ya iniciadas. `motivos_pausa`: `{id,nombre,requiere_observacion:0|1}`; refrescar, no fijarlos en código. habilitado indica si tiene alguna asignación actual o histórica.

`GET /asignaciones?page=1`: `{items:[...],total,page,per_page:30,activa_id,fecha_servidor}`. Orden fecha descendente, ID descendente. Items incluyen campos de asignación, fecha, sucursal, procedencia y modo_registro; sin tramos/desglose/objetivos/pausas/reportes/métricas. activa_id contempla todo el historial aunque esté fuera de la página.

Cada tarjeta muestra ID, fecha, pallets asignados y estado. Al abrir consultar `GET /asignaciones/{id}`. Abrir **no inicia** el reloj: confirmar Iniciar y primer tipo. Si otra actividad de tareas o vacíos está en curso/pausada, mostrar acceso a ella y bloquear segundo inicio. Pausar no libera la actividad. No iniciar fechas futuras; sí pendientes anteriores.

## Detalle por tramos

Conserva id, plan_id, empresa_id, empleado_id, empleado_nombre, fecha, sucursal_id, pallets_asignados, estado, revision, inicio, fin, cajones_reales, observacion_cierre, procedencia, tipo, pausas, reportes, metricas, fecha_servidor y campos de anulación.

| Campo nuevo | Contenido |
|---|---|
| modo_registro | tramos o historico |
| tramo_activo_id | ID abierto, incluso pausado; null si no hay |
| objetivos | Tres `{tipo,id,pallets_hora}` copiados al iniciar; `[]` antes de inicio o histórico |
| tramos | Por ID: `{id,tarea_id,tipo,inicio,fin,cajones_reales,observacion,metricas}` |
| desglose | Siempre tres entradas: propios, competencia, mixtos |
| pausas[].tramo_id | Tramo al que corresponde; null histórico |
| reportes[].tramo_id | Tramo al que corresponde; null histórico |

Métricas de tramo: segundos_totales, segundos_pausa, segundos_efectivos. Cajones de tramo abierto son null, no cero. Una anulación puede cerrar un tramo con cantidad null porque no se confirmó.

Cada entrada desglose contiene tipo, cajones_reales, pallets_reales, segundos_totales, segundos_pausa, segundos_efectivos, objetivo_pallets_hora, segundos_esperados, pallets_hora, rendimiento_pct, desvio_segundos, completo. Suma cantidades confirmadas; completo=false indica algún tramo sin cantidad. Tipos no usados: cantidad cero. En históricos solo se expone cantidad conocida del único tipo; otros tipos y tiempos por tipo son null, completo=false.

Métricas globales mantienen segundos_totales, segundos_pausa, segundos_efectivos, pallets_reales, cumplimiento_pct y pallets_hora; agregan segundos_esperados, rendimiento_pct y desvio_segundos. Antes de cerrar son provisionales. Sin objetivo para cualquier tipo usado, históricos o anulaciones: comparación global null. Sin tiempo efectivo positivo: velocidades/rendimiento null.

## Cronómetro y acciones

Estados: `pendiente → en_curso ⇄ pausada → finalizada → aprobada`; cancelada terminal. Sin cierre automático por cambio de día. Cerrar app no pausa: al volver refrescar detalle. Animar con reloj monotónico desde métricas del servidor; pausada aumenta total/pausa, no efectivo. No iniciar relojes al renderizar tarjetas.

### Iniciar

`POST /asignaciones/{id}/iniciar`, JSON:

```json
{"envio_id":"94869ccf-f126-41e8-9087-b533295bf967","revision":0,"tipo_envases":"propios"}
```

Tipo obligatorio elegido por operario, sin preselección desde plan. Crea primer tramo y copia objetivos de los tres tipos. Cambios administrativos posteriores no afectan esta asignación.

### Cambiar tipo o comenzar otro lote

`POST /asignaciones/{id}/cambiar_tipo`, JSON:

```json
{"envio_id":"94869ccf-f126-41e8-9087-b533295bf968","revision":1,"pallets_completos":5,"cajones_adicionales":0,"observacion_tramo":"","tipo_envases":"competencia"}
```

Cantidades son **solo del tramo que termina**. Tipo es **del próximo tramo**. Cierra/abre en mismo instante y transacción, sin tiempo perdido ni superpuesto. Solo en_curso; si pausada, reanudar primero. Puede repetir tipo para distinguir lotes. No permite cambiar retroactivamente un tipo ya medido. Sin producción, observacion_tramo obligatoria.

### Pausar / reanudar

`POST /asignaciones/{id}/pausar`: UUID, revision, motivo_id, observacion (hasta 2000 caracteres, obligatoria según motivo). Vincula pausa al tramo activo y preserva nombre del motivo. `POST /asignaciones/{id}/reanudar`: UUID y revision. Sin pausas superpuestas.

### Finalizar

`POST /asignaciones/{id}/finalizar`, **JSON**:

```json
{
  "envio_id":"20aa3d41-4331-4d88-b18d-043176360aee",
  "revision":3,
  "pallets_completos":3,
  "cajones_adicionales":0,
  "observacion_tramo":"",
  "desglose":{"propios":250,"competencia":200,"mixtos":150},
  "observacion":""
}
```

Ejemplo después de 5 propios + 4 competencia, cerrando 3 mixtos: total 12 pallets. pallets_completos/cajones_adicionales son **del último tramo**, no del total. Pallets entero 0..1000000; adicionales 0..49. desglose es objeto obligatorio con exactamente las tres claves y cantidades enteras en **cajones**, incluidos ceros. Flutter muestra pallets/cajones para confirmarlos y convierte a cajones al enviar. Debe coincidir con tramos anteriores más último; no sirve para corregir tramos. Total máximo 2000000000 cajones.

Servidor cierra último tramo/pausa, valida resumen y calcula total; un error revierte todo. observacion_tramo obligatoria si último tramo produjo cero; observacion obligatoria si total real difiere de asignados × 50 por exceso/defecto. Ambas hasta 2000 caracteres. Queda finalizada para aprobación. No enviar tipo_envases para cambiar tipo al cerrar. Faltantes no se descuentan automáticamente.

## Productividad administrativa

El KPI **Pallets/h general y por operario** utiliza el objetivo anual del KPI vinculado en **Clasificación de vacíos → Objetivos**. El valor se edita en **KPIs → Objetivos**, por empresa, sector y año. La migración `20261216_04_vacios_kpi` vincula el KPI existente si hay una única definición llamada CLASIFICACION DE VACIOS; no copia ni modifica sus objetivos. Si hay ambigüedad, se selecciona el KPI desde el panel. Debe estar activo, ser de promedio y tener condición `gte` con valor positivo. La tasa rige igual para todos los meses, sin dividir por 12. Una modificación anual actualiza la comparación de ese año; los objetivos por tipo conservan sus snapshots.

Semáforo: verde >=100% del objetivo, amarillo >=90% y <100%, rojo <90%; gris sin objetivo o sin tiempo efectivo. General = pallets aprobados totales / horas efectivas totales, sin promediar velocidades. Para períodos con varios años, el objetivo se pondera por horas efectivas aprobadas de cada año; si falta alguno utilizado no se evalúa.

Objetivos por empresa/tipo: listado con modal, versiones y desactivación. Sin valores supuestos. Se aplican al iniciar, también para asignaciones planificadas antes del cambio pero pendientes.

- Pallets/h = pallets / horas efectivas, sin pausas.
- Cantidad cumplida = reales aprobados / asignados de esas asignaciones aprobadas.
- Esperado = suma por tipo de pallets / objetivo pallets/h.
- Rendimiento = esperado / efectivo × 100; menos de 100% indica menor velocidad.
- Desvío = efectivo − esperado; positivo indica tiempo extra, sin atribuir automáticamente una causa.

Dashboard solo incluye aprobadas en productividad; anuladas fuera. Agrupa por operario con detalle de los tres tipos. Suma tiempos/cantidades, no promedia velocidades. Con objetivos distintos entre asignaciones muestra objetivo ponderado = pallets / horas esperadas. Históricos aportan al total general sin comparación por tipo inventada. Objetivo ausente: sin comparación. Filtros empresa/fechas de planificación hasta 366 días.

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

## Verificación Flutter

1. Mismo empleado/día: tarjetas, IDs y estados independientes. Anular una no cambia otra. Clave modulo/id en bandeja unificada.
2. Abrir no inicia. Iniciar requiere tipo; recuperar tarjeta/tramo al reabrir app.
3. 5 propios + 4 competencia + 3 mixtos = 12, con tiempos por tipo. Repetir tipo suma cantidades/tiempos.
4. Cambiar tipo pausado: 409. Cerrar pausado: pausa/tramo cerrados juntos.
5. Desglose incompleto/inconsistente: 400; tramo sigue abierto y revisión no cambia.
6. Reporte de tramo ajeno: 404. Faltante sin foto: 400; observación sin foto permitida.
7. UUID repetido no duplica; otra actividad pausada bloquea inicio; revisión vieja devuelve 409.
8. Objetivos ausentes/históricos: sin comparación, no 0% ni objetivos inventados.
9. Anulada: motivo visible, evidencias conservadas, ninguna acción nueva.

## 4. Faltantes, observaciones y fotografías

`POST /asignaciones/{id}/reportar`.

Permitido en en_curso, pausada o finalizada, hasta aprobación. No pausa automáticamente el reloj. Cada reporte incrementa `revision`, por lo que hay que actualizar el estado local con la respuesta.

Para fotos, usar `multipart/form-data` con campos de texto y repetir `fotos` por archivo. **No JSON base64.** No establecer manualmente Content-Type sin el boundary que genera el cliente HTTP.

| Campo | Regla |
|---|---|
| envio_id / revision | Obligatorios, mismas reglas de las demás acciones |
| tramo_id | Obligatorio en modo tramos: ID de un tramo de esta asignación, abierto o cerrado |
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
