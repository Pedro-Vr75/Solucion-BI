"""
Actividad 3 - Validación del conjunto integrado
Compara la base SQLite contra las fuentes originales y contra cifras publicadas por el INEC.

Uso (desde la raíz del repositorio, después de 02_etl_integracion.py):
    python scripts_etl/03_validacion.py

Resultado: evidencias/04_validacion.txt y evidencias/04_validacion.csv
"""
from pathlib import Path
import sqlite3
import io
import contextlib

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DB = RAIZ / "datos_resultantes" / "solucion_bi.db"
CAMAS_CSV = RAIZ / "datos_fuente" / "inec_camas_hospitalarias_2024.csv"
EVID = RAIZ / "evidencias"
EVID.mkdir(exist_ok=True)

# Cifras oficiales del boletín del INEC (Camas y Egresos Hospitalarios 2024)
INEC_CAMAS_PUBLICAS = 14_328
INEC_CAMAS_PRIVADAS = 9_398
INEC_TASA_EGRESOS_1K = 63.04
# Total de la hoja 3.3 de proyecciones (suma de los 221 cantones, 2024)
POB_2024 = 17_966_573

resultados = []


def check(nombre, esperado, obtenido, ok=None):
    ok = (esperado == obtenido) if ok is None else ok
    resultados.append({"control": nombre, "esperado": str(esperado), "obtenido": str(obtenido),
                       "resultado": "OK" if ok else "FALLA"})


def q(con, sql):
    return con.execute(sql).fetchone()[0]


def main():
    fuente = pd.read_csv(CAMAS_CSV, sep=";", encoding="utf-8-sig")
    con = sqlite3.connect(DB)

    # --- Completitud: no se pierden ni duplican registros ---
    check("Establecimientos cargados = filas del CSV original",
          len(fuente), q(con, "SELECT COUNT(*) FROM establecimiento"))
    check("Establecimientos sin cod_canton", 0,
          q(con, "SELECT COUNT(*) FROM establecimiento WHERE cod_canton IS NULL"))
    check("Cantones en la tabla integrada", 221, q(con, "SELECT COUNT(*) FROM canton_integrado"))
    check("cod_canton duplicados en la tabla integrada", 0,
          q(con, "SELECT COUNT(*) - COUNT(DISTINCT cod_canton) FROM canton_integrado"))

    # --- Conservación de totales antes y después de integrar ---
    check("Camas disponibles: CSV original = tabla integrada",
          int(fuente.camas_disp.sum()), q(con, "SELECT SUM(camas_disponibles) FROM canton_integrado"))
    check("Egresos: CSV original = tabla integrada",
          int(fuente.totegres.sum()), q(con, "SELECT SUM(egresos) FROM canton_integrado"))
    check("Días de estada: CSV original = tabla integrada",
          int(fuente.dia_estad.sum()), q(con, "SELECT SUM(dias_estada) FROM canton_integrado"))
    check("Población 2024: hoja 3.3 = tabla integrada",
          POB_2024, q(con, "SELECT SUM(pob_total) FROM canton_integrado"))

    # --- Contraste con cifras publicadas por el INEC ---
    check("Camas públicas = boletín INEC", INEC_CAMAS_PUBLICAS,
          q(con, "SELECT SUM(camas_publicas) FROM canton_integrado"))
    check("Camas privadas = boletín INEC", INEC_CAMAS_PRIVADAS,
          q(con, "SELECT SUM(camas_privadas) FROM canton_integrado"))
    tasa = round(q(con, "SELECT SUM(egresos)*1000.0/SUM(pob_total) FROM canton_integrado"), 2)
    check("Egresos por 1.000 hab. (nacional) = boletín INEC", INEC_TASA_EGRESOS_1K, tasa)

    # --- Coherencia interna ---
    check("Integridad referencial establecimiento -> dim_canton (huérfanos)", 0,
          q(con, "SELECT COUNT(*) FROM establecimiento e LEFT JOIN dim_canton d USING(cod_canton) "
                 "WHERE d.cod_canton IS NULL"))
    check("Cantones sin internación con camas > 0", 0,
          q(con, "SELECT COUNT(*) FROM canton_integrado WHERE tiene_internacion = 0 AND camas_disponibles > 0"))
    check("Cantones sin internación", 96,
          q(con, "SELECT COUNT(*) FROM canton_integrado WHERE tiene_internacion = 0"))
    check("Camas públicas + privadas = camas disponibles (filas que no cuadran)", 0,
          q(con, "SELECT COUNT(*) FROM canton_integrado WHERE camas_publicas + camas_privadas <> camas_disponibles"))
    check("Hombres + mujeres = población total (filas que no cuadran)", 0,
          q(con, "SELECT COUNT(*) FROM canton_integrado WHERE pob_hombres + pob_mujeres <> pob_total"))
    check("Suma de etapas de vida = población total (filas que no cuadran)", 0,
          q(con, "SELECT COUNT(*) FROM canton_integrado "
                 "WHERE pob_0_11+pob_12_17+pob_18_29+pob_30_64+pob_65_mas <> pob_total"))
    check("Indicadores negativos o nulos en cantones con camas", 0,
          q(con, "SELECT COUNT(*) FROM canton_integrado WHERE tiene_internacion = 1 AND "
                 "(camas_por_10k_hab IS NULL OR camas_por_10k_hab < 0 OR pct_ocupacion IS NULL)"))
    check("Nombres de cantón distintos al catálogo oficial", 0,
          q(con, "SELECT COUNT(*) FROM establecimiento e JOIN dim_canton d USING(cod_canton) "
                 "WHERE e.canton <> d.canton"))

    tabla = pd.DataFrame(resultados)
    tabla.to_csv(EVID / "04_validacion.csv", index=False, encoding="utf-8-sig")

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print("=== VALIDACIÓN DEL CONJUNTO INTEGRADO (solucion_bi.db) ===\n")
        print(tabla.to_string(index=False))
        print(f"\nControles superados: {(tabla.resultado == 'OK').sum()} de {len(tabla)}\n")

        print("--- Registros conservados con bandera de revisión ---")
        print(pd.read_sql("SELECT SUM(flag_disp_mayor_dotacion) AS disp_mayor_dotacion, "
                          "SUM(flag_ocupacion_mayor_100) AS ocupacion_mayor_100 FROM establecimiento", con)
              .to_string(index=False), "\n")

        print("--- Asignación de cod_canton por método ---")
        print(pd.read_sql("SELECT metodo_asignacion, COUNT(*) AS establecimientos, "
                          "COUNT(DISTINCT cod_canton) AS cantones FROM establecimiento GROUP BY 1", con)
              .to_string(index=False), "\n")

        print("--- Muestra: 10 cantones con internación y menos camas por 10.000 hab. ---")
        print(pd.read_sql("SELECT provincia, canton, pob_total, camas_disponibles, camas_por_10k_hab "
                          "FROM canton_integrado WHERE tiene_internacion = 1 "
                          "ORDER BY camas_por_10k_hab LIMIT 10", con).to_string(index=False), "\n")

        print("--- Muestra: provincias ordenadas por camas por 10.000 hab. (vista v_provincia) ---")
        print(pd.read_sql("SELECT provincia, pob_total, camas_disponibles, camas_publicas, camas_privadas, "
                          "camas_por_10k_hab, egresos_por_1k_hab, pct_ocupacion "
                          "FROM v_provincia ORDER BY camas_por_10k_hab", con).to_string(index=False), "\n")

        print("--- Cantones más poblados sin establecimientos con internación ---")
        print(pd.read_sql("SELECT provincia, canton, pob_total FROM canton_integrado "
                          "WHERE tiene_internacion = 0 ORDER BY pob_total DESC LIMIT 10", con)
              .to_string(index=False))
        print(f"\nPoblación en cantones sin internación: "
              f"{q(con, 'SELECT SUM(pob_total) FROM canton_integrado WHERE tiene_internacion = 0'):,}")
    con.close()

    (EVID / "04_validacion.txt").write_text(buf.getvalue(), encoding="utf-8")
    print(buf.getvalue())
    if (tabla.resultado != "OK").any():
        raise SystemExit("Hay controles con FALLA")


if __name__ == "__main__":
    main()
