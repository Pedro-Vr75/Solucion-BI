-- Consultas para revisar solucion_bi.db en DB Browser for SQLite (pestaña "Ejecutar SQL")

-- 1. Totales que deben coincidir con las fuentes (23.726 camas, 1.132.667 egresos, 17.966.573 hab.)
SELECT SUM(camas_disponibles) AS camas, SUM(egresos) AS egresos, SUM(pob_total) AS poblacion
FROM canton_integrado;

-- 2. Camas por sector (INEC: 14.328 públicas y 9.398 privadas)
SELECT SUM(camas_publicas) AS publicas, SUM(camas_privadas) AS privadas FROM canton_integrado;

-- 3. Establecimientos sin cantón asignado (debe dar 0)
SELECT COUNT(*) FROM establecimiento WHERE cod_canton IS NULL;

-- 4. Nombres corregidos con el diccionario de equivalencias
SELECT DISTINCT provincia, canton_original, canton, cod_canton
FROM establecimiento WHERE metodo_asignacion = 'equivalencia';

-- 5. Provincias ordenadas por camas por cada 10.000 habitantes
SELECT provincia, pob_total, camas_disponibles, camas_por_10k_hab, pct_ocupacion
FROM v_provincia ORDER BY camas_por_10k_hab;

-- 6. Cantones con internación y menos camas por cada 10.000 habitantes
SELECT provincia, canton, pob_total, camas_disponibles, camas_por_10k_hab
FROM canton_integrado WHERE tiene_internacion = 1
ORDER BY camas_por_10k_hab LIMIT 15;

-- 7. Cantones más poblados sin ningún establecimiento con internación
SELECT provincia, canton, pob_total FROM canton_integrado
WHERE tiene_internacion = 0 ORDER BY pob_total DESC LIMIT 15;

-- 8. Bitácora de la carga
SELECT * FROM etl_bitacora;
