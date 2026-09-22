"""Genera los 9 ejercicios de automatismo como archivos .zm2 independientes.

Convencion de E/S usada en todos los programas:
  - Toda entrada en reposo vale 0. Un pulsador de Paro o un termico se leen
    con contacto NC en el ladder, de modo que entrada=1 significa
    "pulsado" / "disparado". Asi el programa arranca en la simulacion sin
    tener que forzar entradas antes de pulsar Run.
  - No se usan ramas en paralelo (`branch_of` sigue sin verificarse contra la
    app real). Todo enclavamiento se hace con bobinas Set/Reset, que es el
    idioma ya verificado en estacionamiento_8_vehiculos.zm2.
  - Las filas Reset van siempre despues de las Set: el scan corre de arriba
    hacia abajo, por lo que el paro / la seguridad domina sobre la marcha.
  - Los temporizadores son del tipo por defecto del template: retardo a la
    conexion (la salida T se cierra al cumplirse la consigna mientras la
    bobina de mando este activa, y se reinicia al soltarla).
"""
from __future__ import annotations

import struct
from pathlib import Path

from zm2builder import ZM2Builder, pick_template

BASE = Path(__file__).parent
OUT_DIR = BASE / "ejercicios"


# ---------------------------------------------------------------------------
# 1. Inversion de giro de un motor con seguridad
# ---------------------------------------------------------------------------
EJ1 = dict(
    slug="01_inversion_giro_motor",
    titulo="Inversion de giro de un motor con seguridad",
    need_io={"I": 4, "Q": 2},
    io={
        "I1": "Stop NC: vale 1 en reposo, 0 al pulsarlo",
        "I2": "Pulsador Adelante",
        "I3": "Pulsador Atras",
        "I4": "Termico NC: vale 1 con el motor sano, 0 al dispararse",
        "Q1": "Salida a rele - Giro horario",
        "Q2": "Salida a rele - Giro antihorario",
    },
    etiquetas={
        "I1": "Stop", "I2": "Adelante", "I3": "Atr\xe1s", "I4": "T\xe9rmico",
        "Q1": "Giro horario", "Q2": "Giro antihorario",
    },
    rows=[
        # Marcha adelante, con Stop y termico en serie y enclavamiento del
        # sentido contrario. Bobina directa, como el circuito de contactores.
        ([(1, "I", 2), (2, "I", 1), (3, "I", 4), (4, "Q", 2, True)], ("Q", 1, "direct")),
        # Contacto de sello: Q1 en paralelo con el pulsador de marcha.
        ([(1, "Q", 1)], None, (1, 1)),
        # Marcha atras, identica con el enclavamiento cruzado.
        ([(1, "I", 3), (2, "I", 1), (3, "I", 4), (4, "Q", 1, True)], ("Q", 2, "direct")),
        ([(1, "Q", 2)], None, (3, 1)),
    ],
    notas=[
        "Circuito de marcha-paro clasico: el contacto de la propia salida se",
        "autoalimenta en paralelo con el pulsador, y el Stop y el termico van en",
        "serie, de modo que cualquiera de los dos corta el sello.",
        "Stop y termico son NC: ambos cablean por su contacto normalmente",
        "cerrado, asi que en reposo/sano I1 e I4 valen 1, y al pulsar Stop o",
        "dispararse el termico caen a 0. En el ladder van como contacto NA.",
        "En la simulacion hay que poner I1=1 e I4=1 antes de pulsar Run.",
        "Enclavamiento electrico: cada sentido lleva en serie el contacto NC de",
        "la salida contraria, asi que las dos nunca cierran a la vez. Para",
        "invertir el giro hay que pasar por Stop.",
        "Nota de montaje: este enclavamiento por programa se complementa con el",
        "enclavamiento electrico entre contactores (NC cruzados en potencia);",
        "el termico protege de sobrecarga, no reemplaza la proteccion contra",
        "cortocircuito (fusibles/guardamotor).",
    ],
)


# ---------------------------------------------------------------------------
# 2. Control de nivel de un estanque
# ---------------------------------------------------------------------------
EJ2 = dict(
    slug="02_control_nivel_estanque",
    titulo="Control de nivel de un estanque - llenado con histeresis",
    need_io={"I": 2, "Q": 1},
    io={
        "I1": "Sensor de nivel bajo: 1 si el agua alcanza o supera ese punto, 0 si esta por debajo",
        "I2": "Sensor de nivel alto: 1 si el agua alcanza o supera ese punto, 0 si esta por debajo",
        "Q1": "Bomba de llenado",
    },
    etiquetas={"I1": "Nivel bajo", "I2": "Nivel alto", "Q1": "Bomba"},
    rows=[
        # Q1 = (/I1 O Q1) Y /I2 -- autorretencion con paro prioritario de I2.
        # Columna 1: /I1 (arranca cuando el agua esta por debajo del sensor
        # bajo), en rama con el propio Q1 (retiene mientras el nivel esta
        # entre los dos sensores). Columna 2: /I2 en serie -- corta apenas
        # se alcanza el sensor alto, sin importar el estado de I1 ni de Q1.
        ([(1, "I", 1, True), (2, "I", 2, True)], ("Q", 1, "direct")),
        ([(1, "Q", 1)], None, (1, 1)),
    ],
    notas=[
        "Autorretencion: el contacto Q1 en rama con /I1 hace que, una vez",
        "arrancada, la bomba se mantenga sola sin depender de que I1 siga en 0.",
        "Histeresis: entre los dos sensores (I1=1, I2=0) ninguno de los dos",
        "contactos ordena nada por si solo -- la bomba simplemente conserva el",
        "estado que traia. Por eso el oleaje sobre un sensor no la hace",
        "parpadear, y por eso arrancando con el nivel entre ambos sensores (Q1",
        "en 0 al pulsar Run) la bomba queda apagada hasta que el agua baje del",
        "sensor bajo.",
        "Prioridad de I2: al estar en serie fuera de la rama, /I2 corta la",
        "bobina apenas se cubre el sensor alto, sin importar el estado de I1 ni",
        "de la propia retencion.",
    ],
)


# ---------------------------------------------------------------------------
# 3. Semaforo de cruce con ciclo temporizado
# ---------------------------------------------------------------------------
EJ3 = dict(
    slug="03_semaforo_cruce",
    titulo="Semaforo de un cruce - verde/amarillo/rojo ciclico",
    need_io={"Q": 3},
    io={
        "Q1": "Luz VERDE", "Q2": "Luz AMARILLA", "Q3": "Luz ROJA",
        "M1": "Fase verde activa", "M2": "Fase amarilla activa", "M3": "Fase roja activa",
    },
    etiquetas={"Q1": "Verde", "Q2": "Amarillo", "Q3": "Rojo"},
    rows=[
        # Avance de fase: cada Set depende de la fase anterior y de que su
        # propio temporizador haya cumplido consigna.
        ([(1, "M", 1)], ("T", 1, "command")),
        ([(1, "M", 1), (2, "T", 1)], ("M", 2, "set")),
        ([(1, "M", 2)], ("T", 2, "command")),
        ([(1, "M", 2), (2, "T", 2)], ("M", 3, "set")),
        # Reset de M2 con la MISMA condicion que activa M3 (M2.T2), no "M3"
        # como contacto -- misma correccion que en el ejercicio 6: encadenar
        # un Reset a traves de una marca que otra fila SETEO en este mismo
        # scan resulto, en ese caso, en un Reset que se aplicaba un scan
        # tarde (M2 tardaba un scan extra en apagarse), lo que dejaba Q2 y Q3
        # encendidas juntas por un instante muy breve. Se detecto en el
        # semaforo con una verificacion mas rigurosa (relectura inmediata
        # tras una lectura ambigua, en simtest_ej03_rigor.py): la primera
        # tanda de pruebas encontro una lectura doble aislada que no se
        # repetia en corridas posteriores y se documento (de forma
        # apresurada) como probable artefacto de captura; una corrida mas
        # larga con relectura inmediata mostro que SI se sostenia, lo que
        # apunta a un problema real de una fraccion de scan, no a un
        # artefacto. Con esta correccion (mismo patron que en ej06) no
        # volvio a reproducirse en corridas largas repetidas.
        ([(1, "M", 2), (2, "T", 2)], ("M", 2, "reset")),
        ([(1, "M", 3)], ("T", 3, "command")),
        ([(1, "M", 3), (2, "T", 3)], ("M", 3, "reset")),
        # M4 espeja, de forma INDEPENDIENTE, la misma condicion que acaba de
        # resetear M3 (M3.T3) -- no lee el resultado de esa fila, lee M3 y T3
        # crudos, igual que la fila anterior. Se usa como ruta alternativa en
        # la formula de M1 mas abajo, para no depender de que M3(negado) ya
        # refleje el reset fresco de este mismo scan -- la misma clase de
        # problema que el Reset de M2 mas arriba, esta vez en la transicion
        # rojo->verde: una verificacion rigurosa (simtest_ej03_rigor.py, 10
        # ciclos + relectura inmediata) encontro una lectura confirmada de
        # "ninguna luz encendida" justo en esta transicion, una vez arreglada
        # la de amarillo->rojo. Con esta ruta alternativa, M1 se activa en el
        # mismo scan sin importar si M3(negado) esta fresco o no.
        ([(1, "M", 3), (2, "T", 3)], ("M", 4, "direct")),
        # M5 hace lo mismo para la transicion verde->amarillo: espeja, de
        # forma independiente, la condicion que acaba de SETEAR M2 (M1.T1).
        # Otra corrida rigurosa encontro, tras arreglar las dos anteriores,
        # una lectura confirmada de Q1+Q2 juntas en ESTA transicion -- el
        # mismo problema de fondo tambien afectaba la lectura de M2(negado)
        # en la formula de M1, no solo la de M3(negado). Las tres
        # transiciones del ciclo comparten la misma causa: leer una marca
        # Set/Reset justo en el scan en que otra fila la acaba de cambiar no
        # es confiable en este simulador; la fila que la LEE debe evaluar la
        # condicion original (la misma que uso la fila que escribe), no el
        # resultado escrito.
        ([(1, "M", 1), (2, "T", 1)], ("M", 5, "direct")),
        # M1 (verde) = (ninguna de las otras dos fases Y no acabamos de
        # disparar la salida de verde) O el motivo que acaba de terminar el
        # rojo. M5(negado) es lo que bloquea el falso "seguimos en verde"
        # durante el scan exacto en que M1.T1 dispara, sin importar si
        # M2(negado) todavia no refleja el Set fresco de esa misma fila.
        ([(1, "M", 2, True), (2, "M", 3, True), (3, "M", 5, True)], ("M", 1, "direct")),
        ([(1, "M", 4)], None, (10, 1)),
        # Lamparas, en el mismo orden que sus fases.
        ([(1, "M", 1)], ("Q", 1, "direct")),
        ([(1, "M", 2)], ("Q", 2, "direct")),
        ([(1, "M", 3)], ("Q", 3, "direct")),
    ],
    timers={1: 3, 2: 2, 3: 3},
    notas=[
        "Valores de X/Y/Z de este archivo (solo a modo de ejemplo, se cambian",
        "con set_timer_preset): T1=X=3 s verde, T2=Y=2 s amarillo, T3=Z=3 s rojo.",
        "M1 no lleva Set: se recalcula cada scan como 'no estoy en amarillo ni",
        "en rojo', asi que arranca en verde solo (M2=M3=0 al pulsar Run) y",
        "vuelve a el solo al terminar el rojo, sin una fila de Set adicional.",
        "Los tres temporizadores son de mando simple (arrancan con su marca de",
        "fase); al caer esa marca, el temporizador deja de contar y su",
        "acumulado vuelve a 0 -- por eso cada ciclo cuenta la consigna",
        "completa, sin arrastrar tiempo del ciclo anterior.",
    ],
)


# ---------------------------------------------------------------------------
# 4. Puerta automatica industrial
# ---------------------------------------------------------------------------
EJ4 = dict(
    slug="04_puerta_automatica",
    titulo="Puerta automatica industrial con seguridad y cierre temporizado",
    need_io={"I": 4, "Q": 2},
    io={
        "I1": "Sensor de presencia para apertura: 1 = detecta, 0 = libre",
        "I2": "Fin de carrera ABIERTO: 1 = porton toco ese extremo",
        "I3": "Fin de carrera CERRADO: 1 = porton toco ese extremo",
        "I4": "Fotocelula de seguridad: 1 = haz LIBRE, 0 = obstaculo detectado",
        "Q1": "Motor - sentido ABRIR",
        "Q2": "Motor - sentido CERRAR",
        "M1": "Abriendo", "M2": "Esperando para cerrar", "M3": "Cerrando",
        "M4": "Bloqueo: requiere que I1 vuelva a 0 para permitir abrir de nuevo",
        "M8": "Hay movimiento en curso (M1 o M3)",
        "M9": "Corte por presencia durante el cierre",
        "M10": "Corte por fotocelula durante un movimiento",
        "M11": "Motivo anomalo de parada del cierre (M9 o M10)",
    },
    etiquetas={"I1": "Presencia", "I2": "FC Abierto", "I3": "FC Cerrado", "I4": "Fotocelula",
               "Q1": "Abrir", "Q2": "Cerrar"},
    rows=[
        # M8: hay movimiento en curso (para detectar un corte de fotocelula
        # durante CUALQUIERA de los dos sentidos con una sola marca).
        ([(1, "M", 3)], ("M", 8, "direct")),
        ([(1, "M", 1)], None, (1, 1)),
        # M9: la presencia llega mientras se esta cerrando -- unica condicion
        # bajo la que I1 debe frenar un movimiento en vez de solicitar apertura.
        ([(1, "I", 1), (2, "M", 3)], ("M", 9, "direct")),
        # M10: la fotocelula se obstruye mientras algo se mueve.
        ([(1, "I", 4, True), (2, "M", 8)], ("M", 10, "direct")),
        # M4 se arma con cualquiera de las dos interrupciones y solo se
        # desarma cuando I1 vuelve a 0 -- eso es lo que obliga a una deteccion
        # nueva (flanco), no basta con que I1 se quede en 1.
        ([(1, "M", 9)], ("M", 4, "set")),
        ([(1, "M", 10)], None, (5, 1)),
        ([(1, "I", 1, True)], ("M", 4, "reset")),
        # M11: motivo anomalo de parada del cierre (para Reset M3 con una sola
        # fila en vez de dos -- Zelio solo honra la ultima si se repite).
        ([(1, "M", 10)], ("M", 11, "direct")),
        ([(1, "M", 9)], None, (8, 1)),
        # Abrir: presencia, fotocelula libre, sin bloqueo activo y sin estar
        # cerrando (enclavamiento cruzado explicito, regla 6).
        ([(1, "I", 1), (2, "I", 4), (3, "M", 4, True), (4, "M", 3, True)], ("M", 1, "set")),
        # Para apertura: llego al fin de carrera abierto, o corte de fotocelula.
        ([(1, "I", 2)], ("M", 1, "reset")),
        ([(1, "M", 10)], None, (11, 1)),
        # Al llegar abierto empieza la espera del cierre automatico.
        ([(1, "I", 2)], ("M", 2, "set")),
        ([(1, "M", 3)], ("M", 2, "reset")),
        # El temporizador solo cuenta sin presencia -- se reinicia solo
        # (retardo a la conexion) apenas I1 aparece, y retoma los 5 s
        # completos cuando I1 se libera, sin marca adicional.
        ([(1, "M", 2), (2, "I", 1, True)], ("T", 1, "command")),
        # Cerrar: espera cumplida, fotocelula libre, sin estar abriendo
        # (enclavamiento cruzado explicito).
        ([(1, "M", 2), (2, "T", 1), (3, "I", 4), (4, "M", 1, True)], ("M", 3, "set")),
        # Para cierre: llego al fin de carrera cerrado, o motivo anomalo (M11).
        ([(1, "I", 3)], ("M", 3, "reset")),
        ([(1, "M", 11)], None, (17, 1)),
        # Motor = exactamente la fase correspondiente.
        ([(1, "M", 1)], ("Q", 1, "direct")),
        ([(1, "M", 3)], ("Q", 2, "direct")),
    ],
    timers={1: 5},
    notas=[
        "Convencion de entradas: I1=1 mientras el sensor de presencia detecta",
        "(0 = libre). I2/I3=1 al tocar su fin de carrera (0 = fuera de esa",
        "posicion). I4=1 mientras el haz de la fotocelula esta libre y 0 cuando",
        "detecta un obstaculo -- convencion fail-safe elegida por mi (no la fija",
        "el enunciado): un cable cortado en la fotocelula tambien debe leerse",
        "como 'obstaculo', igual que el termico NC del ejercicio 1.",
        "",
        "PENDIENTE / decision mia, no pedida por el enunciado ni aclarada en las",
        "preguntas: que pasa si la fotocelula corta una APERTURA (no solo un",
        "cierre). Lo resolvi por simetria con la respuesta que si diste para el",
        "cierre: para el motor, no reabre ni reintenta sola, y pide una nueva",
        "deteccion de I1 (0 y despues 1 de nuevo) para volver a moverse. Si",
        "preferis otro comportamiento para ese caso especifico, se puede ajustar",
        "sin tocar el resto del programa.",
        "",
        "Tambien decision mia: la fotocelula bloqueada impide TAMBIEN que",
        "arranque un cierre nuevo (fila 'M2.T1.I4.M1/ -> Set M3' exige I4 libre)",
        "y bloquea una apertura nueva (fila de Set M1 exige I4 libre) -- lectura",
        "amplia de 'prioridad sobre las ordenes de marcha' (regla 5), no",
        "limitada a interrumpir un movimiento ya en curso.",
        "",
        "Arranque a medio recorrido (ni I2 ni I3 en 1 al pulsar Run): no",
        "cubierto por el enunciado ni las preguntas. Con este programa, arranca",
        "con M1=M2=M3=0 (ambos motores parados) y queda a la espera de una",
        "deteccion de I1 para abrir -- no intenta ir a ninguna posicion solo.",
    ],
)


# ---------------------------------------------------------------------------
# 5. Cinta transportadora con conteo de piezas y lote
# ---------------------------------------------------------------------------
EJ5 = dict(
    slug="05_cinta_conteo_lote",
    titulo="Cinta transportadora con conteo de piezas y lote de 10",
    need_io={"I": 4, "Q": 2},
    io={
        "I1": "Marcha: 1 mientras esta pulsado, 0 en reposo",
        "I2": "Paro: 1 mientras esta pulsado, 0 en reposo",
        "I3": "Sensor optico: 1 mientras detecta una pieza, 0 libre",
        "I4": "Reset: 1 mientras esta pulsado, 0 en reposo",
        "Q1": "Motor de la cinta",
        "Q2": "Luz LOTE COMPLETO",
        "M1": "Pieza ya contada, todavia bajo el sensor",
        "M3": "Paro o Reset pulsados",
        "M2": "Motivo de detener la cinta (M3 o lote completo)",
    },
    etiquetas={"I1": "Marcha", "I2": "Paro", "I3": "Sensor", "I4": "Reset",
               "Q1": "Motor cinta", "Q2": "Lote completo"},
    rows=[
        # Conteo: solo mientras la cinta esta en marcha, y solo si esta pieza
        # todavia no fue contada (M1). Esta fila va ANTES de la que arma M1
        # (mas abajo) a proposito: si estuviera despues, en el mismo scan en
        # que llega una pieza nueva M1 ya estaria en 1 y esa primera cuenta
        # nunca se haria.
        ([(1, "I", 3), (2, "Q", 1), (3, "M", 1, True)], ("C", 1, "inc")),
        # M1 se arma con la sola deteccion (I3), sin importar si la cinta
        # esta corriendo -- una pieza detectada durante un Paro nunca se
        # cuenta, ni siquiera si la Marcha se reanuda despues con la misma
        # pieza todavia ahi (ver explicacion mas abajo). Se desarma recien
        # cuando la pieza libera el sensor.
        ([(1, "I", 3)], ("M", 1, "set")),
        ([(1, "I", 3, True)], ("M", 1, "reset")),
        # M3 = Paro o Reset. M2 = M3 o lote completo -- las tres causas de
        # detener la cinta, reunidas para que Q1 tenga una unica condicion de
        # paro (evita repetir Reset sobre la misma bobina).
        ([(1, "I", 2)], ("M", 3, "direct")),
        ([(1, "I", 4)], None, (4, 1)),
        ([(1, "M", 3)], ("M", 2, "direct")),
        ([(1, "C", 1)], None, (6, 1)),
        # Marcha con autorretencion (el propio Q1 se sostiene en paralelo con
        # el pulsador), cortada por M2 -- Paro tiene prioridad porque basta
        # con que estè en la cadena en serie para cortar el sello.
        ([(1, "I", 1), (2, "M", 2, True)], ("Q", 1, "direct")),
        ([(1, "Q", 1)], None, (8, 1)),
        # Reset: borra el conteo. La luz (Q2) se apaga sola porque es
        # literalmente el contacto de C1, sin logica propia.
        ([(1, "I", 4)], ("C", 1, "reset")),
        ([(1, "C", 1)], ("Q", 2, "direct")),
    ],
    counters={1: 10},
    notas=[
        "Al llegar a 10 piezas C1 se activa: corta la cinta (entra en M2) y",
        "enciende Q2 directamente (Q2 es el propio contacto de C1). Marcha no",
        "puede arrancar otro lote mientras C1 siga arriba, sin importar cuantas",
        "veces se pulse I1 -- Reset (I4) es la unica salida de ese estado.",
        "",
        "Por que no hace falta una marca de flanco para el sensor en si: el",
        "contador de Zelio ya cuenta una sola vez por flanco de subida en su",
        "propia entrada de conteo -- lo comprobe manteniendo una entrada en 1",
        "de forma continua durante 8 s contra un contador con consigna 3, y",
        "nunca llego a esa consigna (si contara por nivel, habria llegado casi",
        "al instante). Verificado antes de escribir este programa.",
        "",
        "Por que SI hace falta M1 (a pesar de lo anterior): la condicion de",
        "conteo no es 'I3 sola', es 'I3 Y Q1' (para que solo cuente durante la",
        "marcha). Esa combinacion (I3 . Q1) tiene su PROPIO flanco, distinto",
        "del flanco de I3: si una pieza queda quieta bajo el sensor (I3=1 fijo)",
        "durante un ciclo Paro-Marcha, la señal 'I3.Q1' sube de 0 a 1 en el",
        "instante en que Q1 vuelve a subir, aunque I3 nunca se haya movido --",
        "y el contador, que solo ve esa señal combinada, la cuenta como una",
        "pieza nueva. Lo reproduje en un programa minimo antes de escribir",
        "este (diag_contador_resume.py) y confirme el doble conteo. M1 corta",
        "esa combinacion desde antes de que Q1 suba, asi que cuando Q1 sube la",
        "señal 'I3.Q1.M1(neg)' ya estaba en 0 de los dos lados y no hay flanco",
        "que contar.",
        "",
        "Consecuencia de que M1 se arme solo con I3 (sin exigir Q1): una pieza",
        "detectada mientras la cinta esta parada queda marcada como 'ya vista'",
        "y JAMAS se cuenta, ni siquiera si Marcha arranca despues con esa misma",
        "pieza todavia bajo el sensor. Es la lectura mas literal de 'cuenta las",
        "detecciones producidas durante la marcha': una deteccion ocurrida en",
        "Paro no lo fue, y no se rescata despues. En una cinta real esto no",
        "puede pasar (nada mueve una pieza hasta el sensor con el motor",
        "parado); solo es alcanzable forzando I3 a mano en la simulacion.",
    ],
)


# ---------------------------------------------------------------------------
# 6. Sistema de llenado y mezclado (batch)
# ---------------------------------------------------------------------------
EJ6 = dict(
    slug="06_llenado_mezclado_batch",
    titulo="Sistema de llenado y mezclado por lotes (batch)",
    need_io={"I": 3, "Q": 3},
    io={
        "I1": "Marcha: 1 mientras esta pulsado, 0 en reposo",
        "I2": "Sensor de nivel ALTO: 1 si el liquido alcanza o supera ese punto, 0 si esta debajo",
        "I3": "Sensor de nivel BAJO: 1 mientras hay liquido a esa altura, 0 cuando el estanque ya vacio por debajo de ese punto",
        "Q1": "Valvula de llenado",
        "Q2": "Agitador",
        "Q3": "Valvula de vaciado",
        "M1": "Etapa 1 - llenando", "M2": "Etapa 2 - mezclando", "M3": "Etapa 3 - vaciando",
        "M5": "Bloqueo de rearranque: espera que se suelte Marcha tras un ciclo",
    },
    etiquetas={"I1": "Marcha", "I2": "Nivel alto", "I3": "Nivel bajo",
               "Q1": "Llenado", "Q2": "Agitador", "Q3": "Vaciado"},
    rows=[
        # Arranca solo desde reposo (ninguna etapa activa) y solo con Marcha
        # recien pulsada -- M5 bloquea un rearranque automatico si el
        # operario deja el pulsador apretado hasta que el ciclo termina solo
        # (ver notas: sin este bloqueo, "queda en reposo" se comportaria
        # igual que "repite automatico" apenas Marcha quedara sostenida).
        ([(1, "I", 1), (2, "M", 1, True), (3, "M", 2, True), (4, "M", 3, True), (5, "M", 5, True)],
         ("M", 1, "set")),
        ([(1, "I", 1), (2, "M", 1, True), (3, "M", 2, True), (4, "M", 3, True), (5, "M", 5, True)],
         ("M", 5, "set")),
        ([(1, "I", 1, True)], ("M", 5, "reset")),
        # Etapa 1 -> 2 al alcanzar el nivel alto; se apaga el llenado en el
        # mismo scan en que arranca el agitador (M2 ya actualizado al leerlo).
        ([(1, "M", 1), (2, "I", 2)], ("M", 2, "set")),
        ([(1, "M", 2)], ("M", 1, "reset")),
        # Etapa 2: agitacion temporizada de 10 s, y paso a la 3 -- mismo
        # criterio de orden (M3 se lee fresco en la fila siguiente).
        ([(1, "M", 2)], ("T", 1, "command")),
        ([(1, "M", 2), (2, "T", 1)], ("M", 3, "set")),
        # Reset de M2 con la MISMA condicion que arma M3 (M2.T1), no "M3"
        # como contacto. Motivo real, no cosmetico: si el nivel bajo (I3) ya
        # estuviera en 0 en el instante en que se cumplen los 10 s -- cosa
        # que puede pasar de verdad si el estanque ya estaba vacio -- la fila
        # de mas abajo (I3 negado -> Reset M3) compite con esta misma Set M3
        # en el mismo scan, y en Zelio el Reset gana sobre el Set en la misma
        # direccion sin importar el orden de las lineas (lo confirme armando
        # un programa minimo: con Reset continuamente activo sobre la marca
        # que el Set intenta prender, el Set nunca la prende ni un instante).
        # Si M2 dependiera de que M3 realmente haya quedado en 1, se quedaria
        # trabada en mezclando para siempre. Con esta condicion identica,
        # M2 se apaga igual aunque M3 pierda esa carrera.
        ([(1, "M", 2), (2, "T", 1)], ("M", 2, "reset")),
        # Etapa 3 termina cuando el nivel bajo indica estanque vacio -- y si
        # ya estaba vacio desde antes, esta misma fila evita que M3 llegue a
        # prender, pasando directo a reposo.
        ([(1, "I", 3, True)], ("M", 3, "reset")),
        # Actuadores, uno por etapa -- nunca dos etapas activas a la vez por
        # construccion, asi que nunca hay dos salidas juntas.
        ([(1, "M", 1)], ("Q", 1, "direct")),
        ([(1, "M", 2)], ("Q", 2, "direct")),
        ([(1, "M", 3)], ("Q", 3, "direct")),
    ],
    timers={1: 10},
    notas=[
        "Maquina de estados de tres etapas con marcas M1/M2/M3: solo una activa",
        "a la vez, porque cada etapa Set la siguiente y se resetea a si misma",
        "de inmediato (la fila de reset lee, en el mismo scan, la marca que",
        "acaba de activarse la fila de arriba).",
        "Secuencia: llenar hasta nivel alto - agitar 10 s - vaciar hasta vacio.",
        "Al terminar el vaciado (I3 cae a 0) el sistema queda en reposo, tal",
        "como elegiste, en vez de arrancar un ciclo nuevo por su cuenta.",
        "",
        "M5 (bloqueo de rearranque) no lo pide el enunciado: lo agrego porque",
        "dejaste sin responder si Marcha debe poder repulsarse en medio de un",
        "ciclo, y sin este bloqueo un pulsador mantenido presionado durante",
        "todo el ciclo (llenado+10s+vaciado, varios segundos) arrancaria un",
        "ciclo nuevo automaticamente apenas el anterior terminara -- exactamente",
        "el comportamiento de 'repite automatico' que dijiste que NO querias.",
        "M5 se arma junto con M1 y solo se libera cuando Marcha se suelta,",
        "asi que hace falta una pulsacion nueva (soltar y volver a apretar)",
        "para el proximo ciclo, consistente con 'queda en reposo'.",
    ],
)


# ---------------------------------------------------------------------------
# 7. Estacion de taladrado semiautomatica
# ---------------------------------------------------------------------------
EJ7 = dict(
    slug="07_estacion_taladrado",
    titulo="Estacion de taladrado semiautomatica",
    need_io={"I": 4, "Q": 4},
    io={
        "I1": "Inicio: 1 mientras esta pulsado, 0 en reposo",
        "I2": "Confirmacion de sujecion: 1 cuando la prensa confirma pieza sujeta",
        "I3": "Fin de carrera INFERIOR: 1 cuando el taladro toca ese extremo",
        "I4": "Fin de carrera SUPERIOR: 1 cuando el taladro toca ese extremo",
        "Q1": "Electrovalvula de sujecion (monoestable: activa=sujeta, desactiva=libera)",
        "Q2": "Electrovalvula BAJAR taladro (monoestable)",
        "Q3": "Electrovalvula SUBIR taladro (monoestable)",
        "Q4": "Motor del husillo",
        "M1": "Sujetando (ciclo en curso, de principio a fin)",
        "M2": "Bajando", "M3": "Subiendo",
        "M5": "Bloqueo de rearranque: espera que se suelte Inicio",
    },
    etiquetas={"I1": "Inicio", "I2": "Sujecion OK", "I3": "FC inferior", "I4": "FC superior",
               "Q1": "Sujecion", "Q2": "Bajar", "Q3": "Subir", "Q4": "Husillo"},
    rows=[
        # Arranca solo en reposo, con el taladro ya arriba (condicion inicial
        # que declaro yo, no la pide el enunciado) y sin bloqueo de
        # rearranque. M1 (sujetando) alcanza para saber "ciclo en curso": por
        # construccion M2/M3 solo valen 1 mientras M1 tambien vale 1 (la
        # prensa nunca se libera antes de que ambas etapas terminen), asi que
        # no hace falta repetir M2/M3 negados aca.
        ([(1, "I", 1), (2, "I", 4), (3, "M", 1, True), (4, "M", 5, True)], ("M", 1, "set")),
        ([(1, "I", 1), (2, "I", 4), (3, "M", 1, True), (4, "M", 5, True)], ("M", 5, "set")),
        ([(1, "I", 1, True)], ("M", 5, "reset")),
        # El descenso espera la confirmacion de sujecion, no el pulsador de
        # Inicio -- y no arranca si por algun motivo ya estuviera subiendo
        # (enclavamiento cruzado explicito, aunque la secuencia ya lo impide
        # por construccion).
        ([(1, "M", 1), (2, "I", 2), (3, "M", 3, True)], ("M", 2, "set")),
        # Fin de carrera inferior: misma condicion arranca la subida y apaga
        # la bajada, por separado (no se encadena "M2 -> Reset M2" ni se usa
        # M3 como gatillo del Reset: la leccion del ejercicio 6 fue que
        # encadenar un Reset a que la OTRA marca haya prendido puede perder
        # la carrera contra un Set que compite en el mismo scan).
        ([(1, "M", 2), (2, "I", 3)], ("M", 3, "set")),
        ([(1, "M", 2), (2, "I", 3)], ("M", 2, "reset")),
        # Fin de carrera superior: misma logica para terminar el ciclo y
        # liberar la prensa, con la MISMA condicion para las dos bobinas.
        ([(1, "M", 3), (2, "I", 4)], ("M", 3, "reset")),
        ([(1, "M", 3), (2, "I", 4)], ("M", 1, "reset")),
        # Actuadores: uno por etapa. El husillo gira solo durante el
        # descenso (decision mia, el enunciado no lo especifica).
        ([(1, "M", 1)], ("Q", 1, "direct")),
        ([(1, "M", 2)], ("Q", 2, "direct")),
        ([(1, "M", 3)], ("Q", 3, "direct")),
        ([(1, "M", 2)], ("Q", 4, "direct")),
    ],
    notas=[
        "M1 (sujetando) abarca todo el ciclo: se activa con Inicio+confirmacion",
        "de que el taladro esta arriba, y se desactiva recien cuando el taladro",
        "vuelve a tocar el fin de carrera superior -- asi la prensa permanece",
        "sujetando durante la bajada Y la subida completas, tal como pide el",
        "enunciado, sin necesitar una marca separada para cada tramo.",
        "",
        "M5 (bloqueo de rearranque): igual que en el ejercicio 6, evita que",
        "mantener Inicio pulsado dispare un ciclo nuevo apenas termina el",
        "anterior. Se arma junto con M1 y solo se libera al soltar Inicio.",
        "",
        "Condicion inicial que declaro yo (el enunciado no la fija): un ciclo",
        "nuevo solo arranca con el taladro ya arriba (I4=1). Sin esto, pulsar",
        "Inicio con el taladro a mitad de camino -- una posicion que no deberia",
        "darse en operacion normal, pero que la simulacion permite forzar --",
        "arrancaria un ciclo superpuesto al anterior.",
    ],
)


# ---------------------------------------------------------------------------
# 8. Control de ventilacion escalonada por temperatura
# ---------------------------------------------------------------------------
EJ8 = dict(
    slug="08_ventilacion_escalonada",
    titulo="Control de ventilacion escalonada por temperatura (umbrales digitales)",
    need_io={"I": 3, "Q": 3},
    io={
        "I1": "Temperatura >= T1: 1 al alcanzar o superar ese umbral, 0 por debajo",
        "I2": "Temperatura >= T2: 1 al alcanzar o superar ese umbral, 0 por debajo",
        "I3": "Temperatura >= T3: 1 al alcanzar o superar ese umbral, 0 por debajo",
        "Q1": "Extractor 1", "Q2": "Extractor 2", "Q3": "Extractor 3",
    },
    etiquetas={"I1": ">= T1", "I2": ">= T2", "I3": ">= T3",
               "Q1": "Extractor 1", "Q2": "Extractor 2", "Q3": "Extractor 3"},
    rows=[
        # Cada extractor es, literalmente, el contacto de su propio umbral.
        # Como los umbrales son acumulativos (I3=1 implica I2=1 implica
        # I1=1, por el propio termostato de umbrales, no por logica que yo
        # agregue), esto ya da la escalera 1-2-3 sin marcas ni Set/Reset.
        ([(1, "I", 1)], ("Q", 1, "direct")),
        ([(1, "I", 2)], ("Q", 2, "direct")),
        ([(1, "I", 3)], ("Q", 3, "direct")),
    ],
    notas=[
        "No hay memorias, temporizadores ni Set/Reset: con umbrales",
        "acumulativos, el extractor N encendido significa exactamente 'la",
        "temperatura alcanzo o supero TN', que es ya el contacto INn en si",
        "mismo. Bajar la temperatura apaga en el mismo orden, por la misma",
        "razon: no hay nada que retener entre scans.",
        "",
        "En la simulacion las entradas deben accionarse en combinaciones",
        "coherentes con la acumulacion (por ejemplo I1=I2=1,I3=0 para 'entre",
        "T2 y T3'; nunca I3=1 con I1=0). El circuito no valida esto porque el",
        "enunciado pide no agregar logica de diagnostico para combinaciones",
        "imposibles -- ante una combinacion incoherente (que en un termostato",
        "real de umbrales no puede darse) cada Qn simplemente sigue a su",
        "propio In, sin ninguna garantia adicional.",
    ],
)


# ---------------------------------------------------------------------------
# 9. Prensado neumatico bimanual de seguridad
# ---------------------------------------------------------------------------
EJ9 = dict(
    slug="09_prensado_bimanual",
    titulo="Control de prensado neumatico bimanual de seguridad",
    need_io={"I": 2, "Q": 1},
    io={
        "I1": "Pulsador mano IZQUIERDA: 1 mientras esta pulsado, 0 al soltar",
        "I2": "Pulsador mano DERECHA: 1 mientras esta pulsado, 0 al soltar",
        "Q1": "Electrovalvula de descenso (monoestable; retorno propio de la valvula al desactivar Q1)",
        "M1": "Solo la mano izquierda pulsada",
        "M2": "Solo la mano derecha pulsada",
        "M3": "Una sola mano pulsada (M1 o M2)",
        "M4": "Motivo de bloqueo: hubo un cierre valido antes, o se agoto la ventana",
        "M5": "Bloqueo armado: exige soltar las dos manos para un nuevo intento",
        "M6": "Hubo un cierre valido de manos en este intento",
    },
    etiquetas={"I1": "Mano izq.", "I2": "Mano der.", "Q1": "Descenso"},
    rows=[
        # Deteccion de "una sola mano", cada lado por separado, y su union en
        # M3 -- esto NO es la prueba de simultaneidad (esa es Q1 en la fila
        # final): es solo lo que manda al temporizador de ventana.
        ([(1, "I", 1), (2, "I", 2, True)], ("M", 1, "direct")),
        ([(1, "I", 2), (2, "I", 1, True)], ("M", 2, "direct")),
        ([(1, "M", 1)], ("M", 3, "direct")),
        ([(1, "M", 2)], None, (3, 1)),
        ([(1, "M", 3)], ("T", 1, "command")),
        # M4 junta los dos motivos de bloqueo: la ventana se agoto (T1), o ya
        # hubo un cierre valido en este intento y ahora volvio a quedar una
        # sola mano (M6). Probe primero una version que en vez de M6 leia Q1
        # directamente (la propia salida, antes de su fila, para no
        # autorretenerla) -- funcionaba para el timeout pero NO para el caso
        # de soltar durante un descenso ya activo: at reproducirlo aislado
        # (diag_*.py), Q1 volvia a 0 correctamente pero M4 nunca vio ese
        # "vino de 1" y el bloqueo no se armaba. Reemplace esa lectura por
        # M6, una marca Set/Reset propia que registra el cierre valido sin
        # depender de releer otra bobina directa -- con eso si funciono,
        # verificado en simulacion real.
        ([(1, "T", 1)], ("M", 4, "direct")),
        ([(1, "M", 6)], None, (6, 1)),
        # Se arma el bloqueo solo si hay una mano sola (M3) Y alguno de los
        # dos motivos (M4).
        ([(1, "M", 3), (2, "M", 4)], ("M", 5, "set")),
        # El bloqueo solo se libera soltando LAS DOS manos -- asi mantener
        # una pulsada y tocar repetidas veces la otra no reactiva nada una
        # vez que el bloqueo quedo armado.
        ([(1, "I", 1, True), (2, "I", 2, True)], ("M", 5, "reset")),
        # M6 registra, con la MISMA condicion que abre Q1, que un cierre
        # valido ocurrio en este intento -- se limpia junto con M5.
        ([(1, "I", 1), (2, "I", 2), (3, "M", 5, True)], ("M", 6, "set")),
        ([(1, "I", 1, True), (2, "I", 2, True)], ("M", 6, "reset")),
        # Prueba real de simultaneidad: no son dos contactos en serie sueltos,
        # es la MISMA condicion que, si no se cumple dentro de la ventana,
        # ya armo M5 arriba y bloquea esta fila.
        ([(1, "I", 1), (2, "I", 2), (3, "M", 5, True)], ("Q", 1, "direct")),
    ],
    timers={1: 0.5},
    notas=[
        "Ventana de simultaneidad: 0,5 s -- valor de ejemplo que elegi yo, el",
        "enunciado no fija un tiempo y esto no es una cifra normativa.",
        "Valvula monoestable de una sola salida (Q1): al desactivarla la propia",
        "valvula retorna, sin necesitar una segunda salida de ascenso -- eleccion",
        "mia entre las dos que pregunte, no la unica valida.",
        "",
        "Por que dos contactos en serie NO alcanzan (y que agrego en su lugar):",
        "'I1.I2 -> Q1' solo prueba que las dos estan pulsadas en este instante,",
        "no que hayan llegado juntas. Con eso, sostener I1 apretado media hora y",
        "tocar I2 en cualquier momento bajaria la prensa. La ventana (T1) y el",
        "bloqueo (M5) son los que de verdad imponen la simultaneidad.",
        "",
        "Por que M5 se arma tambien al soltar durante un descenso ya valido (no",
        "solo por la ventana vencida): sin esto, mantener una mano apretada y",
        "tocar la otra repetidas veces SI podria producir varios descensos (el",
        "primer toque, dentro de la ventana, es un cierre legitimo de manos;",
        "M5 es lo que impide que el segundo toque, y los siguientes, cuenten",
        "tambien). Lo verifique con el escenario exacto del enunciado: mano",
        "sostenida + toques repetidos de la otra, sin ningun descenso despues",
        "del primero.",
        "",
        "Q1 sigue siendo una bobina directa (fila final): nunca se autorretiene.",
        "Soltar cualquier mano la apaga en el mismo scan, sin depender de M5",
        "para eso -- M5 solo decide si un intento FUTURO se permite, no si este",
        "se corta.",
    ],
)


PROGRAMAS = [EJ1, EJ2, EJ3, EJ4, EJ5, EJ6, EJ7, EJ8, EJ9]


def construir(ej: dict) -> tuple[Path, str, list[str]]:
    """Compila un ejercicio y devuelve (ruta, modulo elegido, advertencias)."""
    template = pick_template(ej["need_io"])
    builder = ZM2Builder(template)
    # Los templates arrastran los comentarios del programa del que se
    # capturaron: se borran todos y se escriben los de este ejercicio, para que
    # la columna Comentario diga lo que de verdad hace cada direccion.
    builder.clear_io_comments()
    recortados = builder.set_io_comments(ej.get("etiquetas", {}))
    for fila in ej["rows"]:
        contacts, coil = fila[0], fila[1]
        builder.add_row(contacts=contacts, coil=coil, branch_of=fila[2] if len(fila) > 2 else None)
    for idx, seg in ej.get("timers", {}).items():
        builder.set_timer_preset(idx, seg)
    for idx, val in ej.get("counters", {}).items():
        builder.set_counter_preset(idx, val)

    warnings = builder.check_coil_conflicts()
    esperado = builder._compile_matrix()
    modulo = builder.module_name() or template.stem
    ruta = builder.save(OUT_DIR / f"{ej['slug']}.zm2")

    # Verificacion: releer el archivo guardado y comprobar que la matriz de
    # celdas que contiene es exactamente la que se compilo.
    reabierto = ZM2Builder(ruta)
    for r in range(len(ej["rows"])):
        for c in range(6):
            pin = f"P{r * 6 + 3 + c}"
            off = reabierto.pin_offsets[pin]
            leido = struct.unpack("<I", reabierto.base_plain[off:off + 4])[0]
            assert leido == esperado[r][c], (
                f"{ej['slug']}: fila {r + 1} columna {c + 1} "
                f"esperaba 0x{esperado[r][c]:04x}, el archivo tiene 0x{leido:04x}"
            )
    return ruta, modulo, warnings


def escribir_readme(resultados: list[tuple[dict, Path, str]]) -> Path:
    lineas = [
        "# Ejercicios de automatismo - ZelioSoft2",
        "",
        "Nueve programas ladder independientes, uno por archivo `.zm2`.",
        "Generados con `generate_ejercicios.py`.",
        "",
        "## Convenciones comunes",
        "",
        "- Toda entrada en reposo vale 0. Los pulsadores de paro y los termicos",
        "  se leen con contacto NC en el ladder: entrada = 1 significa pulsado o",
        "  disparado. Por eso la simulacion arranca sin forzar entradas.",
        "- Los enclavamientos usan bobinas Set/Reset en vez de ramas en paralelo.",
        "- Las filas Reset van despues de las Set, asi el paro y la seguridad",
        "  dominan sobre la marcha dentro del mismo scan.",
        "- Temporizadores con retardo a la conexion (tipo por defecto del modulo).",
        "- La columna *Comentario* del editor va en blanco a proposito: esos",
        "  textos no se pueden escribir todavia desde el generador, y dejarlos",
        "  heredados del template mostraba etiquetas de otra maquina. La",
        "  asignacion real de cada direccion es la tabla de cada ejercicio.",
        "",
    ]
    for ej, ruta, modulo in resultados:
        n = ej["slug"].split("_")[0]
        lineas += [
            f"## {n}. {ej['titulo']}",
            "",
            f"Archivo: `{ruta.name}` - Modulo: **{modulo}** - {len(ej['rows'])} lineas",
            "",
            "| Direccion | Funcion |",
            "|---|---|",
        ]
        for addr, desc in ej["io"].items():
            lineas.append(f"| `{addr}` | {desc} |")
        lineas.append("")
        if ej.get("timers"):
            for idx, seg in ej["timers"].items():
                lineas.append(f"- Consigna `T{idx}` = {seg} s")
        if ej.get("counters"):
            for idx, val in ej["counters"].items():
                lineas.append(f"- Consigna `C{idx}` = {val}")
        if ej.get("timers") or ej.get("counters"):
            lineas.append("")
        lineas += [" ".join(ej["notas"]), ""]

    destino = OUT_DIR / "README.md"
    destino.write_text("\n".join(lineas), encoding="utf-8")
    return destino


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    resultados = []
    for ej in PROGRAMAS:
        ruta, modulo, warnings = construir(ej)
        resultados.append((ej, ruta, modulo))
        print(f"OK  {ruta.name:36s} {modulo:20s} {len(ej['rows']):2d} lineas  {ruta.stat().st_size} bytes")
        for w in warnings:
            print(f"    aviso: {w}")
    readme = escribir_readme(resultados)
    print(f"\n{len(resultados)} programas en {OUT_DIR}")
    print(f"Tabla de E/S en {readme.name}")


if __name__ == "__main__":
    main()
