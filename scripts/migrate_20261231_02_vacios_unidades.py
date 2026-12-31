"""Preserve existing pallet quantities; allow fractions and remember input units."""


def migrate_cursor(c):
    columns = {'cv_planes': ('pallets_disponibles', 'pallets_propios', 'pallets_competencia', 'pallets_mixtos'),
               'cv_tareas': ('pallets_asignados',), 'cv_plan_tipos': ('pallets_disponibles',)}
    for table, names in columns.items():
        for name in names:
            c.execute(f"SHOW COLUMNS FROM {table} LIKE '{name}'")
            col = c.fetchone()
            if not str(col[1]).lower().startswith('decimal(14,2)'):
                nullable = 'NULL DEFAULT NULL' if col[2] == 'YES' else 'NOT NULL'
                c.execute(f'ALTER TABLE {table} MODIFY COLUMN {name} DECIMAL(14,2) UNSIGNED {nullable}')
    for table, name in [('cv_planes', 'unidad_carga'), ('cv_tareas', 'unidad_asignacion')]:
        c.execute(f"SHOW COLUMNS FROM {table} LIKE '{name}'")
        if not c.fetchone():
            c.execute(f"ALTER TABLE {table} ADD COLUMN {name} VARCHAR(10) NOT NULL DEFAULT 'pallets'")
