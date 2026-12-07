# IA-Delivery-Routes

**Proyecto 1 · Máster FP en Inteligencia Artificial y Big Data (Stucom)**
Plataforma de distribución de mercancías perecederas para **IA DELIVERY SL** (Mataró).

Herramienta que calcula las rutas de reparto óptimas desde Mataró a los centros
logísticos de los clientes (España, Portugal y Andorra) y determina la **flota mínima
de camiones propios** necesaria para servir los pedidos antes de que caduquen.

## Problema

- Cada pedido se entrega con **un único camión** y lo antes posible.
- Debe llegar antes de su **fecha de caducidad**:
  `Caducidad pedido = min(FechaPedido + 1 día + TiempoFabricación + DíasCaducidad)` de sus productos
  (la fabricación empieza el día siguiente a recibir el pedido).
- Si todos los productos se fabrican a la vez, **ningún pedido llega a tiempo** (todos mezclan productos de
  15 días de fabricación con Ensalada Preparada, que caduca a los 7). Por eso planificamos la fabricación
  *just in time*: cada producto termina el mismo día que el más lento y el pedido sale con 7 días de margen.
- Flota homogénea: coste/km, velocidad media y capacidad (nº de productos) constantes; un conductor por viaje (ida y vuelta).
- Objetivo: minimizar el nº de camiones y el coste/km respetando capacidad y caducidad
  → problema de rutas de vehículos con capacidad y ventanas de tiempo (**CVRPTW**).

## Datos

Base de datos `BDIADelivery` final (MySQL) entregada en clase: `data/raw/BDIADelivery_MySQL.sql`.
La versión inicial (SQL Server), que tenía las coordenadas mal, ya no está en el repositorio (queda en el historial de Git). Su análisis se conserva en `notebooks/obsoleta/`.

| Tabla | Filas | Contenido |
|---|---:|---|
| Pedidos | 133 | Id, fecha, cliente, destino |
| LineasPedido | 17.689 | 133 líneas por pedido, 1–500 unidades por línea |
| Productos | 10.000 | Precio, tiempo de fabricación (1–15 días), caducidad (7–730 días) |
| Destinos | 1.500 | Dirección, provincia, país, Latitud/Longitud y Coordenadas (geography) |
| Clientes | 500 | Datos de contacto |
| Provincias | 47 | Provincias españolas |

Para trabajar sin SQL Server, el script se convierte a CSV. **El script original nunca se modifica**:
solo se lee, y un test comprueba que sigue siendo idéntico al que nos dieron (MD5).

### Instalación y ejecución

Requisitos: Python 3.10 o superior. Los comandos se ejecutan desde la raíz del proyecto.

**Windows (PowerShell)**

```powershell
# 1. Crear y activar el entorno virtual
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Indicar dónde está el código fuente (solo una vez por terminal)
$env:PYTHONPATH = "src"

# 4. Convertir el script SQL a CSV
python -m ia_delivery.sql_loader data/raw/BDIADelivery_MySQL.sql data/processed

# 5. Preparar la capa Gold (las tablas que lee el simulador)
python -m ia_delivery.gold

# 6. Ejecutar los tests
python -m pytest tests
```

> Si PowerShell bloquea la activación del entorno virtual, ejecuta una vez
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a intentarlo.

**Windows (CMD)**

```cmd
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
set PYTHONPATH=src
python -m ia_delivery.sql_loader data/raw/BDIADelivery_MySQL.sql data/processed
python -m ia_delivery.gold
python -m pytest tests
```

**Linux / macOS (bash)**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m ia_delivery.sql_loader data/raw/BDIADelivery_MySQL.sql data/processed
PYTHONPATH=src python -m ia_delivery.gold
PYTHONPATH=src python -m pytest tests
```

### ⚠️ Aviso sobre los destinos (BBDD inicial, ya sustituida)

La BBDD final (MySQL) ya tiene coordenadas reales. Este aviso explica el problema que detectamos en la inicial:


Las coordenadas de la tabla `Destinos` son **aleatorias** dentro de un rectángulo de la península:

- El campo `Pais` no cuadra con la posición (67 de los 75 destinos de Portugal están en España;
  ninguno de los 45 de Andorra está en Andorra) y algunos puntos caen en el mar.
- `IdProvincia` sigue la misma numeración que `IdDestino`, sin relación con la posición.
- La columna `Coordenadas` (geography) **no coincide** con `Latitud`/`Longitud` en ningún destino.
  La guardamos descodificada en `GeoLatitud`/`GeoLongitud`.

El profesor confirmó que no era la buena y nos pasó la final (`BDIADelivery_MySQL.sql`), que sí está bien.
Más detalle en `notebooks/01_analisis_exploratorio.ipynb`.

## Distancias por carretera

No guardamos el mapa de carreteras de España: usamos [OSRM](https://project-osrm.org/), un motor de rutas
libre sobre OpenStreetMap. Le pasamos Mataró y los 127 destinos y nos devuelve los km y minutos por
carretera entre cada pareja de puntos. Se guardan en `data/processed/`:

- `matriz_carretera_km.csv` (128 × 128)
- `matriz_carretera_min.csv` (128 × 128)

Se leen con `ia_delivery.carreteras.cargar_matriz_carretera()`. Para volver a descargarlas
(hacen falta unas 9 consultas, porque el servidor público acepta 100 puntos como máximo):

```bash
PYTHONPATH=src python -m ia_delivery.carreteras
```

La matriz en línea recta (`ia_delivery.distancias.matriz_distancias`, Haversine) se queda para comparar:
por carretera sale de media un 33 % más.

## Simulador

Simulador en Streamlit. Tiene seis pestañas:

- **Mapa**: los pedidos sobre el mapa y, después de calcular, las rutas de cada camión siguiendo las carreteras
  (`trazados.py`: OSRM da el camino más corto con Contraction Hierarchies, una versión acelerada de Dijkstra).
  Los tramos se descargan una vez (`python -m ia_delivery.trazados`: Mataró con cada destino y destinos a menos
  de 500 km) y van en la capa Gold, así que el mapa no necesita internet, también en Render. Si falta un tramo
  se pide a OSRM en ese momento y, si no responde, va en línea recta discontinua.
- **Rutas**: una fila por camión con su recorrido, carga, km, horas, coste y margen de caducidad.
- **Pedidos**: la tabla con horas de ida y coste.
- **Análisis**: el EDA, con histograma, boxplot, dispersión y matriz de correlación (Pearson, Spearman o Kendall).
- **Calidad de datos**: % de nulos, duplicados y outliers por IQR de cada tabla.
- **Cómo funciona**: la explicación para el usuario.

Con los valores por defecto de la barra lateral (20.000 unidades, 80 km/h, 1,20 €/km) el simulador no calcula:
usa el plan ya guardado en `data/gold/planes.parquet` para cada espera máxima (`python -m ia_delivery.planes`).
En Render hay muy poca CPU y el optimizador llega al límite de 110 s antes de quitar el último camión
(salían 45 en vez de 44). Con cualquier otro valor se calcula en directo.

**Coste por km con el gasóleo de hoy** (`combustible.py`). Por defecto el coste por km no es fijo:
coste por km = otros costes por km + consumo × precio del gasóleo A. El precio es la mediana de todas las
gasolineras de España, del servicio REST del Geoportal de Gasolineras (Ministerio para la Transición Ecológica,
datos abiertos, sin registro), y se vuelve a consultar cada hora. Otros costes: 1,09 €/km, sacado del
Observatorio de Costes del Transporte de Mercancías por Carretera (enero 2025: 1,55 €/km cargado y el 29,7 %
combustible). Consumo: 33 L/100 km. Los dos se pueden cambiar en la barra lateral, y también se puede volver
al coste fijo de 1,20 €/km. Si el Ministerio no responde, se usa el último precio guardado
(`data/gold/gasoleo.json`, se actualiza con `python -m ia_delivery.combustible`) y se dice de qué día es.

En la barra lateral se fijan los parámetros de la flota. El botón **Calcular rutas** llama al optimizador con los km por carretera.

Siguiendo la regla de clase de que el dashboard no hace ingeniería de datos, la página solo lee la capa Gold (`data/gold/*.parquet`). Si cambian los datos o el código que la genera, vuelve a ejecutar `python -m ia_delivery.gold`; un test avisa si está desactualizada.

```bash
streamlit run app/app.py
```

### En línea (Render)

**Abrir el simulador: https://ia-delivery-routes.onrender.com** (plan gratuito: si nadie lo ha usado en un rato, la
primera visita tarda hasta un minuto en arrancar).

**Tests y publicación automática** (`.github/workflows/ci.yml`, GitHub Actions):
- En cada PR y en cada cambio en `main` se pasan todos los tests con Python 3.12.
- Si pasan y el cambio está en `main`, se avisa a Render con la *Deploy Hook* del servicio y publica la versión nueva.
- También se puede lanzar a mano desde la pestaña **Actions › Tests y publicación en Render › Run workflow**.

La *Deploy Hook* es una clave y va guardada como secreto **`RENDER_DEPLOY_HOOK`** en GitHub. Solo el dueño del
repositorio puede crearla: *Settings › Secrets and variables › Actions › New repository secret*, con el valor que da Render
en *Settings › Deploy Hook* del servicio `ia-delivery-routes`. Mientras no esté, los tests se pasan igual, pero para
publicar hay que pulsar en Render **Manual Deploy › Deploy latest commit**.

El simulador se publica en [Render](https://render.com) con `render.yaml`:
- instala `requirements.txt` con Python 3.12;
- arranca Streamlit en el puerto que da Render (`--server.port $PORT --server.address 0.0.0.0`).

No necesita nada más: lee la capa Gold y las matrices por carretera que ya están en el repositorio.

Para crearlo, en Render: **New › Blueprint** con este repositorio, o **New › Web Service** con la URL pública del repositorio y los mismos comandos. El plan gratuito se duerme si no se usa: la primera visita tarda un poco en arrancar.

## Optimizador de rutas

`src/ia_delivery/optimizador.py` calcula el plan de reparto con OR-Tools: cuántos camiones salen de
Mataró, a qué pedidos va cada uno y en qué orden.

- **Capacidad:** ningún camión lleva más unidades de las que caben.
- **Caducidad:** cada entrega llega antes de que caduque el producto. Con 7 días de margen y 9 h de
  conducción al día, eso son 63 h de volante como mucho desde Mataró.
- **Flota mínima:** primero se usan los menos camiones posibles y, con esa flota, los menos km. CP-SAT
  comprueba si la carga cabe en un camión menos y, si cabe, OR-Tools rehace las rutas.
- **Distancias:** los km por carretera de OSRM (`carreteras.py`) si están todos los destinos; si falta
  alguno (un escenario inventado), la línea recta para todo el plan. `plan.distancias` dice cuál se ha usado.

Con los 133 pedidos reales y camiones de 20.000 unidades salen **44 camiones** (65.282 km por carretera).
Es la flota mínima: CP-SAT demuestra que con 43 la carga no cabe.

**Varios viajes por camión** (`viajes.py`): un camión que ha vuelto a Mataró puede hacer otra ruta si
sus pedidos no esperan más de `espera_max_horas` y nada caduca. Por defecto la espera es 0 (apartado
1.5: no dejar pedidos esperando solo para ahorrar camiones), y con los datos reales todos los pedidos
están listos a la vez, así que cada camión hace un viaje. Si se permite esperar:

| Espera máxima | Camiones | Viajes | Entrega más tardía (h reales, caduca a las 168) |
|---|---|---|---|
| 0 h | 44 | 44 | 54,2 |
| 12 h | 42 | 44 | 54,2 |
| 24 h | 42 | 44 | 54,2 |
| 48 h | 23 | 44 | 87,8 |

```bash
python -m ia_delivery.optimizador        # 10 s por búsqueda; se puede pasar otro valor: ... optimizador 30
python -m ia_delivery.optimizador 10 48  # 10 s por búsqueda y hasta 48 h de espera
```

Desde código: `resolver(pedidos, capacidad, velocidad_kmh=80, coste_km=1.20, tiempo_s=10)` devuelve un
`PlanRutas` con `num_camiones`, `km_totales`, `coste_total`, `pedidos_sin_servir`, `distancias` y `rutas`. Cada ruta
tiene `camion`, `paradas` (IdPedido en orden), `horas_llegada`, `km`, `unidades`, `horas` y `coste`.

## Rendimiento (Goal 6)

`python -m ia_delivery.rendimiento` ejecuta el optimizador con 50, 133, 250 y 500 pedidos (sacados de los
reales con una semilla fija) y con 1, 5 y 10 s por búsqueda. Guarda la tabla en
`docs/rendimiento/rendimiento.csv` y los gráficos en `docs/img/rendimiento/`.

| Pedidos | Segundos (1 / 5 / 10 s por búsqueda) | Camiones | Mínimo por capacidad |
|---|---|---|---|
| 50 | 1,2 / 5,2 / 10,2 | 17 | 16 |
| 133 | 4,4 / 16,4 / 25,0 | 44 | 41 |
| 250 | 3,1 / 20,4 / 37,2 | 84 / 83 / 83 | 78 |
| 500 | 6,6 / 12,1 / 22,5 | 167 | 154 |

- **RNF-1 cumplido:** el caso más lento tarda 37 s, y 500 pedidos tardan 23 s como mucho.
- **El tiempo depende de las vueltas de CP-SAT, no del número de pedidos:** con 250 pedidos CP-SAT encuentra un camión que sobra y se rehacen las rutas; con 500 se queda sin tiempo y para antes.
- **Más tiempo de búsqueda apenas mejora el plan:** con 500 pedidos baja un 3 % los km y no quita camiones. Con 5 s se llega al mismo resultado que con 10 en casi la mitad de tiempo.
- **Camiones entre un 6 y un 8 % por encima del mínimo por capacidad,** porque los pedidos no se pueden partir. Con 133, CP-SAT demuestra que 44 es el mínimo de verdad.

## Comparativa de algoritmos de rutas

¿Por qué OR-Tools + GLS + CP-SAT y no otro? Lo comparamos con 10 alternativas en el mismo problema
(capacidad, caducidad y un viaje por camión), con `src/ia_delivery/comparativa.py`:

- **Referencia:** un camión por pedido.
- **Heurísticas clásicas** (programadas por nosotros): vecino más cercano, Clarke-Wright (ahorros) y barrido.
- **OR-Tools, solo la primera solución:** arco más barato, ahorros e inserción en paralelo.
- **OR-Tools + metaheurística** (10 s cada una): Guided Local Search, búsqueda tabú y recocido simulado.
- **El nuestro:** GLS + CP-SAT para quitar camiones (lo que usa `resolver`).

Elegimos con los **15 escenarios de validación** del generador y confirmamos con los **15 de prueba** (500 pedidos
cada uno) y con los **133 pedidos reales**, para no elegir y medir con los mismos datos. Métricas (clase de métricas):
% de planes válidos, % de acierto (saca la flota más pequeña), MAE y RMSE de camiones de más y % de km de más.

| Algoritmo | Acierto validación | Acierto prueba | MAE camiones (prueba) | Reales (camiones) | Tiempo |
|---|---:|---:|---:|---:|---:|
| **OR-Tools + GLS + CP-SAT (el nuestro)** | **93 %** | **87 %** | **0,13** | **44** | 27 s |
| OR-Tools + Guided Local Search | 67 % | 67 % | 0,40 | 45 | 11 s |
| OR-Tools + recocido simulado | 67 % | 67 % | 0,40 | 45 | 11 s |
| OR-Tools + búsqueda tabú | 67 % | 60 % | 0,53 | 45 | 11 s |
| OR-Tools: arco más barato | 47 % | 40 % | 0,73 | 45 | 1,4 s |
| Vecino más cercano | 40 % | 33 % | 0,80 | 45 | 0,03 s |
| Clarke-Wright (ahorros) | 0 % | 7 % | 2,27 | 45 | 0,3 s |
| Barrido | 0 % | 0 % | 9,60 | 47 | 0 s |

Todos dan planes válidos el 100 % de las veces, así que esa métrica sola no distingue (como la paradoja
de la *accuracy*). El nuestro es el que más veces saca la flota mínima y el único que llega a 44 camiones
con los pedidos reales; a cambio tarda más, pero sigue por debajo de los 2 minutos del RNF-1. Resultados
completos en `data/processed/comparativa_algoritmos.csv` y gráficos en `docs/img/comparativa/`.

```bash
python -m ia_delivery.comparativa      # unos 35 minutos; con un número (p. ej. 3) solo usa esos escenarios
```

## Estructura

```
data/raw/          script SQL original
data/processed/    CSV generados desde el SQL (capa Silver; data/raw es la Bronze)
data/gold/         tablas que lee el simulador, en Parquet (capa Gold: python -m ia_delivery.gold)
src/ia_delivery/   código del prototipo (carga, preprocesado, optimización)
app/               interfaz Streamlit (simulador)
notebooks/         estudio previo de la BBDD (gráficos en docs/img/eda)
tests/             pruebas unitarias, de integración y de aceptación
docs/              figuras y capturas para la documentación
tools/             utilidades (capturas de código para la memoria)
```

## Plan de trabajo

Sigue el «Calendario GOALS» del grupo. La memoria completa está en el Drive del grupo (P1G1).

| Fase | Goal | Contenido | Estado |
|---|---|---|---|
| 1. Arquitectura, entorno y datos | 1 | Requisitos, arquitectura y repositorio | 🟡 Repo y requisitos hechos; faltan diagramas |
| | 2 | Carga de la BBDD, estudio previo y generación de escenarios | 🟡 Carga y estudio previo hechos; faltan escenarios |
| 2. Prototipo IA y algoritmia | 3 | Enrutamiento base desde Mataró (OR-Tools) | ✅ `optimizador.py` |
| | 4 | Restricciones de capacidad y caducidad, flota mínima | ✅ Con km por carretera (OSRM) y conectado al simulador: 44 camiones, todos los pedidos a tiempo |
| 3. Validación y rendimiento | 5 | Pruebas unitarias, de integración y de aceptación | 🟡 Primeros tests de la carga |
| | 6 | Análisis de rendimiento | ✅ `rendimiento.py` (se puede repetir con los escenarios de Javier) |
| 4. Documentación y cierre | 7–10 | Especificaciones, casos de uso, manual, vídeo y entrega (15/12/2026) | ⏳ |

## Trabajo de Pol

Lo que ha hecho Pol Carvajal en el prototipo, dónde está cada parte y en qué issue o rama:

| Qué | Dónde | Issue / rama |
|---|---|---|
| Ejemplo mínimo de OR-Tools: 1 camión, Mataró y 5 destinos inventados (la ruta óptima se comprueba por fuerza bruta) | `src/ia_delivery/ejemplo_ortools.py` | [#12](https://github.com/marcfg2002/IA-Delivery-Routes/issues/12) · rama `pol` |
| Capa **Gold** en Parquet: el simulador solo lee datos ya preparados («el dashboard no hace ingeniería de datos») | `src/ia_delivery/gold.py`, `data/gold/` | [#12](https://github.com/marcfg2002/IA-Delivery-Routes/issues/12) · rama `pol` |
| Pestaña **Análisis** (EDA): histograma, boxplot, dispersión y matriz de correlación (Pearson, Spearman o Kendall) | `src/ia_delivery/analisis.py`, `app/pestanas.py`, `app/graficos.py` | [#12](https://github.com/marcfg2002/IA-Delivery-Routes/issues/12) · rama `pol` |
| Pestaña **Calidad de datos**: % de nulos, duplicados y outliers (IQR) por tabla y por columna | `src/ia_delivery/calidad.py`, `app/pestanas.py` | [#12](https://github.com/marcfg2002/IA-Delivery-Routes/issues/12) · rama `pol` |
| **Animaciones** (ver la lista debajo) | `app/animaciones.py` | [#10](https://github.com/marcfg2002/IA-Delivery-Routes/issues/10) · `10-simulador-animaciones-y-pulido-visual` |
| **La ruta en 3D** (ver la lista debajo) | `app/animaciones.py` | [#11](https://github.com/marcfg2002/IA-Delivery-Routes/issues/11) · `11-simulador-mapa-3d-con-las-rutas-desde-mataro` |
| **Optimizador de rutas** con capacidad, caducidad y flota mínima (OR-Tools + CP-SAT) | `src/ia_delivery/optimizador.py` | [#16](https://github.com/marcfg2002/IA-Delivery-Routes/issues/16) · `16-optimizador-rutas-con-capacidad-caducidad-y-flota-minima` |

Las animaciones:

- Las cifras cuentan desde 0 al abrir la página.
- El mínimo de camiones late al cambiar la capacidad.
- Los pedidos brotan en el mapa en oleadas por distancia.
- Las pestañas entran con un fundido.
- Los gráficos se resaltan al pasar el ratón.

La ruta en 3D:

- La entrada se ve en perspectiva: un camión recorre una carretera que se aleja desde Mataró.
- Cada parada se levanta de cara al usuario y, al final, la carretera gira hasta quedar de frente.

Las animaciones solo usan `transform` y `opacity`, y se desactivan si el sistema pide reducir el movimiento.

**Forma de trabajar:** cada tarea sigue el mismo camino.

1. Se abre una issue.
2. Se crea una rama con su número (`N-titulo`).
3. Se hacen commits pequeños.
4. Se abre una PR a `main` con `Closes #N`.

Todo va con tests (`python -m pytest tests`).

## Autores

Marc Fernández González · Pol Carvajal García · Javier Givica Ferrer
