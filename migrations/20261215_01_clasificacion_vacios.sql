CREATE TABLE IF NOT EXISTS cv_planes (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 empresa_id INT NOT NULL, sucursal_id INT NOT NULL, fecha DATE NOT NULL,
 tipo ENUM('propios','competencia','mixtos') NULL DEFAULT NULL,
 pallets_disponibles INT UNSIGNED NOT NULL,
 procedencia VARCHAR(500) NOT NULL DEFAULT '',
 creado_por INT NOT NULL, creado_at DATETIME(6) NOT NULL,
 KEY idx_cv_plan (empresa_id, fecha, sucursal_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS cv_motivos (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, empresa_id INT NOT NULL,
 nombre VARCHAR(100) NOT NULL, requiere_observacion TINYINT NOT NULL DEFAULT 0,
 activo TINYINT NOT NULL DEFAULT 1,
 UNIQUE KEY uq_cv_motivo (empresa_id, nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS cv_tareas (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 plan_id BIGINT UNSIGNED NOT NULL, empresa_id INT NOT NULL, empleado_id INT NOT NULL,
 empleado_nombre VARCHAR(255) NOT NULL, pallets_asignados INT UNSIGNED NOT NULL,
 tipo ENUM('propios','competencia','mixtos') NULL DEFAULT NULL,
 estado ENUM('pendiente','en_curso','pausada','finalizada','aprobada') NOT NULL DEFAULT 'pendiente',
 inicio DATETIME(6) NULL, fin DATETIME(6) NULL, cajones_reales INT UNSIGNED NULL,
 observacion_cierre TEXT NULL, revision INT NOT NULL DEFAULT 0,
 empleado_activo INT GENERATED ALWAYS AS (CASE WHEN estado IN ('en_curso','pausada') THEN empleado_id ELSE NULL END) STORED,
 UNIQUE KEY uq_cv_activa (empresa_id, empleado_activo),
 UNIQUE KEY uq_cv_asignacion (plan_id, empleado_id),
 KEY idx_cv_empleado (empresa_id, empleado_id, estado),
 FOREIGN KEY (plan_id) REFERENCES cv_planes(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS cv_pausas (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, tarea_id BIGINT UNSIGNED NOT NULL,
 motivo_id BIGINT UNSIGNED NOT NULL, motivo_nombre VARCHAR(100) NOT NULL,
 observacion VARCHAR(2000) NOT NULL, inicio DATETIME(6) NOT NULL, fin DATETIME(6) NULL,
 tarea_abierta BIGINT UNSIGNED GENERATED ALWAYS AS (CASE WHEN fin IS NULL THEN tarea_id ELSE NULL END) STORED,
 UNIQUE KEY uq_cv_pausa (tarea_abierta),
 FOREIGN KEY (tarea_id) REFERENCES cv_tareas(id), FOREIGN KEY (motivo_id) REFERENCES cv_motivos(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS cv_reportes (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, tarea_id BIGINT UNSIGNED NOT NULL,
 tipo ENUM('faltante','observacion') NOT NULL, descripcion VARCHAR(2000) NOT NULL,
 cantidad INT UNSIGNED NULL, unidad ENUM('envases','cajones') NULL,
 camion VARCHAR(120) NOT NULL DEFAULT '', cliente VARCHAR(200) NOT NULL DEFAULT '',
 referencia VARCHAR(120) NOT NULL DEFAULT '',
 estado ENUM('pendiente','confirmado','descartado') NOT NULL DEFAULT 'pendiente',
 resolucion VARCHAR(2000) NOT NULL DEFAULT '', creado_at DATETIME(6) NOT NULL,
 FOREIGN KEY (tarea_id) REFERENCES cv_tareas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS cv_fotos (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, reporte_id BIGINT UNSIGNED NOT NULL,
 contenido MEDIUMBLOB NOT NULL, FOREIGN KEY (reporte_id) REFERENCES cv_reportes(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS cv_eventos (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, tarea_id BIGINT UNSIGNED NOT NULL,
 actor_tipo VARCHAR(20) NOT NULL, actor_id INT NOT NULL, accion VARCHAR(40) NOT NULL,
 datos TEXT NOT NULL, creado_at DATETIME(6) NOT NULL,
 envio_id VARCHAR(36) NULL, envio_hash CHAR(64) NULL,
 UNIQUE KEY uq_cv_envio (tarea_id, envio_id),
 FOREIGN KEY (tarea_id) REFERENCES cv_tareas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT IGNORE INTO cv_motivos (empresa_id, nombre, requiere_observacion)
 SELECT id, 'Desayuno', 0 FROM empresas;
INSERT IGNORE INTO cv_motivos (empresa_id, nombre, requiere_observacion)
 SELECT id, 'Hidratación', 0 FROM empresas;
INSERT IGNORE INTO cv_motivos (empresa_id, nombre, requiere_observacion)
 SELECT id, 'Atención de puerta', 0 FROM empresas;
INSERT IGNORE INTO cv_motivos (empresa_id, nombre, requiere_observacion)
 SELECT id, 'Otros', 1 FROM empresas;
