"""Vincula el objetivo general de vacíos al catálogo de KPIs existente."""
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db import init_orm
from extensions import get_db


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.lower()) if not unicodedata.combining(c)).strip()


def migrate_cursor(c):
    c.execute('''CREATE TABLE IF NOT EXISTS cv_configuracion_kpi (
        empresa_id INT PRIMARY KEY, kpi_id INT UNSIGNED NULL,
        revision INT NOT NULL DEFAULT 0, actualizado_por INT NULL,
        actualizado_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (kpi_id) REFERENCES kpis_definicion(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
    c.execute('SELECT empresa_id,id,nombre FROM kpis_definicion WHERE activo=1')
    matches = {}
    for company, kid, name in c.fetchall():
        if normalized(name) == 'clasificacion de vacios':
            matches.setdefault(company, []).append(kid)
    for company, ids in matches.items():
        if len(ids) == 1:
            c.execute('INSERT IGNORE INTO cv_configuracion_kpi (empresa_id,kpi_id) VALUES (%s,%s)', (company, ids[0]))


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
