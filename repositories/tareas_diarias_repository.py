"""Consultas del planificador y tareas; mutaciones transaccionales en el servicio."""
from repositories.carga_repository import transaction, one, all_rows, insert


def assignment(c, task_id, company, employee=None, lock=False):
    row = one(c, 'SELECT * FROM td_asignaciones WHERE id=%s AND empresa_id=%s' + (' FOR UPDATE' if lock else ''), (task_id, company))
    if not row or (employee is not None and row['empleado_id'] != employee):
        return None
    return row


def photo(photo_id, company, employee=None):
    args = [photo_id, company]
    extra = ''
    if employee is not None:
        extra = ' AND a.empleado_id=%s'
        args.append(employee)
    with transaction(read_only=True) as c:
        return one(c, '''SELECT f.contenido FROM td_fotos f JOIN td_evidencias e ON e.id=f.evidencia_id
            JOIN td_asignaciones a ON a.id=e.asignacion_id WHERE f.id=%s AND a.empresa_id=%s''' + extra, tuple(args))
