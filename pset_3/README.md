# PSet 3 - Modelado con CSV del equipo
Esta variante sustituye la extraccion del paquete anterior por el CSV 08_dataset_modelo.csv.
No cambia las etiquetas del equipo: caida >=30% en 12 meses, valor futuro dentro de +/-90 dias.
Solo ESTADO_ETIQUETA=etiquetada y FECHA_MADUREZ <= 2026-06-12. No usar el CSV de 40%.
El CSV es un derivado suministrado, no una extraccion directa de la OBT realizada por este codigo.
Para satisfacer reproducibilidad desde Snowflake, adjuntar el SQL/notebook original de construccion
del CSV, sus ventanas point-in-time y su fecha de extraccion. El README del repositorio original
documenta como acceder a FOOTBALL.GOLD.OBT_FOOTBALL_EVENTS; no sustituir esa OBT por datos simulados.

## Ejecucion
Desde el repositorio, incorporar pset_3/ en una rama nueva. Archivar el cache y los resultados del
paquete anterior antes de usar esta variante. No mezclar experimentos.
```bash
cd pset_3
mkdir -p data
cp ~/Downloads/08_dataset_modelo.csv data/
cp .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
docker compose up -d
curl http://127.0.0.1:5000/health
git add .
git commit -m "Adapt model experiments to team dataset"
python -m pytest tests
jupyter lab
```
Ejecutar notebooks 01 a 06 en orden, Restart + Run All y guardar salidas.
03 genera baselines y cinco candidatos clasicos; el quinto es Naive Bayes (no modelo fundacional).
El ensayo adicional con LLM usa una muestra de validacion, no es comparable con CV completa:
enviar docs/llm_prompt.txt a un LLM, guardar JSON en docs/llm_response.json y modelo/fecha
en docs/llm_model.txt; volver a ejecutar evaluate_response(). Si se exige un modelo fundacional
como quinto candidato, debe anadirse con el mismo protocolo antes de seleccionar.
04 registra 30 configuraciones por cada uno de los tres mejores, incluyendo pipelines completos.
El coste de tiempo y almacenamiento de Random Forest/MLP puede ser considerable.
05 registra champion/challenger, exporta docs/corridas.csv; 06 reproduce AP.
La regla de negocio provisional usa LOG_RET_12M <= log(0.7); confirmar con PSet 1.
AP es la metrica tecnica provisional y (2 FN + FP)/N el proxy de negocio; confirmar con equipo.
El threshold se obtiene de predicciones out-of-fold, nunca del holdout.
No se ha confirmado codigo de generacion de ventanas del CSV: auditar antes de dar por probada
la ausencia de fuga. Se usa lista conservadora de features. La categoria COMPETITION_ID se
codifica con one-hot de hasta 16 categorias, ajustadas en cada entrenamiento.
La separacion es por fechas unicas (80/20), con purga por FECHA_MADUREZ.
No volver a elegir el ganador tras observar el holdout.
Completar memo con evidencia real y captura MLflow; maximo 6 paginas.
