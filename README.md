# Solución BI – Capacidad hospitalaria y población por cantón (Ecuador 2024)

Proyecto de integración y preparación de datos abiertos para una solución de Inteligencia de Negocios (UTPL).

**Integrantes:** Daniel Sebastián Matute Zuñiga · Carlos Daniel Medina Larreategui · Pedro Antonio Vargas Ruiz

**Necesidad de información:** ¿qué provincias y cantones del Ecuador tienen menos camas hospitalarias disponibles por cada 10.000 habitantes en 2024, y cómo se reparte esa capacidad entre el sector público y el privado?

## Fuentes de datos (INEC, datos abiertos)

| # | Conjunto | Archivo | Enlace |
|---|---|---|---|
| 1 | Registro Estadístico de Camas y Egresos Hospitalarios 2024 | `inec_camas_hospitalarias_2024.csv` | https://www.ecuadorencifras.gob.ec/camas-y-egresos-hospitalarios/ |
| 2 | Estimaciones y Proyecciones de Población, Revisión 2024 (hoja 3.3, nivel cantonal) | `Tabulados_Estimacion_Proyeccion_v2.xlsx` | https://www.ecuadorencifras.gob.ec/proyecciones-poblacionales/ |

Los dos archivos originales, tal como se descargaron del INEC, están en `datos_fuente/`. En [`datos_fuente/README.md`](datos_fuente/README.md) se describe cada uno con su enlace oficial.

## Estructura

```
datos_fuente/        Los dos archivos originales del INEC + README con enlaces
scripts_etl/         Scripts de exploración, diagnóstico y ETL (Python + pandas)
datos_resultantes/   Base integrada SQLite (solucion_bi.db) – se abre con DB Browser for SQLite
evidencias/          Salidas del diagnóstico y de las validaciones
propuesta_almacenamiento.md   Actividad 4: Data Mart, mantenimiento y uso de los datos
```

## Cómo reproducir

```bash
pip install pandas openpyxl
# 1. Exploración y diagnóstico de calidad (Actividades 1 y 2)
python scripts_etl/01_exploracion_diagnostico.py
# 2. ETL: genera datos_resultantes/solucion_bi.db y los CSV integrados (Actividad 3)
python scripts_etl/02_etl_integracion.py
# 3. Validación del resultado
python scripts_etl/03_validacion.py
```

Para revisar la base: abre `datos_resultantes/solucion_bi.db` en [DB Browser for SQLite](https://sqlitebrowser.org/) y ejecuta las consultas de `scripts_etl/consultas_validacion.sql`.

## Tablas de la base `solucion_bi.db`

| Tabla / vista | Filas | Contenido |
|---|---|---|
| `dim_canton` | 221 | Catálogo oficial de cantones (código, provincia, nombre) |
| `poblacion_canton` | 221 | Población 2024 por sexo y etapa de vida |
| `establecimiento` | 626 | Establecimientos limpios, con `cod_canton` asignado y banderas de calidad |
| `camas_canton_sector` | 197 | Camas, egresos y días por cantón y sector |
| `canton_integrado` | 221 | **Conjunto integrado final**: población + camas + indicadores |
| `v_provincia` | 24 | Vista con los indicadores agregados por provincia |
| `etl_bitacora` | 5 | Registro de cada carga (tabla, filas, fuente, fecha) |

## Avance

- [x] Actividad 1 – Selección y exploración de fuentes
- [x] Actividad 2 – Diagnóstico de calidad y diseño de la integración
- [x] Actividad 3 – Implementación del proceso ETL
- [x] Actividad 4 – Propuesta de almacenamiento y utilización → [`propuesta_almacenamiento.md`](propuesta_almacenamiento.md)
- [ ] Informe técnico en PDF (se entrega en EVA)
