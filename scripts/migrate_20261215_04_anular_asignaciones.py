"""Anulación administrativa persistente de tareas y clasificación de vacíos."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db import init_orm
from extensions import get_db


def migrate_cursor(cursor):
    cursor.execute("SHOW COLUMNS FROM cv_tareas LIKE 'estado'")
    state = cursor.fetchone()
    if state and 'cancelada' not in state[1]:
        cursor.execute("ALTER TABLE cv_tareas MODIFY COLUMN estado ENUM('pendiente','en_curso','pausada','finalizada','aprobada','cancelada') NOT NULL DEFAULT 'pendiente'")
    for table in ('cv_tareas', 'td_asignaciones'):
        for name, definition in [('motivo_anulacion', 'VARCHAR(2000) NULL'), ('anulada_at', 'DATETIME(6) NULL'), ('anulada_por', 'INT NULL')]:
            cursor.execute(f"SHOW COLUMNS FROM {table} LIKE '{name}'")
            if not cursor.fetchone():
                cursor.execute(f'ALTER TABLE {table} ADD COLUMN {name} {definition}')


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
    print('Anulacion de asignaciones habilitada en ambos modulos.')


if __name__ == '__main__':
    migrate()
