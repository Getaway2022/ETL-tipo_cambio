-- Esquema de referencia. El pipeline también lo crea solo (SQLAlchemy create_all).

CREATE TABLE IF NOT EXISTS tipo_cambio (
    fecha           DATE PRIMARY KEY,
    compra          NUMERIC(8, 4) NOT NULL,
    venta           NUMERIC(8, 4) NOT NULL,
    spread          NUMERIC(8, 4) NOT NULL,
    fuente          VARCHAR(50)   NOT NULL,
    actualizado_en  TIMESTAMPTZ   NOT NULL
);

-- Vista pensada para Power BI: variación diaria y promedio móvil de 5 días hábiles.
CREATE OR REPLACE VIEW v_tipo_cambio_analitica AS
SELECT
    fecha,
    compra,
    venta,
    spread,
    ROUND((venta / LAG(venta) OVER (ORDER BY fecha) - 1) * 100, 3) AS variacion_pct,
    ROUND(AVG(venta) OVER (ORDER BY fecha ROWS BETWEEN 4 PRECEDING AND CURRENT ROW), 4)
        AS venta_promedio_5d,
    EXTRACT(YEAR FROM fecha)::INT  AS anio,
    EXTRACT(MONTH FROM fecha)::INT AS mes
FROM tipo_cambio;
