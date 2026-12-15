"""Tipo de envases por asignación, informado por el operario. Migración repetible."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db import init_orm
from extensions import get_db


def apply(cursor):
    cursor.execute("SHOW COLUMNS FROM cv_tareas LIKE 'tipo'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE cv_tareas ADD COLUMN tipo ENUM('propios','competencia','mixtos') NULL DEFAULT NULL")
        # Conservar el tipo histórico de trabajos ya iniciados, no asignarlo a pendientes.
        cursor.execute("""UPDATE cv_tareas t JOIN cv_planes p ON p.id=t.plan_id
            SET t.tipo=p.tipo WHERE t.estado<>'pendiente' AND t.tipo IS NULL""")
    cursor.execute("SHOW COLUMNS FROM cv_planes LIKE 'tipo'")
    column = cursor.fetchone()
    if column and column[2] != 'YES':
        cursor.execute("ALTER TABLE cv_planes MODIFY COLUMN tipo ENUM('propios','competencia','mixtos') NULL DEFAULT NULL")


def migrate():
    init_orm()
    db = get_db()
    cursor = db.cursor()
    try:
        apply(cursor)
        db.commit()
    finally:
        cursor.close()
        db.close()
    print('Tipo de envases habilitado por asignacion. Planificacion sin tipo.')


if __name__ == '__main__':
    migrate()
