CREATE TABLE IF NOT EXISTS td_catalogo (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, empresa_id INT NOT NULL,
 nombre VARCHAR(120) NOT NULL, instrucciones TEXT NOT NULL,
 frecuencia ENUM('diaria','semanal','mensual') NOT NULL DEFAULT 'diaria',
 dia_mes TINYINT UNSIGNED NULL, foto_requerida TINYINT NOT NULL DEFAULT 1,
 unidad VARCHAR(40) NOT NULL DEFAULT '', prioridad ENUM('normal','alta') NOT NULL DEFAULT 'normal',
 activo TINYINT NOT NULL DEFAULT 1, revision INT NOT NULL DEFAULT 0,
 UNIQUE KEY uq_td_nombre (empresa_id,nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS td_planes (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, empresa_id INT NOT NULL, sucursal_id INT NOT NULL,
 semana DATE NOT NULL, repetir TINYINT NOT NULL DEFAULT 0, revision INT NOT NULL DEFAULT 0,
 creado_por INT NULL, creado_at DATETIME(6) NOT NULL,
 UNIQUE KEY uq_td_semana (empresa_id,sucursal_id,semana)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS td_filas (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, plan_id BIGINT UNSIGNED NOT NULL,
 clave CHAR(36) NOT NULL, empleado_id INT NOT NULL, catalogo_id BIGINT UNSIGNED NOT NULL,
 dias TINYINT UNSIGNED NOT NULL DEFAULT 0, lugar VARCHAR(200) NOT NULL DEFAULT '',
 cantidad INT UNSIGNED NULL, frecuencia ENUM('diaria','semanal','mensual') NOT NULL,
 dia_mes TINYINT UNSIGNED NULL, activo TINYINT NOT NULL DEFAULT 1,
 UNIQUE KEY uq_td_fila (plan_id,clave), FOREIGN KEY (plan_id) REFERENCES td_planes(id),
 FOREIGN KEY (catalogo_id) REFERENCES td_catalogo(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS td_asignaciones (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, empresa_id INT NOT NULL, sucursal_id INT NOT NULL,
 fila_id BIGINT UNSIGNED NOT NULL, empleado_id INT NOT NULL, catalogo_id BIGINT UNSIGNED NOT NULL,
 empleado_nombre VARCHAR(255) NOT NULL, tarea_nombre VARCHAR(120) NOT NULL, instrucciones TEXT NOT NULL,
 fecha DATE NOT NULL, lugar VARCHAR(200) NOT NULL, cantidad INT UNSIGNED NULL, cantidad_real INT UNSIGNED NULL,
 unidad VARCHAR(40) NOT NULL, foto_requerida TINYINT NOT NULL, prioridad ENUM('normal','alta') NOT NULL,
 estado ENUM('pendiente','en_curso','pausada','finalizada','aprobada','cancelada','devuelta') NOT NULL DEFAULT 'pendiente',
 resultado ENUM('completa','incompleta','no_realizada') NULL,
 visto_at DATETIME(6) NULL, inicio DATETIME(6) NULL, fin DATETIME(6) NULL,
 segundos_acumulados BIGINT UNSIGNED NOT NULL DEFAULT 0, segundos_pausa_acumulados BIGINT UNSIGNED NOT NULL DEFAULT 0,
 intento INT NOT NULL DEFAULT 1, revision INT NOT NULL DEFAULT 0,
 observacion_cierre TEXT NULL, revision_nota TEXT NULL,
 empleado_activo INT GENERATED ALWAYS AS (CASE WHEN estado IN ('en_curso','pausada') THEN empleado_id ELSE NULL END) STORED,
 UNIQUE KEY uq_td_activa (empresa_id,empleado_activo), UNIQUE KEY uq_td_ocurrencia (fila_id,fecha),
 KEY idx_td_empleado (empresa_id,empleado_id,fecha), KEY idx_td_fecha (empresa_id,fecha,sucursal_id),
 FOREIGN KEY (fila_id) REFERENCES td_filas(id), FOREIGN KEY (catalogo_id) REFERENCES td_catalogo(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS td_pausas (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, asignacion_id BIGINT UNSIGNED NOT NULL,
 intento INT NOT NULL, motivo_id BIGINT UNSIGNED NOT NULL, motivo_nombre VARCHAR(100) NOT NULL,
 observacion VARCHAR(2000) NOT NULL, inicio DATETIME(6) NOT NULL, fin DATETIME(6) NULL,
 tarea_abierta BIGINT UNSIGNED GENERATED ALWAYS AS (CASE WHEN fin IS NULL THEN asignacion_id ELSE NULL END) STORED,
 UNIQUE KEY uq_td_pausa (tarea_abierta), FOREIGN KEY (asignacion_id) REFERENCES td_asignaciones(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS td_evidencias (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, asignacion_id BIGINT UNSIGNED NOT NULL,
 intento INT NOT NULL, observacion VARCHAR(2000) NOT NULL, creado_at DATETIME(6) NOT NULL,
 FOREIGN KEY (asignacion_id) REFERENCES td_asignaciones(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS td_fotos (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, evidencia_id BIGINT UNSIGNED NOT NULL,
 contenido MEDIUMBLOB NOT NULL, FOREIGN KEY (evidencia_id) REFERENCES td_evidencias(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS td_auditoria (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, empresa_id INT NOT NULL,
 entidad VARCHAR(20) NOT NULL, entidad_id BIGINT UNSIGNED NOT NULL,
 actor_tipo VARCHAR(20) NOT NULL, actor_id INT NULL, accion VARCHAR(40) NOT NULL,
 datos MEDIUMTEXT NOT NULL, creado_at DATETIME(6) NOT NULL,
 envio_id CHAR(36) NULL, envio_hash CHAR(64) NULL,
 UNIQUE KEY uq_td_envio (entidad,entidad_id,envio_id), KEY idx_td_audit (empresa_id,entidad,entidad_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT IGNORE INTO td_catalogo (empresa_id,nombre,instrucciones,frecuencia,foto_requerida)
 SELECT id,'Limpieza de baños','Limpiar y dejar el sector en condiciones. Adjuntar evidencia al finalizar.','diaria',1 FROM empresas;
INSERT IGNORE INTO td_catalogo (empresa_id,nombre,instrucciones,frecuencia,foto_requerida)
 SELECT id,'Cortar el pasto','Realizar el corte en el lugar asignado y retirar los residuos.','semanal',1 FROM empresas;
INSERT IGNORE INTO td_catalogo (empresa_id,nombre,instrucciones,frecuencia,foto_requerida,unidad)
 SELECT id,'Reempaque de productos','Reempacar los productos indicados e informar la cantidad realizada.','diaria',1,'cajas' FROM empresas;
INSERT IGNORE INTO td_catalogo (empresa_id,nombre,instrucciones,frecuencia,foto_requerida)
 SELECT id,'Barrer el depósito','Barrer el lugar asignado y retirar los residuos.','diaria',1 FROM empresas;
