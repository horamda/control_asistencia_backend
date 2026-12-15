"""Migración aditiva y repetible. Ejecutar antes de publicar el módulo."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from db import init_orm
from extensions import get_db


def migrate():
    init_orm()
    db = get_db()
    cursor = db.cursor()
    try:
        sql = (ROOT / 'migrations/20261215_01_clasificacion_vacios.sql').read_text(encoding='utf-8')
        for statement in sql.split(';'):
            if statement.strip():
                cursor.execute(statement)
        db.commit()
    finally:
        cursor.close()
        db.close()
    print('Clasificación de vacíos: migración aplicada. Asigne permisos en el panel.')


if __name__ == '__main__':
    migrate()
