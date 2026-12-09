"""
Textos del simulador en español (es), catalán (ca) e inglés (en).

Uso:
    from idiomas import t
    t("tabs.mapa")                      # texto en el idioma elegido
    t("mapa.ruta", camion=3, ...)    # con huecos {camion}

El idioma se guarda en `st.session_state["idioma"]` (cada usuario tiene el suyo).
Si falta una clave en un idioma, se usa el español.
"""
from __future__ import annotations

IDIOMAS = {"es": "Español", "ca": "Català", "en": "English"}
IDIOMA_POR_DEFECTO = "es"
CLAVE_IDIOMA = "idioma"


def idioma() -> str:
    """Idioma activo de la sesión actual (es, ca o en)."""
    try:
        import streamlit as st
        codigo = st.session_state.get(CLAVE_IDIOMA, IDIOMA_POR_DEFECTO)
    except Exception:  # fuera de Streamlit (tests, scripts)
        return IDIOMA_POR_DEFECTO
    return codigo if codigo in IDIOMAS else IDIOMA_POR_DEFECTO


def t(clave: str, **huecos) -> str:
    """Texto `clave` en el idioma activo; `huecos` rellena los {nombres} del texto."""
    texto = TEXTOS[idioma()].get(clave)
    if texto is None:
        texto = TEXTOS[IDIOMA_POR_DEFECTO][clave]
    return texto.format(**huecos) if huecos else texto


def existe(clave: str) -> bool:
    """True si la clave está traducida en el idioma activo."""
    return clave in TEXTOS[idioma()]


# ============================================================================
# ESPAÑOL
# ============================================================================
ES = {
    # --- Pedidos en CSV
    "bbdd.etiqueta": "Base de datos",
    "bbdd.profes": "La de clase (133)",
    "bbdd.grande": "Grande (5.000)",
    "bbdd.ayuda": "La grande es la misma base de datos con 5.000 pedidos de 200 líneas, como en los scripts de los profes. Sin km por carretera para sus 1.500 destinos, va en línea recta.",
    "bbdd.lenta": "Con 5.000 pedidos y otros valores, el plan se calcula en directo y puede tardar un par de minutos.",
    "csv.titulo": "Probar con otros pedidos (CSV)",
    "csv.subir": "Sube un CSV de pedidos",
    "csv.volver": "Volver a los pedidos reales",
    "csv.ejemplo": "Descargar CSV de ejemplo",
    "csv.linea_recta": "Hay destinos que no están en la matriz por carretera de la capa Gold, así que todo el plan se calcula en línea recta.",

    # --- Página general
    "pagina.titulo": "Planificador de rutas · IA DELIVERY",
    "idioma.etiqueta": "Idioma",
    "error.datos": "Los datos del simulador no están preparados. {error}",

    # --- Mapa
    "mapa.capa": "Mapa",
    "mapa.sede": "Sede de IA DELIVERY SL (Mataró)",
    "mapa.ruta": "<b>Camión {camion}, viaje {viaje}</b><br>{pedidos} pedidos, {unidades} unidades<br>{km} km, {horas} h",
    "mapa.pedido": "<b>Pedido {id}</b>, {provincia}<br>{unidades} unidades<br>{km} km por carretera, {horas} h de ida",
    "mapa.pedido_recta": "<b>Pedido {id}</b>, {provincia}<br>{unidades} unidades<br>{km} km en línea recta, {horas} h de ida",
    "mapa.dibujando": "Dibujando las rutas por carretera…",
    "mapa.nota_rutas": "Las líneas son las rutas de cada camión por carretera.",
    "mapa.nota_rutas_recta": "Las líneas son las rutas de cada camión, en línea recta discontinua: la BBDD grande no tiene km por carretera.",
    "mapa.nota_rutas_sin": "Las líneas son las rutas de cada camión por carretera; {n} sin conexión con el servidor de rutas van en línea recta discontinua.",
    "mapa.tamano": "El tamaño del punto indica las unidades del pedido.",

    # --- Barra lateral
    "lateral.titulo": "Tu flota",
    "lateral.texto": "Todos los camiones son iguales. Cambia los valores y el resto de la página se recalcula.",
    "lateral.capacidad": "Capacidad por camión (unidades)",
    "lateral.capacidad_ayuda": "Número de productos que caben en un camión.",
    "lateral.velocidad": "Velocidad media (km/h)",
    "lateral.coste": "Coste por kilómetro (€)",
    "lateral.modo_coste": "Coste por kilómetro",
    "lateral.gasoleo_hoy": "Con el gasóleo de hoy",
    "lateral.fijo": "Fijo",
    "lateral.modo_coste_ayuda": "El precio actual se obtiene del Ministerio; si no responde, se usa el último precio guardado.",
    "lateral.consumo": "Consumo (L/100 km)",
    "lateral.otros_costes": "Otros costes por km (€)",
    "lateral.otros_costes_ayuda": "Conductor, peajes, mantenimiento, seguros y amortización. Estimación del Observatorio de Costes del Transporte.",
    "gasoleo.consultando": "Consultando el precio del gasóleo…",
    "gasoleo.no_guardado": "No hay un precio del gasóleo guardado: se usa el coste fijo.",
    "gasoleo.hoy": "hoy, {fecha}",
    "gasoleo.ultimo_guardado": "último guardado, del {fecha}",
    "gasoleo.detalle": "Gasóleo A: <b>{precio} €/L</b> ({origen}; mediana de {gasolineras} gasolineras).<br>Coste: <b>{coste} €/km</b>.",
    "lateral.espera": "Espera máxima de un pedido en Mataró",
    "lateral.espera_formato": "{h} h",
    "lateral.espera_ayuda": "Cuánto puede esperar un pedido ya listo a que vuelva un camión para salir. Con 0 h cada camión hace un solo viaje; si se permite esperar, un camión puede repetir y hacen falta menos, pero las entregas llegan más tarde (siempre antes de caducar).",
    "lateral.calcular": "Calcular rutas",

    # --- Cabecera y tira
    "cabecera.titulo": "Planificador de rutas",
    "cabecera.subtitulo": "Reparto de los pedidos pendientes de IA DELIVERY desde Mataró, antes de que caduquen.",
    "cabecera.sello": "{n} pedidos del {fecha}",
    "tira.origen": "Mataró",
    "tira.origen_que": "salida de todos los camiones",
    "tira.pedidos": "pedidos pendientes",
    "tira.destinos": "destinos en España",
    "tira.unidades": "unidades a repartir",
    "tira.minimo": "camiones como mínimo",
    "tira.nota": "con {capacidad} unidades y un viaje por camión",

    # --- Plan
    "plan.calculando": "Buscando la flota mínima y las rutas. Tarda alrededor de medio minuto…",
    "plan.ok": "Todos los pedidos llegan antes de caducar.",
    "plan.sin_servir": "{n} pedidos no caben en un camión o no llegan a tiempo ni yendo solos.",
    "plan.desactualizado": "Has cambiado la flota: pulsa «Calcular rutas» para rehacer el plan.",
    "plan.camiones": "camiones necesarios",
    "plan.viajes": "viajes",
    "plan.km": "km por carretera",
    "plan.km_recta": "km en línea recta",
    "plan.coste": "coste total",
    "plan.servidos": "pedidos servidos",

    # --- Pestañas
    "tabs.mapa": "Mapa",
    "tabs.rutas": "Rutas",
    "tabs.pedidos": "Pedidos",
    "tabs.analisis": "Análisis",
    "tabs.calidad": "Calidad de datos",
    "tabs.como": "Cómo funciona",

    # --- Pestaña Rutas
    "rutas.vacio": "Pulsa **Calcular rutas** en la barra lateral para ver qué hace cada camión.",
    "rutas.camion": "Camión",
    "rutas.viaje": "Viaje",
    "rutas.sale": "Sale",
    "rutas.sale_ayuda": "Horas desde que están listos los primeros pedidos.",
    "rutas.recorrido": "Recorrido desde Mataró",
    "rutas.pedidos": "Pedidos",
    "rutas.carga": "Carga",
    "rutas.km": "Km (ida y vuelta)",
    "rutas.horas": "Horas de volante",
    "rutas.coste": "Coste",
    "rutas.holgura": "Margen hasta caducar",
    "rutas.holgura_ayuda": "Horas reales que le sobran a la entrega más justa del viaje antes de caducar, contando la espera en Mataró y los descansos del tacógrafo (9 h al volante al día).",

    # --- Pestaña Pedidos
    "pedidos.pedido": "Pedido",
    "pedidos.unidades": "Unidades",
    "pedidos.km": "Km por carretera desde Mataró",
    "pedidos.horas": "Horas de ida",
    "pedidos.coste": "Ida y vuelta (€)",
    "pedidos.coste_ayuda": "Si el pedido fuera solo en un camión",
    "pedidos.dias": "Días hasta caducar",
    "pedidos.dias_formato": "%d días",

    # --- Cómo funciona
    "como.texto": (
        '<div class="como">\n\n'
        "#### Qué estás viendo\n"
        "Cada punto del mapa es un destino con pedidos pendientes. Todos salen de la sede de Mataró, "
        "y cada pedido tiene que ir entero en un solo camión.\n\n"
        "#### El mínimo de camiones\n"
        "Es la cuenta más sencilla: las unidades de todos los pedidos entre la capacidad de un camión. "
        "El número real será mayor, porque además hay que respetar las distancias y la caducidad.\n\n"
        "#### Calcular rutas\n"
        "El optimizador (OR-Tools) agrupa los pedidos en camiones y decide el orden de las paradas. "
        "Primero busca la flota más pequeña que respeta la capacidad y la caducidad, y después los "
        "menos kilómetros. Los km son reales por carretera (OSRM, sobre OpenStreetMap), y en el mapa "
        "cada ruta sigue las carreteras: OSRM busca el camino más corto entre paradas con Contraction "
        "Hierarchies, una versión acelerada del algoritmo de Dijkstra.\n\n"
        "Con **Espera máxima** decides cuánto puede esperar un pedido ya listo a que vuelva un camión. "
        "Con 0 h cada camión hace un viaje; si dejas esperar, un mismo camión puede hacer varios y hacen "
        "falta menos, a cambio de que algunas entregas lleguen más tarde (nunca caducadas).\n\n"
        "#### De dónde salen los datos\n"
        "Los datos se organizan en tres capas, de lo más crudo a lo más útil:\n\n"
        "- **Bronze** (`data/raw`): el script SQL original de la base de datos, que nunca se modifica.\n"
        "- **Silver** (`data/processed`): una tabla limpia por cada tabla de la base de datos.\n"
        "- **Gold** (`data/gold`): lo que usa esta página, ya calculado (pedidos, calidad de datos, "
        "outliers y correlaciones). La página solo lee y dibuja: no prepara datos al abrirse.\n\n</div>"
    ),
    "como.caducidad": (
        "Todos los pedidos llevan productos que caducan a los 7 días. "
        "Por eso la fabricación se planifica para que todo termine a la vez y el camión salga con "
        "7 días de margen para llegar a su destino."
    ),

    # --- Franjas de distancia
    "franja.cerca": "menos de 250 km",
    "franja.media": "de 250 a 500 km",
    "franja.lejos": "de 500 a 750 km",
    "franja.muy_lejos": "más de 750 km",

    # --- Variables
    "var.Unidades": "Unidades",
    "var.Importe": "Importe (€)",
    "var.DistanciaKm": "Distancia (km)",
    "var.Latitud": "Latitud",
    "var.Longitud": "Longitud",

    # --- Gráficos
    "graf.unidades_pedido": "Unidades por pedido",
    "graf.pedidos": "Pedidos",
    "graf.unidades": "Unidades",
    "graf.pedido": "Pedido",
    "graf.provincia": "Provincia",
    "graf.distancia_mataro": "Distancia a Mataró (km)",
    "graf.distancia": "Distancia (km)",
    "graf.unidades_del_pedido": "Unidades del pedido",
    "graf.fila": "Fila",
    "graf.columna": "Columna",
    "graf.correlacion": "Correlación",

    # --- Análisis
    "analisis.intro": "Estudio de los pedidos antes de optimizar las rutas. Cada gráfico responde a una pregunta con el tipo de gráfico que mejor la contesta.",
    "analisis.p_unidades": "¿Cuántas unidades lleva cada pedido?",
    "analisis.c_histograma": "**Histograma**: distribución de una variable numérica. Los pedidos llevan entre {min} y {max} unidades, así que la capacidad del camión decide cuántos caben en un viaje.",
    "analisis.p_lejos": "¿Hay destinos anormalmente lejos?",
    "analisis.c_boxplot": "**Boxplot**: mediana, cuartiles y outliers (lo que queda a más de 1,5 veces el rango intercuartílico de la caja). Cada punto es un pedido.",
    "analisis.p_grandes": "¿Los pedidos lejanos son más grandes?",
    "analisis.c_dispersion": "**Gráfico de dispersión**: relación entre dos variables. Pearson = {r}: relación {intensidad}. El tamaño del pedido no depende de lo lejos que esté.",
    "analisis.p_juntas": "¿Qué variables van juntas?",
    "analisis.coeficiente": "Coeficiente de correlación",
    "analisis.c_mapa_calor": "**Mapa de calor** de la matriz de correlación (de −1 a 1). {metodo}: {descripcion}",
    "analisis.recuadro": "<b>Correlación no implica causalidad.</b> Con {metodo}, la relación más fuerte es <b>{a} ↔ {b}</b> ({valor}, {intensidad}). {explicacion}",
    "analisis.expl_distancia_longitud": "Mataró está en el extremo este de la península: cuanto más al oeste está un destino (longitud menor), más lejos queda. Es geografía, no una causa del negocio.",
    "analisis.expl_unidades_importe": "Cuantas más unidades lleva un pedido, más cuesta: el importe sale de multiplicar unidades por precio.",

    # --- Intensidad de una correlación
    "int.fuerte": "fuerte",
    "int.moderada": "moderada",
    "int.debil": "débil",
    "int.nula": "prácticamente nula",
    "int.directa": "directa",
    "int.inversa": "inversa",
    "int.y_directa": "y",
    "int.y_inversa": "e",

    # --- Calidad de datos
    "calidad.intro": "Antes de calcular rutas comprobamos que los datos son fiables: valores vacíos, filas repetidas y valores atípicos en cada tabla de la base de datos.",
    "calidad.estado_ok": "sin valores vacíos ni filas repetidas",
    "calidad.estado_incidencias": "con incidencias",
    "calidad.titulo": "{tablas} tablas y {filas} filas revisadas, {estado}",
    "calidad.atipicos": "Valores atípicos por columna",
    "calidad.tabla": "Tabla",
    "calidad.filas": "Filas",
    "calidad.pct_nulos": "% nulos",
    "calidad.pct_duplicados": "% duplicados",
    "calidad.pct_outliers": "% outliers",
    "calidad.medidas": "Columnas analizadas",
    "calidad.medidas_ayuda": "Columnas numéricas que son magnitudes; los identificadores y códigos no se miran.",
    "calidad.columna": "Columna",
    "calidad.min": "Mínimo",
    "calidad.max": "Máximo",
    "calidad.limite_inf": "Límite inferior",
    "calidad.limite_sup": "Límite superior",
    "calidad.recuadro": "<b>Un outlier no es un error.</b> Con el rango intercuartílico (IQR), un valor es atípico si queda fuera de [Q1 − 1,5·IQR, Q3 + 1,5·IQR]. Donde más hay es en <b>{columna}</b> de {tabla}: un {pct} % supera {limite} (el máximo es {maximo}). Son valores reales del negocio, como productos que duran uno o dos años o líneas de pedido grandes, así que no se borran ni se imputan.",

    # --- Métodos de correlación (solo se usan en ca/en; en español salen del código original)
    "metodo.pearson.etiqueta": "Pearson",
    "metodo.pearson.descripcion": "mide la relación lineal entre dos variables.",
    "metodo.spearman.etiqueta": "Spearman",
    "metodo.spearman.descripcion": "mide si dos variables crecen juntas, aunque no sea en línea recta (usa posiciones, no valores).",
    "metodo.kendall.etiqueta": "Kendall",
    "metodo.kendall.descripcion": "compara pares de pedidos y cuenta cuántos van en el mismo sentido en las dos variables.",
}

# ============================================================================
# CATALÀ
# ============================================================================
CA = {
    # --- Pedidos en CSV
    "bbdd.etiqueta": "Base de dades",
    "bbdd.profes": "La de classe (133)",
    "bbdd.grande": "Gran (5.000)",
    "bbdd.ayuda": "La gran és la mateixa base de dades amb 5.000 comandes de 200 línies, com als scripts dels professors. Sense km per carretera per a les seves 1.500 destinacions, va en línia recta.",
    "bbdd.lenta": "Amb 5.000 comandes i altres valors, el pla es calcula en directe i pot trigar un parell de minuts.",
    "csv.titulo": "Provar amb altres comandes (CSV)",
    "csv.subir": "Puja un CSV de comandes",
    "csv.volver": "Tornar a les comandes reals",
    "csv.ejemplo": "Descarregar CSV d'exemple",
    "csv.linea_recta": "Hi ha destinacions que no són a la matriu per carretera de la capa Gold, així que tot el pla es calcula en línia recta.",

    "pagina.titulo": "Planificador de rutes · IA DELIVERY",
    "idioma.etiqueta": "Llengua",
    "error.datos": "Les dades del simulador no estan preparades. {error}",

    "mapa.capa": "Mapa",
    "mapa.sede": "Seu d'IA DELIVERY SL (Mataró)",
    "mapa.ruta": "<b>Camió {camion}, viatge {viaje}</b><br>{pedidos} comandes, {unidades} unitats<br>{km} km, {horas} h",
    "mapa.pedido": "<b>Comanda {id}</b>, {provincia}<br>{unidades} unitats<br>{km} km per carretera, {horas} h d'anada",
    "mapa.pedido_recta": "<b>Comanda {id}</b>, {provincia}<br>{unidades} unitats<br>{km} km en línia recta, {horas} h d'anada",
    "mapa.dibujando": "Dibuixant les rutes per carretera…",
    "mapa.nota_rutas": "Les línies són les rutes de cada camió per carretera.",
    "mapa.nota_rutas_recta": "Les línies són les rutes de cada camió, en línia recta discontínua: la BD gran no té km per carretera.",
    "mapa.nota_rutas_sin": "Les línies són les rutes de cada camió per carretera; {n} sense connexió amb el servidor de rutes van en línia recta discontínua.",
    "mapa.tamano": "La mida del punt indica les unitats de la comanda.",

    "lateral.titulo": "La teva flota",
    "lateral.texto": "Tots els camions són iguals. Canvia els valors i la resta de la pàgina es recalcula.",
    "lateral.capacidad": "Capacitat per camió (unitats)",
    "lateral.capacidad_ayuda": "Nombre de productes que caben en un camió.",
    "lateral.velocidad": "Velocitat mitjana (km/h)",
    "lateral.coste": "Cost per quilòmetre (€)",
    "lateral.modo_coste": "Cost per quilòmetre",
    "lateral.gasoleo_hoy": "Amb el gasoil d'avui",
    "lateral.fijo": "Fix",
    "lateral.modo_coste_ayuda": "El preu actual s'obté del Ministeri; si no respon, s'utilitza l'últim preu desat.",
    "lateral.consumo": "Consum (L/100 km)",
    "lateral.otros_costes": "Altres costos per km (€)",
    "lateral.otros_costes_ayuda": "Conductor, peatges, manteniment, assegurances i amortització. Estimació de l'Observatori de Costos del Transport.",
    "gasoleo.consultando": "Consultant el preu del gasoil…",
    "gasoleo.no_guardado": "No hi ha cap preu del gasoil desat: s'utilitza el cost fix.",
    "gasoleo.hoy": "avui, {fecha}",
    "gasoleo.ultimo_guardado": "últim desat, del {fecha}",
    "gasoleo.detalle": "Gasoil A: <b>{precio} €/L</b> ({origen}; mediana de {gasolineras} gasolineres).<br>Cost: <b>{coste} €/km</b>.",
    "lateral.espera": "Espera màxima d'una comanda a Mataró",
    "lateral.espera_formato": "{h} h",
    "lateral.espera_ayuda": "Quant pot esperar una comanda ja llesta que torni un camió per sortir. Amb 0 h cada camió fa un sol viatge; si es permet esperar, un camió pot repetir i en fan falta menys, però els lliuraments arriben més tard (sempre abans de caducar).",
    "lateral.calcular": "Calcular rutes",

    "cabecera.titulo": "Planificador de rutes",
    "cabecera.subtitulo": "Repartiment de les comandes pendents d'IA DELIVERY des de Mataró, abans que caduquin.",
    "cabecera.sello": "{n} comandes del {fecha}",
    "tira.origen": "Mataró",
    "tira.origen_que": "sortida de tots els camions",
    "tira.pedidos": "comandes pendents",
    "tira.destinos": "destinacions a Espanya",
    "tira.unidades": "unitats a repartir",
    "tira.minimo": "camions com a mínim",
    "tira.nota": "amb {capacidad} unitats i un viatge per camió",

    "plan.calculando": "Cercant la flota mínima i les rutes. Triga uns trenta segons…",
    "plan.ok": "Totes les comandes arriben abans de caducar.",
    "plan.sin_servir": "{n} comandes no caben en un camió o no arriben a temps ni anant soles.",
    "plan.desactualizado": "Has canviat la flota: prem «Calcular rutes» per refer el pla.",
    "plan.camiones": "camions necessaris",
    "plan.viajes": "viatges",
    "plan.km": "km per carretera",
    "plan.km_recta": "km en línia recta",
    "plan.coste": "cost total",
    "plan.servidos": "comandes servides",

    "tabs.mapa": "Mapa",
    "tabs.rutas": "Rutes",
    "tabs.pedidos": "Comandes",
    "tabs.analisis": "Anàlisi",
    "tabs.calidad": "Qualitat de les dades",
    "tabs.como": "Com funciona",

    "rutas.vacio": "Prem **Calcular rutes** a la barra lateral per veure què fa cada camió.",
    "rutas.camion": "Camió",
    "rutas.viaje": "Viatge",
    "rutas.sale": "Surt",
    "rutas.sale_ayuda": "Hores des que estan llestes les primeres comandes.",
    "rutas.recorrido": "Recorregut des de Mataró",
    "rutas.pedidos": "Comandes",
    "rutas.carga": "Càrrega",
    "rutas.km": "Km (anada i tornada)",
    "rutas.horas": "Hores de volant",
    "rutas.coste": "Cost",
    "rutas.holgura": "Marge fins a caducar",
    "rutas.holgura_ayuda": "Hores reals que li sobren al lliurament més just del viatge abans de caducar, comptant l'espera a Mataró i els descansos del tacògraf (9 h al volant al dia).",

    "pedidos.pedido": "Comanda",
    "pedidos.unidades": "Unitats",
    "pedidos.km": "Km per carretera des de Mataró",
    "pedidos.horas": "Hores d'anada",
    "pedidos.coste": "Anada i tornada (€)",
    "pedidos.coste_ayuda": "Si la comanda anés sola en un camió",
    "pedidos.dias": "Dies fins a caducar",
    "pedidos.dias_formato": "%d dies",

    "como.texto": (
        '<div class="como">\n\n'
        "#### Què estàs veient\n"
        "Cada punt del mapa és una destinació amb comandes pendents. Totes surten de la seu de Mataró, "
        "i cada comanda ha d'anar sencera en un sol camió.\n\n"
        "#### El mínim de camions\n"
        "És el compte més senzill: les unitats de totes les comandes entre la capacitat d'un camió. "
        "El nombre real serà més gran, perquè a més cal respectar les distàncies i la caducitat.\n\n"
        "#### Calcular rutes\n"
        "L'optimitzador (OR-Tools) agrupa les comandes en camions i decideix l'ordre de les parades. "
        "Primer busca la flota més petita que respecta la capacitat i la caducitat, i després els "
        "menys quilòmetres. Els km són reals per carretera (OSRM, sobre OpenStreetMap), i al mapa "
        "cada ruta segueix les carreteres: OSRM busca el camí més curt entre parades amb Contraction "
        "Hierarchies, una versió accelerada de l'algorisme de Dijkstra.\n\n"
        "Amb **Espera màxima** decideixes quant pot esperar una comanda ja llesta que torni un camió. "
        "Amb 0 h cada camió fa un viatge; si deixes esperar, un mateix camió en pot fer diversos i en fan "
        "falta menys, a canvi que alguns lliuraments arribin més tard (mai caducats).\n\n"
        "#### D'on surten les dades\n"
        "Les dades s'organitzen en tres capes, del més cru al més útil:\n\n"
        "- **Bronze** (`data/raw`): l'script SQL original de la base de dades, que mai no es modifica.\n"
        "- **Silver** (`data/processed`): una taula neta per cada taula de la base de dades.\n"
        "- **Gold** (`data/gold`): el que fa servir aquesta pàgina, ja calculat (comandes, qualitat de "
        "dades, outliers i correlacions). La pàgina només llegeix i dibuixa: no prepara dades en obrir-se.\n\n</div>"
    ),
    "como.caducidad": (
        "Totes les comandes porten productes que caduquen als 7 dies. "
        "Per això la fabricació es planifica perquè tot acabi alhora i el camió surti amb "
        "7 dies de marge per arribar a la seva destinació."
    ),

    "franja.cerca": "menys de 250 km",
    "franja.media": "de 250 a 500 km",
    "franja.lejos": "de 500 a 750 km",
    "franja.muy_lejos": "més de 750 km",

    "var.Unidades": "Unitats",
    "var.Importe": "Import (€)",
    "var.DistanciaKm": "Distància (km)",
    "var.Latitud": "Latitud",
    "var.Longitud": "Longitud",

    "graf.unidades_pedido": "Unitats per comanda",
    "graf.pedidos": "Comandes",
    "graf.unidades": "Unitats",
    "graf.pedido": "Comanda",
    "graf.provincia": "Província",
    "graf.distancia_mataro": "Distància a Mataró (km)",
    "graf.distancia": "Distància (km)",
    "graf.unidades_del_pedido": "Unitats de la comanda",
    "graf.fila": "Fila",
    "graf.columna": "Columna",
    "graf.correlacion": "Correlació",

    "analisis.intro": "Estudi de les comandes abans d'optimitzar les rutes. Cada gràfic respon una pregunta amb el tipus de gràfic que millor la contesta.",
    "analisis.p_unidades": "Quantes unitats porta cada comanda?",
    "analisis.c_histograma": "**Histograma**: distribució d'una variable numèrica. Les comandes porten entre {min} i {max} unitats, així que la capacitat del camió decideix quantes caben en un viatge.",
    "analisis.p_lejos": "Hi ha destinacions anormalment lluny?",
    "analisis.c_boxplot": "**Boxplot**: mediana, quartils i outliers (el que queda a més d'1,5 vegades el rang interquartílic de la caixa). Cada punt és una comanda.",
    "analisis.p_grandes": "Les comandes llunyanes són més grans?",
    "analisis.c_dispersion": "**Gràfic de dispersió**: relació entre dues variables. Pearson = {r}: relació {intensidad}. La mida de la comanda no depèn de com de lluny estigui.",
    "analisis.p_juntas": "Quines variables van juntes?",
    "analisis.coeficiente": "Coeficient de correlació",
    "analisis.c_mapa_calor": "**Mapa de calor** de la matriu de correlació (de −1 a 1). {metodo}: {descripcion}",
    "analisis.recuadro": "<b>Correlació no implica causalitat.</b> Amb {metodo}, la relació més forta és <b>{a} ↔ {b}</b> ({valor}, {intensidad}). {explicacion}",
    "analisis.expl_distancia_longitud": "Mataró és a l'extrem est de la península: com més a l'oest és una destinació (longitud menor), més lluny queda. És geografia, no una causa del negoci.",
    "analisis.expl_unidades_importe": "Com més unitats porta una comanda, més costa: l'import surt de multiplicar unitats per preu.",

    "int.fuerte": "forta",
    "int.moderada": "moderada",
    "int.debil": "feble",
    "int.nula": "pràcticament nul·la",
    "int.directa": "directa",
    "int.inversa": "inversa",
    "int.y_directa": "i",
    "int.y_inversa": "i",

    "calidad.intro": "Abans de calcular rutes comprovem que les dades són fiables: valors buits, files repetides i valors atípics a cada taula de la base de dades.",
    "calidad.estado_ok": "sense valors buits ni files repetides",
    "calidad.estado_incidencias": "amb incidències",
    "calidad.titulo": "{tablas} taules i {filas} files revisades, {estado}",
    "calidad.atipicos": "Valors atípics per columna",
    "calidad.tabla": "Taula",
    "calidad.filas": "Files",
    "calidad.pct_nulos": "% nuls",
    "calidad.pct_duplicados": "% duplicats",
    "calidad.pct_outliers": "% outliers",
    "calidad.medidas": "Columnes analitzades",
    "calidad.medidas_ayuda": "Columnes numèriques que són magnituds; els identificadors i els codis no es miren.",
    "calidad.columna": "Columna",
    "calidad.min": "Mínim",
    "calidad.max": "Màxim",
    "calidad.limite_inf": "Límit inferior",
    "calidad.limite_sup": "Límit superior",
    "calidad.recuadro": "<b>Un outlier no és un error.</b> Amb el rang interquartílic (IQR), un valor és atípic si queda fora de [Q1 − 1,5·IQR, Q3 + 1,5·IQR]. On n'hi ha més és a <b>{columna}</b> de {tabla}: un {pct} % supera {limite} (el màxim és {maximo}). Són valors reals del negoci, com productes que duren un o dos anys o línies de comanda grans, així que no s'esborren ni s'imputen.",

    "metodo.pearson.etiqueta": "Pearson",
    "metodo.pearson.descripcion": "mesura la relació lineal entre dues variables.",
    "metodo.spearman.etiqueta": "Spearman",
    "metodo.spearman.descripcion": "mesura si dues variables creixen juntes, encara que no sigui en línia recta (fa servir posicions, no valors).",
    "metodo.kendall.etiqueta": "Kendall",
    "metodo.kendall.descripcion": "compara parelles de comandes i compta quantes van en el mateix sentit en les dues variables.",
}

# ============================================================================
# ENGLISH
# ============================================================================
EN = {
    # --- Pedidos en CSV
    "bbdd.etiqueta": "Database",
    "bbdd.profes": "The class one (133)",
    "bbdd.grande": "Large (5,000)",
    "bbdd.ayuda": "The large one is the same database with 5,000 orders of 200 lines each, as in the teachers' scripts. There are no road km for its 1,500 destinations, so it uses straight lines.",
    "bbdd.lenta": "With 5,000 orders and other values, the plan is calculated live and may take a couple of minutes.",
    "csv.titulo": "Try other orders (CSV)",
    "csv.subir": "Upload an orders CSV",
    "csv.volver": "Back to the real orders",
    "csv.ejemplo": "Download example CSV",
    "csv.linea_recta": "Some destinations are not in the Gold road matrix, so the whole plan is calculated in straight lines.",

    "pagina.titulo": "Route planner · IA DELIVERY",
    "idioma.etiqueta": "Language",
    "error.datos": "The simulator data is not ready. {error}",

    "mapa.capa": "Map",
    "mapa.sede": "IA DELIVERY SL headquarters (Mataró)",
    "mapa.ruta": "<b>Truck {camion}, trip {viaje}</b><br>{pedidos} orders, {unidades} units<br>{km} km, {horas} h",
    "mapa.pedido": "<b>Order {id}</b>, {provincia}<br>{unidades} units<br>{km} km by road, {horas} h one way",
    "mapa.pedido_recta": "<b>Order {id}</b>, {provincia}<br>{unidades} units<br>{km} straight-line km, {horas} h one way",
    "mapa.dibujando": "Drawing the routes along the roads…",
    "mapa.nota_rutas": "The lines are each truck's route along the roads.",
    "mapa.nota_rutas_recta": "The lines are each truck's route as dashed straight lines: the large database has no road km.",
    "mapa.nota_rutas_sin": "The lines are each truck's route along the roads; {n} with no connection to the routing server are shown as dashed straight lines.",
    "mapa.tamano": "The size of the dot shows the units in the order.",

    "lateral.titulo": "Your fleet",
    "lateral.texto": "All trucks are identical. Change the values and the rest of the page is recalculated.",
    "lateral.capacidad": "Capacity per truck (units)",
    "lateral.capacidad_ayuda": "Number of products that fit in one truck.",
    "lateral.velocidad": "Average speed (km/h)",
    "lateral.coste": "Cost per kilometre (€)",
    "lateral.modo_coste": "Cost per kilometre",
    "lateral.gasoleo_hoy": "Using today's diesel price",
    "lateral.fijo": "Fixed",
    "lateral.modo_coste_ayuda": "The current price comes from the Ministry; if unavailable, the last saved price is used.",
    "lateral.consumo": "Fuel consumption (L/100 km)",
    "lateral.otros_costes": "Other costs per km (€)",
    "lateral.otros_costes_ayuda": "Driver, tolls, maintenance, insurance and depreciation. Estimate from the Transport Costs Observatory.",
    "gasoleo.consultando": "Checking the diesel price…",
    "gasoleo.no_guardado": "No saved diesel price is available: the fixed cost is used.",
    "gasoleo.hoy": "today, {fecha}",
    "gasoleo.ultimo_guardado": "last saved, from {fecha}",
    "gasoleo.detalle": "Diesel A: <b>{precio} €/L</b> ({origen}; median of {gasolineras} stations).<br>Cost: <b>{coste} €/km</b>.",
    "lateral.espera": "Maximum wait of an order in Mataró",
    "lateral.espera_formato": "{h} h",
    "lateral.espera_ayuda": "How long an order that is already ready can wait for a truck to come back and leave. With 0 h each truck makes a single trip; if waiting is allowed, a truck can repeat and fewer are needed, but deliveries arrive later (always before expiry).",
    "lateral.calcular": "Calculate routes",

    "cabecera.titulo": "Route planner",
    "cabecera.subtitulo": "Delivery of IA DELIVERY's pending orders from Mataró, before they expire.",
    "cabecera.sello": "{n} orders from {fecha}",
    "tira.origen": "Mataró",
    "tira.origen_que": "departure of all trucks",
    "tira.pedidos": "pending orders",
    "tira.destinos": "destinations in Spain",
    "tira.unidades": "units to deliver",
    "tira.minimo": "trucks at least",
    "tira.nota": "with {capacidad} units and one trip per truck",

    "plan.calculando": "Looking for the minimum fleet and the routes. It takes about half a minute…",
    "plan.ok": "All orders arrive before they expire.",
    "plan.sin_servir": "{n} orders don't fit in a truck or can't arrive in time even when travelling alone.",
    "plan.desactualizado": "You have changed the fleet: press “Calculate routes” to redo the plan.",
    "plan.camiones": "trucks needed",
    "plan.viajes": "trips",
    "plan.km": "km by road",
    "plan.km_recta": "straight-line km",
    "plan.coste": "total cost",
    "plan.servidos": "orders served",

    "tabs.mapa": "Map",
    "tabs.rutas": "Routes",
    "tabs.pedidos": "Orders",
    "tabs.analisis": "Analysis",
    "tabs.calidad": "Data quality",
    "tabs.como": "How it works",

    "rutas.vacio": "Press **Calculate routes** in the sidebar to see what each truck does.",
    "rutas.camion": "Truck",
    "rutas.viaje": "Trip",
    "rutas.sale": "Departs",
    "rutas.sale_ayuda": "Hours since the first orders are ready.",
    "rutas.recorrido": "Route from Mataró",
    "rutas.pedidos": "Orders",
    "rutas.carga": "Load",
    "rutas.km": "Km (round trip)",
    "rutas.horas": "Driving hours",
    "rutas.coste": "Cost",
    "rutas.holgura": "Margin until expiry",
    "rutas.holgura_ayuda": "Real hours left for the tightest delivery of the trip before it expires, counting the wait in Mataró and the tachograph rest periods (9 h of driving per day).",

    "pedidos.pedido": "Order",
    "pedidos.unidades": "Units",
    "pedidos.km": "Km by road from Mataró",
    "pedidos.horas": "One-way hours",
    "pedidos.coste": "Round trip (€)",
    "pedidos.coste_ayuda": "If the order travelled alone in a truck",
    "pedidos.dias": "Days until expiry",
    "pedidos.dias_formato": "%d days",

    "como.texto": (
        '<div class="como">\n\n'
        "#### What you are looking at\n"
        "Each point on the map is a destination with pending orders. All of them leave from the Mataró "
        "headquarters, and each order must travel whole in a single truck.\n\n"
        "#### The minimum number of trucks\n"
        "It is the simplest calculation: the units of all the orders divided by the capacity of one truck. "
        "The real number will be higher, because distances and expiry must also be respected.\n\n"
        "#### Calculate routes\n"
        "The optimizer (OR-Tools) groups the orders into trucks and decides the order of the stops. "
        "First it looks for the smallest fleet that respects capacity and expiry, and then for the "
        "fewest kilometres. The km are real road distances (OSRM, on OpenStreetMap), and on the map "
        "each route follows the roads: OSRM finds the shortest path between stops with Contraction "
        "Hierarchies, a sped-up version of Dijkstra's algorithm.\n\n"
        "With **Maximum wait** you decide how long an order that is already ready can wait for a truck to "
        "come back. With 0 h each truck makes one trip; if you allow waiting, the same truck can make "
        "several and fewer are needed, at the cost of some deliveries arriving later (never expired).\n\n"
        "#### Where the data comes from\n"
        "The data is organised in three layers, from rawest to most useful:\n\n"
        "- **Bronze** (`data/raw`): the original SQL script of the database, which is never modified.\n"
        "- **Silver** (`data/processed`): one clean table for each table in the database.\n"
        "- **Gold** (`data/gold`): what this page uses, already calculated (orders, data quality, "
        "outliers and correlations). The page only reads and draws: it does not prepare data when it opens.\n\n</div>"
    ),
    "como.caducidad": (
        "All orders carry products that expire after 7 days. "
        "That is why production is planned so that everything finishes at the same time and the truck "
        "leaves with 7 days of margin to reach its destination."
    ),

    "franja.cerca": "under 250 km",
    "franja.media": "250 to 500 km",
    "franja.lejos": "500 to 750 km",
    "franja.muy_lejos": "over 750 km",

    "var.Unidades": "Units",
    "var.Importe": "Amount (€)",
    "var.DistanciaKm": "Distance (km)",
    "var.Latitud": "Latitude",
    "var.Longitud": "Longitude",

    "graf.unidades_pedido": "Units per order",
    "graf.pedidos": "Orders",
    "graf.unidades": "Units",
    "graf.pedido": "Order",
    "graf.provincia": "Province",
    "graf.distancia_mataro": "Distance to Mataró (km)",
    "graf.distancia": "Distance (km)",
    "graf.unidades_del_pedido": "Units in the order",
    "graf.fila": "Row",
    "graf.columna": "Column",
    "graf.correlacion": "Correlation",

    "analisis.intro": "A study of the orders before optimizing the routes. Each chart answers a question with the type of chart that answers it best.",
    "analisis.p_unidades": "How many units does each order carry?",
    "analisis.c_histograma": "**Histogram**: distribution of a numeric variable. Orders carry between {min} and {max} units, so the truck's capacity decides how many fit in a trip.",
    "analisis.p_lejos": "Are there abnormally distant destinations?",
    "analisis.c_boxplot": "**Boxplot**: median, quartiles and outliers (anything beyond 1.5 times the interquartile range from the box). Each dot is an order.",
    "analisis.p_grandes": "Are distant orders bigger?",
    "analisis.c_dispersion": "**Scatter plot**: relationship between two variables. Pearson = {r}: {intensidad} relationship. The size of an order doesn't depend on how far away it is.",
    "analisis.p_juntas": "Which variables go together?",
    "analisis.coeficiente": "Correlation coefficient",
    "analisis.c_mapa_calor": "**Heatmap** of the correlation matrix (from −1 to 1). {metodo}: {descripcion}",
    "analisis.recuadro": "<b>Correlation does not imply causation.</b> With {metodo}, the strongest relationship is <b>{a} ↔ {b}</b> ({valor}, {intensidad}). {explicacion}",
    "analisis.expl_distancia_longitud": "Mataró is on the eastern edge of the peninsula: the further west a destination is (lower longitude), the further away it is. It is geography, not a business cause.",
    "analisis.expl_unidades_importe": "The more units an order carries, the more it costs: the amount is units multiplied by price.",

    "int.fuerte": "strong",
    "int.moderada": "moderate",
    "int.debil": "weak",
    "int.nula": "practically none",
    "int.directa": "direct",
    "int.inversa": "inverse",
    "int.y_directa": "and",
    "int.y_inversa": "and",

    "calidad.intro": "Before calculating routes we check that the data is reliable: empty values, repeated rows and outliers in each table of the database.",
    "calidad.estado_ok": "with no empty values or repeated rows",
    "calidad.estado_incidencias": "with issues",
    "calidad.titulo": "{tablas} tables and {filas} rows checked, {estado}",
    "calidad.atipicos": "Outliers by column",
    "calidad.tabla": "Table",
    "calidad.filas": "Rows",
    "calidad.pct_nulos": "% nulls",
    "calidad.pct_duplicados": "% duplicates",
    "calidad.pct_outliers": "% outliers",
    "calidad.medidas": "Columns analysed",
    "calidad.medidas_ayuda": "Numeric columns that are measures; identifiers and codes are not examined.",
    "calidad.columna": "Column",
    "calidad.min": "Minimum",
    "calidad.max": "Maximum",
    "calidad.limite_inf": "Lower limit",
    "calidad.limite_sup": "Upper limit",
    "calidad.recuadro": "<b>An outlier is not an error.</b> With the interquartile range (IQR), a value is an outlier if it falls outside [Q1 − 1.5·IQR, Q3 + 1.5·IQR]. The most are in <b>{columna}</b> of {tabla}: {pct} % exceed {limite} (the maximum is {maximo}). These are real business values, such as products that last one or two years or large order lines, so they are neither deleted nor imputed.",

    "metodo.pearson.etiqueta": "Pearson",
    "metodo.pearson.descripcion": "measures the linear relationship between two variables.",
    "metodo.spearman.etiqueta": "Spearman",
    "metodo.spearman.descripcion": "measures whether two variables grow together, even if not in a straight line (it uses ranks, not values).",
    "metodo.kendall.etiqueta": "Kendall",
    "metodo.kendall.descripcion": "compares pairs of orders and counts how many go in the same direction on both variables.",
}

TEXTOS = {"es": ES, "ca": CA, "en": EN}
