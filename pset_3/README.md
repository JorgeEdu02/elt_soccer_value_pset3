# PSet 3 — Soccer Market Value

Clasificación binaria: caída del valor de mercado de al menos 30 % a 12 meses. La unidad de observación es jugador-fecha de valoración.

## Fuente y requisitos

El pipeline del PSet 2 (Kestra, dbt, Spark) publica `FOOTBALL.GOLD.OBT_FOOTBALL_EVENTS` en Snowflake. Esta versión del PSet 3 usa el CSV derivado `08_dataset_modelo.csv` entregado por el equipo, no una extracción directa de Snowflake. Se necesita el CSV exacto (SHA-256 `6194c733714b67272391f60b03bbaea19dbc6f1b65299cdccdac9e853e15ebd0`), Python 3.11, Docker Compose y Git. El manifiesto y los resultados de referencia están en `docs/evidencias/`. El SQL/notebook original de construcción de las ventanas del CSV y su fecha de extracción aún deben incorporarse para reproducir desde la OBT.

Para acceder a Snowflake desde el pipeline original, consultar el README de la raíz del repositorio. Configurar en el `.env` de la raíz `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_ROLE`, `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE=FOOTBALL` y los esquemas `BRONZE`, `SILVER`, `GOLD`. Ejecutar el flujo de fútbol de Kestra según el README original; comprobar `GOLD.OBT_FOOTBALL_EVENTS`. El código de modelado no usa estas credenciales ni genera el CSV desde la OBT. No subir `.env`, claves ni contraseñas.

## Reproducir en una instalación nueva

Desde la raíz del repositorio:

```bash
cd pset_3
mkdir -p data
cp ~/Downloads/08_dataset_modelo.csv data/
cp .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install 'pyarrow<19'
python -m pip check
python -m ipykernel install --user --name pset3 --display-name 'Python (PSet 3)'
docker compose up -d
curl http://127.0.0.1:5000/health
git rev-parse HEAD
python -m pytest tests
python -m jupyterlab
```

La instalación de PyArrow inferior a 19 corrige la advertencia del conector Snowflake; el entorno experimental original usó PyArrow 19.0.1. Para reproducir exactamente su entorno, conservar las versiones de `requirements.txt`; el conector no se usa en la ruta CSV. La interfaz de MLflow está en http://127.0.0.1:5000. Backend SQLite y artefactos persisten en el volumen `mlflow-data`; no usar `docker compose down -v` para conservar las corridas. El experimento original es `elt_soccer_value_csv30`; sus 105 corridas incluyen 2 fallidas por Git.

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

## Limitaciones pendientes

Confirmar SQL de origen y disponibilidad histórica de las features, definición y costos del PSet 1 y contrato de inferencia con valores faltantes. Se evaluaron cinco familias clásicas, y GPT-6.2 mediante prompting sobre 30 observaciones: AP 0.560853, no comparable con la CV completa. Si la rúbrica exige un modelo fundacional como candidato con el mismo protocolo, ese requisito no está satisfecho por el ensayo separado. No afirmar que el modelo está listo para producción sin cerrar estas validaciones.
