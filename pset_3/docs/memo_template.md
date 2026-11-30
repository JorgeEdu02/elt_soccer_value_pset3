# PSet 3 — Experimentación y selección del modelo

Soccer Market Value | Equipo: Silva, Santellán, Almeida, Torres (confirmar integrantes y orden).

**BORRADOR: no entregar sin ejecutar y reemplazar los campos pendientes.**

## 1. EDA
Fuente inmediata: 08_dataset_modelo.csv, derivado del proyecto Snowflake. Adjuntar codigo de construccion y fecha de extraccion; no se ha verificado la OBT directamente. Fecha de corte, tamaño y hash: [manifest]. Insertar perfil, distribución de clases y tres hallazgos de `eda_findings.csv` con evidencia y consecuencia; anexar boxplots, IQR, Z-score y Spearman. Spearman permite examinar asociaciones monótonas sin asumir linealidad, con cautela para un target binario.

## 2. Features
Unidad jugador-fecha de valoración. Explicar evidencia real de minutos por partido (180 dias) y cambio de minutos entre dos ventanas de 180 dias con `feature_evidence.csv`; vincular al hallazgo EDA correspondiente solo si los datos lo respaldan. Las ventanas deben usar eventos anteriores al dia de observacion; verificar codigo upstream para demostrarlo; la valoración actual y la competición de ese evento ya se conocen. El target usa exclusivamente una valoración futura y se excluye de X. La fecha de contrato del snapshot se excluye para impedir fuga histórica. La competición se codifica one-hot; numéricas se imputan y escalan dentro de cada fold.

## 3. Preparación y validación
Corte [fecha]; entrenamiento [N], prueba [N], purga [N]. CV temporal con 4 folds de fechas únicas y purga de etiquetas cuya fecha de horizonte alcanza la siguiente validación. AP para comparar modelos; coste ponderado de falsos negativos y positivos [justificar relación con PSet 1]. Umbral obtenido en entrenamiento. Caida >=30%, valor futuro dentro de +/-90 dias; confirmar con PSet 1.

## 4. Diseño experimental
Insertar conteo efectivo de corridas, snapshot, hash, commit, captura real de MLflow. Documentar familias, parámetros por defecto, seed, pipeline, firma y ejemplo. Incluir resultado del LLM, modelo exacto, prompt y límites; no comparar directamente su muestra con CV completa.

## 5. Resultados
Insertar tabla de los siete modelos: AP entrenamiento, AP CV promedio ± desviación, brecha, learning rate cuando aplica y tiempo. Comparar contra ambas baselines. Diagnosticar sobreajuste con AP entrenamiento por fold vs AP validación. Comentar calibración con Brier score y limitaciones.

## 6. Tuning
Insertar `tuning_comparison.csv` y gráfico. Describir tres espacios de búsqueda reales (src/pipeline.py), distribuciones logarítmicas y rangos; 30 configuraciones por modelo. Una mejora inferior a la desviación entre pliegues no se considera concluyente.

## 7. Decisión
Champion [familia, run_id, versión, AP CV y desviación, AP prueba, coste, umbral, tiempo entrenamiento/inferencia, explicabilidad]. Challenger [mismos campos]. Justificar preferencia con variación CV y simplicidad. Si ninguno supera las baselines, declarar que no existe evidencia suficiente para desplegar. Adjuntar verificación independiente del alias champion y comparación de resultados. No usar holdout para cambiar umbral o seleccionar de nuevo.

## 8. Limitaciones
Documentar cobertura temporal, fechas irregulares de valoraciones, censura por ausencia de valoraciones futuras, posible selección de jugadores, cobertura de partidos, uso de atributos del snapshot, estimación indirecta de valor de mercado, coste de negocio como proxy, incertidumbre entre folds y restricciones reales de cómputo. Distinguir problemas observados de riesgos teóricos.
