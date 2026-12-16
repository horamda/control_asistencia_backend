"""Horarios opcionales y ocurrencias independientes por fila, fecha y hora."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db import init_orm
from extensions import get_db


def migrate_cursor(cursor):
    for table in ('td_catalogo', 'td_filas'):
        cursor.execute(f"SHOW COLUMNS FROM {table} LIKE 'horarios'")
        if not cursor.fetchone():
            cursor.execute(f'ALTER TABLE {table} ADD COLUMN horarios TEXT NULL')
    cursor.execute("SHOW COLUMNS FROM td_asignaciones LIKE 'hora_programada'")
    if not cursor.fetchone():
        cursor.execute('ALTER TABLE td_asignaciones ADD COLUMN hora_programada VARCHAR(5) NULL')
    cursor.execute("SHOW COLUMNS FROM td_asignaciones LIKE 'horario_clave'")
    if not cursor.fetchone():
        cursor.execute("ALTER TABLE td_asignaciones ADD COLUMN horario_clave VARCHAR(5) GENERATED ALWAYS AS (COALESCE(hora_programada,'')) STORED")
    cursor.execute("SHOW INDEX FROM td_asignaciones WHERE Key_name='uq_td_ocurrencia_hora'")
    if not cursor.fetchall():
        cursor.execute('ALTER TABLE td_asignaciones ADD UNIQUE KEY uq_td_ocurrencia_hora (fila_id,fecha,horario_clave)')
    # El nuevo índice también sostiene la FK de fila_id, antes de retirar el anterior.
    cursor.execute("SHOW INDEX FROM td_asignaciones WHERE Key_name='uq_td_ocurrencia'")
    if cursor.fetchall():
        cursor.execute('ALTER TABLE td_asignaciones DROP INDEX uq_td_ocurrencia')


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
    print('Horarios multiples habilitados. Asignaciones anteriores conservadas sin hora.')


if __name__ == '__main__':
    migrate()
