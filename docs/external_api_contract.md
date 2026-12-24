# Contrato API Externa v1

Version de contrato: 1.6.0
Fecha de corte: 2026-12-24
Base URL local: `http://localhost:5000`
Base URL produccion: `https://control-asistencia.up.railway.app`
Prefijo: `/api/v1/external`

Este documento fija el contrato para aplicaciones externas que necesiten consultar empresas, sucursales, empleados, justificaciones, vacaciones, horas diarias y reportes de asistencia.
Fuente tecnica: `routes/external_api_routes.py`.

Desde 1.6.0 se puede consultar el calendario compartido de feriados y dias no laborables
mediante `GET /api/v1/external/dias-no-laborables` (alias: `/api/v1/external/feriados`).

Desde 1.5.0 la consulta diaria de horas, `GET /api/v1/external/horas-extras`, informa la jornada
fichada de cada empleado por dia: `ingreso`, `egreso`, `horas_totales`, `cantidad_tramos` y `tramos`.
Son campos agregados: los anteriores conservan nombre y significado. Incluye los sectores Operaciones,
Almacen y Logistica de Casa Central y Dolores. Ver [endpoint 8](#8-get-apiv1externalhoras-extras).

Desde 1.4.0 tambien admite carga incremental de resultados diarios de KPIs mediante
`POST /api/v1/external/kpis/resultados`. Requiere habilitar escritura y obtener un
token con `kpis:write`. Contrato y ejemplos: [Carga de KPIs](external_kpis_api.md).

## Autenticacion

El mecanismo habilitado para nuevas integraciones es iniciar sesion con el usuario tecnico y la contrasena entregados por la empresa. El login devuelve un Bearer token temporal.

### Obtener token

```http
POST /api/v1/external/auth/token
Content-Type: application/json

{
  "username": "<USUARIO_TECNICO>",
  "password": "<CONTRASENA>"
}
```

Respuesta `200`:

```json
{
  "access_token": "<TOKEN_JWT>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "external:read reports:read"
}
```

El consumidor debe solicitar un token nuevo cuando venza. No existe refresh token.

### Usar token

```http
Authorization: Bearer <TOKEN_JWT>
```

### Configuracion del backend

Las credenciales tecnicas no usan la tabla de usuarios del panel. Se configuran en Railway:

```env
EXTERNAL_API_USERNAME=ApiFichaYa
EXTERNAL_API_PASSWORD_HASH=<HASH_DE_LA_CONTRASENA>
EXTERNAL_API_JWT_SECRET=<CLAVE_ALEATORIA_DE_AL_MENOS_32_CARACTERES>
EXTERNAL_API_TOKEN_TTL_MINUTES=60
```

Generar el hash sin guardar la contrasena en el repositorio:

```bash
python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('REEMPLAZAR_CONTRASENA'))"
```

Generar el secreto de firma:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Si `EXTERNAL_API_JWT_SECRET` no esta configurada, se usa `JWT_SECRET`. Se recomienda una clave separada para la integracion.

### API key anterior

La API key estatica queda deshabilitada por defecto. Solo debe activarse para una integracion anterior que no pueda migrar a token temporal.

Header recomendado:

```http
X-API-Key: <EXTERNAL_API_KEY>
```

Tambien se acepta:

```http
Authorization: Bearer <EXTERNAL_API_KEY>
```

La API key se configura en el backend:

```env
EXTERNAL_API_ALLOW_STATIC_KEY=1
EXTERNAL_API_KEY=clave_larga_y_segura
```

La API key no esta incluida en este contrato. Debe crearse y guardarse como variable
de entorno en Railway, en el servicio del backend:

```text
EXTERNAL_API_KEY=<clave_larga_y_segura>
```

No usar este mecanismo para integraciones nuevas.

## Respuestas de error

### 401 credencial ausente o invalida

```json
{
  "error": "API key invalida o ausente."
}
```

El mismo `401` se devuelve si el Bearer token es invalido o esta vencido.

### 401 usuario o contrasena invalidos

```json
{
  "error": "Credenciales invalidas."
}
```

### 503 autenticacion externa no configurada en backend

```json
{
  "error": "EXTERNAL_API_KEY o credenciales de API externa no configuradas."
}
```

### 400 Parametro invalido

```json
{
  "error": "estado invalido. Use activo, inactivo, suspendido o all."
}
```

### 429 limite de consultas

Por minuto: 5 en `/auth/token`; 30 en `/horas-extras`, `/reportes/asistencia.csv` y `/kpis/resultados`.
Esperar antes de reintentar.

## Endpoints

### 1. `GET /api/v1/external/catalogo`

Endpoint recomendado cuando la app externa necesita traer empresas, sucursales y empleados en una sola llamada.

#### Query params

| Parametro | Tipo | Default | Descripcion |
|---|---:|---:|---|
| `empresa_id` | int | - | Filtra sucursales y empleados por empresa. |
| `sucursal_id` | int/csv/repetible | - | Filtra empleados por ID de sucursal. |
| `sucursales_id` | int/csv/repetible | - | Alias de `sucursal_id`. |
| `sucursal` | string/csv/repetible | - | Filtra empleados por nombre de sucursal. |
| `sucursal_nombre` | string/csv/repetible | - | Alias de `sucursal`. |
| `sucursales` | string/csv/repetible | - | Alias de `sucursal`. |
| `puesto_id` | int/csv/repetible | - | Filtra empleados por ID de puesto. |
| `puestos_id` | int/csv/repetible | - | Alias de `puesto_id`. |
| `tipo_empleado` | string/csv/repetible | - | Filtra empleados por nombre de puesto. |
| `tipo` | string/csv/repetible | - | Alias de `tipo_empleado`. |
| `puesto` | string/csv/repetible | - | Alias de `tipo_empleado`. |
| `puestos` | string/csv/repetible | - | Alias de `tipo_empleado`. |
| `estado` | string/csv/repetible | - | Valores: `activo`, `inactivo`, `suspendido`, `all`. |
| `estados` | string/csv/repetible | - | Alias de `estado`. |
| `activo` | bool/all | `1` | Si no se envia `estado`, filtra empleados activos. Valores: `1`, `0`, `all`. |
| `empresas_activa` | bool/all | `1` | Filtra empresas activas. Valores: `1`, `0`, `all`. |
| `sucursales_activa` | bool/all | `1` | Filtra sucursales activas. Valores: `1`, `0`, `all`. |
| `q` | string | - | Busca empleados por apellido, nombre, DNI o legajo. |
| `page` | int | `1` | Pagina de empleados. |
| `per_page` | int | `100` | Empleados por pagina. Maximo `500`. |
| `per` | int | - | Alias de `per_page`. |
| `limit` | int | - | Alias de `per_page`. |

Notas:
- `tipo_empleado` consulta el puesto principal y tambien puestos adicionales del empleado.
- Los filtros por nombre no distinguen mayusculas/minusculas.
- Los valores se pueden enviar separados por coma o repitiendo el parametro.
- `choferes` y `ayudantes` tambien matchean `chofer` y `ayudante`.
- Si se envia `estado`, el filtro `activo` no se aplica, salvo `estado=all&activo=1`.

#### Ejemplo Dolores

```http
GET /api/v1/external/catalogo?sucursal=Dolores&tipo_empleado=choferes,ayudantes&estado=activo&per_page=500
Authorization: Bearer <TOKEN_JWT>
```

#### Ejemplo Casa Central

```http
GET /api/v1/external/catalogo?sucursal=Casa%20Central&tipo_empleado=choferes,ayudantes&estado=activo&per_page=500
Authorization: Bearer <TOKEN_JWT>
```

#### Response 200

```json
{
  "empresas": [
    {
      "id": 1,
      "razon_social": "Empresa SA",
      "nombre_fantasia": "Empresa",
      "cuit": "30-00000000-1",
      "email": "info@empresa.com",
      "telefono": "123456",
      "direccion": "Calle 123",
      "activa": true
    }
  ],
  "sucursales": [
    {
      "id": 10,
      "empresa_id": 1,
      "empresa_nombre": "Empresa SA",
      "nombre": "Dolores",
      "direccion": "Ruta 2",
      "latitud": -36.3132,
      "longitud": -57.6791,
      "radio_permitido_m": 150,
      "activa": true
    }
  ],
  "empleados": [
    {
      "id": 7,
      "empresa_id": 1,
      "empresa_nombre": "Empresa SA",
      "sucursal_id": 10,
      "sucursal_nombre": "Dolores",
      "sector_id": 3,
      "sector_nombre": "Operaciones",
      "puesto_id": 2,
      "puesto_nombre": "Chofer",
      "puestos_adicionales_ids": [3],
      "puestos_adicionales_nombres": ["Ayudante"],
      "reporta_a_empleado_id": 1,
      "reporta_a_nombre": "Gomez Maria",
      "legajo": "L001",
      "dni": "30123456",
      "cuil": "20-30123456-7",
      "nombre": "Juan",
      "apellido": "Perez",
      "email": "juan.perez@empresa.com",
      "telefono": "11223344",
      "fecha_ingreso": "2024-01-15",
      "fecha_baja": null,
      "tipo_contrato": "efectivo",
      "modalidad": "presencial",
      "categoria": "C",
      "cod_chess_erp": 1234,
      "estado": "activo",
      "activo": true,
      "codigo_postal": "7100",
      "localidad_nombre": "Dolores"
    }
  ],
  "counts": {
    "empresas": 1,
    "sucursales": 1,
    "empleados": 1
  },
  "empleados_pagination": {
    "page": 1,
    "per_page": 500,
    "total": 1,
    "pages": 1
  }
}
```

### 2. `GET /api/v1/external/empresas`

Lista empresas.

#### Query params

| Parametro | Tipo | Default | Descripcion |
|---|---:|---:|---|
| `activa` | bool/all | `1` | `1` activas, `0` inactivas, `all` todas. |

#### Response 200

```json
{
  "data": [
    {
      "id": 1,
      "razon_social": "Empresa SA",
      "nombre_fantasia": "Empresa",
      "cuit": "30-00000000-1",
      "email": "info@empresa.com",
      "telefono": "123456",
      "direccion": "Calle 123",
      "activa": true
    }
  ],
  "count": 1
}
```

### 3. `GET /api/v1/external/sucursales`

Lista sucursales.

#### Query params

| Parametro | Tipo | Default | Descripcion |
|---|---:|---:|---|
| `empresa_id` | int | - | Filtra por empresa. |
| `activa` | bool/all | `1` | `1` activas, `0` inactivas, `all` todas. |

#### Response 200

```json
{
  "data": [
    {
      "id": 10,
      "empresa_id": 1,
      "empresa_nombre": "Empresa SA",
      "nombre": "Dolores",
      "direccion": "Ruta 2",
      "latitud": -36.3132,
      "longitud": -57.6791,
      "radio_permitido_m": 150,
      "activa": true
    }
  ],
  "count": 1
}
```

### 4. `GET /api/v1/external/empleados`

Lista empleados. Usa los mismos filtros de empleados que `/catalogo`.

#### Ejemplo

```http
GET /api/v1/external/empleados?sucursal=Dolores&tipo_empleado=choferes,ayudantes&estado=activo&per_page=500
Authorization: Bearer <TOKEN_JWT>
```

#### Response 200

```json
{
  "data": [
    {
      "id": 7,
      "empresa_id": 1,
      "empresa_nombre": "Empresa SA",
      "sucursal_id": 10,
      "sucursal_nombre": "Dolores",
      "sector_id": 3,
      "sector_nombre": "Operaciones",
      "puesto_id": 2,
      "puesto_nombre": "Chofer",
      "puestos_adicionales_ids": [3],
      "puestos_adicionales_nombres": ["Ayudante"],
      "reporta_a_empleado_id": 1,
      "reporta_a_nombre": "Gomez Maria",
      "legajo": "L001",
      "dni": "30123456",
      "cuil": "20-30123456-7",
      "nombre": "Juan",
      "apellido": "Perez",
      "email": "juan.perez@empresa.com",
      "telefono": "11223344",
      "fecha_ingreso": "2024-01-15",
      "fecha_baja": null,
      "tipo_contrato": "efectivo",
      "modalidad": "presencial",
      "categoria": "C",
      "cod_chess_erp": 1234,
      "estado": "activo",
      "activo": true,
      "codigo_postal": "7100",
      "localidad_nombre": "Dolores"
    }
  ],
  "pagination": {
    "page": 1,
    "per_page": 500,
    "total": 1,
    "pages": 1
  }
}
```

### 5. `GET /api/v1/external/justificaciones`

Lista justificaciones en formato JSON, sólo lectura.

#### Query params

| Parametro | Tipo | Default | Descripcion |
|---|---:|---:|---|
| `empresa_id` | int | - | Filtra por empresa del empleado. |
| `empleado_id` | int | - | Filtra por empleado. |
| `sucursal_id` | int | - | Filtra por sucursal del empleado. |
| `sector_id` | int | - | Filtra por sector del empleado. |
| `fecha_desde` | date | - | Incluye justificaciones cuyo rango termina en o despues de esta fecha. |
| `fecha_hasta` | date | - | Incluye justificaciones cuyo rango empieza en o antes de esta fecha. |
| `estado` | string/all | - | `pendiente`, `aprobada`, `rechazada` o `all`. |
| `q` | string | - | Busca por apellido, nombre, DNI, legajo o motivo. |
| `page` | int | `1` | Pagina. |
| `per_page` | int | `100` | Filas por pagina. Maximo `500`. |
| `per` | int | - | Alias de `per_page`. |
| `limit` | int | - | Alias de `per_page`. |

#### Response 200

```json
{
  "data": [
    {
      "id": 5,
      "empleado_id": 10,
      "empresa_id": 1,
      "empresa_nombre": "Empresa SA",
      "sucursal_id": 2,
      "sucursal_nombre": "Dolores",
      "sector_id": 3,
      "sector_nombre": "Operaciones",
      "legajo": "L001",
      "dni": "30123456",
      "apellido": "Perez",
      "nombre": "Juan",
      "asistencia_id": 99,
      "asistencia_fecha": "2026-07-01",
      "fecha": "2026-07-01",
      "fecha_desde": "2026-07-01",
      "fecha_hasta": "2026-07-02",
      "motivo": "Certificado medico",
      "archivo": null,
      "estado": "aprobada",
      "resuelto_by_usuario_id": 99,
      "resuelto_by_usuario": "rrhh",
      "resuelto_at": "2026-07-03T12:00:00",
      "comentario_resolucion": "Certificado validado.",
      "motivo_rechazo": null,
      "notificado_empleado_at": "2026-07-03T12:00:00",
      "visto_por_empleado_at": null,
      "created_at": "2026-07-03T10:30:00",
      "adjuntos_count": 1
    }
  ],
  "pagination": {"page": 1, "per_page": 100, "total": 1, "pages": 1}
}
```

### 6. `GET /api/v1/external/vacaciones/movimientos`

Lista movimientos de vacaciones en formato JSON, sólo lectura.

#### Query params

| Parametro | Tipo | Default | Descripcion |
|---|---:|---:|---|
| `empresa_id` | int | - | Filtra por empresa. |
| `empleado_id` | int | - | Filtra por empleado. |
| `sucursal_id` | int | - | Filtra por sucursal del empleado. |
| `sector_id` | int | - | Filtra por sector del empleado. |
| `anio` | int | - | Filtra por año del movimiento. |
| `mes` | int | - | Filtra por mes calendario. Requiere `anio`. |
| `fecha_desde` | date | - | Incluye movimientos cuyo rango termina en o despues de esta fecha. |
| `fecha_hasta` | date | - | Incluye movimientos cuyo rango empieza en o antes de esta fecha. |
| `estado` | string/all | - | `pendiente`, `aprobado`, `rechazado`, `cancelado` o `all`. |
| `tipo` | string/all | - | `tomado`, `compensatorio`, `ajuste` o `all`. |
| `q` | string | - | Busca por apellido, nombre, DNI, legajo u observacion. |
| `page` | int | `1` | Pagina. |
| `per_page` | int | `100` | Filas por pagina. Maximo `500`. |
| `per` | int | - | Alias de `per_page`. |
| `limit` | int | - | Alias de `per_page`. |

#### Response 200

```json
{
  "data": [
    {
      "id": 9,
      "empleado_id": 10,
      "empresa_id": 1,
      "empresa_nombre": "Empresa SA",
      "sucursal_id": 2,
      "sucursal_nombre": "Dolores",
      "sector_id": 3,
      "sector_nombre": "Operaciones",
      "legajo": "L001",
      "dni": "30123456",
      "apellido": "Perez",
      "nombre": "Juan",
      "anio": 2026,
      "tipo": "tomado",
      "dias": 5,
      "observacion": "Vacaciones",
      "fecha_desde": "2026-01-10",
      "fecha_hasta": "2026-01-14",
      "estado": "aprobado",
      "motivo_resolucion": null,
      "resuelto_by": 99,
      "resuelto_by_nombre": "Admin RRHH",
      "resuelto_at": "2026-01-02T12:00:00",
      "origen_movimiento_id": null,
      "revertido_por_movimiento_id": null,
      "created_at": "2026-01-01T09:00:00",
      "updated_at": "2026-01-02T12:00:00"
    }
  ],
  "pagination": {"page": 1, "per_page": 100, "total": 1, "pages": 1}
}
```

### 7. `GET /api/v1/external/reportes/asistencia.csv`

Descarga el reporte de fichadas en CSV, ordenado por fecha y hora ascendente, con el mismo formato que el boton `Reporte CSV` del panel.

#### Query params

| Parametro | Tipo | Default | Descripcion |
|---|---:|---:|---|
| `empresa_id` | int | - | Filtra por empresa. |
| `empleado_id` | int | - | Filtra por empleado. |
| `fecha_desde` | date | - | Fecha inicial inclusive, formato `YYYY-MM-DD`. |
| `fecha_hasta` | date | - | Fecha final inclusive, formato `YYYY-MM-DD`. |
| `tipo_marca` | string | - | Filtra el tipo de marca, por ejemplo `jornada`. |
| `accion` | string | - | `ingreso` o `egreso`. |
| `metodo` | string | - | Filtra el metodo, por ejemplo `qr` o `manual`. |
| `gps_ok` | bool/all | `all` | `1`, `0` o `all`. |
| `activo` | bool/all | `1` | Filtra por empleados activos por defecto. Usar `all` para incluir inactivos. |
| `estado` | string/csv/repetible | - | Filtra por estado del empleado: `activo`, `inactivo`, `suspendido` o `all`. Si se envia, no se aplica `activo`, salvo `estado=all&activo=1`. |
| `estados` | string/csv/repetible | - | Alias de `estado`. |
| `q` | string | - | Busca por apellido, nombre, DNI o legajo. |
| `limit` | int | `20000` | Maximo de filas. El backend limita el valor a `20000`. |

#### Columnas y orden

```csv
MES,FECHA,HORA,PUERTA,TIPO MOV,CODIGO,NOMBRE,SECTOR
6,11/6/2026,13:50,Porton Lateral,Salida,58,PEREYRA GABRIEL,Reparto
```

- `PUERTA` usa actualmente el nombre de la sucursal del empleado porque la marca no guarda una puerta independiente.
- `CODIGO` usa legajo; si no existe, usa DNI y luego ID de empleado.
- La respuesta incluye `X-Report-Row-Count` con la cantidad de filas exportadas.

#### Ejemplo

```http
GET /api/v1/external/reportes/asistencia.csv?empresa_id=1&fecha_desde=2026-06-01&fecha_hasta=2026-06-30&estado=activo
Authorization: Bearer <TOKEN_JWT>
```

### 8. `GET /api/v1/external/horas-extras`

Una fila por empleado y por dia, con la jornada segun las fichadas y el estado de las horas extras.
Referencia completa de campos: [Horas diarias](external_horas_api.md).

#### Query params

| Parametro | Tipo | Default | Descripcion |
|---|---:|---:|---|
| `empresa_id` | int | requerido | Empresa a consultar. |
| `fecha_desde` | date | requerido | Fecha inicial inclusive, formato `YYYY-MM-DD`. |
| `fecha_hasta` | date | requerido | Fecha final inclusive. Maximo 62 dias por consulta. |
| `sucursal_id` | int | - | Reduce el alcance a una sucursal. |
| `empleado_id` | int | - | Reduce el alcance a un empleado. |

No hay paginacion: `data` contiene todo el rango.

#### Ejemplo

```http
GET /api/v1/external/horas-extras?empresa_id=1&fecha_desde=2026-12-01&fecha_hasta=2026-12-01
Authorization: Bearer <TOKEN_JWT>
```

#### Response 200

```json
{
  "data": [
    {
      "empresa_id": 1,
      "empleado_id": 7,
      "legajo": "L001",
      "nombre": "Juan",
      "apellido": "Perez",
      "sucursal_id": 10,
      "sucursal_nombre": "Dolores",
      "sector_id": 3,
      "sector_nombre": "Operaciones",
      "fecha": "2026-12-01",
      "ingreso": "2026-12-01T07:00:00",
      "egreso": "2026-12-01T15:00:00",
      "horas_totales": 8.0,
      "cantidad_tramos": 1,
      "tramos": [
        {
          "ingreso": "2026-12-01T07:00:00",
          "egreso": "2026-12-01T15:00:00",
          "minutos": 480,
          "horas": 8.0,
          "completo": true,
          "automatico": false
        }
      ],
      "estado_jornada": "normal",
      "observacion": null,
      "estado_horas_extras": "sin_extras",
      "minutos_programados": 480,
      "minutos_fichados": 480,
      "minutos_trabajados": 480,
      "minutos_ordinarios": 480,
      "minutos_excedente": 0,
      "minutos_extras_aprobados": 0
    }
  ],
  "count": 1,
  "calculado_at": "2026-12-02T09:00:00",
  "fuente": "calculo_en_vivo",
  "fecha_desde": "2026-12-01",
  "fecha_hasta": "2026-12-01"
}
```

- Para las horas de cada dia usar `horas_totales`: suma los tramos completos, sin mirar el horario asignado
  ni la aprobacion de extras. El tiempo entre tramos no se suma.
- Si falta una fichada, el tramo llega con `completo: false`, `minutos` y `horas` en null, y no suma.
- `automatico: true` indica un egreso puesto por el cierre automatico: suma, pero la salida real no esta confirmada.
- Un turno nocturno cuenta en el dia del ingreso y su egreso lleva la fecha siguiente. Horas locales de Argentina, sin zona.
- Una correccion de fichadas cambia el resultado: volver a consultar los dias recientes.

### 9. `POST /api/v1/external/kpis/resultados`

Unico endpoint de escritura. Requiere la escritura habilitada y un token con `kpis:write`.
Contrato y ejemplos: [Carga de KPIs](external_kpis_api.md).

### 9. GET /api/v1/external/dias-no-laborables

Alias equivalente: `GET /api/v1/external/feriados`. Usa la misma autenticacion de lectura.
Devuelve los registros del calendario del reporte mensual, incluidos los feriados cargados alli.
No consulta calendarios externos ni infiere si un registro es feriado nacional o dia no laborable:
la fuente actual no distingue esas categorias. Ambos endpoints devuelven el mismo contenido.

Filtros opcionales: `fecha_desde` y `fecha_hasta` (YYYY-MM-DD, inclusivos),
`empresa_id`, `sucursal_id`, `sector_id` (enteros positivos), `page` (1 por defecto)
y `per_page` (100 por defecto, maximo 500).

Cada filtro de ambito incluye el ID solicitado y los registros generales (`0`) de ese nivel.
Sin un filtro se incluyen todos los valores de ese nivel: para consultar el calendario aplicable
a una persona, enviar su empresa, sucursal y sector. Sin filtros se lista todo el calendario.
Los IDs devueltos conservan el ambito original; `0` significa que no hay restriccion en ese nivel.
Se devuelve una fila por registro, ordenada por fecha e ID; puede haber varias filas para una
misma fecha con distintos ambitos. Para contar dias, deduplicar por fecha tras aplicar los filtros.
`motivo` puede ser `null`. No incluye fines de semana que no esten cargados en el calendario.

```http
GET /api/v1/external/dias-no-laborables?empresa_id=1&sucursal_id=2&sector_id=3&fecha_desde=2026-12-01&fecha_hasta=2026-12-31
Authorization: Bearer <TOKEN_JWT>
```

Ejemplo de respuesta (si Navidad esta cargada como dia general):

```json
{
  "data": [
    {"id": 1, "fecha": "2026-12-25", "motivo": "Navidad", "empresa_id": 0, "sucursal_id": 0, "sector_id": 0}
  ],
  "pagination": {"page": 1, "per_page": 100, "total": 1, "pages": 1}
}
```

Sin coincidencias devuelve `data: []` y total 0. Parametros invalidos o rango invertido:
400; credenciales ausentes o invalidas: 401. Solo consulta; no modifica el calendario.

## Ejemplos de integracion

### Login y descarga con curl

```bash
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"username":"<USUARIO_TECNICO>","password":"<CONTRASENA>"}' \
  "https://control-asistencia.up.railway.app/api/v1/external/auth/token"

curl -H "Authorization: Bearer <TOKEN_JWT>" \
  -o reporte_asistencia.csv \
  "https://control-asistencia.up.railway.app/api/v1/external/reportes/asistencia.csv?fecha_desde=2026-06-01&fecha_hasta=2026-06-30"
```

### JavaScript / Fetch

```js
const loginRes = await fetch("https://control-asistencia.up.railway.app/api/v1/external/auth/token", {
  method: "POST",
  headers: {"Content-Type": "application/json"},
  body: JSON.stringify({
    username: process.env.EXTERNAL_API_USERNAME,
    password: process.env.EXTERNAL_API_PASSWORD,
  }),
});
if (!loginRes.ok) {
  throw new Error(`Login API externa error ${loginRes.status}: ${await loginRes.text()}`);
}
const {access_token} = await loginRes.json();

const url = new URL("https://control-asistencia.up.railway.app/api/v1/external/catalogo");
url.searchParams.set("sucursal", "Dolores");
url.searchParams.set("tipo_empleado", "choferes,ayudantes");
url.searchParams.set("estado", "activo");
url.searchParams.set("per_page", "500");

const res = await fetch(url, {
  headers: {
    "Authorization": `Bearer ${access_token}`
  }
});

if (!res.ok) {
  throw new Error(`API externa error ${res.status}: ${await res.text()}`);
}

const data = await res.json();
console.log(data.empresas);
console.log(data.sucursales);
console.log(data.empleados);
```

### Python / requests

```python
import requests

login = requests.post(
    "https://control-asistencia.up.railway.app/api/v1/external/auth/token",
    json={
        "username": "<USUARIO_TECNICO>",
        "password": "<CONTRASENA>",
    },
    timeout=30,
)
login.raise_for_status()
token = login.json()["access_token"]

res = requests.get(
    "https://control-asistencia.up.railway.app/api/v1/external/catalogo",
    headers={"Authorization": f"Bearer {token}"},
    params={
        "sucursal": "Dolores",
        "tipo_empleado": "choferes,ayudantes",
        "estado": "activo",
        "per_page": 500,
    },
    timeout=30,
)
res.raise_for_status()
data = res.json()
```

## Reglas operativas

- Solo usar HTTPS en produccion.
- Guardar usuario, contrasena y token como secretos de entorno en la app externa.
- No exponer credenciales en frontend publico, URL, logs ni repositorios.
- Renovar el token al recibir `401`; el valor default vence a los 60 minutos.
- Paginacion: si `empleados_pagination.pages` es mayor a `1`, pedir las paginas siguientes con `page=2`, `page=3`, etc.
- El contrato es de solo lectura, salvo la carga de resultados de KPIs (`POST /kpis/resultados`).
- No configurar `EXTERNAL_API_ALLOW_STATIC_KEY` ni `EXTERNAL_API_KEY` para integraciones nuevas.

## Paquete para entregar al integrador

Entregar:

1. Este archivo `docs/external_api_contract.md`.
2. `docs/external_reports_openapi.yaml`, importable en Postman o Swagger.
3. `docs/external_horas_api.md` si consulta horas y `docs/external_kpis_api.md` si carga KPIs.
4. La Base URL de produccion.
5. El valor de `EXTERNAL_API_USERNAME`.
6. La contrasena original usada para generar `EXTERNAL_API_PASSWORD_HASH`.

Enviar el usuario y la contrasena por un canal seguro, idealmente por canales separados. No entregar `EXTERNAL_API_PASSWORD_HASH`, `EXTERNAL_API_JWT_SECRET`, `JWT_SECRET`, credenciales de Railway ni credenciales de MySQL.
