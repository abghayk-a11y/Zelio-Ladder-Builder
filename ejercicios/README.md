# Ejercicios de automatismo - ZelioSoft2

Nueve programas ladder independientes, uno por archivo `.zm2`.
Generados con `generate_ejercicios.py`.

## Convenciones comunes

- Toda entrada en reposo vale 0. Los pulsadores de paro y los termicos
  se leen con contacto NC en el ladder: entrada = 1 significa pulsado o
  disparado. Por eso la simulacion arranca sin forzar entradas.
- Los enclavamientos usan bobinas Set/Reset en vez de ramas en paralelo.
- Las filas Reset van despues de las Set, asi el paro y la seguridad
  dominan sobre la marcha dentro del mismo scan.
- Temporizadores con retardo a la conexion (tipo por defecto del modulo).
- La columna *Comentario* del editor va en blanco a proposito: esos
  textos no se pueden escribir todavia desde el generador, y dejarlos
  heredados del template mostraba etiquetas de otra maquina. La
  asignacion real de cada direccion es la tabla de cada ejercicio.

## 01. Inversion de giro de un motor con seguridad

Archivo: `01_inversion_giro_motor.zm2` - Modulo: **SR2A101FU** - 4 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Stop NC: vale 1 en reposo, 0 al pulsarlo |
| `I2` | Pulsador Adelante |
| `I3` | Pulsador Atras |
| `I4` | Termico NC: vale 1 con el motor sano, 0 al dispararse |
| `Q1` | Salida a rele - Giro horario |
| `Q2` | Salida a rele - Giro antihorario |

Circuito de marcha-paro clasico: el contacto de la propia salida se autoalimenta en paralelo con el pulsador, y el Stop y el termico van en serie, de modo que cualquiera de los dos corta el sello. Stop y termico son NC: ambos cablean por su contacto normalmente cerrado, asi que en reposo/sano I1 e I4 valen 1, y al pulsar Stop o dispararse el termico caen a 0. En el ladder van como contacto NA. En la simulacion hay que poner I1=1 e I4=1 antes de pulsar Run. Enclavamiento electrico: cada sentido lleva en serie el contacto NC de la salida contraria, asi que las dos nunca cierran a la vez. Para invertir el giro hay que pasar por Stop. Nota de montaje: este enclavamiento por programa se complementa con el enclavamiento electrico entre contactores (NC cruzados en potencia); el termico protege de sobrecarga, no reemplaza la proteccion contra cortocircuito (fusibles/guardamotor).

## 02. Control de nivel de un estanque con histeresis

Archivo: `02_control_nivel_estanque.zm2` - Modulo: **SR2A101FU** - 2 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Sensor de nivel BAJO (1 = hay liquido a esa altura) |
| `I2` | Sensor de nivel ALTO (1 = tanque lleno) |
| `Q1` | Bomba / electrovalvula de llenado |

La histeresis es el propio enclavamiento Set/Reset: entre el nivel bajo y el alto la bomba mantiene su estado, asi que el oleaje sobre un sensor no la hace parpadear.

## 03. Semaforo de cruce de dos vias con ciclo temporizado

Archivo: `03_semaforo_cruce.zm2` - Modulo: **SR2B201JD** - 17 lineas

| Direccion | Funcion |
|---|---|
| `Q1` | Via A - VERDE |
| `Q2` | Via A - AMARILLO |
| `Q3` | Via A - ROJO |
| `Q4` | Via B - VERDE |
| `Q5` | Via B - AMARILLO |
| `Q6` | Via B - ROJO |
| `M1` | Fase 1 - verde A |
| `M2` | Fase 2 - amarillo A |
| `M3` | Fase 3 - verde B |
| `M4` | Fase 4 - amarillo B |

- Consigna `T1` = 10 s
- Consigna `T2` = 3 s
- Consigna `T3` = 10 s
- Consigna `T4` = 3 s

Ciclo: A verde 10 s - A amarillo 3 s - B verde 10 s - B amarillo 3 s. No lleva entradas: arranca solo al pulsar Run y se repite indefinidamente. Mientras una via tiene verde o amarillo, la otra tiene rojo por construccion.

## 04. Puerta automatica industrial con cierre temporizado

Archivo: `04_puerta_automatica.zm2` - Modulo: **SR2A101FU** - 6 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Sensor de presencia / peticion de apertura |
| `I2` | Final de carrera PUERTA ABIERTA |
| `I3` | Final de carrera PUERTA CERRADA |
| `I4` | Fotocelula de seguridad (1 = haz interrumpido) |
| `Q1` | Motor ABRIR |
| `Q2` | Motor CERRAR |
| `M1` | Permiso de cierre (ninguna causa de paro presente) |

- Consigna `T1` = 5 s

Temporizador de cierre automatico: 5 s desde que la puerta queda abierta y libre de presencia y obstaculos. Cualquier deteccion lo reinicia. La fotocelula detiene el cierre; si ademas hay presencia, la primera fila vuelve a mandar abrir, con lo que la puerta se reabre sola.

## 05. Cinta transportadora con conteo de piezas y lote de 10

Archivo: `05_cinta_conteo_lote.zm2` - Modulo: **SR2A101FU** - 8 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Pulsador MARCHA |
| `I2` | Pulsador PARO (NC en ladder) |
| `I3` | Sensor optico de piezas |
| `I4` | Pulsador RESET de lote |
| `Q1` | Motor de la cinta |
| `Q2` | Luz piloto LOTE COMPLETO |
| `M1` | Memoria de flanco del sensor de piezas |
| `M2` | Permiso de marcha (ni paro ni lote completo) |
| `C1` | Contador de piezas (consigna 10) |

- Consigna `C1` = 10

Al llegar a 10 piezas la cinta se detiene sola y enciende Q2. El operario pulsa RESET (I4) para borrar el contador y apagar la luz, y despues MARCHA (I1) para arrancar el lote siguiente. M1 evita que una pieza detenida frente al sensor cuente varias veces.

## 06. Sistema de llenado y mezclado por lotes (batch)

Archivo: `06_llenado_mezclado_batch.zm2` - Modulo: **SR2A101FU** - 13 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Pulsador MARCHA de ciclo |
| `I2` | Sensor de nivel ALTO |
| `I3` | Pulsador PARO / emergencia (NC en ladder) |
| `I4` | Sensor de nivel BAJO (1 = queda liquido) |
| `Q1` | Valvula de llenado |
| `Q2` | Agitador |
| `Q3` | Valvula de vaciado |
| `M1` | Etapa 1 - llenando |
| `M2` | Etapa 2 - mezclando |
| `M3` | Etapa 3 - vaciando |
| `M4` | Permiso etapa 1 |
| `M5` | Permiso etapa 2 |
| `M6` | Permiso etapa 3 |

- Consigna `T1` = 10 s

Maquina de estados de tres etapas con marcas M1/M2/M3: solo una activa a la vez, porque cada etapa borra la anterior al entrar. Secuencia: llenar hasta nivel alto - agitar 10 s - vaciar hasta vacio.

## 07. Estacion de taladrado semiautomatica

Archivo: `07_estacion_taladrado.zm2` - Modulo: **SR2A101FU** - 13 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Pulsador INICIO de ciclo |
| `I2` | Final de carrera PRENSA CERRADA (sujecion confirmada) |
| `I3` | Final de carrera TALADRO ABAJO |
| `I4` | Final de carrera TALADRO ARRIBA |
| `I5` | Paro de emergencia (NC en ladder) |
| `Q1` | Electrovalvula de la prensa |
| `Q2` | Motor del husillo |
| `Q3` | Electrovalvula BAJAR taladro |
| `Q4` | Electrovalvula SUBIR taladro |
| `M1` | Ciclo en curso (pieza sujeta) |
| `M2` | Bajando |
| `M3` | Subiendo |
| `M4` | Fin de ciclo (taladro arriba) |
| `M5` | Permiso de ciclo |
| `M6` | Permiso de bajada |

El husillo (Q2) gira durante todo el tiempo que la pieza esta sujeta, es decir en la bajada y en la subida, y se detiene al liberar la prensa. Bajar y subir nunca coinciden: cada etapa borra la anterior.

## 08. Control de ventilacion escalonada por temperatura

Archivo: `08_ventilacion_escalonada.zm2` - Modulo: **SR2A101FU** - 5 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Termostato umbral 1 (temperatura baja superada) |
| `I2` | Termostato umbral 2 (temperatura media superada) |
| `I3` | Termostato umbral 3 (temperatura alta superada) |
| `Q1` | Extractor 1 |
| `Q2` | Extractor 2 |
| `Q3` | Extractor 3 |

- Consigna `T1` = 3 s
- Consigna `T2` = 3 s

Los umbrales se toman como entradas digitales de termostato: cada una cierra al superarse su temperatura. El escalonado de 3 s entre etapas evita la punta de corriente de arrancar los tres extractores juntos. Al bajar la temperatura los extractores caen en orden inverso.

## 09. Control de prensado neumatico bimanual de seguridad

Archivo: `09_prensado_bimanual.zm2` - Modulo: **SR2A101FU** - 10 lineas

| Direccion | Funcion |
|---|---|
| `I1` | Pulsador de seguridad IZQUIERDO |
| `I2` | Pulsador de seguridad DERECHO |
| `I3` | Final de carrera PRENSA ABAJO |
| `I4` | Paro de emergencia (NC en ladder) |
| `I5` | Final de carrera PRENSA ARRIBA |
| `Q1` | Electrovalvula DESCENSO |
| `Q2` | Electrovalvula ASCENSO |
| `M1` | Bloqueo por falta de sincronismo |
| `M2` | Solo la mano izquierda |
| `M3` | Solo la mano derecha |
| `M4` | Manos sincronizadas (ninguna sola) |
| `M5` | Condiciones de descenso presentes |

- Consigna `T1` = 0.5 s

Bimanual con ventana de sincronismo de 0,5 s (tipo EN 574 IIIC): si una mano se adelanta mas de ese tiempo, M1 bloquea el descenso hasta que se sueltan los dos pulsadores, de modo que no se puede atar un pulsador. Al soltar una mano, Q1 cae y Q2 sube la prensa de inmediato.
