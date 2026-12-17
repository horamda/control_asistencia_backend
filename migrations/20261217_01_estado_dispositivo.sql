ALTER TABLE mobile_sesiones
    ADD COLUMN bateria_pct TINYINT UNSIGNED NULL,
    ADD COLUMN estado_carga VARCHAR(24) NULL,
    ADD COLUMN wifi TINYINT(1) NULL,
    ADD COLUMN fecha_estado DATETIME NULL;
