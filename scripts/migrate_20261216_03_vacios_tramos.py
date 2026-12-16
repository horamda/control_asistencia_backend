"""Tramos reales por tipo y versiones de objetivos; no reinterpreta el historial."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db import init_orm
from extensions import get_db


def migrate_cursor(c):
    c.execute('''CREATE TABLE IF NOT EXISTS cv_objetivos (
        id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, empresa_id INT NOT NULL,
        tipo ENUM('propios','competencia','mixtos') NOT NULL,
        pallets_hora DECIMAL(10,3) NULL, creado_at DATETIME(6) NOT NULL,
        creado_por INT NOT NULL, KEY idx_cv_objetivo (empresa_id,tipo,id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
    c.execute('''CREATE TABLE IF NOT EXISTS cv_tramos (
        id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, tarea_id BIGINT UNSIGNED NOT NULL,
        tipo ENUM('propios','competencia','mixtos') NOT NULL,
        inicio DATETIME(6) NOT NULL, fin DATETIME(6) NULL, cajones_reales INT UNSIGNED NULL,
        observacion VARCHAR(2000) NOT NULL DEFAULT '',
        tarea_abierta BIGINT UNSIGNED GENERATED ALWAYS AS (CASE WHEN fin IS NULL THEN tarea_id ELSE NULL END) STORED,
        UNIQUE KEY uq_cv_tramo_abierto (tarea_abierta),
        FOREIGN KEY (tarea_id) REFERENCES cv_tareas(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
    for table, column, definition in (
        ('cv_tareas', 'modo_registro', "VARCHAR(20) NOT NULL DEFAULT 'historico'"),
        ('cv_tareas', 'objetivos_snapshot', 'TEXT NULL'),
        ('cv_pausas', 'tramo_id', 'BIGINT UNSIGNED NULL'),
        ('cv_reportes', 'tramo_id', 'BIGINT UNSIGNED NULL'),
    ):
        c.execute(f"SHOW COLUMNS FROM {table} LIKE '{column}'")
        if not c.fetchone():
            c.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
    for table in ('cv_pausas', 'cv_reportes'):
        c.execute('''SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS
            WHERE CONSTRAINT_SCHEMA=DATABASE() AND TABLE_NAME=%s AND CONSTRAINT_NAME=%s''',
            (table, f'fk_{table}_tramo'))
        if not c.fetchone():
            c.execute(f'ALTER TABLE {table} ADD CONSTRAINT fk_{table}_tramo FOREIGN KEY (tramo_id) REFERENCES cv_tramos(id)')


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
    print('Tramos y objetivos habilitados; historial conservado.')


if __name__ == '__main__':
    migrate()
