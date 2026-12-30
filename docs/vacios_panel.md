# Clasificación de vacíos: asignación, aprobación y KPI

El panel abre en el día de hoy. Desde/Hasta filtran por fecha del plan y permiten
consultar otros períodos. El botón Hoy vuelve al día actual.

## Asignar pallets

1. Elegir fecha, sucursal y pallets disponibles por tipo.
2. Cargar cantidades manualmente o seleccionar operarios y usar Repartir saldo.
3. Revisar el resumen y confirmar la creación.

Repartir saldo agrega únicamente cantidades que todavía no están asignadas.
Conserva lo cargado, incluso en los operarios no seleccionados, y permite repartir
un solo tipo o todos. La selección sirve para repartir: se guardan todas las
cantidades positivas del personal mostrado. Los operarios se ordenan por apellido
y nombre. Cada tipo asignado genera su propia tarea.

## Aprobar

La bandeja Listas para aprobar muestra tareas finalizadas del período con sus
cantidades, minutos efectivos y observación de cierre. Las diferencias respecto
de lo asignado se destacan. El detalle conserva los faltantes, evidencias e historial.

Seleccionar una o varias tareas y aprobar. El máximo por envío es 100.
Se exige permiso de aprobación, sesión, CSRF y revisión vigente de cada tarea.
El lote se guarda en una sola transacción, con bloqueo por tarea y auditoría
individual. Si una cambió o no pertenece a la empresa, no se aprueba ninguna.
La aprobación individual del detalle usa la misma operación. Los faltantes se
resuelven por separado, como antes.

## Anular registros erróneos

Desde el detalle, Anular asignación permite excluir un registro sin borrarlo.
El motivo es obligatorio. Se conservan cantidades, tiempos, evidencias, usuario,
fecha de anulación e historial. Si estaba en curso, se detiene el cronómetro.
También se pueden anular tareas aprobadas: se requieren permisos de edición
y aprobación. La autorización se comprueba con la tarea bloqueada, evitando
que una aprobación simultánea eluda el permiso.

Una tarea anulada no suma asignados, realizados, pendientes, aprobados, horas
ni KPI. Queda visible en seguimiento como Anulada y no puede reactivarse o
aprobarse. Anular un tipo no afecta las otras asignaciones del mismo operario.

## Totales y fórmula

- Asignados: pallets encargados en tareas no anuladas, cualquiera sea su estado.
- Realizados: producción registrada al finalizar, aprobada o pendiente.
- Por aprobar: producción de tareas finalizadas todavía sin aprobar.
- Aprobados: producción real validada, incluidos los cajones parciales.
- KPI: pallets aprobados totales / horas efectivas de esas mismas tareas.

Un pallet equivale a 50 cajones. El tiempo efectivo descuenta las pausas.
No se promedian velocidades individuales, no se usan pallets asignados como
producción y no se agregan tiempos de tareas sin aprobar al denominador.
Sin tiempo efectivo aprobado se muestra un guion, no una velocidad inventada.
Sin meta vinculada se muestra igualmente el KPI, sin semáforo de cumplimiento.

Las cantidades y tiempos históricos se conservan. Un registro con mucha producción
y poco tiempo eleva la velocidad del período: revisar su detalle y la fecha del plan
antes de interpretarlo. El cambio no corrige ni modifica registros reales.

No requiere migración de base ni cambios en el contrato de la app móvil.
