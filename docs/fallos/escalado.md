# Fallo: con 2.000 pedidos el optimizador no servía ninguno

## Cómo lo vimos

La BBDD de clase tiene 133 pedidos, pero los scripts de los profes están preparados para generar 5.000 de 200
líneas. Para tener una prueba con ese volumen, quisimos generar esa base de datos y medir el optimizador con más
pedidos que en el análisis de rendimiento, que solo llegaba a 500.

| Pedidos | Segundos | Camiones | Pedidos sin servir |
|---:|---:|---:|---:|
| 500 | 6,6 | 167 | 0 |
| 1.000 | 12,9 | 337 | 0 |
| **2.000** | **86,8** | **0** | **2.000** |

Con 2.000 pedidos el plan salía vacío: ningún camión y todos los pedidos sin servir.

## Por qué pasaba

1. El optimizador empieza por el peor caso, **un camión por pedido**, porque siempre es un plan válido. Después
   CP-SAT va quitando camiones.
2. OR-Tools crea las variables de cada camión para cada parada, así que el modelo crece con el cuadrado de los
   pedidos: con 2.000 son 2.000 camiones × 2.000 paradas. **Solo montar el modelo ya tardaba 86 s.**
3. A la búsqueda le dábamos 1 s y no le daba tiempo a construir la primera solución.
4. El modelo deja apartar pedidos (para los que no caben o caducan yendo solos). Cuando se acababa el tiempo, la
   única solución que tenía era esa: **no servir ninguno**.

Y había un segundo fallo, más feo: **nadie avisaba**. El experimento de rendimiento solo miraba el tiempo, así que
marcaba ese caso como que cumplía el RNF-1 (menos de 2 minutos), aunque no hubiera servido nada. Con 500 o menos
nunca pasaba y por eso no lo habíamos visto.

Al generar los planes de la BBDD grande salió un tercer problema parecido: con espera, el reparto de viajes entre
camiones también usa CP-SAT, con una variable por viaje y camión. Con 2.500 viajes, el modelo no acababa de montarse.

## Cómo lo arreglamos

- **Grupos por zona** (`optimizador._grupos_por_zona`): si hay más de 400 pedidos, se ordenan por el ángulo de su
  destino visto desde Mataró y se cortan en trozos seguidos de 400 como mucho (un barrido). Cada grupo es un
  «sector» y se resuelve por separado, con su parte del tiempo. Con 133 pedidos no se parte nada, así que los
  resultados de la BBDD de clase no cambian.
- **Volver a buscar** si la primera búsqueda deja pedidos fuera: todos se pueden servir yendo solos, así que si
  falta alguno es que no le ha dado tiempo. Se repite con 4 veces más tiempo.
- **El reparto de viajes** usa CP-SAT solo con 300 viajes o menos; con más, el reparto voraz.
- **El experimento de rendimiento** solo cuenta que se cumple el RNF-1 si además no se deja ningún pedido.

## Resultado

| Pedidos | Segundos (1 s por búsqueda) | Camiones | Mínimo por capacidad | Sin servir |
|---:|---:|---:|---:|---:|
| 2.000 | 13,7 | 683 | 617 | 0 |
| 5.000 | 36,3 | 1.743 | 1.541 | 0 |
| 5.000 (BBDD grande, línea recta) | 37,3 | 2.507 | 2.358 | 0 |

De 86 s y ningún pedido servido a 14 s con todos servidos.

Lo que cuesta: al partir por zonas, dos pedidos cercanos que caen en grupos distintos no pueden ir en el mismo
camión. Por eso, con 5.000 pedidos, el plan queda un 13 % por encima del mínimo por capacidad, y con 500 un 8 %.
Para un primer prototipo nos parece razonable: lo importante era que escalara y que nunca más saliera un plan
vacío sin avisar.

Lo comprueban `tests/test_optimizador.py::test_con_mas_pedidos_que_el_grupo_se_sirven_todos`,
`tests/test_optimizador.py::test_si_a_or_tools_no_le_da_tiempo_vuelve_a_buscar` y
`tests/test_bbdd_grande.py::test_los_planes_de_la_bbdd_grande_sirven_todo_sin_pasarse`.
