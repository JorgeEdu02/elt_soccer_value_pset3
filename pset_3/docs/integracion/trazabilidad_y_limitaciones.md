# Auditoría complementaria del PSet 3

## Fuente y alcance

Repositorio de origen: https://github.com/iCebka/pset-3-test/tree/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4. El puntero Git LFS de `data/processed/08_dataset_modelo.csv` declara SHA-256 `6194c733714b67272391f60b03bbaea19dbc6f1b65299cdccdac9e853e15ebd0` y 356.542.248 bytes. El script local verificó el hash y el split de referencia. Se revisó el código de origen, pero no se regeneró el CSV desde Gold ni se verificó la fecha de extracción de Snowflake. La OBT de modelado se construyó **desde las exportaciones Gold**, no desde la OBT de eventos del PSet 2.

Ruta documentada: Gold CSV → `scripts/02_horizontes_valor.py` → `scripts/04_dataset_objetivo.py` → `scripts/05_dataset_base.py` → depuración (06) → `scripts/07_ingenieria_features.py` → `scripts/08_seleccion_features.py` → CSV 08. Para reproducir desde Snowflake todavía se necesitan las exportaciones exactas y su trazabilidad.

## Auditoría de las 21 entradas

| Features | Evidencia de código | Reserva |
|---|---|---|
| EDAD, EDAD_CUADRADA | `05_dataset_base.py:perfil`, `src/ingenieria.py:derivar`: fecha de valoración menos fecha de nacimiento, edad al cuadrado | Fecha de nacimiento de dimensión snapshot; comprobar calidad y revisiones. |
| LOG_MARKET_VALUE_IN_EUR | `src/ingenieria.py:derivar`: ln(1+valor actual) | Valor contemporáneo a la valoración; comprobar disponibilidad real. |
| DRAWDOWN, MESES_DESDE_PICO, N_VALORACIONES_HIST, ANIOS_EN_SERIE | `05_dataset_base.py:valoraciones`: orden por jugador-fecha, máximo acumulado, fecha del pico y primera valoración, conteo acumulado; `derivar`: ratios y tiempo transcurrido | No se usan valoraciones posteriores por diseño. |
| LOG_RET_6M, LOG_RET_12M, LOG_RET_ULTIMA | `valoraciones`: shift o merge_asof cerca de fecha pasada, con aserción fecha encontrada < t; `derivar`: diferencia de logaritmos | La cobertura depende de cadencia histórica. |
| MINUTOS_180D, MINUTOS_180D_ANTERIORES, PARTIDOS_REGISTRADOS_180D, PARTIDOS_REGISTRADOS_365D, GOLES_180D, GOLES_365D | `05_dataset_base.py:partidos`, `src/features.py:Ventanas`: límites con searchsorted left, ventanas [t-W,t) y [t-2W,t-W) | No confundir cero con ausencia; minutos eran solo para baseline en protocolo del equipo. |
| TIENE_PARTIDOS_180D, TIENE_PARTIDOS_365D | Indicadores de cobertura deportiva en etapa 07, conservados en 08 | Dependientes de la cobertura histórica. |
| MINUTOS_POR_PARTIDO_180D, CAMBIO_MINUTOS_180D | `pset_3/src/datos.py:build_dataset`: cociente y diferencia de ventanas anteriores | Sin denominador válido o insumos ausentes quedan nulos. |
| COMPETITION_ID | Valor asociado a la fila de valoración Gold, retenido en CSV 08 | Verificar que la asociación liga-fecha fue histórica y no reconstruida con snapshot posterior. |

**Límite:** revisión estática, no prueba integral de point-in-time ni de disponibilidad en producción. La selección supervisada de features del equipo usó desarrollo con madurez anterior a 2023-07-01, parcialmente superpuesto con el hold-out propio desde 2020-12-28 y sus folds. Por ello no se afirma independencia total ni ausencia completa de fuga. No se alteran las particiones ni se reentrenan los candidatos.

## Resultados posteriores

Ejecutar `python auditoria_pset3.py` desde `pset_3/` con el CSV, cache y servidor MLflow originales. La auditoría no ajusta candidatos ni cambia el registro; estima probabilidades empíricas de la regla fija por grupo con datos de entrenamiento. Los CSV/JSON reales están en esta carpeta. El informe conserva las seis páginas originales como registro del experimento; los anexos E y F actualizan su interpretación.

Baseline PSet1: EDAD > 30 o caída de minutos > 1/3 entre ventanas de 180 días, con ambos valores finitos y anterior positivo. AP CV 0.280030 ± 0.046842; ROC-AUC CV 0.621656 ± 0.028281. Las cinco familias clásicas superan su AP medio. La baseline original de nuestro experimento sigue en MLflow y no debe confundirse con esta evaluación posterior.

A igual número de alertas (41.054), cobertura monetaria: baseline 43,42%, champion 53,04%, challenger 50,78%. Reducción relativa de depreciación no alertada del champion frente a baseline: 17,01%. ROC-AUC hold-out: 0,645767 / 0,772975 / 0,756484, respectivamente. No es ahorro financiero real: observaciones repetidas de jugadores pueden sumar la misma exposición económica. El KPI del PSet1 (reducir 50% las transferencias desfavorables) requiere intervención real. El AP permanece como criterio histórico de selección; ROC-AUC y la cobertura se calculan después, no para seleccionar otra versión.

Importancia descriptiva por permutación: 3.000 filas de entrenamiento, semilla 42, tres repeticiones, AP. No es evidencia independiente ni explicación individual. La prueba pyfunc con 20 filas con nulos en columnas opcionales pasó; las columnas enteras requeridas no se probaron con nulos. El LLM no comparte la CV completa. No se garantiza preparación para producción.
