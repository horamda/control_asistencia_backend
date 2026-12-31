# Catálogo y gestión de clasificación

En el Portal de Depósito, Clasificación de vacíos → Tipos de envase permite crear, consultar, editar, anular y reactivar tipos por empresa. La baja es lógica: nunca se borran tipos, tareas ni producción histórica. Nombre y descripción se editan; el código interno permanece estable. Toda modificación requiere permisos, revisión vigente y deja auditoría. Anular/reactivar exige motivo.

La planificación consulta tipos activos y vuelve a validarlos dentro de la transacción, usando el mismo bloqueo de empresa que la anulación. Un formulario abierto antes de anular un tipo no puede crear asignaciones con ese tipo. Las tareas ya asignadas pueden terminar normalmente: anular un tipo no anula trabajo existente. El nombre de cada tarea por tipo se conserva en `tipo_nombre`; renombrar el catálogo no cambia ese historial.

Las asignaciones nuevas siguen creándose desde Planificar. El detalle permite modificar operario, tipo y pallets mientras la tarea por tipo esté pendiente y no tenga inicio. El operario debe pertenecer a la empresa y sucursal del plan. Se valida disponibilidad por tipo, duplicados, revisión y estado. La corrección exige motivo, registra antes/después y avisa a los operarios afectados. Las tareas iniciadas se consultan, operan o anulan según los permisos existentes; no se sobreescriben sus tiempos o cantidades reales.

El dashboard filtra por fechas, sucursal, operario, tipo (incluidos anulados), estado y nombre/ID. Los indicadores se calculan con el mismo conjunto filtrado, antes de paginar la lista (50 asignaciones por página). KPI = pallets aprobados / horas efectivas aprobadas; anulaciones no suman. Los saldos son de los planes completos del período/sucursal/tipo, no del subconjunto de operarios o estados: la pantalla lo indica.

## Esquema y despliegue

`scripts/migrate_20261231_01_vacios_catalogo.py`, incorporado al bootstrap del backend:

- Crea `cv_tipos`, `cv_tipos_eventos` y `cv_plan_tipos`.
- Conserva los códigos propios/competencia/mixtos y los carga por empresa.
- Amplía los campos `tipo` de ENUM a VARCHAR(64) sin cambiar sus valores.
- Copia los saldos históricos con disponibilidad conocida a la nueva tabla; no inventa saldos para planes antiguos sin desglose.
- Conserva las columnas antiguas para la transición. Las nuevas escrituras usan la tabla por tipo y mantienen las columnas de los tres tipos originales.

Aplicar la migración antes de desplegar el portal y el backend nuevos. El portal independiente no ejecuta migraciones. No volver a una versión que desconozca tipos dinámicos después de crearlos.

## Flutter y API

El contrato 1.65.0 agrega `tipos_catalogo: [{codigo,nombre}]` con todos los tipos activos. `tipo` es un código estable, ya no un enum de tres valores; `tipo_nombre` es la etiqueta guardada en la asignación. La bandeja unificada utiliza esa etiqueta en el título.

Para no romper el desglose fijo de las versiones Flutter anteriores, `tipos` conserva los tres códigos históricos que sigan activos para los flujos legacy por tramos. Los tipos nuevos se asignan mediante `modo_registro=por_tipo`: el operario inicia/cierra sin elegir tipo ni enviar desglose, como en el contrato anterior. No requiere reinstalar la app para ejecutar esas asignaciones; las versiones antiguas pueden mostrar el código en el detalle si todavía no usan `tipo_nombre`.

Se mantiene la conversión de 50 cajones por pallet. El catálogo no cambia esa unidad de medida.

## Pruebas

Usar `VACIOS_TEST_DB_PORT` con MariaDB local aislado. Las pruebas crean bases temporales, nunca producción. Cubren alta/edición/anulación/reactivación, permisos, CSRF, aislamiento por empresa, formularios desactualizados, saldos, estados, registro de producción con tipos nuevos, KPI y conservación de registros anteriores.
