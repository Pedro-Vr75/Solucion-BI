"""
Actividades 1 y 2 - Exploración y diagnóstico de calidad
Proyecto: Solución BI - Capacidad hospitalaria vs. población por cantón (Ecuador 2024)

Fuentes (en datos_fuente/):
  1. inec_camas_hospitalarias_2024.csv          -> INEC, Registro Estadístico de Camas y Egresos Hospitalarios 2024
  2. Tabulados_Estimacion_Proyeccion_v2.xlsx    -> INEC, Estimaciones y Proyecciones de Población, Revisión 2024 (hoja 3.3)

Uso (desde la raíz del repositorio):
    python scripts_etl/01_exploracion_diagnostico.py

Genera los archivos de evidencia en evidencias/.
"""
from pathlib import Path
import unicodedata
import re
import io
import contextlib

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
FUENTE = RAIZ / "datos_fuente"
EVID = RAIZ / "evidencias"
EVID.mkdir(exist_ok=True)

CAMAS_CSV = FUENTE / "inec_camas_hospitalarias_2024.csv"
POB_XLSX = FUENTE / "Tabulados_Estimacion_Proyeccion_v2.xlsx"
HOJA_POB = "3.3"          # Etapas de vida por sexo - Nivel cantonal 2010-2035
ANIO = 2024

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)


def normalizar(texto):
    """Mayúsculas, sin tildes, sin espacios repetidos. Se usa solo para comparar nombres."""
    if pd.isna(texto):
        return texto
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", t).strip().upper()


# ---------------------------------------------------------------------------
# 1. CAMAS HOSPITALARIAS
# ---------------------------------------------------------------------------
def perfil_camas():
    camas = pd.read_csv(CAMAS_CSV, sep=";", encoding="utf-8-sig")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print("=== PERFIL: inec_camas_hospitalarias_2024.csv ===")
        print(f"Filas: {camas.shape[0]}  Columnas: {camas.shape[1]}")
        print("Separador ';'  |  Codificación UTF-8 con BOM  |  Fin de línea CRLF")
        print("Grano: una fila por establecimiento de salud con internación (sin código de establecimiento)\n")

        print("--- Tipos de datos ---")
        print(camas.dtypes.value_counts().to_string(), "\n")

        print("--- Valores nulos por columna (solo las que tienen) ---")
        nulos = camas.isna().sum()
        print(nulos[nulos > 0].to_string() if nulos.any() else "Ninguna columna tiene nulos", "\n")

        print(f"Filas duplicadas exactas: {camas.duplicated().sum()}")
        claves = ["prov_ubi", "cant_ubi", "parr_ubi", "area_ubi", "clase", "tipo", "entidad", "sector"]
        print(f"Filas que repiten la combinación de las 8 columnas descriptivas: "
              f"{camas.duplicated(claves).sum()}  -> no existe identificador único de establecimiento\n")

        print("--- Valores distintos en columnas categóricas ---")
        print(camas[claves].nunique().to_string(), "\n")
        for c in ["area_ubi", "clase", "tipo", "entidad", "sector"]:
            print(f"[{c}]")
            print(camas[c].value_counts().to_string(), "\n")

        print("--- Variables numéricas principales ---")
        num = ["camas_dnor", "camas_disp", "dia_estad", "dias_cdis", "totegres", "falmen48", "falmas48"]
        print(camas[num].describe().T.round(1).to_string(), "\n")

        print("--- Reglas de consistencia ---")
        print(f"Establecimientos con 0 camas disponibles: {(camas.camas_disp == 0).sum()}")
        print(f"Establecimientos con 0 egresos: {(camas.totegres == 0).sum()}")
        print(f"camas_disp > camas_dnor (más disponibles que dotación normal): {(camas.camas_disp > camas.camas_dnor).sum()}")
        print(f"dia_estad > dias_cdis (ocupación > 100%): {(camas.dia_estad > camas.dias_cdis).sum()}")
        print(f"dias_cdis > camas_disp*366 (días-cama fuera de rango): {(camas.dias_cdis > camas.camas_disp * 366).sum()}")
        print(f"Columnas de camas por especialidad (dot*/dis*): {sum(c.startswith('dot') for c in camas.columns)} dot / "
              f"{sum(c.startswith('dis') and c != 'dias_cdis' for c in camas.columns)} dis -> formato ancho\n")

        print("--- Espacios en blanco al inicio/fin en texto ---")
        txt = camas.select_dtypes("object")
        esp = txt.apply(lambda s: (s != s.str.strip()).sum()).loc[lambda s: s > 0]
        print(esp.to_string() if len(esp) else "Ninguno", "\n")
        print("--- Mayúsculas inconsistentes en nombres de cantón (ej. 'De' en lugar de 'de') ---")
        print(sorted(camas.cant_ubi[camas.cant_ubi.str.contains(r"\s(?:De|Del|Los|La)\s", regex=True)].unique()), "\n")

        print("--- Columnas sin nombres descriptivos (ejemplos) ---")
        print("dotmedic, dismedic, camas_dnor, dias_cdis, falmen48 ... requieren diccionario de variables del INEC\n")

        print(f"Provincias: {camas.prov_ubi.nunique()}  Cantones: {camas.cant_ubi.nunique()}  "
              f"Pares provincia-cantón: {camas[['prov_ubi','cant_ubi']].drop_duplicates().shape[0]}")
        print(f"Total camas disponibles: {camas.camas_disp.sum():,}  |  Total egresos: {camas.totegres.sum():,}")
    (EVID / "01_perfil_camas.txt").write_text(buf.getvalue(), encoding="utf-8")
    print(buf.getvalue())
    return camas


# ---------------------------------------------------------------------------
# 2. PROYECCIONES DE POBLACIÓN (hoja 3.3)
# ---------------------------------------------------------------------------
def leer_poblacion_cruda():
    return pd.read_excel(POB_XLSX, sheet_name=HOJA_POB, header=None, dtype=object)


def perfil_poblacion():
    raw = leer_poblacion_cruda()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print(f"=== PERFIL: Tabulados_Estimacion_Proyeccion_v2.xlsx  (hoja {HOJA_POB}) ===")
        print(f"Hojas del libro: 38 (nacional, provincial y cantonal). Se usa la {HOJA_POB}: "
              "'Etapas de vida por Sexo - Nivel Cantonal 2010-2035'")
        print(f"Dimensión cruda de la hoja: {raw.shape[0]} filas x {raw.shape[1]} columnas\n")

        print("--- Estructura (no es una tabla plana) ---")
        print("* Filas 1-12: título, fuente y metadatos (no son datos)")
        print("* Fila 13: encabezado de primer nivel (Código Provincia, Provincia, Código Cantón, Cantón, Etapa de vida, años)")
        print("* Fila 14: años en celdas combinadas (cada año ocupa 3 columnas)")
        print("* Fila 15: sexo (Hombre / Mujer / Total)")
        print("* Columna A vacía; al final una fila 'Total Nacional' y una fila de nota\n")

        hdr_anio = raw.iloc[13].ffill()
        hdr_sexo = raw.iloc[14]
        cols = list(raw.iloc[12, :6])
        datos = raw.iloc[15:].copy()
        datos.columns = cols + [f"{int(a)}_{s}" for a, s in zip(hdr_anio[6:], hdr_sexo[6:])]
        datos = datos.drop(columns=[datos.columns[0]])
        datos.columns = ["cod_prov", "provincia", "cod_canton", "canton", "etapa_vida"] + list(datos.columns[5:])

        filas_no_dato = datos[datos["cod_canton"].isna()]
        print("--- Filas que no son datos cantonales ---")
        print(filas_no_dato[["cod_prov", "provincia"]].to_string(), "\n")
        datos = datos[datos["cod_canton"].notna()]

        print(f"Filas de datos: {len(datos)}  ->  {datos.cod_canton.nunique()} cantones x "
              f"{datos.etapa_vida.nunique()} etapas de vida")
        print("Etapas:", datos.etapa_vida.unique().tolist(), "\n")

        print("--- Tipos y formatos ---")
        print(f"cod_prov / cod_canton vienen como texto con cero a la izquierda: "
              f"{datos.cod_canton.head(3).tolist()}")
        print(f"Tipos de las columnas de población: {datos.iloc[:, 5:].apply(lambda s: s.map(type).iloc[0].__name__).unique()}\n")

        print("--- Valores nulos en columnas de datos ---")
        print(int(datos.isna().sum().sum()), "\n")
        print(f"Filas duplicadas (cantón + etapa): {datos.duplicated(['cod_canton','etapa_vida']).sum()}\n")

        print("--- Espacios sobrantes en encabezados / textos ---")
        enc = [c for c in raw.iloc[12].dropna().tolist() if c != str(c).strip()]
        print("Encabezados con espacios al final:", enc)
        print("Textos con espacios:", int((datos.canton != datos.canton.str.strip()).sum()), "cantones\n")

        t = f"{ANIO}_Total"
        tot = datos[datos.etapa_vida == "Total"].set_index("cod_canton")[t].astype(int)
        suma = datos[datos.etapa_vida != "Total"].groupby("cod_canton")[t].sum().astype(int)
        print(f"--- Validación interna ({ANIO}) ---")
        print(f"Cantones donde suma de etapas != fila Total: {(tot != suma).sum()}")
        hm = datos[datos.etapa_vida == "Total"]
        print(f"Cantones donde Hombre + Mujer != Total: "
              f"{((hm[f'{ANIO}_Hombre'] + hm[f'{ANIO}_Mujer']) != hm[t]).sum()}")
        print(f"Población nacional {ANIO} (suma cantones): {tot.sum():,}\n")
        print(f"Provincias: {datos.provincia.nunique()}  Cantones: {datos.cod_canton.nunique()}")
        print("Provincias:", sorted(datos.provincia.str.strip().unique().tolist()))
    (EVID / "02_perfil_poblacion.txt").write_text(buf.getvalue(), encoding="utf-8")
    print(buf.getvalue())
    return datos


# ---------------------------------------------------------------------------
# 3. CORRESPONDENCIA DE CLAVES (provincia + cantón)
# ---------------------------------------------------------------------------
def correspondencia(camas, pob):
    c = camas[["prov_ubi", "cant_ubi"]].drop_duplicates().rename(columns={"prov_ubi": "provincia", "cant_ubi": "canton"})
    p = pob[["cod_canton", "provincia", "canton"]].drop_duplicates()
    for df in (c, p):
        df["prov_norm"] = df["provincia"].map(normalizar)
        df["cant_norm"] = df["canton"].map(normalizar)

    exacto = c.merge(p, on=["provincia", "canton"], how="left", suffixes=("", "_pob"))
    norm = c.merge(p, on=["prov_norm", "cant_norm"], how="outer", suffixes=("_camas", "_pob"), indicator=True)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print("=== CORRESPONDENCIA provincia + cantón ===")
        print(f"Pares en camas: {len(c)}  |  Cantones en población: {len(p)}")
        print(f"Coincidencias por texto EXACTO: {exacto.cod_canton.notna().sum()} de {len(c)}")
        print(f"Coincidencias tras NORMALIZAR (mayúsculas, sin tildes, sin espacios dobles): "
              f"{(norm._merge == 'both').sum()} de {len(c)}\n")
        print("--- Pares de camas sin correspondencia exacta (texto distinto entre fuentes) ---")
        sin = exacto[exacto.cod_canton.isna()][["provincia", "canton"]]
        print(sin.to_string(index=False) if len(sin) else "Ninguno", "\n")
        print("--- Pares de camas sin correspondencia ni siquiera normalizados ---")
        x = norm[norm._merge == "left_only"][["provincia_camas", "canton_camas"]]
        print(x.to_string(index=False) if len(x) else "Ninguno", "\n")
        y = norm[norm._merge == "right_only"]
        print(f"--- Cantones con población pero SIN establecimientos con internación: {len(y)} ---")
        print(y[["cod_canton", "provincia_pob", "canton_pob"]].to_string(index=False))
    (EVID / "03_correspondencia_cantones.txt").write_text(buf.getvalue(), encoding="utf-8")
    norm.drop(columns="_merge").assign(estado=norm._merge.map(
        {"both": "coincide", "left_only": "solo_camas", "right_only": "solo_poblacion"})
    ).to_csv(EVID / "03_correspondencia_cantones.csv", index=False, encoding="utf-8-sig")
    print(buf.getvalue())


if __name__ == "__main__":
    camas = perfil_camas()
    pob = perfil_poblacion()
    correspondencia(camas, pob)
    print(f"Evidencias guardadas en: {EVID}")
