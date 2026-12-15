"""Exclusión entre clasificación y tareas. El llamador bloquea primero al empleado."""
from repositories.carga_repository import one
from services.carga_service import CargaError


def ensure_free(cursor, company, employee):
    for table, label in [('cv_tareas', 'clasificación de vacíos'), ('td_asignaciones', 'tarea diaria')]:
        active = one(cursor, f"SELECT id FROM {table} WHERE empresa_id=%s AND empleado_id=%s AND estado IN ('en_curso','pausada') LIMIT 1", (company, employee))
        if active:
            raise CargaError(f'Ya tiene una {label} activa o pausada. Finalícela antes de iniciar otra.', 409)
