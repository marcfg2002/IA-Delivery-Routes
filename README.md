# IA-Delivery-Routes

[![Tests y publicación](https://github.com/marcfg2002/IA-Delivery-Routes/actions/workflows/ci.yml/badge.svg?branch=main&event=push)](https://github.com/marcfg2002/IA-Delivery-Routes/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-276%20%E2%9C%93-0E7C86)
![Cobertura](https://img.shields.io/badge/cobertura-86%25-0E7C86)
![Python](https://img.shields.io/badge/python-3.12-15353B)
![Ruff](https://img.shields.io/badge/estilo-ruff-15353B)
[![Simulador en Render](https://img.shields.io/badge/simulador-en%20l%C3%ADnea-0E7C86)](https://ia-delivery-routes.onrender.com)

**Proyecto 1 · Máster FP en Inteligencia Artificial y Big Data (Stucom) · Grupo P1G1**

Herramienta para **IA DELIVERY SL** (Mataró) que calcula las rutas de reparto de sus productos perecederos y la
**flota mínima de camiones propios** para servir todos los pedidos antes de que caduquen.

**Abrir el simulador: https://ia-delivery-routes.onrender.com**
(plan gratuito: si nadie lo ha usado en un rato, la primera visita tarda hasta un minuto en arrancar).

![Simulador con el plan de los pedidos reales: 44 camiones, rutas por carretera](docs/img/simulador.png)

## Arrancarlo en local

Con Python 3.12, desde la raíz del proyecto:

```bash
git clone https://github.com/marcfg2002/IA-Delivery-Routes.git && cd IA-Delivery-Routes
pip install -r requirements.txt
streamlit run app/app.py
```

Los datos ya preparados (capa Gold) están en el repositorio, así que no hace falta nada más.
Para los tests, el linter y la cobertura: `pip install -r requirements-dev.txt` y después `ruff check .` y
`python -m pytest --cov`.

## Qué hace

- **Flota mínima:** busca el menor número de camiones que reparten todos los pedidos sin pasarse de capacidad y
  sin que caduque nada; con esos camiones, los menos km. Con los 133 pedidos reales: **44 camiones** (con 43 no cabe).
- **Distancias reales por carretera** (OSRM sobre OpenStreetMap), y en el mapa cada ruta sigue las carreteras.
- **Varios viajes por camión** si se permite que un pedido espere en Mataró (44, 41, 41 y 24 camiones con 0, 12, 24
  y 48 h de espera).
- **Coste por km con el precio del gasóleo de hoy** (Geoportal de Gasolineras del Ministerio) o un coste fijo.
- **Cualquier escenario:** además de los pedidos reales, se puede subir un CSV con otros pedidos.
- **Español, catalán e inglés.**
- Pestañas de **análisis** (EDA) y **calidad de datos** (nulos, duplicados y outliers).

## Cómo funciona

```
script SQL ──► CSV (Silver) ──► capa Gold (Parquet) ──► optimizador ──► simulador web
 data/raw       data/processed     data/gold             OR-Tools + CP-SAT   Streamlit (Render)
```

1. **Datos.** El script SQL que nos dieron se convierte a CSV sin modificarlo (un test comprueba su MD5). De ahí
   sale la capa Gold con cada pedido y sus variables: unidades, destino, km por carretera y margen de caducidad.
2. **Caducidad.** Leída al pie de la letra, ningún pedido llega a tiempo (los productos de 15 días de fabricación
   caducan antes de que acabe el último). Planificamos la fabricación *just in time*: todo termina a la vez y el
   pedido sale con 7 días de margen. Con 9 h de conducción al día, son 63 h al volante como mucho.
3. **Optimizador** (`optimizador.py`). OR-Tools reparte los pedidos en camiones con Guided Local Search y CP-SAT
   comprueba si la carga cabe en un camión menos; si cabe, se rehacen las rutas.
4. **Simulador** (`app/`). Solo lee la capa Gold y la dibuja. Con los valores por defecto enseña un plan ya
   calculado, para que en Render (con muy poca CPU) salga lo mismo que en local.

## Resultados

**Comparativa de 11 algoritmos** (`comparativa.py`): elegimos con 15 escenarios de validación y confirmamos con
15 de prueba (500 pedidos cada uno) y con los pedidos reales.

| Algoritmo | Acierto validación | Acierto prueba | MAE camiones | Reales | Tiempo |
|---|---:|---:|---:|---:|---:|
| **OR-Tools + GLS + CP-SAT (el nuestro)** | **93 %** | **87 %** | **0,13** | **44** | 27 s |
| OR-Tools + Guided Local Search | 67 % | 67 % | 0,40 | 45 | 11 s |
| OR-Tools + recocido simulado | 67 % | 67 % | 0,40 | 45 | 11 s |
| OR-Tools + búsqueda tabú | 67 % | 60 % | 0,53 | 45 | 11 s |
| OR-Tools: arco más barato | 47 % | 40 % | 0,73 | 45 | 1,4 s |
| Vecino más cercano | 40 % | 33 % | 0,80 | 45 | 0,03 s |
| Clarke-Wright (ahorros) | 0 % | 7 % | 2,27 | 45 | 0,3 s |
| Barrido | 0 % | 0 % | 9,60 | 47 | 0 s |

*Acierto: % de escenarios en que saca la flota mínima. Todos dan planes válidos el 100 % de las veces, así que esa
métrica sola no distingue.*

**Rendimiento** (`rendimiento.py`): hasta 5.000 pedidos, el caso más lento tarda 37 s, por debajo de los 2 minutos
del requisito, y no se deja ningún pedido sin servir.

| Pedidos | Segundos (1 / 5 / 10 s por búsqueda) | Camiones | Mínimo por capacidad |
|---:|---|---:|---:|
| 50 | 1,1 / 5,1 / 10,2 | 17 | 16 |
| 133 | 2,1 / 13,6 / 23,7 | 44 | 41 |
| 250 | 2,4 / 16,7 / 31,9 | 83 | 78 |
| 500 | 6,9 / 8,6 / 20,5 | 167 | 154 |
| 1.000 | 7,2 / 21,5 / 35,4 | 335 | 308 |
| 2.000 | 13,7 / 14,1 / 34,5 | 681 | 617 |
| 5.000 | 36,3 / 36,8 / 37,3 | 1.743 | 1.541 |
| 5.000 (BBDD grande) | 37,3 / 36,6 / 37,2 | 2.507 | 2.358 |

Al principio no escalaba: con 2.000 pedidos el optimizador no servía ninguno. Lo contamos en
[`docs/fallos/escalado.md`](docs/fallos/escalado.md).

Gráficos en `docs/img/comparativa/` y `docs/img/rendimiento/`; la explicación completa está en la memoria.

## Calidad del código

- **276 tests** unitarios, de integración y de aceptación (`tests/`), con un **86 % de cobertura**.
- **Linter** (`ruff`) sin avisos y **docstrings** en todas las funciones (un test lo comprueba).
- **CI** con GitHub Actions: en cada PR revisa el estilo, pasa los tests y mide la cobertura (falla si baja del
  85 %). Si todo pasa en `main`, publica en Render.
- **Dependencias con versión fija** (`requirements.txt` para el simulador, `requirements-dev.txt` para desarrollar).

## Estructura

```
app/                  simulador (Streamlit)
  app.py              monta la página
  barra_lateral.py    base de datos, flota, coste, espera y pedidos en CSV
  datos.py            capa Gold, pedidos activos, gasóleo y planes
  cabecera.py         título, tira de expedición y resumen del plan
  mapa.py             pedidos y rutas por carretera
  pestanas_plan.py    pestañas Mapa, Rutas, Pedidos y Cómo funciona
  pestanas.py         pestañas Análisis y Calidad de datos
  idiomas.py          textos en español, catalán e inglés
src/ia_delivery/      lógica del prototipo
  sql_loader.py       script SQL → CSV
  data.py             variables de cada pedido (unidades, caducidad…)
  gold.py             capa Gold
  carreteras.py       km y minutos por carretera (OSRM)
  trazados.py         forma de las rutas en el mapa
  optimizador.py      rutas y flota mínima (OR-Tools + CP-SAT)
  viajes.py           varios viajes por camión
  planes.py           planes guardados de los valores por defecto
  combustible.py      precio del gasóleo de hoy
  pedidos_csv.py      pedidos subidos en CSV
  generador.py        escenarios de prueba y partición 70/15/15
  comparativa.py      comparativa de 11 algoritmos
  rendimiento.py      análisis de rendimiento
  bbdd_grande.py      la BBDD con 5.000 pedidos, como los scripts de los profes
data/raw/             script SQL original (no se modifica)
data/bbdd_5000/       BBDD grande (SQL comprimido), sus pedidos y sus planes
data/processed/       CSV (capa Silver), matrices por carretera y tramos
data/gold/            lo que lee el simulador (Parquet)
tests/                pruebas
docs/                 diagramas, gráficos y capturas
notebooks/            estudio previo de la base de datos
```

## Regenerar los datos

Solo hace falta si cambian los datos o el código que los prepara (un test avisa si la capa Gold está
desactualizada). Desde la raíz, con `PYTHONPATH=src` (en PowerShell: `$env:PYTHONPATH = "src"`):

```bash
python -m ia_delivery.sql_loader data/raw/BDIADelivery_MySQL.sql data/processed   # SQL → CSV
python -m ia_delivery.carreteras    # km y minutos por carretera (OSRM, unos minutos)
python -m ia_delivery.trazados      # tramos para el mapa (solo los que falten)
python -m ia_delivery.gold          # capa Gold
python -m ia_delivery.planes        # planes de los valores por defecto
python -m ia_delivery.combustible   # último precio del gasóleo
python -m ia_delivery.comparativa   # comparativa de algoritmos (unos 35 minutos)
python -m ia_delivery.rendimiento   # análisis de rendimiento (hasta 5.000 pedidos)
python -m ia_delivery.bbdd_grande   # BBDD de 5.000 pedidos, sus pedidos y sus planes (unos 5 minutos)
```

## Datos y limitaciones

- Base de datos `BDIADelivery` final (MySQL) que nos dieron en clase: 133 pedidos, 17.689 líneas, 10.000
  productos, 1.500 destinos. La inicial tenía las coordenadas aleatorias (el país no cuadraba con la posición);
  el profesor nos pasó la final, que está bien. El análisis de la inicial queda en `notebooks/obsoleta/`.
- Esa BBDD tiene 133 pedidos, pero los scripts con los que se generó crean 5.000 de 200 líneas. Por si acaso,
  tenemos también la **BBDD grande** (`bbdd_grande.py`): la misma, con los mismos clientes, destinos y productos,
  pero con 5.000 pedidos generados como en esos scripts (con semilla fija). Se elige en la barra lateral del
  simulador. Para sus 1.500 destinos no tenemos km por carretera, así que va en línea recta.
- El enunciado habla de reparto peninsular (España, Portugal y Andorra), pero los pedidos de la base de datos solo
  van a destinos de España.
- OSRM da los tiempos de un coche; por eso usamos la velocidad media del enunciado (constante) para las horas.

## Publicación

`render.yaml` describe el servicio de Render (Python 3.12, `pip install -r requirements.txt` y
`streamlit run app/app.py`). Cada cambio en `main` que pasa el CI se publica solo, con la *Deploy Hook* guardada
como secreto `RENDER_DEPLOY_HOOK`. También se puede lanzar a mano en **Actions › Tests y publicación en Render ›
Run workflow**.

## Plan de trabajo

Sigue el «Calendario GOALS» del grupo. La memoria completa está en el Drive del grupo (P1G1).

| Fase | Goal | Contenido | Estado |
|---|---|---|---|
| 1. Arquitectura, entorno y datos | 1 | Requisitos, arquitectura y repositorio | ✅ 5 diagramas en `docs/img/diagramas/` y requisitos con trazabilidad en `docs/requisitos.md` |
| | 2 | Carga de la BBDD, estudio previo y escenarios | ✅ 100 escenarios de 500 pedidos, reparto 70/15/15 |
| 2. Prototipo IA y algoritmia | 3 | Enrutamiento desde Mataró (OR-Tools) | ✅ |
| | 4 | Capacidad, caducidad y flota mínima | ✅ 44 camiones, todos los pedidos a tiempo |
| 3. Validación y rendimiento | 5 | Pruebas unitarias, de integración y de aceptación | ✅ 276 tests, 86 % de cobertura |
| | 6 | Análisis de rendimiento | ✅ Rendimiento y comparativa de 11 algoritmos |
| 4. Documentación y cierre | 7–10 | Especificaciones, casos de uso, manual, vídeo y entrega (15/12/2026) | 🟡 Falta el vídeo |

**Forma de trabajar:** cada tarea tiene su issue, su rama (`N-titulo`), commits pequeños y una PR a `main` con
`Closes #N`. El CI tiene que pasar antes de juntarla.

## Autores

Marc Fernández González · Pol Carvajal García · Javier Givica Ferrer
