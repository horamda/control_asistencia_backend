"""Persistencia de clasificación. Todas las mutaciones se transaccionan en el servicio."""
from repositories.carga_repository import transaction, one as _one, all_rows as _all_rows, insert
from services.vacios_unidades import number, assignment


def normalize(row):
    return assignment({key: number(value) for key, value in row.items()}) if row else row


def one(cursor, sql, params=()):
    return normalize(_one(cursor, sql, params))


def all_rows(cursor, sql, params=()):
    return [normalize(row) for row in _all_rows(cursor, sql, params)]


def tasks(c, empresa_id, empleado_id=None, desde=None, hasta=None, page=None):
    where, args = ['t.empresa_id=%s'], [empresa_id]
    for column, op, value in [('t.empleado_id', '=', empleado_id), ('p.fecha', '>=', desde), ('p.fecha', '<=', hasta)]:
        if value is not None:
            where.append(f'{column}{op}%s')
            args.append(value)
    pagination = ''
    if page is not None:
        pagination = ' LIMIT %s OFFSET %s'
        args.extend([30, (page - 1) * 30])
    return all_rows(c, '''SELECT t.*, p.fecha, p.sucursal_id, p.procedencia
        FROM cv_tareas t JOIN cv_planes p ON p.id=t.plan_id WHERE ''' + ' AND '.join(where) +
        ' ORDER BY p.fecha DESC, t.id DESC' + pagination, tuple(args))


def detail(c, task_id, empresa_id, empleado_id=None, lock=False):
    row = one(c, 'SELECT * FROM cv_tareas WHERE id=%s AND empresa_id=%s' + (' FOR UPDATE' if lock else ''), (task_id, empresa_id))
    if not row or (empleado_id is not None and row['empleado_id'] != empleado_id):
        return None
    return row


def photo(photo_id, empresa_id, empleado_id=None):
    args = [photo_id, empresa_id]
    extra = ''
    if empleado_id is not None:
        extra = ' AND t.empleado_id=%s'
        args.append(empleado_id)
    with transaction(read_only=True) as c:
        return one(c, '''SELECT f.contenido FROM cv_fotos f JOIN cv_reportes r ON r.id=f.reporte_id
            JOIN cv_tareas t ON t.id=r.tarea_id WHERE f.id=%s AND t.empresa_id=%s''' + extra, tuple(args))
