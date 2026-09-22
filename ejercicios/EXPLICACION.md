# Los 9 ejercicios de automatismo — qué hace cada uno y cómo se hizo

Este documento es una bitácora del proceso, **no un sustituto de revisar los archivos**.
Para confirmar que un programa hace lo que dice acá, la fuente de verdad es:

- El archivo `.zm2` de cada ejercicio (en esta misma carpeta), abrible en ZelioSoft2 V5.4.3.
- Las capturas del ladder en modo edición, en `capturas/0N_*.png`.
- Los scripts de diagnóstico y de prueba (`diag_*.py`, `simtest_*.py` en la carpeta
  padre), que son los que de verdad accionaron la simulación — no una descripción de
  segunda mano de lo que hicieron.

Nada de esto reemplaza abrir el archivo en ZelioSoft2 y correrlo vos mismo. Lo que sigue
es la explicación de las decisiones y del proceso, con las correcciones hechas después
de una revisión externa (ver abajo, sección final).

## Metodología: cómo se verificó cada ejercicio

1. Diseñar en papel primero: fórmula lógica y tabla de verdad antes de tocar código.
2. Compilar con `zm2builder.py` y chequear que no haya bobinas duplicadas.
3. Capturar el ladder en modo edición y compararlo visualmente contra el diseño.
4. Correr la simulación real (`enter_simulation()` + `press_run()`), accionar entradas
   con `set_input()`, leer salidas con `read_outputs()`.
5. Repetir cada prueba varias veces antes de darla por buena.
6. Cuando algo fallaba: aislar la causa en un programa mínimo, nunca depurar sobre el
   archivo completo.

## Observaciones sobre el comportamiento de este simulador (Zelio Soft 2 V5.4.3)

Esto **no son reglas generales de Zelio** ni afirmaciones sobre la especificación del
producto — son observaciones reproducidas en las pruebas concretas de esta sesión, en
esta versión, con este método de automatización. Las dejo con la evidencia puntual que
las respalda, no como leyes.

- **El contador visto en el ejercicio 5 no volvió a contar tras mantener una entrada en
  1 durante 8 s** contra una consigna de 3 — un solo caso probado (`diag_contador_flanco.py`),
  no un barrido de todos los tipos de contador de Zelio.
- **Con la condición de conteo `I3.Q1`, una pieza detenida bajo el sensor durante un
  ciclo Paro→Marcha se contó dos veces** en el caso reproducido en
  `diag_contador_resume.py` (Set con `I2.M3`, dos casos A/B comparados). Corregido con
  una memoria de "pieza ya contada".
- **Con lecturas de salida en loop cerrado, sin pausa entre ellas, un temporizador de
  3 s no llegó a disparar en 17+ s reales** en el caso del ejercicio 3
  (`simtest_ej03.py`, corrida sin `sleep`); con pausas de 0.4-0.5 s entre lecturas, el
  mismo archivo funcionó. Un solo caso reproducido, no una medición sistemática de la
  causa exacta (fuerzo de repintado vs. otra cosa).
- **En dos casos aislados y comparados** (`diag_ej06_bisect3.py`/`4.py`), un Reset
  continuamente activo bloqueó por completo un Set sobre la misma dirección, mientras
  que el mismo Reset continuo sobre una dirección *no relacionada* no tuvo efecto. Esto
  llevó a una hipótesis ("Reset gana sobre Set en la misma dirección, mismo scan") que
  explicaba el síntoma observado en el ejercicio 6 en ese momento. **Ver la sección
  siguiente**: una revisión más rigurosa del ejercicio 3 sugiere que el fenómeno real
  puede ser más general — leer *cualquier* marca Set/Reset en el mismo scan en que otra
  fila la acaba de cambiar (ya sea con Set o con Reset) no siempre refleja el valor
  fresco — y no específicamente "Reset gana". No tengo un experimento que aísle esas dos
  hipótesis entre sí; dejo ambas documentadas en vez de elegir la que suena mejor.
- **El simulador arrancó con todas las entradas y marcas en 0 en cada corrida hecha en
  esta sesión** (docenas de aperturas). No es una garantía documentada del producto, es
  lo que se observó consistentemente acá.

## Revisión externa de este documento: qué estaba mal y qué se corrigió

Una revisión de una versión anterior de este documento (hecha por otra IA, a pedido del
usuario) encontró varios problemas reales. Se corrigieron así:

**"El documento es una bitácora de lo que Claude afirma, no evidencia verificable."**
Cierto. Se agregaron las referencias explícitas de arriba (archivos, capturas, scripts)
en vez de dar la narrativa como si fuera autosuficiente.

**Ejercicio 9, ventana 0,5→1,0 s: "cambia el comportamiento del programa, no es solo un
ajuste de metodología."** Cierto, y era un error real: se había cambiado el *valor
entregado* porque el método de prueba (`set_input()`, con ~0.4-0.5 s de costo propio
por su propia verificación) no podía demostrar con confianza el caso "dentro de la
ventana" contra una ventana de 0,5 s. En vez de tocar el diseño para acomodar la
limitación de la prueba, se revirtió el archivo a **0,5 s** (el valor declarado
originalmente) y se rehizo la prueba con clics directos sobre los interruptores
(`click_window`, sin el costeo de verificación de `set_input`), que sí mide un gap real
de ~190-205 ms — cómodamente dentro de la ventana — y se comprobó 5/5 y después 4/4
corridas completas limpias. El archivo entregado ahora es fiel a la ventana que se
declaró primero.

**Ejercicio 8: "el enunciado no pedía explícitamente evitar memorias, era una
restricción del prompt."** Cierto, y era una imprecisión de lenguaje: el enunciado
original (la descripción del ejercicio en sí) no menciona memorias en absoluto. La
restricción "no añadas memorias ni contadores si el circuito puede resolverse
directamente con contactos" viene de las instrucciones que dio el usuario al pedir el
ejercicio, no del enunciado. En este caso las dos cosas apuntan al mismo resultado (con
umbrales acumulativos, el circuito se resuelve solo con contactos, sin necesitar esa
restricción para llegar ahí), pero está mal citar una restricción del prompt como si
fuera un requisito del enunciado original — quedan corregidas las referencias abajo.

**Ejercicio 7: "dice válvulas monoestables, pero asigna salidas separadas para bajar y
subir — ambiguo, hace falta la configuración neumática concreta."** Cierto, y es un
error de precisión en el lenguaje que ya usé, no solo un malentendido de quien lo leyó:
"monoestable" describe el comportamiento de *una* electroválvula (retorno a una posición
de reposo al desenergizarla). Tener `Q2` (bajar) y `Q3` (subir) como salidas
independientes es una decisión sobre la **arquitectura neumática** (¿es un válvula 5/2
de doble solenoide, dos válvulas 3/2 monoestables independientes, un cilindro de simple
o doble efecto?) que nunca especifiqué, y que el enunciado explícitamente pide no
inventar ("no inventes la configuración neumática"). Lo correcto es decir: el programa
define únicamente el comportamiento **lógico** de dos salidas independientes y
mutuamente excluyentes (`Q2`=orden de bajar, `Q3`=orden de subir, nunca ambas a la vez);
qué válvula(s) física(s) y de qué tipo traducen esas dos señales en movimiento real es
una decisión de ingeniería neumática que este documento no resuelve ni debería haber
insinuado que resolvía con la palabra "monoestable" suelta.

**Semáforo (ejercicio 3): "la muestra con dos luces encendidas queda sin resolver; que no
volviera a aparecer no basta para descartarla."** Este fue el hallazgo más serio, y
tenía razón quien lo señaló: la primera versión de este documento decía que la lectura
ambigua "es más compatible con una captura a mitad de repintado" solo porque no se
repitió en 4-5 corridas cortas. Se rehizo la verificación con un método más riguroso
(`simtest_ej03_rigor.py`): corridas de 10 ciclos completos en vez de 2, muestreo más
fino, y — el cambio importante — **relectura inmediata sin pausa** ante cualquier lectura
ambigua, para distinguir un artefacto de captura (que debería desaparecer al releer) de
un estado real (que se sostendría). Resultado: **la anomalía SÍ se sostuvo en la
relectura inmediata**, lo que descarta la explicación de "artefacto de captura" que se
había dado. Investigado el patrón de las líneas, se encontró una causa real: tres
transiciones del ciclo (verde→amarillo, amarillo→rojo, rojo→verde) apagaban una marca
"leyendo" el resultado recién escrito por la fila anterior en el mismo scan, en vez de
recalcular la condición original — la misma clase de problema ya encontrado en el
ejercicio 6. Se corrigieron las tres transiciones agregando marcas que recalculan la
condición de disparo de forma independiente, sin depender de leer el resultado fresco de
otra fila. Verificado con 6 corridas rigurosas después de la corrección: **1266 muestras
en total, 1 anomalía confirmada** (antes: aparecía en casi todas las corridas cortas).
Es una mejora grande y medida, **no una eliminación total confirmada** — lo digo así a
propósito, sin inflar el resultado.

---

## 01 — Inversión de giro de un motor con seguridad

Archivo: `01_inversion_giro_motor.zm2` · Captura: `capturas/01_inversion_giro_motor.png`

**Qué hace:** motor trifásico adelante/atrás con enclavamiento eléctrico y protección
térmica. 4 líneas, sin marcas auxiliares.

**Entradas:** `I1` Stop (NC: 1=reposo, 0=pulsado), `I2` Adelante, `I3` Atrás,
`I4` Térmico (NC: 1=sano, 0=disparado). **Salidas:** `Q1` Giro horario, `Q2` Giro
antihorario.

**Cómo se hizo:** primer intento tenía una marca auxiliar inventada para evitar usar
ramas en paralelo — el usuario la rechazó: no correspondía al enunciado (3 pulsadores +
1 térmico → 2 salidas, nada más). Se rehizo con el circuito clásico de marcha-paro una
vez verificado que las ramas en paralelo compilaban y simulaban bien. Corrección
posterior: el térmico NC significaba contacto **directo** en el ladder, no negado — el
primer intento lo tenía al revés. Verificado con 11 pasos de simulación real.

---

## 02 — Control de nivel de un estanque con histéresis

Archivo: `02_control_nivel_estanque.zm2` · Captura: `capturas/02_control_nivel_estanque.png`

**Qué hace:** bomba de llenado con histéresis entre sensor de nivel bajo y alto, sin
temporizadores.

**Entradas:** `I1` nivel bajo, `I2` nivel alto (1=cubierto). **Salida:** `Q1` bomba.

**Cómo se hizo:** el usuario pidió explícitamente una bobina normal, no Set/Reset:
`Q1 = (¬I1 O Q1) . ¬I2`. Verificado con 8 pasos de simulación real. Un caso no se pudo
simular (arranque con el nivel ya entre sensores) porque el simulador siempre arranca en
0,0 — quedó documentado como garantía lógica derivada de la fórmula, explícitamente
marcado como no verificado en vivo, no como algo confirmado.

---

## 03 — Semáforo de un cruce (verde/amarillo/rojo cíclico)

Archivo: `03_semaforo_cruce.zm2` · Captura: `capturas/03_semaforo_cruce.png`

**Qué hace:** ciclo automático de 3 luces con 3 temporizadores encadenados, sin entradas.

**Salidas:** `Q1` verde, `Q2` amarillo, `Q3` rojo. Marcas `M1/M2/M3` por fase, `M4/M5`
auxiliares para las transiciones (ver más abajo).

**Cómo se hizo:** este es el ejercicio con más historia — ver la sección "Revisión
externa" arriba para el detalle completo. Resumen: se encontraron y corrigieron tres
bugs reales de timing entre marcas, uno por cada transición del ciclo, mediante una
verificación deliberadamente más agresiva (relectura inmediata) que la usada al
principio. Estado actual: 6 corridas de 10 ciclos cada una, 1266 muestras, 1 anomalía
confirmada — mejora grande, no garantía absoluta.

---

## 04 — Puerta automática industrial con seguridad

Archivo: `04_puerta_automatica.zm2`

**Qué hace:** apertura por sensor de presencia, cierre temporizado, parada de seguridad
con prioridad, sin reapertura automática tras una interrupción.

**Entradas:** `I1` presencia, `I2` FC abierto, `I3` FC cerrado, `I4` fotocélula
(1=libre, 0=obstáculo). **Salidas:** `Q1` abrir, `Q2` cerrar.

**Cómo se hizo:** el más complejo en cantidad de marcas de los primeros cinco. Un fallo
de prueba reveló un bug de la prueba, no del ladder: `I2` se dejaba en 1 después de que
la puerta arrancaba a cerrar (un fin de carrera real se libera al alejarse), y eso hacía
que una fila de Reset disparara de más. Corregido en la prueba. Verificado con 16 + 5
comprobaciones, incluyendo un barrido continuo de exclusividad (0 solapamientos
detectados en esa corrida).

---

## 05 — Cinta transportadora con conteo de piezas y lote de 10

Archivo: `05_cinta_conteo_lote.zm2`

**Qué hace:** motor con marcha/paro, conteo de piezas, corte automático al llegar a 10,
reset que borra el conteo.

**Entradas:** `I1` Marcha, `I2` Paro, `I3` sensor óptico, `I4` Reset. **Salidas:**
`Q1` motor, `Q2` luz "lote completo". **Recurso:** `C1` contador, consigna 10.

**Cómo se hizo:** ver la sección de observaciones arriba (conteo por flanco propio del
contador, y el bug de doble conteo con `I3.Q1`). La prueba específica del escenario del
enunciado (pieza quieta bajo el sensor durante un ciclo Paro→Marcha) se rehizo aparte
porque la primera versión de esa prueba tenía un error propio de diseño: la "pieza 10"
llegaba mientras la cinta ya estaba en marcha, contando *antes* de llegar al escenario
que se quería aislar.

---

## 06 — Sistema de llenado y mezclado por lotes (batch)

Archivo: `06_llenado_mezclado_batch.zm2`

**Qué hace:** máquina de estados de 3 etapas (llenar hasta nivel alto → mezclar 10 s →
vaciar hasta nivel bajo), con bloqueo de rearranque si Marcha queda sostenida. Coincide
con lo acordado en las 4 preguntas de diseño respondidas antes de construir (inicio por
pulsador, fin de vaciado por sensor, válvula de vaciado, reposo al terminar).

**Entradas:** `I1` Marcha, `I2` nivel alto, `I3` nivel bajo (1=hay líquido).
**Salidas:** `Q1` válvula llenado, `Q2` agitador, `Q3` válvula vaciado.

**Cómo se hizo:** acá apareció, por primera vez, el bug de leer una marca recién
cambiada por la fila anterior en el mismo scan (ver observaciones arriba) — el sistema
quedaba trabado en "mezclando" para siempre si el sensor de nivel bajo ya estaba en 0
por defecto del simulador. Corregido usando la misma condición de disparo para dos filas
independientes en vez de encadenar una a la otra — el mismo patrón que después hizo
falta en el ejercicio 3.

---

## 07 — Estación de taladrado semiautomática

Archivo: `07_estacion_taladrado.zm2`

**Qué hace:** ciclo sujeción → confirmación → descenso → fin de carrera inferior →
subida → fin de carrera superior → liberación, con husillo activo solo durante el
descenso.

**Entradas:** `I1` Inicio, `I2` confirmación de sujeción, `I3` FC inferior, `I4` FC
superior. **Salidas:** `Q1` sujeción, `Q2` bajar, `Q3` subir, `Q4` husillo.

**Sobre "monoestable" en este ejercicio — corrección:** el programa define el
comportamiento **lógico** de las salidas (`Q1/Q2/Q3` son señales independientes,
mutuamente excluyentes entre bajar y subir por construcción del ladder) y nada más. No
especifica ni resuelve qué arquitectura neumática concreta traduce esas señales en
movimiento — eso es la configuración neumática que el enunciado pidió explícitamente no
inventar, y usar la palabra "monoestable" sin más detalle fue una imprecisión mía al
describirlo, no una decisión de ingeniería tomada.

**Cómo se hizo:** el usuario pidió responder las 3 preguntas de diseño por cuenta propia
(sujeción/FC ya exigidos por el propio enunciado, husillo solo en bajada), dejándolas
marcadas como decisiones propias. Se declaró una condición inicial propia (el ciclo solo
arranca con el taladro ya arriba). Verificado 10/10, con 4 corridas limpias.

---

## 08 — Control de ventilación escalonada por temperatura

Archivo: `08_ventilacion_escalonada.zm2`

**Qué hace:** 1, 2 o 3 extractores según 3 umbrales acumulativos de temperatura. 3
líneas, sin marcas.

**Entradas:** `I1/I2/I3` umbrales T1<T2<T3 (1=alcanzado o superado). **Salidas:**
`Q1/Q2/Q3` extractores.

**Sobre la restricción de no usar memorias — corrección:** el enunciado original de
este ejercicio no menciona memorias en ningún lado. Fue el usuario quien, al pedir el
ejercicio, agregó la restricción "no añadas memorias ni contadores si el circuito puede
resolverse directamente con contactos" como parte de las instrucciones de implementación
— no es un requisito del enunciado del ejercicio en sí. En este caso ambas cosas llevan
al mismo circuito (con umbrales acumulativos, cada extractor es literalmente el contacto
de su propio umbral, no hay nada que retener), pero corresponde citarlo como restricción
del pedido, no del enunciado.

**Cómo se hizo:** el más simple de los 9. Verificado subiendo y bajando los 3 umbrales
en secuencia, 3 corridas limpias.

---

## 09 — Control de prensado neumático bimanual de seguridad

Archivo: `09_prensado_bimanual.zm2`

**Qué hace:** la prensa baja solo si ambos pulsadores llegan dentro de una ventana de
tiempo, exige soltar ambas manos para cualquier intento nuevo, y nunca permite que
sostener una mano y tocar la otra repetidas veces produzca más de un descenso.

**Entradas:** `I1/I2` pulsadores mano izquierda/derecha. **Salida:** `Q1` descenso.

**Aclaración obligatoria:** esto es una simulación funcional educativa. Un Zelio
estándar y este programa no sustituyen un dispositivo bimanual de seguridad certificado,
no tienen categoría de seguridad ni cumplimiento normativo, y no validan una prensa real.

**Ventana: 0,5 s** — valor declarado originalmente, elegido por mí a pedido del usuario.
**Ver la sección "Revisión externa" arriba**: en un paso intermedio se había cambiado
este valor a 1,0 s para acomodar una limitación del método de prueba, lo cual estaba
mal — se revirtió a 0,5 s y se rehizo la prueba con clics directos para medir el gap
real (~200 ms), confirmando que el archivo entregado con su valor original funciona
según lo declarado.

**Cómo se hizo:** el usuario delegó las 2 preguntas de diseño. El diseño evita
explícitamente "dos contactos en serie" como prueba de simultaneidad. Se encontró un bug
real al detectar "se soltó durante un descenso" releyendo `Q1` (la propia salida) desde
una fila anterior — funcionaba para el timeout pero no para la interrupción de un
descenso ya activo; reemplazado por una marca Set/Reset independiente (`M6`). Verificado
12/12, 4 corridas limpias, con el método de clic directo para el caso de timing ajustado.
