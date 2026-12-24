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
- `ingreso`, `egreso`, `horas_totales`, `cantidad_tramos`, `tramos`.

## Jornada y tramos

Ejemplo de los campos de jornada de una fila (07:00 a 12:00 y 13:00 a 16:30):

```json
{
  "fecha": "2026-12-01",
  "ingreso": "2026-12-01T07:00:00",
  "egreso": "2026-12-01T16:30:00",
  "horas_totales": 8.5,
  "cantidad_tramos": 2,
  "tramos": [
    {"ingreso": "2026-12-01T07:00:00", "egreso": "2026-12-01T12:00:00", "minutos": 300, "horas": 5.0, "completo": true, "automatico": false},
    {"ingreso": "2026-12-01T13:00:00", "egreso": "2026-12-01T16:30:00", "minutos": 210, "horas": 3.5, "completo": true, "automatico": false}
  ]
}
```

- `horas_totales`: suma de los tramos completos en horas decimales. Sale solo de las fichadas:
  no depende del horario asignado ni de la aprobacion de extras.
  Equivale a `minutos_fichados` y no incluye el descanso computable, que si esta en `minutos_trabajados`.
- `ingreso` y `egreso`: inicio del primer tramo y fin del ultimo. Son null si esa fichada falta o no hay fichadas.
- `tramos`: en orden cronologico; lista vacia si no ficho. Si falta el ingreso o el egreso, ese extremo,
  `minutos` y `horas` son null, `completo` es false y el tramo no suma horas.
- `automatico`: true si el egreso lo genero el cierre automatico. Suma horas, pero la salida real esta sin confirmar.
- Las fechas y horas son locales de Argentina, sin zona. En un turno nocturno el egreso lleva la fecha siguiente.

## Interpretacion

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
