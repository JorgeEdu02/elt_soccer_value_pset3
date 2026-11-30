# PSet 3 — Soccer Market Value

Clasificación binaria: caída del valor de mercado de al menos 30 % a 12 meses. La unidad de observación es jugador-fecha de valoración.

## Fuente y requisitos

El pipeline del PSet 2 (Kestra, dbt, Spark) publica `FOOTBALL.GOLD.OBT_FOOTBALL_EVENTS` en Snowflake. Esta versión del PSet 3 usa el CSV derivado `08_dataset_modelo.csv` entregado por el equipo, no una extracción directa de Snowflake. Se necesita el CSV exacto (SHA-256 `6194c733714b67272391f60b03bbaea19dbc6f1b65299cdccdac9e853e15ebd0`), Python 3.11, Docker Compose y Git. El manifiesto y los resultados de referencia están en `docs/evidencias/`. La procedencia del CSV se documenta en [trazabilidad_y_limitaciones.md](docs/integracion/trazabilidad_y_limitaciones.md): código de origen en [pset-3-test](https://github.com/iCebka/pset-3-test/tree/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4), con puntero Git LFS del mismo SHA-256. La OBT de modelado se construye desde exportaciones Gold, no directamente desde la OBT de eventos. No se ha verificado la fecha de extracción ni regenerado el CSV desde Snowflake.

Para acceder a Snowflake desde el pipeline original, consultar el README de la raíz del repositorio. Configurar en el `.env` de la raíz `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_ROLE`, `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE=FOOTBALL` y los esquemas `BRONZE`, `SILVER`, `GOLD`. Ejecutar el flujo de fútbol de Kestra según el README original; comprobar `GOLD.OBT_FOOTBALL_EVENTS`. El código de modelado no usa estas credenciales ni genera el CSV desde la OBT. No subir `.env`, claves ni contraseñas.

## Obtener y verificar el dataset exacto

Requisitos: Git, Git LFS y Python 3.11. En macOS, si falta Git LFS, ejecutar `brew install git-lfs`; en Linux instalar el paquete `git-lfs` de la distribución. El CSV original tiene 356.542.248 bytes. El puntero de Git LFS está en el commit fijo indicado abajo; no usar un CSV de otra versión ni el puntero de texto de 134 bytes.

Desde la raíz del repositorio de entrega, entrar en `pset_3/`. Si ya se dispone del CSV, colocarlo en `data/08_dataset_modelo.csv` y ejecutar únicamente la verificación final. Si no se dispone de él, usar el siguiente bloque (macOS/Linux, shell compatible con POSIX). Descarga solo el objeto LFS necesario, en un directorio temporal, y no cambia ningún remoto del repositorio de entrega.

```bash
cd pset_3
(
  set -e
  mkdir -p data
  if [ -e data/08_dataset_modelo.csv ]; then
    echo 'Dataset already present; verify its hash below.'
  else
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    GIT_LFS_SKIP_SMUDGE=1 git clone --no-checkout https://github.com/iCebka/pset-3-test.git "$tmp/source"
    git -C "$tmp/source" lfs install --local
    GIT_LFS_SKIP_SMUDGE=1 git -C "$tmp/source" checkout --detach 0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4
    git -C "$tmp/source" lfs pull --include='data/processed/08_dataset_modelo.csv' --exclude='' origin
    python3.11 - "$tmp/source/data/processed/08_dataset_modelo.csv" <<'PY'
import hashlib, sys
with open(sys.argv[1], 'rb') as f:
    actual = hashlib.file_digest(f, 'sha256').hexdigest()
if actual != '6194c733714b67272391f60b03bbaea19dbc6f1b65299cdccdac9e853e15ebd0':
    raise SystemExit('Dataset SHA-256 mismatch: ' + actual)
print('SHA-256 OK:', actual)
PY
    cp "$tmp/source/data/processed/08_dataset_modelo.csv" data/
  fi
)
```

Verificar el archivo local desde `pset_3/` antes de ejecutar cualquier notebook:

```bash
python3.11 - <<'PY'
import hashlib
with open('data/08_dataset_modelo.csv', 'rb') as f:
    actual = hashlib.file_digest(f, 'sha256').hexdigest()
if actual != '6194c733714b67272391f60b03bbaea19dbc6f1b65299cdccdac9e853e15ebd0':
    raise SystemExit('Dataset SHA-256 mismatch: ' + actual)
print('SHA-256 OK:', actual)
PY
```

Si Git LFS devuelve un error de cuota, permisos o descarga, solicitar al equipo el CSV exacto y verificarlo con el mismo comando. El puntero LFS y su hash están comprobados; la descarga efectiva depende de la disponibilidad del objeto remoto. No añadir `data/` a Git ni sustituir el dataset sin iniciar un experimento nuevo.

### Referencias de origen (commit fijo)

Repositorio del equipo: [`iCebka/pset-3-test@0d9fa52`](https://github.com/iCebka/pset-3-test/tree/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4).

- [Puntero del CSV 08](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/data/processed/08_dataset_modelo.csv) y [decisiones del equipo](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/docs/00_decisiones.md).
- [Construcción del target](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/scripts/04_dataset_objetivo.py), [dataset base desde Gold](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/scripts/05_dataset_base.py) y [ventanas temporales](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/src/features.py).
- [Ingeniería de features](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/src/ingenieria.py), [materialización de derivadas](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/scripts/07_ingenieria_features.py) y [selección del CSV](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/scripts/08_seleccion_features.py).
- [Protocolo temporal del equipo](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/docs/09_pipeline_validacion.md), [baseline original](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/src/baselines.py) y [métricas de negocio](https://github.com/iCebka/pset-3-test/blob/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4/src/metricas.py).

Estas referencias describen la procedencia y las decisiones del equipo; no sustituyen el protocolo de entrenamiento propio ni prueban la regeneración exacta desde Snowflake. Los dos protocolos tienen particiones, features y métricas primarias distintas. Las reservas de independencia del hold-out se conservan.

## Reproducir en una instalación nueva

Desde `pset_3/`, después de verificar el CSV, en un entorno nuevo (no ejecutar sobre el entorno experimental existente):

```bash
cp -n .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m ipykernel install --user --name pset3 --display-name 'Python (PSet 3)'
python -m pytest tests
git rev-parse HEAD
docker compose up -d
# Repeat the health check if the server is still starting.
curl -f http://127.0.0.1:5000/health
python -m jupyterlab
```

El entorno de modelado utiliza PyArrow 19.0.1, compatible con MLflow 2.22.0 (PyArrow >=4,<20). Se retiró de `requirements.txt` el conector Snowflake 3.15.0, que no interviene en la ruta CSV y puede advertir sobre PyArrow >=19. Para extraer datos de Snowflake, usar el entorno separado del pipeline ELT descrito en el README raíz; no mezclar sus dependencias con las del PSet 3. Se mantienen las versiones fijadas de las demás dependencias directas; no constituyen un lockfile de todas las transitivas. Comprobar `pip check` y las pruebas unitarias antes de ejecutar notebooks. No reinstalar ni modificar el entorno que conserva los modelos originales. La interfaz de MLflow está en http://127.0.0.1:5000. Backend SQLite y artefactos persisten en el volumen `mlflow-data`; no usar `docker compose down -v` para conservar las corridas. El experimento original es `elt_soccer_value_csv30`; sus 105 corridas incluyen 2 fallidas por Git.

Configurar `.env` local con `DATASET_PATH=data/08_dataset_modelo.csv`, `SNAPSHOT_CUTOFF=2026-06-12`, `SNOWFLAKE_DATABASE=FOOTBALL`, `COST_FN=2`, `COST_FP=1`, `MLFLOW_TRACKING_URI=http://127.0.0.1:5000`. No cambiar estos valores para reproducir la ejecución de referencia. Los costos son provisionales, no monetarios.

## Orden de ejecución

| Notebook | Función |
|---|---|
| 01_eda | Perfil del CSV, etiquetas maduras, división temporal, IQR, Z-score, Spearman. |
| 02_features | Evidencia de las dos features derivadas. |
| 03_baseline_candidatos | Dos baselines, cinco candidatos clásicos y evaluación de respuesta LLM. |
| 04_tuning | 90 configuraciones (30 por cada mejor candidato); nested runs. |
| 05_seleccion | Selección por CV, evaluación final única, registro y exportación. |
| 06_verificacion | Carga del alias champion y reproducción del AP. |

En una instalación nueva, ejecutar en orden con Restart Kernel and Run All Cells y guardar salidas. Para el LLM, el prompt de referencia, la respuesta y el modelo/fecha están en `docs/llm_prompt.txt`, `docs/llm_response.json` y `docs/llm_model.txt`. El código genera la misma muestra usando la semilla 42. Se puede evaluar la respuesta ya guardada; no se deben entregar etiquetas al LLM. Un nuevo prompting puede generar otras predicciones.

**Instalación con experimentos ya ejecutados:** no eliminar `cache/`, ni el volumen de MLflow, ni volver a evaluar el hold-out. Los notebooks 03 y 04 reutilizan las corridas guardadas en cache. El 05 bloquea una segunda evaluación cuando existe `cache/final.json`. Para revisar el resultado utilizar el notebook 06 y las salidas guardadas del 05. En un entorno nuevo usar un cache y volumen nuevos, no copiar los JSON de referencia de `docs/evidencias/` a `cache/` (sus run_id pertenecen al servidor original). No mezclar artefactos de servidores distintos. El hash del parquet puede cambiar si cambia el entorno de serialización; comprobar hash de origen y contenido, además del manifiesto.

## Metodología y resultado de referencia

- 655.605 filas originales; 482.952 etiquetas válidas; 244.069 entrenamiento, 52.816 purga, 186.067 hold-out (desde 2020-12-28).
- TimeSeriesSplit de 4 folds por fechas únicas, con purga por madurez de etiqueta. Imputación, escalado y one-hot dentro de cada ajuste. La regla de negocio opera sobre variables sin transformar.
- AP como métrica técnica; costo `(2 FN + FP)/N` como proxy de negocio; umbrales a partir de predicciones OOF. Las versiones ajustadas no superaron el criterio predefinido de mejora frente a la variabilidad entre folds.
- Registro `elt_soccer_value-modelo`: champion v1 HistGradientBoosting, AP hold-out 0.5191571150138861; challenger v2 Random Forest, AP 0.4897224420793118. Run_id champion `ddab612eec3843a3a8dabf1a98ad126d`. Umbrales 0.33 y 0.42.
- `06_verificacion.ipynb` reproduce AP a tolerancia 1e-12 desde `models:/elt_soccer_value-modelo@champion`. La carga sklearn no garantiza que la firma pyfunc acepte entradas con nulos. Para el despliegue verificar esquema y usar `predict_proba` y el umbral registrado; `pyfunc.predict` del artefacto actual devuelve clases del estimador, no las probabilidades con el umbral de negocio.
- `docs/corridas.csv` exportado con `mlflow.search_runs`; el informe y capturas documentan la ejecución original.

## Auditoría complementaria sin reentrenamiento

El análisis posterior conserva champion v1 y challenger v2, sus umbrales, los 105 runs y el protocolo original. Con el CSV, cache y volumen originales disponibles, ejecutar desde `pset_3/`:

```bash
docker compose start mlflow
python auditoria_pset3.py
```

El script verifica hash, split, alias y AP original; evalúa la regla PSet1 por fold y calcula ROC-AUC, cobertura monetaria a igual número de alertas e importancia descriptiva en train. Escribe los resultados en `docs/integracion/`. No ajusta candidatos, no crea corridas ni altera el registro. La evaluación económica es posterior sobre un hold-out ya consultado; no es una nueva prueba independiente. Ver anexos E y F del memo.

Resultados: baseline PSet1 AP CV 0.280030; ROC-AUC de prueba 0.645767 (baseline), 0.772975 (champion), 0.756484 (challenger). Cobertura monetaria a 41.054 alertas: 43,42%, 53,04%, 50,78%, respectivamente. No equivale a ahorro real. La métrica primaria del equipo era ROC-AUC; AP y costo 2:1 permanecen como criterios históricos de esta campaña, no como decisiones aprobadas del PSet1.

## Limitaciones pendientes

La selección supervisada de features de origen usó desarrollo anterior a julio de 2023, con solapamiento del hold-out propio y CV. No se afirma independencia total. Falta verificar la extracción exacta de Snowflake, la asociación histórica de COMPETITION_ID y la disponibilidad real de las entradas. La prueba pyfunc con 20 casos con nulos opcionales pasó; no cubre nulos en enteros requeridos. Se evaluaron cinco familias clásicas, y GPT-6.2 mediante prompting sobre 30 observaciones: AP 0.560853, no comparable con la CV completa. Si la rúbrica exige un modelo fundacional como candidato con el mismo protocolo, ese requisito no está satisfecho por el ensayo separado. No afirmar que el modelo está listo para producción sin cerrar estas validaciones.
