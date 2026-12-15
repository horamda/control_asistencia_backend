# Clasificación de envases vacíos — contrato FichaYA 1.59.0

## Despliegue y alcance

Backend: ejecutar `python scripts/migrate_20261215_01_clasificacion_vacios.py` antes de publicar.
Para actualizar instalaciones existentes, ejecutar además `python scripts/migrate_20261215_02_vacios_tipo_operario.py`: agrega el tipo a la asignación y permite planes sin tipo. Conserva el tipo histórico de tareas ya iniciadas; las pendientes quedan sin tipo. Es repetible.
Es aditiva y repetible; crea tablas `cv_*` y cuatro motivos por empresa existente. Incluir estas tablas (también fotos) en backups. Empresas nuevas: crear motivos desde administración o repetir la migración.

Panel: `/clasificacion-vacios/`. Permisos del módulo `clasificacion_vacios`: `ver`, `crear` (planes/motivos), `editar` (motivos y operación del trabajo desde el panel), `aprobar` (producción/faltantes). Admin y supervisores sin una matriz explícita tienen acceso por defecto. Para usuarios con permisos explícitos, habilitar el módulo desde Usuarios.

El supervisor crea planes por fecha/sucursal, indica pallets totales disponibles y reparte entre empleados activos de esa sucursal. Por defecto, la pantalla muestra al personal de Almacén con puesto Operario interno. La planificación no define tipo de envases, camión, cliente ni faltantes. El operario informa el tipo en su asignación y el origen/faltantes/fotos/observaciones en sus reportes desde Flutter. La cantidad no distribuida se muestra como saldo; en esta versión los planes/asignaciones creados no se editan ni reasignan. Sin carga manual de horarios, corrección de tiempos, exportación ni funcionamiento sin conexión en esta versión.

Flutter debe agregar el acceso **Clasificar vacíos**. Esta entrega implementa backend y panel; no modifica Flutter. La app realiza las acciones con la identidad del empleado autenticado, nunca carga trabajo por otra persona. El panel permite planificar, iniciar, pausar, reanudar, finalizar y revisar; no permite crear reportes ni cargar sus evidencias. Los reportes de faltantes, fotos, observaciones y procedencia se cargan exclusivamente desde la app. La operación administrativa del tiempo actúa sobre el empleado asignado y registra por separado el usuario del panel en auditoría. Las aclaraciones del cierre o de una pausa no son reportes de evidencia.

Unidad fija: litro retornable, **50 cajones por pallet**. No se asume cantidad de envases por cajón. El tipo pertenece a cada asignación: dos operarios del mismo plan pueden informar tipos diferentes. Si una asignación mezcla propios y competencia, informar `mixtos`; su tiempo no se reparte entre tipos en esta versión.

**Las asignaciones se crean exclusivamente desde el panel administrativo.** Mobile solo consulta y ejecuta el trabajo asignado; no existe un endpoint mobile para crear planes, repartir pallets o asignar personas.

La fecha del trabajo puede ser hoy o una fecha futura (por ejemplo, planificación del día siguiente). El mismo operario puede tener varias asignaciones el mismo día, provenientes de distintos planes/repartos. Cada alta genera un `id` independiente, con sus pallets, tipo informado, cronómetro, pausas, reportes y revisión. Flutter debe identificar y mostrar cada registro por `id`, sin agrupar ni sobrescribir por empleado/fecha. Se ejecutan de a una: no se permite iniciar otra mientras haya una activa o pausada. No se inicia una asignación antes de su fecha de trabajo.

## Convenciones

Base: `/api/v1/mobile/vacios`. Todas las rutas requieren `Authorization: Bearer <token>` de empleado activo, incluidas imágenes. Acceso limitado a asignaciones propias y misma empresa.

- Respuestas de fecha: `YYYY-MM-DD`; timestamps ISO 8601 con `-03:00`.
- Tiempo autoritativo: servidor. Nunca enviar hora del teléfono para iniciar/finalizar/pausar.
- Errores: `{"error":"mensaje para mostrar"}`. 400 datos inválidos, 401 sesión inválida, 403 empleado no habilitado, 404 recurso ajeno/inexistente, 409 estado/revisión/envío en conflicto, 413 tamaño excesivo.
- Las mutaciones usan `envio_id` UUID y `revision` del último detalle. Conservar UUID, cuerpo y archivos originales al reintentar exactamente la misma operación. Reutilizarlo con otro contenido devuelve 409. Un reintento idéntico no duplica eventos, reportes ni fotos; devuelve `repetido:true` y el detalle **actual**, que puede haber avanzado.
- Ante 409, consultar el detalle y pedir que el usuario confirme la nueva acción con un UUID nuevo. No reintentar automáticamente una acción diferente.
- JSON y multipart tienen tipos diferentes: un reintento debe conservar también el formato original.

## 1. Configuración

`GET /config`

```json
{
  "habilitado": true,
  "cajones_por_pallet": 50,
  "tipos": ["propios", "competencia", "mixtos"],
  "motivos_pausa": [
    {"id": 1, "nombre": "Desayuno", "requiere_observacion": 0},
    {"id": 4, "nombre": "Otros", "requiere_observacion": 1}
  ],
  "max_fotos": 5,
  "max_foto_bytes": 5242880,
  "fecha_servidor": "2026-12-15T08:00:00-03:00",
  "zona_horaria": "America/Argentina/Buenos_Aires"
}
```

`habilitado` indica si tiene alguna asignación, actual o histórica. Mostrar acceso si es true. Refrescar configuración al entrar y al recuperar la sesión; no fijar los motivos en código. Desayuno, Hidratación, Atención de puerta y Otros son los valores iniciales; administración puede cambiarlos. `requiere_observacion` llega como entero 0/1.

## 2. Bandeja y recuperación

`GET /asignaciones?page=1`

Respuesta: `{items:[...], total:12, page:1, per_page:30, activa_id:42, fecha_servidor:"..."}`.
`activa_id` es null si no hay una tarea en curso o pausada; considera todo el historial, aunque no esté en la página actual. Orden: fecha descendente, ID descendente. La bandeja devuelve los campos de tarea y plan del ejemplo de detalle, sin `pausas`, `reportes` ni `metricas`.

`GET /asignaciones/{id}`

```json
{
  "id": 42,
  "plan_id": 7,
  "empresa_id": 1,
  "empleado_id": 10,
  "empleado_nombre": "Pérez Juan",
  "pallets_asignados": 10,
  "estado": "pausada",
  "inicio": "2026-12-15T08:00:00-03:00",
  "fin": null,
  "cajones_reales": null,
  "observacion_cierre": null,
  "revision": 2,
  "fecha": "2026-12-15",
  "tipo": "propios",
  "sucursal_id": 1,
  "procedencia": "",
  "pausas": [
    {"id": 9, "tarea_id": 42, "motivo_id": 1, "motivo_nombre": "Desayuno", "observacion": "", "inicio": "2026-12-15T08:30:00-03:00", "fin": null}
  ],
  "reportes": [],
  "metricas": {
    "segundos_totales": 2400,
    "segundos_pausa": 600,
    "segundos_efectivos": 1800,
    "pallets_reales": null,
    "cumplimiento_pct": null,
    "pallets_hora": null
  },
  "fecha_servidor": "2026-12-15T08:40:00-03:00"
}
```

Campos adicionales pueden incorporarse; ignorar los desconocidos. Valores de productividad null significan aún no calculables, no cero.
El campo `tipo` es null en asignaciones nuevas hasta que el operario lo informa. Mostrar “Tipo pendiente de informar”, nunca sustituir null por propios. El ejemplo anterior corresponde a una tarea ya iniciada.

## 3. Máquina de estados y cronómetro

`pendiente → en_curso ⇄ pausada → finalizada → aprobada`

Puede finalizar desde en_curso o pausada; al finalizar pausada el servidor cierra esa pausa en el mismo instante. Solo una tarea activa por empleado, incluso entre días distintos. No se permite iniciar una tarea futura; una pendiente de fecha anterior sí puede iniciarse. No hay cierre automático al cambiar de día.

Cerrar la app o bloquear el teléfono no pausa el trabajo. Al reabrir, consultar bandeja y detalle de `activa_id`. Para animar contadores localmente, usar `metricas` como base y un reloj monotónico: en_curso aumenta total y efectivo; pausada aumenta total y pausas, manteniendo efectivo. Reconsultar al volver a primer plano. Los valores finales siempre vienen del backend.

Todas las acciones siguientes responden HTTP 200:

```json
{"repetido": false, "asignacion": {"id": 42, "estado": "en_curso", "revision": 1}}
```

`asignacion` es el detalle completo, abreviado aquí.

### Iniciar

`POST /asignaciones/{id}/iniciar`, JSON:

```json
{"envio_id":"94869ccf-f126-41e8-9087-b533295bf967","revision":0,"tipo_envases":"propios"}
```

`tipo_envases` es obligatorio: `propios`, `competencia` o `mixtos`. Lo selecciona el operario, sin valor preseleccionado tomado del plan. Se guarda en `asignacion.tipo`. No confundir con `tipo` del reporte (`faltante`/`observacion`).

### Pausar

`POST /asignaciones/{id}/pausar`, JSON:

```json
{"envio_id":"4ba2be8d-b2f1-41e9-851b-3e60565c23d9","revision":1,"motivo_id":4,"observacion":"Esperando retiro del material"}
```

Pedir motivo antes de confirmar. `observacion` hasta 2.000 caracteres; obligatoria según configuración. No hay pausas superpuestas. El nombre del motivo queda preservado aunque se renombre o desactive después.

### Reanudar

`POST /asignaciones/{id}/reanudar`, JSON con `envio_id` y `revision`.

### Finalizar

`POST /asignaciones/{id}/finalizar`, JSON:

```json
{"envio_id":"20aa3d41-4331-4d88-b18d-043176360aee","revision":3,"tipo_envases":"mixtos","pallets_completos":8,"cajones_adicionales":25,"observacion":"Quedó material pendiente por atención de puerta"}
```

Pallets: entero 0..1.000.000; cajones adicionales: 0..49. Resultado del ejemplo: 425 cajones, 8,5 pallets. `tipo_envases` permite confirmar o corregir el tipo real; si se omite se conserva el informado al iniciar. Si la tarea fue iniciada desde el panel y aún no tiene tipo, el operario debe informarlo al cerrar por mobile. El panel no puede asignar ni modificar el tipo. Exigir observación si el resultado difiere del objetivo, tanto por defecto como por exceso. Cero producción es válido con explicación. No descontar faltantes de la cantidad clasificada automáticamente. Cierre queda finalizada, pendiente de aprobación administrativa.

## 4. Faltantes, observaciones y fotografías

`POST /asignaciones/{id}/reportar`.

Permitido en en_curso, pausada o finalizada, hasta aprobación. No pausa automáticamente el reloj. Cada reporte incrementa `revision`, por lo que hay que actualizar el estado local con la respuesta.

Para fotos, usar `multipart/form-data` con campos de texto y repetir `fotos` por archivo. **No JSON base64.** No establecer manualmente Content-Type sin el boundary que genera el cliente HTTP.

| Campo | Regla |
|---|---|
| envio_id / revision | Obligatorios, mismas reglas de las demás acciones |
| tipo | `faltante` u `observacion` |
| descripcion | Obligatoria, máximo 2.000 caracteres |
| cantidad | Entero positivo, obligatorio para faltante |
| unidad | `envases` o `cajones`, obligatoria para faltante |
| camion | Texto opcional, máximo 120 caracteres |
| cliente | Texto opcional, máximo 200 caracteres |
| referencia | Viaje/remito/pallet, texto opcional, máximo 120 caracteres |
| fotos | 1..5 para faltante; 0..5 para observación |

El operario identifica camión y/o cliente durante el trabajo, y detalla en `referencia` el viaje, remito o pallet donde detectó el faltante. Puede crear varios reportes con orígenes diferentes dentro de una misma asignación. Se permite procedencia desconocida: mostrar “Sin identificar”; no atribuir automáticamente responsabilidad al camión o cliente. El campo `procedencia` de la asignación se conserva por compatibilidad histórica, pero los planes nuevos lo dejan vacío y Flutter no debe tomarlo como origen del reporte. Esta versión usa referencias textuales, sin integración con catálogos de clientes/camiones.

Ejemplo de campos multipart: `envio_id=<uuid>`, `revision=4`, `tipo=faltante`, `descripcion=Se encontraron cajones incompletos`, `cantidad=20`, `unidad=envases`, `camion=12`, `cliente=Cliente A`, `referencia=Viaje 550 / pallet 3`, `fotos=<archivo>`.

Observaciones sin fotos también aceptan JSON con `envio_id`, `revision`, `tipo:observacion`, `descripcion` y procedencia opcional.

Límites: 5 MiB por archivo, JPG/PNG/WEBP, 20 megapíxeles. Las imágenes se validan, normalizan a JPEG de hasta 1.800 px y se eliminan metadatos EXIF. Límite total del request: 27 MiB. Configurar proxy con capacidad equivalente.

El reporte y todas sus fotos se guardan en una única transacción. No existe un faltante enviado correctamente sin evidencia: esperar respuesta del servidor antes de mostrar éxito. Si falla la red, conservar archivos y UUID para reintentar; esta versión no admite registrar eventos de cronómetro offline ni retroactivos.

Cada reporte del detalle incluye: `id`, `tarea_id`, `tipo`, `descripcion`, `cantidad`, `unidad`, `camion`, `cliente`, `referencia`, `estado`, `resolucion`, `creado_at` y `fotos:[{id,url}]`.
Los faltantes comienzan `pendiente`; administración puede dejarlos `confirmado` o `descartado`, con resolución. Las observaciones permanecen como registro informativo y no requieren resolución.

`GET /fotos/{id}` devuelve JPEG privado. Cargar la URL con Bearer, también en Flutter web (descargar bytes mediante cliente autenticado y mostrar esos bytes). No usar un `<img>` público ni pasar el token en la URL. Sin caché pública.

## 5. Pantallas mínimas en Flutter

1. Acceso condicionado por `/config`, bandeja con pendientes, activa e historial paginado.
2. Detalle: objetivo, tipo, procedencia, estado y tres contadores (total, pausas, efectivo).
3. Botones por estado: iniciar; pausar/finalizar; reanudar/finalizar. Deshabilitar durante un envío.
4. Diálogo de pausa con catálogo y observación condicional.
5. Cierre con pallets completos, cajones adicionales y explicación cuando difiere del objetivo.
6. Reporte con fotos de cámara/galería, validación de faltante y estado visible de subida.
7. Historial de pausas/reportes, fotos privadas y resolución administrativa. Aprobada es de solo lectura.

## 6. Dashboard administrativo

Disponible en el panel, no como API mobile en esta versión. Filtros empresa y fechas (hasta 366 días), producción y tiempo por operario/tipo, seguimiento de todas las asignaciones y saldos por plan.

Productividad = suma de pallets reales aprobados / suma de horas efectivas de esas tareas. Cumplimiento aprobado = reales aprobados / asignados de tareas aprobadas. Asignados totales se muestran aparte. No promediar porcentajes ni velocidades de tareas. Sin tiempo efectivo positivo, productividad null. No convertir pausas como atención de puerta en “ociosidad”.

## 7. Verificación de integración

- Iniciar, cerrar app y reabrir: recuperar la misma tarea y tiempos.
- Pausar por Otros sin texto: 400; pausa válida y reanudación: conservar intervalo.
- Finalizar estando pausado: pausa cerrada y tiempo efectivo correcto.
- Cerrar con 8 pallets + 25 cajones: 425 cajones/8,5 pallets.
- Reportar faltante sin foto: 400 y ningún reporte creado.
- Reportar observación sin foto: permitido.
- Repetir mismo envío: un solo registro; cambiar cuerpo con el mismo UUID: 409.
- Intentar operar/fotografías de otro empleado: 404.
- Segundo inicio con otra tarea activa: 409; revisión antigua: 409.
- Tarea aprobada: no permite nuevas acciones operativas.
## Anulación administrativa (contrato 1.59.0)

El estado `cancelada` es terminal y se muestra como **Anulada**. Solo el panel puede anular una asignación pendiente, en curso, pausada o finalizada sin aprobar, con motivo obligatorio. Las aprobadas no se pueden anular.

Detalle y listado incluyen `motivo_anulacion`, `anulada_at` (ISO con zona) y `anulada_por` (usuario administrativo). Se cierra cualquier pausa abierta y el cronómetro activo; si ya había finalizado, se conserva `fin`. Si no comenzó, inicio/fin permanecen nulos. Fotos, cantidades, reportes y faltantes se conservan. La resolución administrativa de faltantes sigue disponible, pero el operario no puede ejecutar ni agregar reportes a una asignación anulada.

La anulación libera la actividad del empleado, excluye la asignación de productividad/cumplimiento y del total asignado del plan. Los pallets vuelven al saldo sin asignar del mismo plan. No existe reactivación: una nueva asignación debe tener otro ID. Flutter debe deshabilitar las acciones, mostrar el motivo y refrescar al recibir 409 o una notificación `vacios_asignacion` con `accion:cancelada`, `asignacion_id` y `ruta:/vacios/{id}`. La bandeja unificada también devuelve `cancelada`.

Requiere migración `scripts/migrate_20261215_04_anular_asignaciones.py`, incluida en bootstrap.
