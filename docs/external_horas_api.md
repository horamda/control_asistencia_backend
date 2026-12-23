# Horas diarias de Logistica

`GET /api/v1/external/horas-extras`

Usa el mismo token Bearer de `POST /api/v1/external/auth/token`.

Ejemplo (reemplazar empresa_id por el ID real):

```http
GET /api/v1/external/horas-extras?empresa_id=1&fecha_desde=2026-12-01&fecha_hasta=2026-12-08
Authorization: Bearer <TOKEN>
```

Parametros obligatorios: `empresa_id`, `fecha_desde`, `fecha_hasta` (YYYY-MM-DD,
ambos dias incluidos, maximo 62 dias). Opcionales: `sucursal_id`, `empleado_id`.
El alcance siempre son los sectores Operaciones, Almacen y Logistica de Casa Central y Dolores;
se ignoran mayusculas, tildes y espacios redundantes en esos nombres.
Incluye activos y bajas dentro del periodo segun el motor del panel. Los filtros
opcionales solo reducen ese alcance. No hay paginacion: `data` contiene todo el rango.

Respuesta: `data`, `count`, `calculado_at` (hora local de Argentina),
`fecha_desde`, `fecha_hasta`, `fuente: "calculo_en_vivo"`.
Cada fila representa un empleado y un dia, incluso sin extras, con:

- Identificacion: `empresa_id`, `empleado_id`, `legajo`, `nombre`, `apellido`,
  `sucursal_id`, `sucursal_nombre`, `sector_id`, `sector_nombre`, `fecha`.
- `minutos_programados`, `minutos_fichados`, `minutos_trabajados`,
  `minutos_ordinarios`, `minutos_excedente`, `minutos_extras_aprobados`.
- `estado_jornada`, `observacion`, `estado_horas_extras`.

Dividir minutos por 60 para horas decimales (90 minutos = 1,5 horas).
Trabajados incluye el descanso computable definido en la regla del empleado.
Excedente es lo trabajado por encima de lo programado; no implica aprobacion.
Extras aprobados incluye estados aprobada, liquidada y compensada, y es cero
para pendientes o rechazadas. No sumar excedente y aprobados: son medidas distintas.
Los estados de extras son sin_extras, pendiente, visto_jefe, rechazo_jefe,
aprobada, rechazada, liquidada y compensada; se devuelven todos.

El estado de jornada es independiente. `revisar` indica fichadas incompletas u
otras inconsistencias; el motor no calcula excedente en esos casos. No interpretar
ese cero como jornada validada. Los turnos abiertos no acumulan tiempo hasta ahora:
se suman pares de ingreso/egreso. Los turnos nocturnos cuentan en el dia del ingreso.
Los valores son calculados en vivo, incluso para meses cerrados; no reemplazan la
foto de liquidacion del cierre. El estado y los minutos aprobados son la decision guardada.

Errores: 400 parametros invalidos, 401 autenticacion invalida, 503 autenticacion
sin configurar, 429 limite de 30 consultas por minuto, 500 fallo de consulta.
La app consumidora debe consultar desde su backend y conservar alli las credenciales.
