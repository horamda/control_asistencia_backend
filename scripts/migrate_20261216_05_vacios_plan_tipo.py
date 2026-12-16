"""Disponibilidad por tipo y varias asignaciones por operario en un plan."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db import init_orm
from extensions import get_db


def migrate_cursor(c):
    for kind in ('propios', 'competencia', 'mixtos'):
        column = 'pallets_' + kind
        c.execute(f"SHOW COLUMNS FROM cv_planes LIKE '{column}'")
        if not c.fetchone():
            c.execute(f'ALTER TABLE cv_planes ADD COLUMN {column} INT UNSIGNED NULL')
    c.execute("SHOW INDEX FROM cv_tareas WHERE Key_name='uq_cv_asignacion_tipo'")
    if not c.fetchall():
        c.execute('ALTER TABLE cv_tareas ADD UNIQUE KEY uq_cv_asignacion_tipo (plan_id,empleado_id,tipo)')
    # El índice nuevo sostiene la FK de plan antes de quitar la unicidad anterior.
    c.execute("SHOW INDEX FROM cv_tareas WHERE Key_name='uq_cv_asignacion'")
    if c.fetchall():
        c.execute('ALTER TABLE cv_tareas DROP INDEX uq_cv_asignacion')


def migrate():
    init_orm()
    db = get_db()
    c = db.cursor()
    try:
        migrate_cursor(c)
        db.commit()
    finally:
        c.close()
        db.close()


if __name__ == '__main__':
    migrate()
