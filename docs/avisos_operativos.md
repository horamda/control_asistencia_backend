# Avisos de tareas diarias y clasificación de vacíos

## Comportamiento

| Evento | Tareas diarias | Clasificación de vacíos |
|---|---|---|
| Guardar plan | Un resumen por empleado con nuevas/modificadas | Un resumen por empleado al crear el plan, aunque tenga varios tipos |
| Guardar sin cambios de asignaciones | Sin aviso | No hay edición de plan en este módulo |
| Anular | Aviso individual | Aviso individual |
| Devolver | Aviso individual con motivo | No existe esta transición |
| Aprobar | Solo bandeja | Solo bandeja |
| Iniciar, pausar o finalizar | Sin push por la propia acción | Sin push por la propia acción |
| Recordatorio | Opcional, solo con horario | No tiene horario programado |

Los avisos se guardan dentro de la misma transacción que modifica el plan. Un error revierte ambos.
Los resúmenes usan una clave por módulo/plan/revisión/empleado; no se crean resúmenes vacíos.
Las anulaciones al quitar horarios siguen siendo individuales. Los planes automáticos usan el mismo flujo.

## Configuración

En **Comunicados → Configuración de avisos** (`/comunicados/configuracion`), por empresa, aparecen **Tareas diarias**, **Clasificación de vacíos** y
**Recordatorio de tareas con horario**. Las dos primeras están habilitadas por defecto: desactivarlas silencia
el push, pero conserva los avisos en la bandeja. Las aprobaciones nunca generan push.

Los recordatorios están **desactivados por defecto**. Al habilitarlos, la anticipación predeterminada es
10 minutos y admite de 1 a 120 minutos. Se respeta el horario de silencio existente de la empresa.
El silencio difiere avisos normales; un recordatorio que vencería antes del fin del silencio se omite.
La configuración vuelve a comprobarse al enviar (caché existente de hasta 60 segundos).

El scheduler ejecuta `tareas_programadas` cada minuto y luego procesa la cola. No es un reloj de precisión:
un recordatorio puede salir en el siguiente ciclo dentro de la ventana permitida. No se recuperan recordatorios
de horarios ya pasados tras una caída del proceso.

## Recordatorios y vencimiento

Solo se consideran empleados activos y asignaciones pendientes/devueltas con fecha y hora. Las tareas del mismo
empleado, empresa y hora se agrupan. Una clave única impide duplicar el recordatorio entre procesos o reintentos.
Antes del envío se vuelve a consultar el estado, el empleado, la empresa y el horario; se recalculan cantidad y
destino. Si todas se iniciaron, anularon o reprogramaron, se descarta el aviso. Si queda una, abre su detalle;
si quedan varias, abre la sección de tareas.

El recordatorio vence al llegar la hora programada. Los demás avisos operativos nuevos vencen después de 24 horas
en la cola push; su entrada en la bandeja se conserva. `push_envios.estado = descartado` y `error` explican
vencimientos, avisos silenciados o tareas que ya no corresponden. No se modifica la cola histórica al desplegar.

El envío incluye el TTL restante en Android y Web para limitar mensajes almacenados por Firebase cuando el
teléfono está desconectado. Una vez aceptado por Firebase no se puede retractar desde esta cola si la tarea
cambia posteriormente; la app consulta siempre su estado actual al abrirla.
Referencia: [vigencia de mensajes en Firebase](https://firebase.google.com/docs/cloud-messaging/customize-messages/setting-message-lifespan).

## Contrato y app

- Se conservan `tarea_diaria` y `vacios_asignacion`. Para resúmenes: `accion=resumen_plan`, `plan_id`, `cantidad`
  y `ruta=/tareas` o `/vacios`; no hay `asignacion_id` ni referencia individual.
- Nuevo tipo `tareas_recordatorio`, solo push, con `programada_at`, `vence_at` y ruta al módulo o asignación.
  Las marcas de vencimiento internas usan la hora local Argentina del backend.
- Los avisos individuales conservan `asignacion_id` y su ruta anterior.
- Flutter acepta las rutas de módulo, reconoce recordatorios y refresca la bandeja de trabajo cada minuto en
  primer plano, al volver a la app y al recibir push. El detalle mantiene su consulta cada 10 segundos.
  La actualización no depende de tener Firebase habilitado.

En el panel, **Aceptado por Firebase** significa que FCM recibió el envío, no confirma entrega al dispositivo.
**Recibido** y **Abierto** usan los acuses existentes de la app; la ausencia de acuse no demuestra que no llegó.

## Puesta en marcha

No requiere nuevas tablas ni migraciones: reutiliza `push_reglas`, `push_config`, `push_envios` y
`empleado_notificaciones`. Deben estar aplicadas sus migraciones existentes. Desplegar backend y reiniciar el
proceso `scripts/run_scheduler.py`; compilar/distribuir el frontend actualizado antes de habilitar recordatorios.
Las versiones anteriores pueden leer el texto del resumen, pero no abrir sus nuevas rutas de módulo.
Los nuevos avisos están implementados en código; los recordatorios no se activan en empresas automáticamente.

Validación con MariaDB aislado y transporte FCM simulado: agrupación, guardado sin cambios, aprobación silenciosa,
bandeja con push desactivado, concurrencia, cambios antes de enviar, aislamiento de empresa/empleado,
silencio y TTL. Flutter prueba las rutas y actualización en primer plano sin push.
