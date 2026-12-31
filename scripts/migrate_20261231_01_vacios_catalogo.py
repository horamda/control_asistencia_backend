"""Extensible container catalog and plan budgets; preserve legacy codes/history."""
def migrate_cursor(c):
    c.execute('''CREATE TABLE IF NOT EXISTS cv_tipos (
        id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, empresa_id INT NOT NULL,
        codigo VARCHAR(64) NOT NULL, nombre VARCHAR(100) NOT NULL,
        descripcion VARCHAR(500) NOT NULL DEFAULT '', activo TINYINT NOT NULL DEFAULT 1,
        revision INT NOT NULL DEFAULT 0, creado_por INT NULL, creado_at DATETIME NOT NULL,
        UNIQUE KEY uq_cv_tipo_codigo (empresa_id,codigo),
        UNIQUE KEY uq_cv_tipo_nombre (empresa_id,nombre)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
    c.execute('''CREATE TABLE IF NOT EXISTS cv_tipos_eventos (
        id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, tipo_id BIGINT UNSIGNED NOT NULL,
        actor_id INT NOT NULL, accion VARCHAR(30) NOT NULL, datos TEXT NOT NULL,
        creado_at DATETIME NOT NULL, FOREIGN KEY (tipo_id) REFERENCES cv_tipos(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
    for code, name in [('propios','Propios'),('competencia','Competencia'),('mixtos','Mixtos')]:
        c.execute('''INSERT IGNORE INTO cv_tipos (empresa_id,codigo,nombre,creado_at)
            SELECT id,%s,%s,NOW() FROM empresas''', (code,name))
    for table in ('cv_planes','cv_tareas','cv_tramos','cv_objetivos'):
        c.execute(f"SHOW COLUMNS FROM {table} LIKE 'tipo'")
        column = c.fetchone()
        if str(column[1]).lower().startswith('enum'):
            null = 'NULL DEFAULT NULL' if table in ('cv_planes','cv_tareas') else 'NOT NULL'
            c.execute(f'ALTER TABLE {table} MODIFY COLUMN tipo VARCHAR(64) {null}')
    c.execute("SHOW COLUMNS FROM cv_tareas LIKE 'tipo_nombre'")
    if not c.fetchone():
        c.execute('ALTER TABLE cv_tareas ADD COLUMN tipo_nombre VARCHAR(100) NULL')
    c.execute('''UPDATE cv_tareas t JOIN cv_tipos k ON k.empresa_id=t.empresa_id AND k.codigo=t.tipo
        SET t.tipo_nombre=k.nombre WHERE t.tipo_nombre IS NULL''')
    c.execute('''CREATE TABLE IF NOT EXISTS cv_plan_tipos (
        plan_id BIGINT UNSIGNED NOT NULL, tipo VARCHAR(64) NOT NULL,
        pallets_disponibles INT UNSIGNED NOT NULL,
        PRIMARY KEY (plan_id,tipo), FOREIGN KEY (plan_id) REFERENCES cv_planes(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
    for kind in ('propios','competencia','mixtos'):
        c.execute(f'''INSERT IGNORE INTO cv_plan_tipos (plan_id,tipo,pallets_disponibles)
            SELECT id,%s,pallets_{kind} FROM cv_planes WHERE pallets_{kind} IS NOT NULL''', (kind,))
