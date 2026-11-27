"""
Actividad 3 - Proceso ETL
Proyecto: Solución BI - Capacidad hospitalaria vs. población por cantón (Ecuador 2024)

Qué hace este script:
  1. EXTRAE  el CSV de camas y la hoja 3.3 del Excel de proyecciones de población.
  2. TRANSFORMA cada fuente por separado (limpieza, normalización, cambio de formato).
  3. INTEGRA  ambas fuentes por el código de cantón (cod_canton).
  4. CARGA   el resultado en una base SQLite (datos_resultantes/solucion_bi.db) y en CSV.

Uso (desde la raíz del repositorio):
    python scripts_etl/02_etl_integracion.py
"""
from pathlib import Path
from datetime import datetime
import sqlite3
import unicodedata
import re

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
FUENTE = RAIZ / "datos_fuente"
SALIDA = RAIZ / "datos_resultantes"
SALIDA.mkdir(exist_ok=True)

CAMAS_CSV = FUENTE / "inec_camas_hospitalarias_2024.csv"
POB_XLSX = FUENTE / "Tabulados_Estimacion_Proyeccion_v2.xlsx"
HOJA_POB = "3.3"
ANIO = 2024
DB = SALIDA / "solucion_bi.db"

# Nombres del registro de camas que no coinciden con el catálogo oficial ni
# siquiera después de normalizar. Clave: (provincia, cantón) tal como vienen en camas.
EQUIVALENCIAS = {
    ("Guayas", "Crnel. Marcelino Maridueña"): "0923",                  # abreviatura
    ("Guayas", "Empalme"): "0908",                                     # oficial: El Empalme
    ("Imbabura", "Cotacahi"): "1003",                                  # error de digitación
    ("Orellana", "Orellana"): "2201",                                  # oficial: Francisco de Orellana
    ("Pichincha", "Quito"): "1701",                                    # oficial: Distrito Metropolitano de Quito
    ("Santo Domingo de los Tsáchilas", "La Condordia"): "2302",        # error de digitación
}

ETAPAS = {
    "Niñas/os de 0 a 11 años": "pob_0_11",
    "Adolescentes de 12 a 17 años": "pob_12_17",
    "Jóvenes de 18 a 29 años": "pob_18_29",
    "Adultas/os de 30 a 64 años": "pob_30_64",
    "Adultas/os mayores de 65 años o más": "pob_65_mas",
}

COLUMNAS_CAMAS = {
    "prov_ubi": "provincia",
    "cant_ubi": "canton",
    "parr_ubi": "parroquia",
    "area_ubi": "area",
    "clase": "clase",
    "tipo": "tipo",
    "entidad": "entidad",
    "sector": "sector",
    "camas_dnor": "camas_dotacion",
    "camas_disp": "camas_disponibles",
    "dias_cdis": "dias_cama_disponibles",
    "dia_estad": "dias_estada",
    "totegres": "egresos",
    "falmen48": "fallecidos_menos_48h",
    "falmas48": "fallecidos_48h_mas",
}


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}")


def normalizar(texto):
    """Clave de comparación: mayúsculas, sin tildes y con un solo espacio entre palabras."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", t).strip().upper()


# ---------------------------------------------------------------------------
# 1. EXTRACCIÓN
# ---------------------------------------------------------------------------
def extraer():
    camas = pd.read_csv(CAMAS_CSV, sep=";", encoding="utf-8-sig")
    log(f"Extraído camas: {camas.shape[0]} filas x {camas.shape[1]} columnas")
    pob_raw = pd.read_excel(POB_XLSX, sheet_name=HOJA_POB, header=None, dtype=object)
    log(f"Extraído población (hoja {HOJA_POB}): {pob_raw.shape[0]} filas x {pob_raw.shape[1]} columnas")
    return camas, pob_raw


# ---------------------------------------------------------------------------
# 2. TRANSFORMACIÓN
# ---------------------------------------------------------------------------
def transformar_poblacion(raw):
    # Encabezados: fila 14 = año (celdas combinadas -> se rellenan hacia la derecha), fila 15 = sexo
    anios = raw.iloc[13].ffill()
    sexos = raw.iloc[14]
    datos = raw.iloc[15:, 1:].copy()                      # se descarta la columna A (vacía)
    datos.columns = ["cod_prov", "provincia", "cod_canton", "canton", "etapa_vida"] + [
        f"{int(a)}|{str(s).strip()}" for a, s in zip(anios[6:], sexos[6:])
    ]
    # Fuera filas de total nacional y nota (no tienen código de cantón)
    datos = datos[datos["cod_canton"].notna()].copy()
    for c in ["cod_prov", "provincia", "cod_canton", "canton", "etapa_vida"]:
        datos[c] = datos[c].astype(str).str.strip()
    datos["cod_prov"] = datos["cod_prov"].str.zfill(2)
    datos["cod_canton"] = datos["cod_canton"].str.zfill(4)

    # Formato ancho -> largo, y solo el año de análisis
    largo = datos.melt(id_vars=["cod_prov", "provincia", "cod_canton", "canton", "etapa_vida"],
                       var_name="anio_sexo", value_name="poblacion")
    largo[["anio", "sexo"]] = largo["anio_sexo"].str.split("|", expand=True)
    largo["anio"] = largo["anio"].astype(int)
    largo["poblacion"] = pd.to_numeric(largo["poblacion"]).astype(int)
    largo = largo[largo["anio"] == ANIO]

    dim_canton = (datos[["cod_canton", "cod_prov", "provincia", "canton"]]
                  .drop_duplicates().sort_values("cod_canton").reset_index(drop=True))

    # Una fila por cantón: total por sexo + población por etapa (sin la fila "Total" para no duplicar)
    tot = largo[largo["etapa_vida"] == "Total"].pivot(index="cod_canton", columns="sexo", values="poblacion")
    tot = tot.rename(columns={"Total": "pob_total", "Hombre": "pob_hombres", "Mujer": "pob_mujeres"})
    etapas = (largo[(largo["etapa_vida"] != "Total") & (largo["sexo"] == "Total")]
              .assign(etapa=lambda d: d["etapa_vida"].map(ETAPAS))
              .pivot(index="cod_canton", columns="etapa", values="poblacion"))
    poblacion = (tot[["pob_total", "pob_hombres", "pob_mujeres"]]
                 .join(etapas[list(ETAPAS.values())]).reset_index())
    poblacion.insert(1, "anio", ANIO)
    log(f"Población transformada: {len(dim_canton)} cantones, {poblacion.pob_total.sum():,} habitantes en {ANIO}")
    return dim_canton, poblacion


def transformar_camas(camas, dim_canton):
    df = camas[list(COLUMNAS_CAMAS)].rename(columns=COLUMNAS_CAMAS).copy()

    # Limpieza de texto: espacios al inicio/fin y espacios dobles
    for c in ["provincia", "canton", "parroquia", "area", "clase", "tipo", "entidad", "sector"]:
        df[c] = df[c].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)

    # Tipos numéricos explícitos
    num = [v for v in COLUMNAS_CAMAS.values() if v not in
           ("provincia", "canton", "parroquia", "area", "clase", "tipo", "entidad", "sector")]
    df[num] = df[num].apply(pd.to_numeric).astype(int)

    # Identificador propio (la fuente no trae uno)
    df.insert(0, "id_establecimiento", range(1, len(df) + 1))

    # Asignación de cod_canton: (a) equivalencias manuales, (b) nombre normalizado
    cat = dim_canton.assign(_p=dim_canton.provincia.map(normalizar), _c=dim_canton.canton.map(normalizar))
    clave = dict(zip(zip(cat._p, cat._c), cat.cod_canton))
    df["cod_canton"] = [
        EQUIVALENCIAS.get((p, c)) or clave.get((normalizar(p), normalizar(c)))
        for p, c in zip(df.provincia, df.canton)
    ]
    df["metodo_asignacion"] = [
        "equivalencia" if (p, c) in EQUIVALENCIAS else "nombre_normalizado"
        for p, c in zip(df.provincia, df.canton)
    ]
    sin_codigo = df["cod_canton"].isna().sum()
    if sin_codigo:
        raise ValueError(f"{sin_codigo} establecimientos quedaron sin cod_canton")

    # El nombre del cantón queda el oficial; el original se guarda para trazabilidad
    df = df.rename(columns={"canton": "canton_original"})
    df = df.merge(dim_canton[["cod_canton", "canton"]], on="cod_canton", how="left")

    # Categorías estandarizadas
    df["sector_grupo"] = df["sector"].map(lambda s: "Público" if s == "Público" else "Privado")

    # Banderas de calidad (se conservan los registros, solo se marcan)
    df["flag_disp_mayor_dotacion"] = (df.camas_disponibles > df.camas_dotacion).astype(int)
    df["flag_ocupacion_mayor_100"] = (df.dias_estada > df.dias_cama_disponibles).astype(int)
    df["fallecidos"] = df.fallecidos_menos_48h + df.fallecidos_48h_mas

    orden = ["id_establecimiento", "cod_canton", "provincia", "canton", "canton_original", "metodo_asignacion",
             "parroquia", "area", "clase", "tipo", "entidad", "sector", "sector_grupo",
             "camas_dotacion", "camas_disponibles", "dias_cama_disponibles", "dias_estada", "egresos",
             "fallecidos_menos_48h", "fallecidos_48h_mas", "fallecidos",
             "flag_disp_mayor_dotacion", "flag_ocupacion_mayor_100"]
    df = df[orden]
    log(f"Camas transformadas: {len(df)} establecimientos, "
        f"{(df.metodo_asignacion == 'equivalencia').sum()} asignados por equivalencia manual")
    return df


# ---------------------------------------------------------------------------
# 3. INTEGRACIÓN
# ---------------------------------------------------------------------------
def integrar(dim_canton, poblacion, estab):
    medidas = ["camas_disponibles", "camas_dotacion", "dias_cama_disponibles", "dias_estada", "egresos", "fallecidos"]

    por_canton = estab.groupby("cod_canton").agg(
        n_establecimientos=("id_establecimiento", "count"), **{m: (m, "sum") for m in medidas})
    publicas = estab[estab.sector_grupo == "Público"].groupby("cod_canton").camas_disponibles.sum()
    por_canton["camas_publicas"] = publicas
    por_canton = por_canton.fillna({"camas_publicas": 0})
    por_canton["camas_privadas"] = por_canton.camas_disponibles - por_canton.camas_publicas

    # Base = población (221 cantones). LEFT JOIN para no perder cantones sin hospitales.
    canton = (dim_canton.merge(poblacion, on="cod_canton", how="left")
              .merge(por_canton.reset_index(), on="cod_canton", how="left"))
    cols_cero = ["n_establecimientos", "camas_publicas", "camas_privadas"] + medidas
    canton[cols_cero] = canton[cols_cero].fillna(0).astype(int)
    canton["tiene_internacion"] = (canton.n_establecimientos > 0).astype(int)

    # Indicadores
    con_camas = canton.camas_disponibles > 0
    canton["camas_por_10k_hab"] = (canton.camas_disponibles / canton.pob_total * 10_000).round(2)
    canton["egresos_por_1k_hab"] = (canton.egresos / canton.pob_total * 1_000).round(2)
    canton["pct_ocupacion"] = (canton.dias_estada / canton.dias_cama_disponibles * 100).where(con_camas).round(1)
    canton["estancia_promedio_dias"] = (canton.dias_estada / canton.egresos).where(con_camas).round(2)
    canton["pob_65_por_cama"] = (canton.pob_65_mas / canton.camas_disponibles).where(con_camas).round(1)
    canton["tasa_mortalidad_hosp_pct"] = (canton.fallecidos / canton.egresos * 100).where(con_camas).round(2)

    # Desglose cantón x sector (para comparar público/privado)
    por_sector = (estab.groupby(["cod_canton", "sector"])
                  .agg(n_establecimientos=("id_establecimiento", "count"),
                       **{m: (m, "sum") for m in medidas}).reset_index())

    log(f"Integración: {len(canton)} cantones, {canton.tiene_internacion.sum()} con internación, "
        f"{(1 - canton.tiene_internacion).sum()} sin internación")
    return canton, por_sector


# ---------------------------------------------------------------------------
# 4. CARGA
# ---------------------------------------------------------------------------
DDL = """
DROP VIEW  IF EXISTS v_provincia;
DROP TABLE IF EXISTS canton_integrado;
DROP TABLE IF EXISTS camas_canton_sector;
DROP TABLE IF EXISTS establecimiento;
DROP TABLE IF EXISTS poblacion_canton;
DROP TABLE IF EXISTS dim_canton;
DROP TABLE IF EXISTS etl_bitacora;

CREATE TABLE dim_canton (
    cod_canton TEXT PRIMARY KEY,
    cod_prov   TEXT NOT NULL,
    provincia  TEXT NOT NULL,
    canton     TEXT NOT NULL
);
CREATE TABLE poblacion_canton (
    cod_canton  TEXT PRIMARY KEY REFERENCES dim_canton(cod_canton),
    anio        INTEGER NOT NULL,
    pob_total   INTEGER NOT NULL, pob_hombres INTEGER, pob_mujeres INTEGER,
    pob_0_11 INTEGER, pob_12_17 INTEGER, pob_18_29 INTEGER, pob_30_64 INTEGER, pob_65_mas INTEGER
);
CREATE TABLE establecimiento (
    id_establecimiento INTEGER PRIMARY KEY,
    cod_canton TEXT NOT NULL REFERENCES dim_canton(cod_canton),
    provincia TEXT, canton TEXT, canton_original TEXT, metodo_asignacion TEXT,
    parroquia TEXT, area TEXT, clase TEXT, tipo TEXT, entidad TEXT, sector TEXT, sector_grupo TEXT,
    camas_dotacion INTEGER, camas_disponibles INTEGER, dias_cama_disponibles INTEGER,
    dias_estada INTEGER, egresos INTEGER,
    fallecidos_menos_48h INTEGER, fallecidos_48h_mas INTEGER, fallecidos INTEGER,
    flag_disp_mayor_dotacion INTEGER, flag_ocupacion_mayor_100 INTEGER
);
CREATE TABLE camas_canton_sector (
    cod_canton TEXT REFERENCES dim_canton(cod_canton),
    sector TEXT,
    n_establecimientos INTEGER, camas_disponibles INTEGER, camas_dotacion INTEGER,
    dias_cama_disponibles INTEGER, dias_estada INTEGER, egresos INTEGER, fallecidos INTEGER,
    PRIMARY KEY (cod_canton, sector)
);
CREATE TABLE canton_integrado (
    cod_canton TEXT PRIMARY KEY REFERENCES dim_canton(cod_canton),
    cod_prov TEXT, provincia TEXT, canton TEXT, anio INTEGER,
    pob_total INTEGER, pob_hombres INTEGER, pob_mujeres INTEGER,
    pob_0_11 INTEGER, pob_12_17 INTEGER, pob_18_29 INTEGER, pob_30_64 INTEGER, pob_65_mas INTEGER,
    n_establecimientos INTEGER, camas_disponibles INTEGER, camas_dotacion INTEGER,
    dias_cama_disponibles INTEGER, dias_estada INTEGER, egresos INTEGER, fallecidos INTEGER,
    camas_publicas INTEGER, camas_privadas INTEGER, tiene_internacion INTEGER,
    camas_por_10k_hab REAL, egresos_por_1k_hab REAL, pct_ocupacion REAL,
    estancia_promedio_dias REAL, pob_65_por_cama REAL, tasa_mortalidad_hosp_pct REAL
);
CREATE TABLE etl_bitacora (
    paso TEXT, tabla TEXT, filas INTEGER, fuente TEXT, fecha_carga TEXT
);
CREATE VIEW v_provincia AS
SELECT cod_prov, provincia,
       COUNT(*)                                   AS cantones,
       SUM(tiene_internacion)                     AS cantones_con_internacion,
       SUM(pob_total)                             AS pob_total,
       SUM(camas_disponibles)                     AS camas_disponibles,
       SUM(camas_publicas)                        AS camas_publicas,
       SUM(camas_privadas)                        AS camas_privadas,
       SUM(egresos)                               AS egresos,
       ROUND(SUM(camas_disponibles) * 10000.0 / SUM(pob_total), 2)          AS camas_por_10k_hab,
       ROUND(SUM(egresos) * 1000.0 / SUM(pob_total), 2)                     AS egresos_por_1k_hab,
       ROUND(SUM(dias_estada) * 100.0 / NULLIF(SUM(dias_cama_disponibles), 0), 1) AS pct_ocupacion
FROM canton_integrado
GROUP BY cod_prov, provincia;
"""


def cargar(dim_canton, poblacion, estab, por_sector, canton):
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.executescript(DDL)
    tablas = {
        "dim_canton": (dim_canton, "Proyecciones INEC hoja 3.3"),
        "poblacion_canton": (poblacion, "Proyecciones INEC hoja 3.3"),
        "establecimiento": (estab, "Camas INEC 2024"),
        "camas_canton_sector": (por_sector, "Camas INEC 2024"),
        "canton_integrado": (canton, "Integración camas + población"),
    }
    ahora = datetime.now().isoformat(timespec="seconds")
    for nombre, (df, fuente) in tablas.items():
        df.to_sql(nombre, con, if_exists="append", index=False)
        con.execute("INSERT INTO etl_bitacora VALUES (?,?,?,?,?)", ("carga", nombre, len(df), fuente, ahora))
        log(f"Cargado {nombre}: {len(df)} filas")
    con.commit()
    con.close()

    # Copias en CSV del resultado (UTF-8 con BOM para que Excel muestre bien las tildes)
    canton.to_csv(SALIDA / "canton_integrado_2024.csv", index=False, encoding="utf-8-sig")
    estab.to_csv(SALIDA / "establecimientos_limpios_2024.csv", index=False, encoding="utf-8-sig")
    log(f"Base SQLite: {DB.relative_to(RAIZ)}  |  CSV en {SALIDA.relative_to(RAIZ)}/")


def main():
    camas_raw, pob_raw = extraer()
    dim_canton, poblacion = transformar_poblacion(pob_raw)
    estab = transformar_camas(camas_raw, dim_canton)
    canton, por_sector = integrar(dim_canton, poblacion, estab)
    cargar(dim_canton, poblacion, estab, por_sector, canton)
    log("ETL terminado. Ejecuta scripts_etl/03_validacion.py para comprobar el resultado.")


if __name__ == "__main__":
    main()
