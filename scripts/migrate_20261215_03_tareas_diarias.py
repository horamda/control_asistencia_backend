"""Catálogo, planificador, ejecución y evidencias persistidas de tareas diarias."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db import init_orm
from extensions import get_db


def migrate_cursor(cursor):
    sql = (ROOT / 'migrations/20261215_03_tareas_diarias.sql').read_text(encoding='utf-8')
    for statement in sql.split(';'):
        if statement.strip():
            cursor.execute(statement)


def migrate():
    init_orm()
    db = get_db()
    cursor = db.cursor()
    try:
        migrate_cursor(cursor)
        db.commit()
    finally:
        cursor.close()
        db.close()
    print('Tareas diarias: tablas y catalogo inicial creados.')


if __name__ == '__main__':
    migrate()
