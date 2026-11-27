# datos_fuente/

Esta carpeta contiene los dos archivos originales, sin modificar, tal como se descargaron de las fuentes oficiales. Los scripts solo los leen; nunca los editan.

| Archivo | Fuente | Enlace | Tamaño |
|---|---|---|---|
| `inec_camas_hospitalarias_2024.csv` | INEC – Registro Estadístico de Camas y Egresos Hospitalarios 2024 (base de camas) | https://www.ecuadorencifras.gob.ec/camas-y-egresos-hospitalarios/ | 248 KB |
| `Tabulados_Estimacion_Proyeccion_v2.xlsx` | INEC – Estimaciones y Proyecciones de Población, Revisión 2024 | https://www.ecuadorencifras.gob.ec/documentos/web-inec/Poblacion_y_Demografia/Proyecciones_Poblacionales/censo_2022/revision_2024_areas/Tabulados_Estimacion_Proyeccion_v2.xlsx | 56 MB |

Página de las proyecciones: https://www.ecuadorencifras.gob.ec/proyecciones-poblacionales/

## Notas
- **Camas:** CSV separado por `;`, UTF-8 con BOM, 626 filas × 131 columnas (una fila por establecimiento con internación).
- **Población:** libro Excel de 38 hojas. Solo se usa la hoja **3.3 – "Etapas de vida por Sexo – Nivel Cantonal 2010-2035"** (221 cantones × 6 etapas de vida × 26 años × Hombre/Mujer/Total). Las cifras están al 30 de junio de cada año.
- Ambas fuentes son datos abiertos del Instituto Nacional de Estadística y Censos (INEC) del Ecuador.
