"""Amplía las periodicidades sin modificar los planes ni asignaciones existentes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db import init_orm
from extensions import get_db


def migrate_cursor(cursor):
    # Mantener los tres valores originales en su posición dentro del ENUM.
    values = "'diaria','semanal','mensual','quincenal','bimestral','trimestral','semestral','anual'"
    for table in ('td_catalogo', 'td_filas'):
        cursor.execute(f"SHOW COLUMNS FROM {table} LIKE 'frecuencia'")
        column = cursor.fetchone()
        if column and 'quincenal' not in column[1]:
            default = " DEFAULT 'diaria'" if table == 'td_catalogo' else ''
            cursor.execute(f'ALTER TABLE {table} MODIFY COLUMN frecuencia ENUM({values}) NOT NULL{default}')
        cursor.execute(f"SHOW COLUMNS FROM {table} LIKE 'fecha_referencia'")
        if not cursor.fetchone():
            cursor.execute(f'ALTER TABLE {table} ADD COLUMN fecha_referencia DATE NULL')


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
    print('Periodicidades de tareas ampliadas a ocho opciones.')


if __name__ == '__main__':
    migrate()
