# Requisitos y trazabilidad

Cada requisito tiene un ID, una prioridad y la forma de comprobar que se cumple.
La última columna dice qué test (archivo `tests/…::función`) o qué parte del proyecto lo cubre,
así cualquiera puede ir al test y ver que pasa.

Prioridad: **Alta** = sin esto el proyecto no sirve · **Media** = lo pide el enunciado pero no bloquea · **Baja** = mejora.

`tests/test_requisitos.py` lee esta tabla y falla si algún test que se nombra aquí deja de existir.

## Requisitos funcionales

| ID | Requisito | Prioridad | Cómo se comprueba | Lo cubre |
|---|---|---|---|---|
| RF-1.1 | Leer pedidos, líneas, productos y destinos de la base de datos sin modificar el script | Alta | Se carga el script original y se compara con lo que esperamos (filas, nulos, coordenadas) | `tests/test_sql_loader.py::test_script_final_sin_modificar`, `tests/test_sql_loader.py::test_final_numero_de_filas`, `tests/test_sql_loader.py::test_final_sin_nulos` |
| RF-1.2 | Distancias reales por carretera entre Mataró y cada destino | Alta | La carretera nunca es más corta que la línea recta y la matriz no tiene huecos | `tests/test_carreteras.py::test_carretera_nunca_mas_corta_que_linea_recta`, `tests/test_carreteras.py::test_sin_huecos_y_diagonal_cero` |
| RF-1.3 | Leer también la BBDD grande (5.000 pedidos, como los scripts de los profes) sin tocar la original | Baja | Se genera con semilla, se lee con el mismo loader y la de los profes no cambia (mismo hash) | `tests/test_bbdd_grande.py::test_la_bbdd_grande_se_lee_con_el_mismo_loader_y_no_toca_la_de_los_profes`, `tests/test_bbdd_grande.py::test_la_bbdd_grande_del_repositorio_tiene_5000_pedidos` |
| RF-2.1 | La caducidad de un pedido es la mínima de sus productos | Alta | Pedido con varios productos: se queda la fecha más temprana | `tests/test_pedidos_csv.py::test_convierte_columnas_minimas_y_usa_caducidad_minima`, `tests/test_gold.py::test_pedidos_mismos_valores_que_build_orders` |
| RF-2.2 | Cada pedido va entero en un solo camión | Alta | Con los pedidos reales, ningún pedido aparece dos veces | `tests/test_optimizador.py::test_pedidos_reales_cada_pedido_sale_una_sola_vez` |
| RF-2.3 | Ninguna entrega llega caducada | Alta | Se recorre el plan y se mira la hora de llegada de cada pedido | `tests/test_optimizador.py::test_pedidos_reales_ninguna_entrega_llega_caducada`, `tests/test_optimizador.py::test_la_espera_nunca_deja_caducar_un_pedido` |
| RF-3.1 | Agrupar pedidos sin pasar la capacidad del camión | Alta | Se suman las unidades de cada ruta | `tests/test_optimizador.py::test_pedidos_reales_ningun_camion_pasa_de_la_capacidad`, `tests/test_optimizador.py::test_la_capacidad_obliga_a_usar_mas_camiones` |
| RF-3.2 | Flota mínima de camiones | Alta | CP-SAT quita camiones mientras quepa; nunca baja del mínimo teórico | `tests/test_optimizador.py::test_busca_la_flota_minima`, `tests/test_optimizador.py::test_si_el_primer_plan_sobra_un_camion_cp_sat_lo_quita`, `tests/test_optimizador.py::test_pedidos_reales_no_bajan_del_minimo_teorico` |
| RF-3.3 | Coste total por km (fijo o con el gasóleo de hoy) | Media | Coste = km × €/km; si el Ministerio no responde se usa el último precio guardado | `tests/test_optimizador.py::test_km_horas_y_coste_de_un_viaje_de_ida_y_vuelta`, `tests/test_combustible.py::test_coste_km_otros_costes_mas_combustible`, `tests/test_combustible.py::test_si_el_ministerio_no_responde_usa_el_ultimo_guardado` |
| RF-4.1 | Simular escenarios cambiando capacidad, velocidad y coste | Alta | Se cambia la flota en el simulador y el plan se vuelve a calcular | `tests/test_app.py::test_minimo_de_camiones_cambia_con_la_capacidad`, `tests/test_app.py::test_si_cambia_la_flota_el_plan_queda_viejo`, `tests/test_app.py::test_coste_con_el_gasoleo_de_hoy_o_fijo` |
| RF-4.2 | Un camión puede hacer varios viajes si se espera | Media | Con espera, el mismo camión repite viaje sin solaparse | `tests/test_app.py::test_con_espera_un_camion_hace_varios_viajes`, `tests/test_viajes.py::test_un_mismo_camion_nunca_tiene_dos_viajes_a_la_vez` |
| RF-4.3 | Ver las rutas en un mapa siguiendo las carreteras | Media | Sin conexión a OSRM el mapa sigue usando los tramos guardados | `tests/test_app.py::test_sin_conexion_a_osrm_las_rutas_siguen_las_carreteras`, `tests/test_planes.py::test_los_planes_guardados_tienen_todos_sus_tramos_por_carretera` |
| RF-4.4 | Subir otros pedidos en CSV | Baja | Un CSV válido calcula; uno roto avisa sin romper la app | `tests/test_app.py::test_un_csv_valido_calcula_todos_los_pedidos_reales`, `tests/test_app.py::test_un_csv_con_columnas_ausentes_muestra_error_sin_romper` |
| RF-5.1 | Comparar nuestro algoritmo con otros (referencia y Clarke-Wright) | Media | Todos dan planes válidos y se cuenta quién gana en cada escenario | `tests/test_comparativa.py::test_todos_los_algoritmos_dan_planes_validos`, `tests/test_comparativa.py::test_resumen_cuenta_en_cuantos_escenarios_gana_cada_uno` |
| RF-5.2 | Generar escenarios sintéticos (100, partidos 70/15/15) | Media | Misma semilla → mismos escenarios; partición disjunta y completa | `tests/test_generador.py::test_reproducible_con_misma_semilla`, `tests/test_generador.py::test_particion_disjunta_y_completa` |
| RF-5.3 | Análisis de calidad de datos y correlaciones | Baja | Nulos, duplicados y outliers por tabla; correlaciones entre −1 y 1 | `tests/test_calidad.py::test_resumen_calcula_nulos_y_duplicados`, `tests/test_gold.py::test_correlaciones_entre_menos_uno_y_uno`, `tests/test_app.py::test_calidad_de_datos_resume_las_seis_tablas` |

## Requisitos no funcionales

| ID | Requisito | Prioridad | Cómo se comprueba | Lo cubre |
|---|---|---|---|---|
| RNF-1 | Rápido: 500 pedidos en menos de 2 minutos | Alta | Experimento de rendimiento con 50 a 5.000 pedidos y 1, 5 y 10 s de búsqueda; columna `CumpleRNF1` | `docs/rendimiento/rendimiento.csv`, `tests/test_rendimiento.py::test_analizar_da_una_fila_por_caso` |
| RNF-1b | Escala: 5.000 pedidos sin dejarse ninguno | Media | Grupos por zona de 400 pedidos como mucho; experimento hasta 5.000 y planes de la BBDD grande válidos | `docs/rendimiento/rendimiento_bbdd_grande.csv`, `tests/test_optimizador.py::test_con_mas_pedidos_que_el_grupo_se_sirven_todos`, `tests/test_optimizador.py::test_si_a_or_tools_no_le_da_tiempo_vuelve_a_buscar`, `tests/test_bbdd_grande.py::test_los_planes_de_la_bbdd_grande_sirven_todo_sin_pasarse` |
| RNF-2 | Reproducible: los mismos datos dan el mismo resultado | Alta | La capa Gold del repositorio coincide con la que se genera; mismo escenario, mismo resultado | `tests/test_gold.py::test_gold_del_repositorio_al_dia`, `tests/test_rendimiento.py::test_el_mismo_escenario_sale_siempre_igual` |
| RNF-3 | Mantenible: código documentado, revisado y probado | Media | Docstring en cada función, ruff sin errores y cobertura ≥ 85 % en el CI | `tests/test_docstrings.py::test_cada_funcion_tiene_docstring`, `.github/workflows/ci.yml`, `pyproject.toml` |
| RNF-4 | Fácil de usar: abrir y pulsar un botón, en tres idiomas | Media | La app arranca sin errores y el botón muestra el plan | `tests/test_app.py::test_app_arranca_sin_errores`, `tests/test_app.py::test_boton_calcular_muestra_el_plan_de_rutas` |
| RNF-5 | Publicado y accesible desde internet | Baja | Render instala con Python 3.12 y arranca en su puerto | `tests/test_render.py::test_arranca_el_simulador_en_el_puerto_de_render`, `tests/test_render.py::test_instala_las_dependencias_con_python_3_12` |
| RNF-6 | Robusto: si falla un servicio externo la app sigue | Media | Sin OSRM línea recta; sin Ministerio, último precio | `tests/test_trazados.py::test_si_falta_un_tramo_y_no_hay_conexion_va_en_linea_recta`, `tests/test_app.py::test_un_destino_nuevo_usa_linea_recta_y_no_rompe_el_mapa` |

## Diagramas

- Flujo de datos: `docs/img/diagramas/flujo_datos.png`
- Componentes: `docs/img/diagramas/componentes.png`
- Secuencia de «Calcular rutas»: `docs/img/diagramas/secuencia.png`
- Arquitectura y casos de uso: `docs/img/diagramas/arquitectura.png`, `docs/img/diagramas/casos_de_uso.png`

Los tres primeros se vuelven a dibujar con `python tools/diagramas.py`.
