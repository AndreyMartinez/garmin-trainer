# -*- coding: utf-8 -*-
"""
Generador del bloque de 5K (21 sep 2026 -> 21 mar 2027).

El calendario acumula los bloques en vez de sustituirlos: lo ya corrido no se
reescribe nunca, porque analiza.py cruza plan contra ejecutado por fecha. De ahi que
haya dos re-entradas y dos fases de umbral dentro del mismo plan — la del paron de 8
dias de octubre y la del paron de 21 dias de noviembre, con la carrera movida de
Reforma (24-ene) a un 5K el 21-mar-2027.

Anclado a zonas.json: si un test cambia LT1/LT2/FCmax, se vuelve a correr esto y
todas las FC y ritmos del plan se recalculan solos.

    python3 zonas.py --lt2 173 --fecha 2026-10-01 --metodo "CR 30 min"
    python3 gen_plan_v4.py

Salidas: plan_maestro.json · PLAN_MAESTRO.csv · sesiones.html (datos embebidos)
"""
import csv, json, os, re, datetime

BASE = os.path.dirname(os.path.abspath(__file__))
DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
CFG = json.load(open(os.path.join(BASE, 'zonas.json'), encoding='utf-8'))
A, REG = CFG['anclas'], CFG['regresion_fc_ritmo']
ZDEF = {z['z']: z for z in CFG['zonas']}

# CAMBIO DE ENCUADRE DEL 30-NOV-2026, pedido por el atleta: "ya no quiero pensar tanto en
# un objetivo de tiempo, sino en como va avanzando todo".
#
# RITMO_OBJ deja de ser un OBJETIVO y pasa a ser lo que siempre fue de verdad: el ritmo
# que las anclas de hoy predicen para 5K en CDMX. Se queda porque hace falta un numero
# para prescribir las sesiones especificas y de VO2 — ro(delta) cuelga de aqui — pero no
# es una promesa ni una vara de medir. Se mueve cuando se mueven las anclas, y las anclas
# las mueven los tests, no el plan.
#
# La medida de progreso de este proyecto es otra, y es la unica que no se puede discutir:
# EL RITMO AJUSTADO POR PENDIENTE A FC IGUALADA. Si a FC 147 el rodaje sale a 5:21/km hoy
# y a 5:10 en seis semanas, el motor mejoro, y eso es cierto aunque no haya una carrera
# cerca y aunque el ritmo bruto diga otra cosa por el terreno. El tiempo de 5K es una
# consecuencia que se mide el dia que se mide.
RITMO_OBJ = 203       # s/km que las anclas de hoy predicen para 5K en CDMX (3:23)
META = ("sacarle el maximo a cada sesion y medir el avance en el ritmo a FC igualada · "
        "carrera el 21-mar-2027 · el tiempo lo dicen los tests, no el plan")


# ---------------------------------------------------------------- zonas -> texto
def lim(zc):
    z = ZDEF[zc]
    if z['lo_off'] is None:
        return None, None
    lo = 0 if z['lo_off'][1] == -999 else A[z['lo_off'][0]] + z['lo_off'][1]
    return lo, A[z['hi_off'][0]] + z['hi_off'][1]


def mmss(seg):
    # Redondear seg % 60 por separado da '3:60'. Se redondea el total y luego se parte.
    s = round(seg)
    return f'{s // 60}:{s % 60:02d}'


def ritmo_fc(fc):
    return 1000.0 / ((fc - REG['b']) / REG['a'])


def Z(zc, etiqueta=True):
    """'Z4 sub-umbral (162-169)'"""
    lo, hi = lim(zc)
    if lo is None:
        return 'N neuromuscular (FC no aplica)'
    rango = f'≤{hi}' if not lo else f'{lo}-{hi}'
    return f"{zc} {ZDEF[zc]['nombre'].lower()} ({rango})" if etiqueta else f'{zc} ({rango})'


def RZ(zc):
    """'3:43-3:58' — ritmo esperado de la zona."""
    lo, hi = lim(zc)
    if lo is None:
        return '—'
    if not lo:
        return f'≥{mmss(ritmo_fc(hi))}'
    return f'{mmss(ritmo_fc(hi))}-{mmss(ritmo_fc(max(lo, 120)))}'


def techo(zc):
    return lim(zc)[1]


def ro(delta=0):
    return mmss(RITMO_OBJ + delta)


# ---------------------------------------------------------------- bloques fijos
RUTINA = ('Rutina diaria (8 min): movilidad de tobillo 2\' · 90/90 de cadera 2\' · '
          'puente de glúteo x15 · plancha 45" · respiración diafragmática 2\'')

CAL = {
 'C1': ["Movilidad dinámica 5 min: círculos de cadera · balanceo frontal 10/lado · balanceo lateral 10/lado · círculos de tobillo · rotación de tronco",
        "Caminar rápido 3 min",
        f"Arrancar 40 s/km más lento que el objetivo y subir progresivo. FC del primer km SIEMPRE ≤{techo('Z1')}",
        "⚑ En día fácil no hacen falta drills ni rectas. El trote es el calentamiento."],
 'C2': ["Movilidad dinámica 5 min",
        f"Trote progresivo 15-18 min terminando en {RZ('Z2')}. FC no debe pasar {techo('Z2')}",
        "Drills 5 min: skipping A 2x20 m · skipping B 2x20 m · talón-glúteo 2x20 m · carioca 2x20 m · taloneo rápido 2x20 m",
        "4 rectas progresivas de 80 m — la última al 95% del ritmo de la sesión. Vuelta caminando",
        "Pausa 2-3 min: hidratar y respirar",
        "⚑ Si la primera repetición es la más rápida del día, calentaste mal o salió demasiado fuerte."],
 'C3': ["Movilidad dinámica 5 min con énfasis en cadera y tobillo",
        f"Los primeros 3 km del fondo en {RZ('Z1')} — FC ≤{techo('Z1')}",
        "⚑ Esos 3 km CUENTAN dentro del volumen. Nunca salgas a ritmo de fondo desde el km 1."],
 'C4': ["Movilidad dinámica 5 min",
        f"Trote 15 min en {Z('Z1', False)} — llega a la cuesta caliente de verdad",
        "Drills 4 min + 3 rectas progresivas en llano",
        # AJUSTE DEL 7-DIC-2026 — dato: el atleta, sobre el domingo de cuestas, «tenía que
        # decidir yo cuánto era el tiempo de descanso o de subida; siempre define los
        # tiempos». Las dos aproximaciones eran los últimos pasos a golpe de botón del plan.
        # Ahora tienen duración: 30 s de subida (más que cualquier rep de 20 s del bloque) y
        # 2 min bajando caminando, el mismo descanso que DESC_CUESTA_20.
        "2 subidas de aproximación de 30 s: la 1ª al 70% y la 2ª al 85%, con 2 min bajando CAMINANDO después de cada una. Las cierra el reloj",
        "⚑ CRÍTICO: nunca arranques a máximo en frío. El riesgo de isquios es real."],
 'C5': ["Movilidad dinámica 6 min",
        "Trote 18 min: 12 min Z1 + 6 min subiendo a Z2",
        "Drills 5 min + 5 rectas de 80 m, la última a ritmo objetivo",
        "Sentarse 3 min. Banda de pecho colocada y señal comprobada ANTES de arrancar",
        "⚑ Protocolo idéntico cada vez que repitas el test: misma pista, misma hora, mismo desayuno."],
 'C6': ["T-45 min · Movilidad dinámica 6 min",
        "T-38 min · Trote progresivo 15 min",
        "T-22 min · Drills técnicos 4 min",
        f"T-16 min · 4 rectas de 80 m — la última EXACTAMENTE a {ro()}/km",
        "T-9 min · Caminar, respirar, últimos sorbos de agua, quitar ropa extra",
        "T-3 min · A la línea + 2 aceleraciones cortas",
        "⚑ Nada nuevo el día de la carrera. Todo esto se ensaya el martes y el jueves previos."],
}
VC = {
 'VC1': ["Bajar el ritmo naturalmente los últimos 5 min",
         "Caminar 3 min",
         "Estiramiento suave 30 s c/u: isquios · cuádriceps · gemelo · sóleo · flexor de cadera · glúteo"],
 'VC2': [f"Trote MUY suave 10-12 min — FC por debajo de {techo('Z1')}",
         "Caminar 3 min",
         "Estiramiento estático 6 min (30-45 s por músculo)",
         "Foam roller 5 min: cuádriceps · banda iliotibial · gemelos · glúteos",
         "Proteína + carbohidrato dentro de los 45 min",
         "⚑ Saltártela es la razón #1 de que un martes duro arruine el miércoles."],
 'VC3': ["Último km trotando suave después del tramo progresivo",
         "Caminar 5 min + hidratar con electrolitos",
         "Estiramiento 6 min · piernas en alto contra la pared 5 min",
         "Comida completa dentro de los 30-45 min. En fondos de 22+ km, 60-80 g de carbohidrato DURANTE."],
 'VC4': ["Trote suave 8-10 min",
         "Estiramiento con énfasis en isquios y gemelos",
         "⚑ Los esfuerzos máximos cargan el tendón. No te lo saltes."],
 'VC6': ["Caminar 5 min INMEDIATAMENTE al cruzar la meta — no te sientes",
         "Trote muy suave 10 min",
         "Estiramiento + hidratación con electrolitos",
         "Anotar en el mismo día: parciales, FC media/máxima, sensación por km. Se olvida en 48 h."],
}
# La fuerza es guiada en Comando Fuerza desde el 1-oct-2026. El plan sigue diciendo QUÉ
# necesita el bloque ese día: sirve para pedírselo al entrenador y como plan B los días
# que no se pueda ir. Lo que no cambia es CUÁNDO: eso lo manda la regla de la fuerza
# (correr primero, 4-6 h de separación, nunca lunes/miércoles/viernes).
GYM = 'Comando Fuerza'

PM = {
 'FA': (f"FUERZA A — Máxima (45 min) · {GYM}",
        [f"Sesión guiada en {GYM}. Lo que hoy necesita el bloque es FUERZA MÁXIMA: "
         "carga alta, pocas repeticiones, descanso largo. Nada de circuitos con poco peso y muchas reps.",
         "Sentadilla trasera 4 x 5 @ 80-85% 1RM",
         "Peso muerto rumano 3 x 6 @ 75-80%",
         "Zancada con mancuernas 3 x 8 por pierna",
         "Elevación de gemelo a 1 pierna 3 x 12",
         "Plancha frontal 3 x 45 s · Dead bug 3 x 10 por lado",
         "→ PLAN B sin gimnasio: la misma lista con mancuernas o peso corporal lastrado.",
         "→ bici o caminar 5 min + estiramiento 5 min + proteína en 30 min"]),
 'FB': (f"FUERZA B — Pliometría + Core (35 min) · {GYM}",
        [f"Sesión guiada en {GYM}. Hoy toca PLIOMETRÍA: salto y rebote, calidad de gesto. "
         "Si se degrada la técnica se corta la serie — no se completa por completarla.",
         "Salto al cajón 4 x 5 (40-50 cm)",
         "Salto con contramovimiento 3 x 6",
         "Bounding / multisaltos 4 x 20 m",
         "Peso muerto a 1 pierna 3 x 8 por pierna",
         "Puente de glúteo a 1 pierna 3 x 12 · Pallof press 3 x 10 por lado",
         "Plancha lateral 3 x 30 s por lado",
         "→ PLAN B sin gimnasio: todo esto sale en un parque, sin material.",
         "→ bici o caminar 5 min + estiramiento 5 min + proteína en 30 min"]),
  # FUERZA C — anadida el 30-nov-2026 a peticion suya: "si hay dias que quiero subir como
 # fuerza, un poquito para marcarme, para ponerme un poquito mas grande y tambien tener
 # potencia". Es la UNICA sesion del bloque que busca tamano, y por eso es solo tren
 # superior y tronco.
 #
 # El razonamiento: masa en las piernas se carga 5 km el dia de la carrera y no compra
 # economia; masa en espalda, pecho y hombro casi no cuesta y sostiene la postura cuando
 # llega el cansancio. Ademas "marcarse" es sobre todo composicion corporal, no hipertrofia:
 # a su volumen de carrera la definicion sale del lado de la grasa, no del musculo. Asi que
 # lo que quiere marcar se entrena aqui y no toca nada de lo que decide el 5K.
 #
 # Va en LUNES por la tarde, y eso contradice en apariencia la regla de "nunca lunes,
 # miercoles ni viernes" escrita arriba. No la contradice: esa regla existe porque la fuerza
 # de PIERNA cerca de un dia de calidad se la come. Esta sesion no toca las piernas, asi que
 # el martes amanece intacto. En casa, ademas, no depende del gimnasio.
 'FC': ("FUERZA C — Tren superior e hipertrofia (40 min) · en casa",
        ["Bandas y mini gym. Guia cronometrada y con voz: https://claude.ai/artifact/UmLDz8h6ZEegjWpuaj3XKW",
         "Es la unica sesion que busca TAMANO, y por eso es solo tren superior: nada aqui "
         "compromete el martes ni el jueves.",
         "Remo con banda 4 x 10-12",
         "Press de pecho 3 x 10-12 · Press militar de pie 3 x 8-10",
         "Flexiones con pies elevados 3 series dejando 2 en el tanque",
         "Face pull con banda 3 x 15 — el que te endereza, no lo saltes",
         "Curl de biceps 3 x 12 · Triceps sobre la cabeza 3 x 12",
         "Hollow hold 3 x 30 s",
         "→ 8-12 repeticiones y parar a 1-2 de fallar. Si llegas a 12 limpias, sube la carga.",
         "→ proteina en los 45 min siguientes"]),
 'MOV': (f"Movilidad 15 min · opcional en {GYM}",
         ["Solo movilidad y estiramiento. Cero carga.",
          f"Es el tercer día de {GYM} si lo quieres usar, pero sin tocar peso: "
          "el viernes existe para que el sábado haya fondo."]),
}


def doble(km, nota=''):
    return (f"DOBLE — Trote regenerativo {km} km",
            [f"Ritmo {RZ('Z1')}, FC por debajo de {techo('Z1')}",
             "Es volumen aeróbico barato: su único trabajo es sumar km sin fatiga.",
             nota or "Si te cuesta arrancar, camina 5 min primero. Si sigue costando, sáltalo sin culpa."])


def doble_umbral_pm(detalle, senal, km):
    return (f"2ª SESIÓN DE UMBRAL — {detalle}",
            [f"Volumen total {km} km con calentamiento y vuelta a la calma incluidos",
             f"FC techo {techo('Z5')}. Si la pasas, acortas la rep — no la aguantes.",
             f"Control sin lactómetro: {senal}",
             "⚑ Esta sesión existe porque el estímulo de umbral se acumula mejor partido en dos que junto en una."])


# ---------------------------------------------------------------- tipos de día
TIPO = {
 'rec':   ('C1', 'VC1'), 'base':  ('C1', 'VC1'), 'fondo': ('C3', 'VC3'),
 'cal':   ('C2', 'VC2'), 'cuesta': ('C4', 'VC4'), 'test':  ('C5', 'VC2'),
 'tt':    ('C2', 'VC2'), 'maxi':  ('C4', 'VC4'), 'carrera': ('C6', 'VC6'),
 'off':   (None, None), 'reentrada': ('C1', 'VC1'),
}

F = {
 0: "Fase 0: Reset",
 1: "Fase 1: Recalibración y base",
 2: "Fase 2: Re-entrada y reconstrucción",
 3: "Fase 3: Umbral — el motor",
 4: "Fase 4: Umbral + VO2 · pico de volumen",
 5: "Fase 5: Específico 5K",
 6: "Fase 6: Taper y carrera",
 # El bloque de marzo (replanificado el 17-nov-2026) usa claves con nombre y no numeros:
 # sus fases se repiten dentro del mismo calendario —hay dos re-entradas y dos fases de
 # umbral en el plan— y volver a numerarlas dejaria el visor ilegible.
 'R':  "Bloque marzo · Re-entrada tras el parón",
 'RC': "Bloque marzo · Reconstrucción y recalibración",
 'U':  "Bloque marzo · Umbral, el motor",
 'V':  "Bloque marzo · Umbral + VO2 · pico de volumen",
 'E':  "Bloque marzo · Específico 5K",
 'T':  "Bloque marzo · Taper y carrera",
}

# ---------------------------------------------------------------- protocolos largos
P_TESTA = [
    "30 minutos al máximo esfuerzo SOSTENIBLE. No es un 10K ni un 5K: es lo máximo que aguantas 30 min exactos.",
    "Auto-lap cada 5 min, para poder aislar después los últimos 20.",
    "Los primeros 10 min NO pueden ser los más rápidos. Sal a un ritmo que creas sostenible; aprieta solo en los últimos 5.",
    "Banda de pecho, no muñeca: en 30 min a tope el sensor óptico se descuelga.",
    "LT2 (= LTHR) = FC MEDIA DE LOS ÚLTIMOS 20 MINUTOS. No la de los 30: los primeros 10 la ensucian mientras la FC sube.",
    "Ritmo de umbral = el ritmo medio de esos mismos 20 min. Debe coincidir con lo que la regresión predice para esa FC.",
    "Un 10K de competencia sirve igual: su FC media es LTHR ±2 lpm. Si corres uno, úsalo y ahórrate el test.",
    "Cargar: python3 zonas.py --lt2 <FC> --fecha <hoy> --metodo 'CR 30 min'   y luego gen_plan_v4.py",
]
P_TESTB = [
    f"10 min progresivos hasta la FC objetivo. Esos 10 min NO cuentan para el cálculo.",
    f"60 min continuos CLAVADO a una FC fija. Primer intento: {A['lt2'] - 18} lpm (LT2 − 18).",
    "Auto-lap cada 15 min. Se corre por FC, no por ritmo: que el ritmo baje solo es exactamente lo que se mide.",
    "Partir los 60 min en dos mitades de 30 y calcular: razón = velocidad media / FC media de cada mitad.",
    "Deriva % = (razón_1 − razón_2) / razón_1 × 100.",
    "Menos del 5 % → estás en o por debajo de LT1: sube 3 lpm y repite. Más del 5 % → estás por encima: baja 3-4 lpm.",
    "LT1 = la FC más alta que todavía deja la deriva por debajo del 5 %.",
    "Cálculo automático: python3 zonas.py --deriva <ritmo1> <fc1> <ritmo2> <fc2>",
    "Prueba del habla en la misma sesión: LT1 es lo más rápido donde aún dices una frase entera cómoda.",
]
P_TESTC = [
    "Cuesta de 3-5% de pendiente. 3 x 2 min: la 1ª al 80%, la 2ª al 90%, la 3ª a todo.",
    "2 min de bajada trotando entre repeticiones.",
    "Los últimos 30 s de la tercera: máximo absoluto, sin reservar nada.",
    "Tomar el valor más alto de los 5 s finales, NO el promedio de la repetición.",
    "Cargar: python3 zonas.py --fcmax <FC> --fecha <hoy> --metodo 'test C cuestas'",
]
P_TESTD = [
    "3000 m a tope en pista. Parciales cada 400 m.",
    "Salir al ritmo que creas sostenible, no al que quieras: los primeros 400 m deciden el test.",
    "Anotar tiempo total, parciales, FC media, FC máxima y cadencia.",
    "Predicción de 5K a la misma altitud: T5K ≈ T3000 × 1.75.",
    "Es el marcador honesto del bloque: un test a tope no se puede sobre-ejecutar.",
]
P_TESTE = [
    "Par de contrarrelojes con 48 h de separación: hoy 1200 m a tope, el sábado 3600 m a tope.",
    "CS = (3600 - 1200) / (t3600 - t1200)  en m/s.     D' = 1200 - CS × t1200  en metros.",
    "5K predicho = (5000 - D') / CS.",
    "Sin lactómetro, CS es el segundo pilar: debe coincidir con el ritmo de umbral del Test A dentro de 2-3 s/km.",
    "Comprobación extra: dos días después, 20 min clavado al ritmo de CS. La FC en la que te estabilices ES tu LT2.",
]
P_TESTF = [
    "3 x 30 m volantes con 20 m de aceleración previa. 3 min COMPLETOS entre intentos.",
    "Cronometrar solo los 30 m centrales. Anotar el mejor.",
    "Velocidad máxima = 30 / mejor tiempo (m/s).  Reserva anaeróbica = Vmax - velocidad a VO2max.",
    "Se mide una vez por bloque para confirmar lo que ya sabemos: la velocidad sobra. No para entrenarla más.",
]
PROTO = {'A': P_TESTA, 'B': P_TESTB, 'C': P_TESTC, 'D': P_TESTD, 'E': P_TESTE, 'F': P_TESTF}




# ---------------------------------------------------------------- colocacion de la fuerza
# Los dias duros se hacen duros y los faciles se dejan en paz. La fuerza maxima pide 48 h
# antes de una sesion de calidad (Ronnestad): ponerla el miercoles dejaba 20 h hasta el
# jueves. Va DESPUES de la calidad del jueves, con el viernes regenerativo absorbiendola.
# La pliometria se junta con las cuestas del domingo, que ya es el dia neuromuscular.
# Frontera de REGLAS, no de bloque: desde este lunes rigen colocar_fuerza (jueves+domingo)
# y compensar=False. La marca el replan del 24-oct-2026 y el del 17-nov-2026 la hereda —
# moverla reescribiría las semanas del 26-oct al 15-nov, que ya pasaron.
REPLAN = '2026-10-26'


def colocar_fuerza_b1(spec):
    """Regla del bloque 1, CONGELADA.

    Las semanas ya corridas no se reescriben: analiza.py cruza plan contra ejecutado por
    fecha, y mover la pesa de un jueves de octubre convertiria el informe en una version
    retocada de lo que de verdad paso. Esta funcion existe solo para eso.
    """
    for d in spec:
        if d['pm'] in ('FA', 'FB'):
            d['pm'] = None
    jue, dom, mar = spec[3], spec[6], spec[1]
    if jue['t'] == 'cal':                       # calidad, no test a tope
        jue['pm'] = 'FA'
    elif mar['t'] == 'cal' and not (mar['pm'] or '').startswith('DU'):
        mar['pm'] = 'FA'                        # respaldo si el jueves es test
    if dom['t'] == 'cuesta':
        dom['pm'] = 'FB'
    elif mar['t'] == 'cal' and not (mar['pm'] or '').startswith('DU') and mar['pm'] != 'FA':
        mar['pm'] = 'FB'
    return spec


def colocar_fuerza(spec):
    """El gimnasio esta reservado JUEVES y DOMINGO: la fuerza vive ahi, no donde cuadre.

    La maxima pide 48 h antes de calidad (Ronnestad). El jueves por la tarde deja el
    viernes regenerativo absorbiendola y el fondo del sabado a 48 h, y da igual que el
    jueves sea calidad o rodaje facil: lo que importa es que no sea un test a tope,
    porque detras de un maximo no va nada. La pliometria se junta con las cuestas del
    domingo, que ya es el dia neuromuscular.

    Si la semana no admite las dos, se queda con una. Son 2 de los 20 dias del mes: el
    margen existe para recolocar, no para meter una tercera.
    """
    for d in spec:
        if d['pm'] in ('FA', 'FB', 'FC'):
            d['pm'] = None
    lun, jue, dom = spec[0], spec[3], spec[6]
    # FUERZA C va el lunes: es tren superior, no toca piernas y se hace en casa, asi que ni
    # depende del gimnasio ni le quita nada al martes. Es tambien la cuarta jornada doble de
    # la semana — ver la regla de las dobles en REGLAS.
    if not lun['pm'] and lun['t'] in ('rec', 'base'):
        lun['pm'] = 'FC'
    # El fondo se mudo al jueves (ver carga_al_centro) y el gimnasio solo esta reservado
    # jueves y domingo, asi que la maxima no se puede llevar a otro dia: o convive con el
    # fondo o no hay. Convive mientras el fondo sea corto; a partir de 13 km, un fondo por
    # la manana mas 45 min de maxima por la tarde es un dia que no va a salir completo, y
    # la semana se queda con una sola pesa — que es lo que ya decia el docstring.
    tope_fa = 13
    if not jue['pm'] and jue['t'] not in ('tt', 'test', 'maxi', 'off', 'carrera') \
            and not (jue['t'] == 'fondo' and km_txt(jue['v']) >= tope_fa):
        jue['pm'] = 'FA'
    if not dom['pm'] and dom['t'] in ('cuesta', 'rec', 'base'):
        dom['pm'] = 'FB'
    return spec


# ---------------------------------------------------------------- carga al centro de semana
# AJUSTE DEL 30-NOV-2026 (segundo). El dato de adherencia ya habia movido el fondo de la
# semana 10 al jueves; lo que faltaba era saber POR QUE no salian los sabados, y lo dijo
# el atleta: "ultimamente he estado un poco vago los dias viernes, he salido de fiesta".
#
# Eso cambia el diagnostico. El sabado no esta bloqueado por nada fijo: es la consecuencia
# del viernes. Un sabado al 30 % no se arregla pidiendole el sabado otra vez, se arregla
# no poniendo nada importante detras de su viernes. Pidio exactamente eso: "dar provecho
# entre semana y que los fines de semana sean un poco mas suaves".
#
# La semana queda con TRES sesiones clave en los tres dias que si ocurren:
#
#   Lun  rodaje facil                         (67 % de adherencia)
#   Mar  CALIDAD — umbral                     (67 %, el dia mas fiable lleva el umbral)
#   Mie  rodaje base + rectas                 (50 %)
#   Jue  FONDO, con final progresivo          (60 %, la sesion mas grande al centro)
#   Vie  ajustable, y de hecho el dia libre   (40 %)
#   Sab  rodaje corto, el prescindible        (30 %, disenado para poder faltar)
#   Dom  CUESTAS                              (40 %, y ofrecio Chapultepec)
#
# Por que se FUSIONA la segunda sesion de calidad en el fondo en vez de reubicarla: de la
# semana 13 en adelante el jueves ya llevaba umbral, asi que un intercambio simple
# jueves<->sabado habria mandado la calidad al dia del 30 % — el mismo error al reves. Con
# dos sesiones de umbral + fondo + cuestas la semana pide cuatro dias duros y el historico
# dice que salen dos, y ademas salen dos CUALQUIERA: prescribir tres y que salgan tres da
# mas estimulo que prescribir cuatro y sortear. El final progresivo del fondo es trabajo
# de umbral de verdad, sobre piernas ya cansadas, que es un estimulo mas especifico para
# un 5K que una segunda tanda de repeticiones.
CARGA_CENTRO = '2026-12-07'

NOTA_SAB = ("EL DIA PRESCINDIBLE, y esta aqui a proposito. Del 21-sep al 29-nov los sabados "
            "salieron 3 de 10 — el peor dia del plan — y el sabado cargaba 124 de los 528 km: "
            "88 km de agujero, mas que todas las sesiones de calidad perdidas juntas. Ya no. "
            "Si este dia no sale, la semana sigue completa y no se recupera nada. Pero si sale, "
            "son kilometros gratis en Z2.")

NOTA_FONDO_JUE = ("LA SESION DE LA SEMANA, y va en jueves porque es el dia que si ocurre. Plano y "
                  "por FC de principio a fin: el estimulo intenso de esta semana se corre el domingo "
                  "en cuesta, asi que aqui no hay final rapido. Su trabajo es el tiempo en pie.")

NOTA_FONDO_FUSION = ("LA SESION DE LA SEMANA, y va en jueves porque es el dia que si ocurre. Los ultimos "
                     "{z3} km entran en Z3 por FC: eso es el trabajo de umbral que antes era una segunda "
                     "sesion suelta, y hecho sobre piernas cansadas vale mas para un 5K que repetirlo "
                     "fresco. El ritmo es la consecuencia, no el objetivo.")

NOTA_DOM_VO2 = ("ESTA ES LA SESION DE VO2 DE LA SEMANA, y se corre en cuesta porque el jueves lo ocupa "
                "el fondo. No es un recorte: 8 minutos a esfuerzo de 5K cuesta arriba a 2,240 m son "
                "trabajo de VO2max de verdad, y mas especificos para un 5K que los mismos minutos en "
                "llano, porque la cuesta carga el gemelo y el gluteo al ritmo al que vas a competir. "
                "Esfuerzo de 5K, NO de 3K: si la octava no puede ser igual que la primera, saliste "
                "fuerte. Hoy no hay pesa: la cuesta ya es el trabajo pliometrico.")

NOTA_SAB_INTENSA = ("El jueves lleva el estimulo mas duro de la semana y eso no se mueve, asi que "
                    "el que cede es el fondo: en esta fase el rodaje largo es mantenimiento de base, "
                    "no lo que mueve el 5K. Kilometros faciles, y es el dia prescindible de la semana.")

NOTA_SAB_TEST = ("Semana de test, asi que esto NO es un fondo. El jueves fue maximo y un rodaje largo "
                 "48 h despues de una contrarreloj era mala sesion antes de mover nada: estaba en sabado "
                 "por costumbre, no por diseno. Hoy son kilometros faciles, y si no salen no se recuperan.")


def _renombra_dias(spec, saltar=()):
    """Intercambia 'jueves' y 'sabado' en las notas de la semana.

    Toda referencia a "la sesion del jueves" sigue siendo verdadera si se renombra el dia,
    porque el contenido es lo que se movio: 42 notas de las semanas 11 a 25 nombran un dia
    concreto, y reordenar sin tocarlas las convertiria en mentira. Solo se llama cuando de
    verdad hubo intercambio entre jueves y sabado.
    """
    T = {'jueves': 'sábado', 'sábado': 'jueves', 'Jueves': 'Sábado', 'Sábado': 'Jueves',
         'JUEVES': 'SÁBADO', 'SÁBADO': 'JUEVES'}
    for i, d in enumerate(spec):
        if i in saltar or not d.get('n'):
            continue
        d['n'] = re.sub('|'.join(T), lambda m: T[m.group(0)], d['n'])
    return spec


def _encoge_sabado(spec, factor, nota):
    """El sabado baja a rodaje y parte de sus km se van al miercoles, que ocurre el 50% de
    las veces contra el 30% del sabado. Techo de 12 km en el miercoles: por encima deja de
    ser dia facil y se convierte en un segundo fondo."""
    km_f = km_txt(spec[5]['v'])
    corto = max(7, round(km_f * factor))
    spec[5] = base(corto, 4, None, nota)
    sobra, mie = km_f - corto, spec[2]
    if sobra > 0 and mie['t'] == 'base':
        spec[2] = dict(mie, v=set_km(mie['v'], min(12, km_txt(mie['v']) + min(sobra, 2))))
    return spec


def carga_al_centro(spec):
    """Mueve la sesion grande al jueves y deja el fin de semana blando.

    Ver el bloque de arriba para el dato. Las cuatro ramas, en orden:

    1. Un TEST en sabado se va al jueves si el jueves esta libre. Un test que no se corre no
       cuesta una sesion, cuesta el bloque de datos que cuelga de el.
    2. Semana de test: el test es la sesion de la semana y no hay segunda. El fondo del
       sabado baja a rodaje — un largo 48 h despues de una contrarreloj era mala sesion
       antes de mover nada, estaba ahi por costumbre.
    3. El jueves lleva Z5/Z6 (VO2, reps a Z5): el fondo se va al jueves y el estimulo
       intenso se corre EN CUESTA el domingo. No se borra y no se degrada a un final
       progresivo: unas repeticiones en cuesta a esfuerzo de 5K son trabajo de VO2 de
       verdad, y a 2,240 m sobre una cuesta son mas especificas para un 5K que unos 1000
       en llano. Ademas el domingo es el dia que el atleta ofrecio (Chapultepec), asi que
       el estimulo se muda al unico hueco del fin de semana que si ocurre. Lo que NO se
       toca asi es la simulacion de 5K ni el trabajo especifico: esos son el ensayo de la
       carrera y dependen del ritmo exacto en llano.
    4. El jueves lleva umbral (Z3/Z4): se FUSIONA en el fondo como final progresivo. Ahi si
       es el mismo estimulo, y hecho sobre piernas cansadas vale mas para un 5K.
    """
    jue, sab = spec[3], spec[5]

    # 1) un test no puede ser el dia prescindible
    if sab['t'] in ('test', 'tt', 'maxi') and jue['t'] in ('base', 'rec'):
        spec[3], spec[5] = sab, jue
        spec = _renombra_dias(spec)
        spec[5]['n'] = NOTA_SAB
        return spec

    if sab['t'] != 'fondo':
        return spec

    # 2) semana de test: no hay segunda sesion grande
    if jue['t'] in ('test', 'tt', 'maxi', 'carrera'):
        return _encoge_sabado(spec, 0.55, NOTA_SAB_TEST)

    if jue['t'] != 'cal':
        # jueves facil: intercambio directo
        spec[3], spec[5] = sab, jue
        spec = _renombra_dias(spec)
        spec[5]['n'] = ((spec[5]['n'] + ' ') if spec[5]['n'] else '') + NOTA_SAB
        return spec

    km_f = km_txt(sab['v'])
    zj = re.match(r'Z(\d)', jue.get('z') or '')
    intensa = bool(zj) and int(zj.group(1)) >= 5
    especifica = any(k in (jue['s'] or '').upper()
                     for k in ('SIMULACI', 'ESPECÍFICO', 'ESPECIFICO', 'AFILADO', 'ACTIVACI'))

    # 3b) lo especifico se queda en llano y en jueves; cede el fondo
    if intensa and especifica:
        return _encoge_sabado(spec, 0.65, NOTA_SAB_INTENSA)

    # 3) VO2 / Z5 -> el domingo, en cuesta; el fondo al jueves entero, en Z2 puro
    if intensa:
        spec[3] = fondo(km_f, 0, NOTA_FONDO_JUE)
        spec[5] = base(min(9, max(6, round(km_txt(jue['v']) * 0.55))), 4, None, NOTA_SAB)
        spec[6] = D('cuesta', 'CUESTAS de VO2 — Chapultepec', '8 km total',
                    '8 x 60 s cuesta a esfuerzo de 5K', Z('N'), 'MOV',
                    NOTA_DOM_VO2, DESC_CUESTA_60)
        return _renombra_dias(spec, saltar=(3, 5, 6))

    # 4) umbral -> final progresivo del fondo
    z3 = 3 if km_f < 16 else 4
    spec[3] = fondo(km_f, z3, NOTA_FONDO_FUSION.format(z3=z3))
    spec[5] = base(min(8, max(5, round(km_txt(jue['v']) * 0.6))), 4, None, NOTA_SAB)
    return _renombra_dias(spec, saltar=(3, 5))


# ---------------------------------------------------------------- semana de 7 dias
# El atleta entrena 7 dias cuando la semana le sale completa (W34, W36 y W38 de agosto-
# septiembre: 7/7). Imponer un descanso no salia de sus datos. El descanso pasa a ser
# regenerativo, y el volumen NO sube: se reparte, que es lo que baja la carga por sesion.
NOTA_VIE = ("DÍA AJUSTABLE. Regenerativo de verdad: FC por debajo de {techo}, y si dudas si vas "
            "demasiado suave, vas bien. Se puede cambiar por 40 min de bici o elíptica sin impacto. "
            "Y es el único día del plan que se puede convertir en descanso total sin recuperarlo: "
            "si el jueves salió mal, si dormiste mal o si algo molesta, hoy no corres y no pasa nada.")


# ---------------------------------------------------------------- descanso neuromuscular
# Decidido con el dato del 30-nov-2026, no por convención, y decidido AQUÍ para que no lo
# decida él a mitad de sesión.
#
# Las rectas se venían corriendo con 47-57 s de TROTE entre repeticiones y la FC se quedaba
# en 148-166 —por encima de LT1 (153), en un día con techo 152—, así que cada recta
# arrancaba ya cargada. El precio está medido: los cinco días con rectas del histórico
# puntuaron efecto anaeróbico 1.5, 1.8, 2.1 y 2.5 en sesiones que eran Z1/Z2, mientras
# 19 de los 20 días fáciles SIN rectas puntuaron 0.0. Y hay dosis-respuesta: a más FC en el
# descanso (148 → 157 → 165 → 166), más efecto anaeróbico (1.8 → 1.5 → 2.5 → 2.1). La recta
# es gesto y no debe costar nada, así que el descanso sube a 90 s CAMINANDO con techo de Z1
# — la única recuperación del histórico en la que la FC sí bajó fue la del Test F del 11-oct:
# 71 s andando y FC 126.
#
# Para las cuestas de 20 s, 2 min: bajar andando ocupa 70-90 s y deja 30-50 s de pie. El
# criterio no es el reloj, es la REGLA del bloque —si la última repetición no puede ser la
# más rápida, la sesión estuvo mal dosificada— y con 20 s de esfuerzo eso pide recuperación
# completa de fosfocreatina.
#
# Van como PASO CRONOMETRADO y no a golpe de botón por dos razones: lo que decide el reloj
# no se negocia cansado, y cada repetición queda en su propia vuelta — pulsar vuelta a mano
# es justo lo que fundió las 6 rectas del 24-nov dentro del bloque continuo y dejó la sesión
# sin parciales que comprobar.
DESC_RECTAS = f'90 s CAMINANDO entre rectas · FC por debajo de {techo("Z1")} antes de la siguiente'
DESC_CUESTA_20 = (f'2 min CAMINANDO · bajar la cuesta andando y esperar abajo a que el reloj '
                  f'cierre el paso · FC por debajo de {techo("Z1")}')
DESC_CUESTA_60 = (f'3 min CAMINANDO · bajar andando y esperar abajo a que el reloj cierre el '
                  f'paso · FC por debajo de {techo("Z1")}')


def km_txt(v):
    m = re.search(r'([\d.]+)\s*km', v or '')
    return float(m.group(1)) if m else 0.0


def set_km(v, nuevo):
    return re.sub(r'[\d.]+(\s*km)', lambda m: f'{nuevo:g}{m.group(1)}', v, count=1)


def a_siete_dias(spec, compensar=True):
    """Convierte los descansos en regenerativos y devuelve el volumen a los dias faciles."""
    objetivo = sum(km_txt(d['v']) for d in spec)
    for d in spec:
        if d['t'] != 'off' or 'DESCANSO' not in d['s']:
            continue
        km = min(8, max(4, round(objetivo * 0.09)))
        d.update(t='rec', s='Regenerativo — día ajustable', v=f'{km} km',
                 r=RZ('Z1'), z=Z('Z1'), pm='MOV',
                 n=NOTA_VIE.format(techo=techo('Z1')))
    if not compensar:
        return spec
    # Devolver parte de los km anadidos, y solo desde los regenerativos: el rodaje base
    # lleva rectas y el fondo es estimulo, recortarlos deforma la semana. Con suelo de 5 km,
    # asi que si no alcanza, la semana sube un poco — que es lo correcto al anadir un dia.
    exceso = sum(km_txt(d['v']) for d in spec) - objetivo
    donantes = sorted((d for d in spec if d['t'] == 'rec' and 'ajustable' not in d['s']),
                      key=lambda d: -km_txt(d['v']))
    i = 0
    while exceso > 0 and donantes and any(km_txt(d['v']) > 5 for d in donantes):
        d = donantes[i % len(donantes)]
        if km_txt(d['v']) > 5:
            d['v'] = set_km(d['v'], km_txt(d['v']) - 1)
            exceso -= 1
        i += 1
    return spec


# ---------------------------------------------------------------- dia
def D(t, s, v, r, z, pm=None, n='', desc='', proto=None, princ=None):
    return dict(t=t, s=s, v=v, r=r, z=z, pm=pm, n=n, desc=desc, proto=proto, princ=princ or [])


OFF = D('off', 'DESCANSO TOTAL', '0 km', '—', '—', 'MOV',
        'Descanso real. El bloque anterior se rompió por semanas perdidas, no por sesiones blandas.')

# Dia del paron que ya pasó. NO lleva 'DESCANSO' en el nombre a propósito: a_siete_dias
# convierte en regenerativo todo descanso que lo lleve, y estos días no son un día libre
# del plan, son días que el plan nuevo ya encontró gastados. Se dejan escritos para que
# analiza.py no los cuente como sesiones omitidas del bloque que empieza después.
PARON = D('off', 'Parón — vacaciones', '0 km', '—', '—', None,
          'Día ya pasado cuando se replanificó el bloque: parte del parón de 21 días '
          '(28-oct → 17-nov). No era una sesión del plan nuevo y no cuenta como omitida.')


def rec(km, n=''):
    return D('rec', 'Recuperación', f'{km} km', RZ('Z1'), Z('Z1'), None,
             n or f"Regenerativo estricto. FC techo {techo('Z1')}: si la pasas, caminas. Nada de 'me sentí bien'.")


def base(km, rectas=0, pm=None, n=''):
    s = 'Rodaje base' + (f' + {rectas} rectas' if rectas else '')
    extra = (f" Terminar con {rectas} rectas de 100 m en progresión y 90 s CAMINANDO entre "
             f"ellas: el paso lo cierra el reloj, no tú." if rectas else '')
    return D('base', s, f'{km} km', RZ('Z2'), Z('Z2'), pm,
             n or f"El grueso del volumen vive aquí. FC techo {techo('Z2')}.{extra}",
             DESC_RECTAS if rectas else '')


def fondo(km, z3=0, n=''):
    r = f"{RZ('Z2')}" + (f" + últimos {z3} km en {RZ('Z3')}" if z3 else '')
    z = Z('Z2') + (f" → {Z('Z3', False)}" if z3 else '')
    return D('fondo', 'FONDO' + (' + final progresivo' if z3 else ''), f'{km} km', r, z, None,
             n or (f"Los últimos {z3} km entran en Z3 por FC, no por ritmo: el ritmo es la consecuencia."
                   if z3 else "Fondo plano, sin final rápido. Su trabajo es el tiempo en pie, no la intensidad."))


def continuo(minutos, km_aprox, s='RE-ENTRADA — rodaje por tiempo', zc='Z1', n='', pm=None):
    """Rodaje prescrito por TIEMPO, no por distancia.

    Al volver de un paron la FC va 3-6 lpm alta para el mismo ritmo: el volumen
    plasmatico cae ~5% en una semana sin correr y tarda otra en volver. Un objetivo
    en kilometros empuja a forzar el ritmo para cerrarlo; con los minutos contando y
    la FC como techo, el kilometraje es la consecuencia — que es la regla del bloque.
    El km aproximado se conserva en el volumen para que analiza.py siga sumando."""
    return D('reentrada', s, f'{km_aprox} km aprox ({minutos} min)',
             f"{minutos} min continuos a {RZ(zc)}", Z(zc), pm, n)


# ---------------------------------------------------------------- semanas
S = []
def W(lunes, etiqueta, fase, dias):
    S.append((lunes, etiqueta, fase, dias))

# ---- S0 · reset -------------------------------------------------------------
W('2026-09-21', 'Semana 0 · RESET post-carrera', F[0], [
  rec(7, "Ya corrido: 6.6 km a 5:19 con FC 137. Exactamente lo que tocaba."),
  base(8, 0, 'MOV', "Suave. Después de un 5K a tope la reparación muscular tarda 7-10 días, no 3."),
  OFF,
  base(7, 4, None, "4 rectas solo para despertar el gesto. Nada de intensidad todavía."),
  OFF,
  fondo(12, 0, "Fondo corto y plano. Esta semana no existe la palabra 'ritmo'."),
  D('off', 'DESCANSO o caminata', '0 km', '—', '—', 'MOV',
    "Último día antes de empezar el proyecto. Comprueba la banda de pecho (cargada y emparejada) y deja la pista apalabrada para el jueves 1: el Test A define las zonas de los próximos cuatro meses.")])

# ---- Fase 1 · recalibración -------------------------------------------------
W('2026-09-28', 'Semana 1 · LOS TESTS', F[1], [
  rec(6),
  base(8, 6, 'FA', "Vuelve la fuerza. Pesado: 4x5 al 80-85%. La fuerza máxima no te hace lento, te hace económico."),
  rec(6, "Muy suave: el jueves es el test que define las zonas de los próximos 4 meses."),
  D('test', 'TEST A — Contrarreloj de 30 min', '13 km total', 'Máximo esfuerzo sostenible 30 min',
    'define LT2 = FC media de los últimos 20 min', None,
    "EL DÍA MÁS IMPORTANTE DEL BLOQUE. Sin este número, todo lo demás es adivinar. "
    "El LTHR=186 del bloque pasado equivalía a ritmo de 3K: por eso ninguna sesión de umbral fue de umbral. "
    "Auto-lap cada 5 min y banda de pecho, obligatorio.",
    None, 'A'),
  OFF,
  fondo(13, 0, "Por FC, no por ritmo. Hoy todavía con las zonas viejas: techo 150 y punto."),
  D('maxi', 'TEST C — FCmax real', '7 km total', '3 x 2 min en cuesta: 80% · 90% · todo',
    'FCmax (hoy solo hay 194 observada)', None,
    "Hoy 194 es la máxima VISTA, no la máxima real. Define el techo de Z6.", '2 min bajando trotando.', 'C')])

W('2026-10-05', 'Semana 2 · Primer sub-umbral real', F[1], [
  rec(6),
  D('cal', 'SUB-UMBRAL — introducción', '11 km total', f"5 x 5 min a {RZ('Z4')}", Z('Z4'), 'FA',
    "La primera sesión de umbral de verdad de tu historia registrada. Se corre por FC, con techo "
    f"{techo('Z4')}. Si el ritmo sale más rápido, MEJOR — pero la FC no se negocia.",
    '1 min de trote entre repeticiones.'),
  base(9, 6),
  D('cal', 'TEMPO CONTINUO', '11 km total', f"20 min continuos a {RZ('Z3')}", Z('Z3'), 'FB',
    "Continuo, sin cortes. Aquí es donde el bloque pasado tenía un agujero: en 6 semanas no hubo "
    "ni un solo esfuerzo continuo entre 4:34 y 3:33 por km."),
  OFF,
  fondo(15, 3),
  D('maxi', 'TEST F — Velocidad máxima + cuestas cortas', '6 km total', '3 x 30 m volantes + 6 x 12 s cuesta',
    Z('N'), None, "Se mide una vez y no se vuelve a tocar: confirma que la velocidad te sobra.",
    'Recuperación COMPLETA: 3 min entre volantes, caminar la bajada.', 'F')])

W('2026-10-12', 'Semana 3 · Validación del umbral', F[1], [
  rec(7),
  D('cal', 'SUB-UMBRAL', '12 km total', f"6 x 6 min a {RZ('Z4')}", Z('Z4'), 'FA',
    f"36 min acumulados en Z4. El control es la FC: debe estabilizarse dentro de la zona en los "
    f"primeros 90 s de cada rep. Si entre la rep 2 y la 6 sube más de 3 lpm al mismo ritmo, "
    f"la sesión salió demasiado fuerte y la siguiente se recorta.", '1 min de trote.'),
  base(10, 6),
  D('cal', 'UMBRAL CONTINUO', '13 km total', f"2 x 12 min a {RZ('Z4')}", Z('Z4'), 'FB',
    "Bloques largos y continuos. El sábado es test, así que hoy se termina con margen.",
    '3 min de trote.'),
  OFF,
  D('test', 'TEST B — Deriva aeróbica', '17 km total',
    f"10 min progresivos + 60 min clavado a {A['lt2'] - 18} lpm", f"FC fija {A['lt2'] - 18}", None,
    "Este test ES el fondo de la semana: 60 min a FC constante. Lo que se mide no es el ritmo sino "
    "cuánto se cae solo al pasar los minutos. Auto-lap cada 15 min o no hay cómo calcularlo.", None, 'B'),
  rec(5, "Corto y suave. Mañana empieza la descarga.")])

W('2026-10-19', 'Semana 4 · DESCARGA + primer marcador', F[1], [
  rec(6, "Semana de descarga: volumen -16%. Aquí es donde se absorbe todo lo anterior."),
  D('cal', 'SUB-UMBRAL corto', '10 km total', f"4 x 6 min a {RZ('Z4')}", Z('Z4'), 'FB',
    "Solo 4 reps. Mantener el estímulo, no acumular fatiga: el jueves hay test.", '1 min de trote.'),
  base(8, 4),
  D('tt', 'TEST D — 3000 m contrarreloj', '10 km total', 'A tope, parciales cada 400 m',
    'máxima', None,
    "Primer marcador objetivo del bloque. Multiplica por 1.75 para tu 5K equivalente en CDMX. "
    "El 20 de septiembre corriste 17:47: eso son 10:10 en 3000 m. Cualquier cosa por debajo ya es progreso.",
    None, 'D'),
  OFF,
  continuo(45, 9,
    n="RE-ENTRADA. Ocho días sin correr: el último fue el viernes 16. Esto NO es el fondo "
      "de 14 km que decía aquí, porque ese fondo daba por hecha una semana de descarga que "
      "no se ejecutó. La sesión de hoy tiene un solo trabajo: volver a arrancar sin cobrar "
      f"nada. Techo {techo('Z1')} y el ritmo libre — va a salir 15-25 s/km más lento de lo "
      "normal y eso es plasma sanguíneo, no forma perdida. Si a los 20 min el cuerpo dice "
      "que no, se corta en 30 y sigue contando como sesión hecha."),
  continuo(35, 7, 'RE-ENTRADA — día 2',
    n="Misma regla: el reloj cuenta minutos y la FC pone el techo, el ritmo es lo que salga. "
      "Tres días fáciles seguidos antes de volver a tocar calidad el martes.")])

# ---- Fase 2 · re-entrada ----------------------------------------------------
# BLOQUE REPLANIFICADO EL 24-OCT-2026, desde cero, con el parón ya dentro del dato.
#
# Lo que se cambió y por qué, para que no haya que reconstruirlo de memoria:
#
# 1) FUERA EL DOBLE UMBRAL. Era el motor del plan anterior y pedía 8-9 sesiones por
#    semana. El histórico dice 5-6: 6 · 6 · 6 · 5 sesiones en las últimas cuatro semanas
#    con dato. Un plan con dobles se ejecuta como un plan sin dobles, y entonces la semana
#    no es ni una cosa ni la otra. El estímulo de umbral se acumula ALARGANDO la sesión
#    única: 24 min en Z4 en octubre, 45 min en diciembre, reps de 6 → 10 → 12 → 15 → 20 min.
#    Los códigos 'DU:' y 'DOB:' siguen vivos en resolver_pm por si el doble vuelve en el
#    bloque siguiente, pero ninguna semana de aquí los usa.
#
# 2) SE SUBE EL PISO, NO EL TECHO. El histórico es claro: las dos únicas semanas por
#    encima de 55 km (56.7 y 66.1) fueron seguidas de un desplome (-35% y -78%), y el único
#    par de semanas sostenidas de todo el registro es 49.4 → 51.0. Media 43.5 km, coeficiente
#    de variación del 30%. El problema no es que el pico sea bajo: es que la media se hunde
#    con cada desplome. Así que las descargas bajan INTENSIDAD, no volumen, y se quedan en
#    ~61-64 nominales (~50 reales, tu mejor semana sostenida); los lunes y miércoles fáciles
#    suben, y el fondo llega a 22 km. Pico nominal 78 (~62 reales), por debajo de tu máximo
#    de 66. La costumbre de volumen se construye con semanas parecidas entre sí, no con una
#    semana enorme. El volumen alto de verdad (80-100 km, base de maratón) va en el bloque
#    de febrero-mayo, sin una carrera tirando de él.
#
# 3) SEIS DÍAS, con el viernes de verdad ajustable. Es lo que se ejecuta.
#
# 4) LOS TESTS, en el orden en que sirven para algo:
#    B  07-nov  LT1 por deriva — el ancla más débil (hoy estimada; deja Z3 de 22 lpm)
#    C  15-nov  FCmax real — LT2/FCmax = 94.3% es imposible, y sin FCmax Z6 sale degenerada
#    A  19-nov  retest de 30 min → reubica LT2 y regenera el plan a 9 semanas de la carrera
#    D  10-dic  3000 m, marcador de mitad de bloque
#    A  31-dic  retest final → las zonas que gobiernan las tres semanas que deciden
#    D  14-ene  3000 m final → de aquí salen las bandas del 24-ene, no de una tabla
#    Test E (velocidad crítica) y Test F (velocidad máxima) salen del bloque: el propio
#    histórico dice que la velocidad no es el limitante y CS ya predijo 18:02 contra 17:47.
W('2026-10-26', 'Semana 5 · RE-ENTRADA', F[2], [
  rec(6, "Tercer día fácil seguido y es deliberado: hoy todavía no vuelve la calidad."),
  D('cal', 'SUB-UMBRAL corto — vuelve la calidad', '9 km total', f"4 x 6 min a {RZ('Z4')}",
    Z('Z4'), None,
    f"24 min en Z4: la sesión del 20-oct que no se corrió. Techo {techo('Z4')}, y si el ritmo no "
    "llega sin pasarlo, se cede el ritmo. Tras un parón la FC va 3-6 lpm alta para el mismo ritmo "
    "durante 3-5 sesiones — el techo manda y el ritmo vuelve solo.", '1 min de trote.'),
  base(8, 6),
  rec(6, "Jueves fácil A PROPÓSITO: en la primera semana de vuelta hay UNA sesión de calidad, "
         "no dos. La pesa sí vuelve hoy, que para eso el jueves está reservado."),
  OFF,
  fondo(12, 0, "Primer fondo tras el parón: plano y sin final progresivo. El final progresivo "
               "vuelve cuando estos 12 km salgan cómodos."),
  D('cuesta', 'CUESTAS cortas — neuromuscular', '5 km total', '6 x 20 s cuesta fuerte', Z('N'), None,
    "Seis, no diez. Es el estímulo que las piernas echan de menos después de una semana parada "
    "y es barato: 20 s no acumulan fatiga.", DESC_CUESTA_20)])

W('2026-11-02', 'Semana 6 · Reconstrucción + LT1', F[2], [
  rec(6, "Semanas 6 y 7 casi iguales a propósito: el parón dejó tu carga de las últimas 4 semanas en ~37 km, y subir aquí sería un salto de 1.45 sobre ella. Primero dos semanas parecidas; la subida empieza el 23-nov."),
  D('cal', 'SUB-UMBRAL', '10 km total', f"5 x 6 min a {RZ('Z4')}", Z('Z4'), None,
    "30 min en Z4. Una repetición más que la semana pasada: eso es toda la progresión que toca.",
    '1 min de trote.'),
  base(9, 6),
  base(9, 4, None, "Jueves fácil otra vez: el sábado hay test y un test de 70 min no se corre "
                   "sobre un jueves duro. FC techo 152 y rectas al final para no apagarse."),
  OFF,
  D('test', 'TEST B — Deriva aeróbica (el del 17-oct)', '15 km total',
    f"10 min progresivos + 60 min clavado a {A['lt2'] - 18} lpm", f"FC fija {A['lt2'] - 18}", None,
    "El test perdido el 17-oct, y se corre HOY y no en la re-entrada a propósito: la deriva mide "
    "cuánto cae el ritmo a FC fija, y eso depende del volumen plasmático — justo lo que vacía un "
    "parón de ocho días. Corrido la semana pasada habría dado deriva inflada y un LT1 falsamente "
    "bajo: el mismo tipo de error que costó el bloque anterior. Con dos semanas de vuelta ya mide "
    "lo que dice medir, y hace falta, porque LT1 sigue siendo estimación y deja Z3 de 22 lpm de "
    "ancho. Este test ES el fondo de la semana. Auto-lap cada 15 min o no hay cálculo.",
    None, 'B'),
  D('cuesta', 'CUESTAS cortas', '5 km total', '8 x 20 s cuesta fuerte', Z('N'), None,
    "Suaves: el test de deriva fueron 70 min clavados a una FC. Si las piernas pesan, 5 km Z1 y ya.",
    DESC_CUESTA_20)])

# ---- Fase 3 · umbral -------------------------------------------------------
W('2026-11-09', 'Semana 7 · Primera carga real + FCmax', F[3], [
  rec(6),
  D('cal', 'SUB-UMBRAL', '11 km total', f"6 x 6 min a {RZ('Z4')}", Z('Z4'), None,
    "36 min en Z4, y ya es la sesión de umbral más grande que has hecho en este bloque. El control "
    "es la deriva: si entre la rep 2 y la 6 la FC sube más de 3 lpm al mismo ritmo, salió fuerte y "
    "el jueves se recorta.", '1 min de trote.'),
  base(8, 6),
  D('cal', 'UMBRAL CONTINUO', '11 km total', f"2 x 15 min a {RZ('Z4')}", Z('Z4'), None,
    "Primera vez en bloques de 15. El objetivo es tiempo bajo tensión aeróbica, no velocidad: "
    "si el ritmo cae 3 s/km dentro del bloque pero la FC se queda en zona, el bloque es bueno.",
    '3 min de trote.'),
  OFF,
  fondo(13, 0),
  D('maxi', 'TEST C — FCmax real', '6 km total', '3 x 2 min en cuesta: 80% · 90% · todo',
    'FCmax (hoy solo hay 194 observada)', None,
    "194 es la máxima VISTA el 1-oct en los últimos 30 s de un esfuerzo de 30 min, que no es un "
    "protocolo de FCmax. Y chirría: LT2/FCmax = 94.3% cuando el rango normal es 85-90%. Si la "
    "FCmax real está 10-15 lpm más arriba, Z6 deja de salir degenerada (190-190) y el VO2 de "
    "diciembre se puede prescribir. Hoy se mide antes de que haga falta, no después. "
    "Valor = el más alto de los 5 s finales de la tercera, no el promedio.",
    '2 min bajando trotando.', 'C')])

# ---- BLOQUE DE MARZO · replanificado el 17-nov-2026 -------------------------
# PARON DE 21 DIAS (28-oct -> 17-nov, vacaciones) y carrera movida a marzo.
#
# Lo que dice el dato, para que no haya que reconstruirlo de memoria:
#
# 1) EL PARON FUERON 21 DIAS, NO OCHO. Ultima carrera: 27-oct, 10.5 km de sub-umbral a
#    5:09/km con FC 158. Nada entre el 28-oct y el 17-nov. Tres semanas sin estimulo
#    cuestan ~6-7% de VO2max —casi todo central: volumen plasmatico y volumen sistolico—,
#    un 5-12% de volumen plasmatico ya en la primera semana y entre un 12% y un 25% de
#    las enzimas mitocondriales. Lo que NO se pierde en tres semanas: densidad capilar,
#    economia de carrera y el gesto. Se recupera en 3-4 semanas de carrera seguida, y la
#    cuenta es la que decide el bloque: Reforma del 24-ene dejaba 9 semanas, de las que
#    3 se iban en volver; marzo deja 18, de las que 14 son de construir.
#
# 2) LAS FC SIGUEN VALIENDO, LOS RITMOS NO. LT2 = 183 lpm se midio el 1-oct con banda de
#    pecho y sigue siendo el mejor dato que hay: el umbral como %FCmax es de lo mas
#    estable que tiene un corredor. Lo que se ha movido es el RITMO a esas pulsaciones:
#    a 183 lpm hoy no se va a 3:47, se va cerca de 4:00. De ahi tres decisiones:
#    (a) no se toca ninguna ancla; (b) NO se re-ajusta la regresion FC-ritmo con los
#    datos del 19-27 oct, que eran una re-entrada del paron anterior y por tanto FC
#    inflada para el ritmo —meterlos acuesta la recta justo donde se prescribe el
#    umbral—; (c) el plan se prescribe por FC, que es la regla del bloque, y el ritmo se
#    vuelve a medir el 10-dic. Un retest dentro de la re-entrada mide el paron, no al
#    atleta.
#
# 3) LA RE-ENTRADA VA POR TIEMPO Y EMPIEZA EL MIERCOLES 18. El lunes 16 y el martes 17 ya
#    pasaron y se dejan escritos como paron, para que el informe no los cuente como
#    sesiones omitidas del bloque nuevo. Los 19 dias omitidos del 28-oct al 15-nov se
#    quedan donde estan: el plan los pidio, no se corrieron, y borrarlos seria retocar el
#    historial.
#
# 4) 18 SEMANAS, Y EL VOLUMEN ES EL PROYECTO. El historico dice que el limitante no es el
#    pico (66.1 km) sino el piso: media 43.5 km con un coeficiente de variacion del 30%,
#    y las dos unicas semanas por encima de 55 seguidas de un desplome del 35% y del 78%.
#    Este bloque tiene el espacio que el de enero no tenia: 17 semanas entre 45 y 78
#    nominales (~36-62 reales), el pico una sola vez —el 8-feb— y las descargas bajando
#    INTENSIDAD, no volumen. Si sale, es el bloque mas sostenido del registro, y ahi esta
#    el sub-17: no en una semana enorme.
#
# 5) LOS TESTS, cada uno con un trabajo:
#    A  jue 10-dic  reubica LT2 tras la vuelta -> cargar y regenerar ESE MISMO DIA
#    B  sab 19-dic  deriva aerobica -> LT1 real (hoy estimado, deja Z3 de 22 lpm de ancho)
#    C  dom 03-ene  FCmax real, antes de que entre el VO2 (LT2/FCmax = 94.3% es imposible)
#    D  jue 14-ene  3000 m, marcador de mitad de bloque
#    A  jue 18-feb  retest final -> las zonas que gobiernan la fase especifica
#    D  jue 04-mar  3000 m final -> de aqui salen las bandas del 21-mar, no de una tabla
#    Reforma del 24-ene queda FUERA del plan: correrla a tres semanas de haber vuelto no
#    mide nada y cuesta una semana del bloque.

W('2026-11-16', 'Semana 8 · RE-ENTRADA tras 21 días', F['R'], [
  PARON, PARON,
  continuo(30, 5.5,
    n="Primer día después de 21 sin correr, y el objetivo son los 30 minutos, no los kilómetros. "
      f"Techo {techo('Z1')} y si hay que caminar para no pasarlo, se camina. Con el volumen plasmático "
      "caído ~10% la FC de siempre va a dar un ritmo 20-30 s/km más lento: eso no es forma perdida, "
      "es sangre que falta, y vuelve en dos semanas de correr."),
  continuo(35, 6.5,
    n="Cinco minutos más y nada más. Hoy no hay pesa: el gimnasio vuelve la semana que viene, cuando "
      "las piernas lleven cuatro días de impacto encima. Lo que se lesiona al volver es el tendón, no "
      "el corazón.", pm='MOV'),
  OFF,
  continuo(40, 7.5,
    n="El rodaje largo de la semana y sigue siendo Z1 puro, sin final progresivo. Si a los 30 min la FC "
      "se escapa del techo sin motivo, se corta ahí y se anota: es el dato más útil de la semana."),
  D('cuesta', 'CUESTAS cortas — despertar el gesto', '5 km total', '6 x 20 s cuesta fuerte', Z('N'), 'MOV',
    "Seis de 20 s, y son baratas: en cuesta no hay impacto excéntrico y 20 s no acumulan fatiga. Es lo "
    "único con intensidad de toda la semana y existe porque tres semanas quietas apagan el gesto antes "
    "que el motor. Hoy tampoco hay pliometría: es lo de más riesgo a cuatro días de volver.",
    DESC_CUESTA_20)])

W('2026-11-23', 'Semana 9 · Re-entrada 2 · vuelve la pesa', F['R'], [
  rec(5, "Segunda semana de vuelta: siete días seguidos de carrera fácil antes de la primera sesión de "
         "calidad, que llega el 1-dic. No es conservador, es la cuenta: las enzimas mitocondriales "
         "vuelven en 2-3 semanas y el umbral sin ellas solo acumula fatiga."),
  base(7, 6, None, "Primer rodaje en Z2 desde el 27-oct. Seis rectas al final, que son gesto y no carga."),
  rec(5),
  base(8, 4, None, "Vuelve la pesa, y vuelve LIGERA: la primera sesión después de tres semanas se hace al "
                   "60-70% de lo que movías, con el movimiento perfecto. El jueves está reservado para esto."),
  OFF,
  fondo(11, 0, "Primer fondo tras el parón: plano, por FC y sin final progresivo. El final progresivo vuelve "
               "cuando estos 11 km salgan cómodos, no antes."),
  D('cuesta', 'CUESTAS cortas', '5 km total', '8 x 20 s cuesta fuerte', Z('N'), 'MOV',
    "Ocho. Sigue sin haber pliometría: eso entra la semana que viene, con dos semanas de impacto ya "
    "acumuladas.", DESC_CUESTA_20)])

# AJUSTE DEL 30-NOV-2026, con la semana 9 ya ejecutada (4/7 sesiones, 28.96 km).
# Tres cosas que dice el dato y que esta semana obedece:
#
# (a) EL MOTOR VOLVIÓ. A FC emparejada, el rodaje del 24-nov salió a 5:21/km ajustado por
#     desnivel con FC 147 y 268 W; el del 14-oct, 5:16 con FC 148 y 272 W. Cinco segundos
#     por km y 4 W de diferencia después de 21 días parado. En Z1, 5:38 con FC 139 contra
#     5:34 con FC 138 el 12-oct. La re-entrada de octubre, a la misma FC, iba a 5:58-6:10:
#     esta va 30-35 s/km mejor. No hay nada que reconstruir en el motor aeróbico.
#
# (b) EL SÁBADO NO EXISTE. Del 21-sep al 29-nov el plan pidió 68 sesiones y se corrieron
#     34. Por día: martes 67%, lunes 67%, jueves 60%, miércoles 50%, viernes 40%, domingo
#     40% y SÁBADO 30%. El sábado es además el día con más kilómetros del plan (124 de los
#     528) y se corrieron 36: el agujero de 88 km es el mayor del bloque, y el fondo se ha
#     perdido dos semanas seguidas. El fondo se muda al jueves, que va al 60%.
#
# (c) EL UMBRAL NUNCA SE CORRIÓ COMO ESTABA ESCRITO. Cuatro sesiones prescritas en Z4
#     (175-182) y cuatro con FC media 172-174: 5x5 min salió 9x2:53, 6x6 salió 10x2:30,
#     2x12 salió 6x3:34 y 4x6 salió 8x3:08. Reps de 2:30-3:10 no alcanzan FC estable, así
#     que la media se queda fuera de la zona por abajo mientras la FC máxima se va a
#     186-188, por encima de LT2, con recuperaciones de 52 s a FC 158. Prescribir Z4 por
#     quinta vez sería repetir el error: se prescribe Z3, que es donde cae solo, y el
#     umbral crece ALARGANDO la rep al mismo techo — 3 min, 6 min, 10 min.
W('2026-11-30', 'Semana 10 · Vuelve la calidad', F['RC'], [
  rec(6, "Regenerativo estricto, techo 140. El miércoles pasado los primeros 5 km salieron clavados a "
         "FC 137 y detrás siguieron 1.3 km más a 145-152: la sesión se acaba cuando se acaba el paso, no "
         "cuando se acaba el circuito. Ese kilómetro y medio de más no construye nada y se lo quita al "
         "martes. Los cuatro días que corriste la semana pasada fueron más largos que lo prescrito: el "
         "problema no es el volumen por sesión, son los días que faltan."),
  D('cal', 'TEMPO — reps de 3', '9 km total', f"8 x 3 min a {RZ('Z3')}", Z('Z3'), None,
    "ESTA SESIÓN CAMBIA DE ZONA, y el motivo está en tu propio dato. Las cuatro sesiones de umbral del "
    "bloque se prescribieron en Z4 (175-182) y las cuatro salieron con FC media 172-174, nunca dentro de "
    "la zona: el 6-oct pedía 5x5 min y corriste 9 reps de 2:53; el 13-oct pedía 6x6 y corriste 10 de "
    "2:30; el 27-oct pedía 4x6 y corriste 8 de 3:08. Una rep de 3 min no llega a FC estable —los "
    "primeros 90 s son la subida—, así que la media se queda baja mientras la FC máxima se va a 186-188, "
    f"por encima de LT2. Eso no es umbral: es Z3 con picos anaeróbicos. Hoy se prescribe Z3, techo "
    f"{techo('Z3')}, que es exactamente donde caes solo, y la recuperación sube a 90 s en vez de los 52 s "
    "que te tomabas (la FC bajaba solo a 158 y la rep siguiente arrancaba ya cargada). El ritmo va a "
    "salir 4:05-4:25 y está bien: a 183 lpm hoy no se va a 3:47. Llevas 34 días sin un solo esfuerzo por "
    "encima de Z2 — hoy no se trata de ir rápido, se trata de volver a tocar la zona. De aquí en "
    "adelante crece la REP, no la FC: 3 min hoy, 6 min el 8-dic, al mismo techo.",
    '90 s de trote suave.'),
  base(7, 6),
  fondo(11, 0, "EL FONDO SE MUDA AL JUEVES y es el cambio más importante de la semana. En el bloque los "
               "sábados pidieron 124 km —más que ningún otro día del plan— y se corrieron 36: 3 de 10 "
               "sesiones, y 1 de los últimos 6 sábados. El jueves va al 60% y es el día que sí aparece. "
               "No era un problema de disciplina: el plan tenía su sesión más grande en su peor día. "
               "Once km y no doce, porque es el primer fondo en 50 días —el último de 11+ km fue el "
               "10-oct—. Plano, por FC, sin final progresivo, y POR LA MAÑANA: el jueves pasado a las "
               "12:03 salió 25 s/km más lento que el martes a la misma FC, con cuatro paradas a caminar "
               "a FC 162. La pesa sigue por la tarde, 4-6 h después."),
  OFF,
  base(8, 4, None, "El sábado deja de sostener la semana: el fondo se fue al jueves. Ocho km en Z2 con 4 "
                   "rectas al final y 90 s CAMINANDO entre ellas, que los cierra el reloj. Si este día "
                   "no sale, la semana sigue estando completa — que es justo lo que no pasaba antes."),
  D('cuesta', 'CUESTAS cortas + pliometría', '5 km total', '8 x 20 s cuesta fuerte', Z('N'), None,
    "Tercera semana que se piden y van dos sin correrse: el 22-nov no hubo sesión y el 29-nov salieron "
    "5.6 km fáciles con FC máxima 165 y efecto anaeróbico 0, es decir, ninguna cuesta. Llevas 34 días "
    "sin un solo esfuerzo neuromuscular y es lo primero que se apaga de todo lo que entrena un 5K. Son "
    "8 x 20 s: menos de 3 minutos de trabajo, sin impacto excéntrico y sin fatiga que llegue al martes. "
    "Si el domingo no es tu día, córrelas el miércoles detrás del rodaje y dilo, que el plan se mueve. "
    "EL DESCANSO YA NO LO DECIDES TÚ: 2 min caminando por repetición, y el paso lo cierra el reloj. "
    "Bajas la cuesta andando —70-90 s— y esperas abajo lo que quede. Con 20 s de esfuerzo eso es "
    "recuperación completa, que es lo que hace falta para que la octava sea tan rápida como la primera. "
    "Hoy entra la pliometría: si algo tira en el tendón de Aquiles o en el sóleo, se cae la pliometría y "
    "se queda la cuesta.", DESC_CUESTA_20)])

W('2026-12-07', 'Semana 11 · Carga ligera + TEST A', F['RC'], [
  rec(6),
  D('cal', 'TEMPO — reps de 6', '10 km total', f"4 x 6 min a {RZ('Z3')}", Z('Z3'), None,
    f"24 min de trabajo, el mismo total que el martes pasado, con la rep al doble de larga y el mismo "
    f"techo de {techo('Z3')}. Así crece el umbral: alargando la repetición, no subiendo la FC. Aquí sí "
    "hay tiempo para que la FC se estabilice —a los 90 s debe estar plana— y por eso esta sesión es el "
    "ensayo del jueves. Si entre la rep 2 y la 4 sube más de 3 lpm al mismo ritmo, el test se corre con "
    "2 lpm de margen. Z4 vuelve cuando el retest reabra las zonas, no antes.",
    '2 min de trote.'),
  base(7, 4),
  D('test', 'TEST A — Contrarreloj de 30 min (reubica LT2)', '12 km total',
    'Máximo esfuerzo sostenible 30 min', 'define LT2 = FC media de los últimos 20 min', None,
    "EL DÍA QUE REABRE LAS ZONAS. La nota original decía '23 días de correr seguido' y eso ya no es "
    "cierto: entre el 17-nov y el 29-nov hubo 7 carreras en 13 días, no 13. CONDICIÓN PARA CORRERLO: "
    "al llegar aquí tienen que haber salido 5 de los 7 días de esta semana y 4 de los de la pasada. Si "
    "no, el test mide los días que faltaron y no al atleta: se mueve al jueves 17-dic y la semana 11 se "
    "repite. Si sí: mismo circuito y misma hora que el 1-oct o el dato no es comparable. Lo que debe "
    "haber cambiado NO es la FC —183 va a seguir siendo 183— es el RITMO a esa FC: el 1-oct fueron "
    "3:47/km. Si hoy sale 3:55-4:05, es exactamente lo previsto y el plan se recalcula solo. Auto-lap "
    "cada 5 min y banda de pecho, obligatorio. Cargar con zonas.py y regenerar HOY: las 14 semanas que "
    "quedan cuelgan de este número.",
    None, 'A'),
  OFF,
  fondo(12, 0, "Plano y por FC. Ayer fue a tope: si las piernas no están, 10 km y a casa."),
  D('cuesta', 'CUESTAS cortas', '5 km total', '6 x 20 s cuesta fuerte', Z('N'), None,
    "Cortas y suaves.", DESC_CUESTA_20)])

W('2026-12-14', 'Semana 12 · Reconstrucción + TEST B', F['RC'], [
  rec(6),
  D('cal', 'UMBRAL — reps de 6', '11 km total', f"6 x 6 min a {RZ('Z4')}", Z('Z4'), None,
    "36 min en Z4, ya con las zonas del retest. El control es la deriva: si entre la rep 2 y la 6 la FC "
    "sube más de 3 lpm al mismo ritmo, salió fuerte y el sábado se recorta.", '1 min de trote.'),
  base(9, 6),
  base(9, 4, None, "Fácil a propósito: el test de deriva son 70 min clavados a una FC y no se corre sobre "
                   "un día duro. Rectas al final para no apagarse."),
  OFF,
  D('test', 'TEST B — Deriva aeróbica (LT1 real)', '15 km total',
    f"10 min progresivos + 60 min clavado a {A['lt2'] - 18} lpm", f"FC fija {A['lt2'] - 18}", None,
    "El test que lleva dos bloques pendiente, y hoy sí se puede: la deriva depende del volumen plasmático, "
    "que es justo lo que vacía un parón, y hoy llevas cuatro semanas y media de vuelta. Corrido en "
    "noviembre habría dado deriva inflada y un LT1 falsamente bajo — el mismo error que costó el bloque "
    "anterior. Hace falta porque LT1 sigue siendo estimación y deja Z3 con 22 lpm de ancho. Este test ES "
    "el fondo de la semana. Auto-lap cada 15 min o no hay cálculo.",
    None, 'B'),
  D('cuesta', 'CUESTAS cortas', '5 km total', '8 x 20 s cuesta fuerte', Z('N'), None,
    "Suaves: el test de deriva fueron 70 min clavados a una FC. Si las piernas pesan, 5 km Z1 y ya.",
    DESC_CUESTA_20)])

W('2026-12-21', 'Semana 13 · Primera carga real', F['U'], [
  rec(7),
  D('cal', 'UMBRAL — reps largas', '12 km total', f"4 x 10 min a {RZ('Z4')}", Z('Z4'), None,
    "40 min en Z4 en bloques de 10. Aquí empieza la parte del bloque que de verdad mueve el 5K: de hoy en "
    "adelante el umbral crece ALARGANDO la repetición, no añadiendo repeticiones.", '2 min de trote.'),
  base(9, 6),
  D('cal', 'UMBRAL CONTINUO', '11 km total', f"3 x 12 min a {RZ('Z4')}", Z('Z4'), 'MOV',
    "36 min en tres bloques, segunda sesión de umbral de la semana. Si la del martes salió por encima del "
    "techo, esta se convierte en 2 x 12 y no pasa nada. Es 24 de diciembre: la SESIÓN se queda —se corre "
    "temprano y se acaba— pero la pesa no, porque el gimnasio estará cerrado. No se recupera: son 2 de "
    "los 20 días del mes y el margen existe justo para esto.", '2:30 de trote.'),
  OFF,
  fondo(15, 3),
  D('cuesta', 'CUESTAS largas', '6 km total', '6 x 60 s cuesta a esfuerzo de 5K', Z('N'), None,
    "Cuesta larga = fuerza específica sin impacto excéntrico. Bajar trotando suave.",
    DESC_CUESTA_60)])

W('2026-12-28', 'Semana 14 · DESCARGA + TEST C', F['U'], [
  rec(7, "Descarga de INTENSIDAD, no de volumen: los km se quedan cerca de tu mejor semana sostenida "
         "(49-51 reales) y lo que baja es el umbral. Y cae en la semana de fiestas a propósito: es la que "
         "siempre se rompe, así que esta vez la rotura ya está planificada."),
  D('cal', 'SUB-UMBRAL de mantenimiento', '10 km total', f"5 x 6 min a {RZ('Z4')}", Z('Z4'), None,
    "Mantener, no cargar. El domingo hay test máximo.", '1 min de trote.'),
  base(9, 4),
  base(9, 4, 'MOV', "Fácil con rectas, y es 31 de diciembre: hoy no hay pesa porque el gimnasio estará "
                   "cerrado. En una semana de descarga eso no cuesta nada — la fuerza vuelve el 7-ene."),
  OFF,
  fondo(13, 0, "Plano."),
  D('maxi', 'TEST C — FCmax real', '6 km total', '3 x 2 min en cuesta: 80% · 90% · todo',
    'FCmax (hoy solo hay 194 observada)', None,
    "194 es la máxima VISTA el 1-oct en los últimos 30 s de un esfuerzo de 30 min, que no es un protocolo "
    "de FCmax. Y chirría: LT2/FCmax = 94.3% cuando el rango normal es 85-90%. Si la real está 10-15 lpm "
    "más arriba, Z6 deja de salir degenerada (190-190) y el VO2 de enero se puede prescribir de verdad. "
    "Se mide hoy, cuatro semanas antes de que haga falta. Valor = el más alto de los 5 s finales de la "
    "tercera, no el promedio.", '2 min bajando trotando.', 'C')])

W('2027-01-04', 'Semana 15 · Carga · 45 min de umbral', F['U'], [
  rec(7),
  D('cal', 'UMBRAL — bloques de 15', '13 km total', f"3 x 15 min a {RZ('Z4')}", Z('Z4'), None,
    "45 min en Z4: el máximo de umbral de todo el bloque. No hay que superarlo, hay que repetirlo limpio "
    "tres veces en seis semanas.", '3 min de trote.'),
  base(10, 6),
  D('cal', 'UMBRAL — reps a Z5', '11 km total', f"3 x 2000 m a {RZ('Z5')}", Z('Z5'), None,
    f"Ritmo de 10K, FC techo {techo('Z5')}. Máximo 30 min acumulados en Z5 por sesión: por encima de eso "
    "ya no es umbral, es carrera.", '2 min de trote.'),
  OFF,
  fondo(16, 4),
  D('cuesta', 'CUESTAS cortas', '6 km total', '10 x 20 s cuesta fuerte', Z('N'), None,
    "Mantenimiento neuromuscular.", DESC_CUESTA_20)])

W('2027-01-11', 'Semana 16 · Carga + marcador de mitad', F['U'], [
  rec(7),
  D('cal', 'SUB-UMBRAL', '10 km total', f"5 x 6 min a {RZ('Z4')}", Z('Z4'), None,
    "Corta a propósito: el jueves hay 3000 a tope.", '1 min de trote.'),
  base(10, 4),
  D('tt', 'TEST D — 3000 m contrarreloj', '11 km total', 'A tope, parciales cada 400 m', 'máxima', None,
    "Marcador de mitad de bloque, el primero de verdad del proyecto. Referencias en CDMX: 10:10 = 17:47 de "
    "5K (tu marca del 20-sep) · 9:50 = 17:12 · 9:39 = 16:53 · 9:08 = 16:00. Un test a tope no se puede "
    "sobre-ejecutar: sal al ritmo que creas sostenible, no al que quieras. Los primeros 400 m deciden el "
    "test. Y mide contra el 27-oct, no contra septiembre: diez semanas atrás no corrías.", None, 'D'),
  OFF,
  fondo(16, 0, "Plano. Ayer fue a tope."),
  D('cuesta', 'CUESTAS cortas', '5 km total', '6 x 20 s cuesta fuerte', Z('N'), None,
    "Suaves.", DESC_CUESTA_20)])

W('2027-01-18', 'Semana 17 · DESCARGA', F['U'], [
  rec(7, "Descarga de INTENSIDAD, no de volumen. Es la última semana tranquila antes del VO2: el bloque "
         "entra en su parte cara y entra descansado."),
  D('cal', 'SUB-UMBRAL de mantenimiento', '10 km total', f"4 x 8 min a {RZ('Z4')}", Z('Z4'), None,
    "32 min en bloques de 8. Mantener el estímulo con menos coste.", '1:30 de trote.'),
  base(10, 6),
  base(9, 4, None, "Fácil con rectas, y la pesa de siempre."),
  OFF,
  fondo(15, 0),
  D('cuesta', 'CUESTAS cortas', '5 km total', '8 x 20 s cuesta fuerte', Z('N'), None,
    "Mañana empieza la fase que decide la carrera.", DESC_CUESTA_20)])

W('2027-01-25', 'Semana 18 · Entra el VO2', F['V'], [
  rec(8, "El VO2 entra esta semana y el pico de volumen es dentro de tres: dos estímulos nuevos no se "
         "meten en la misma semana."),
  D('cal', 'UMBRAL — reps largas', '12 km total', f"4 x 10 min a {RZ('Z4')}", Z('Z4'), None,
    "40 min en Z4. Mismo trabajo que la semana 13, pero esta semana entra el VO2: la semana pesa más aunque "
    "la sesión sea igual.", '2 min de trote.'),
  base(11, 6),
  D('cal', 'VO2max', '12 km total', f"5 x 1000 m a {ro(-8)}-{ro(-3)}", Z('Z6'), None,
    f"Por RITMO, no por FC: a tres minutos por repetición la FC llega tarde. Objetivo {ro(-8)}-{ro(-3)}/km. "
    "UNA sola sesión de VO2 cada 7-10 días — tu reserva de velocidad ya está desarrollada, lo que falta "
    "está debajo.", '2:30 de trote — recuperación amplia de verdad.'),
  OFF,
  fondo(17, 4),
  D('cuesta', 'CUESTAS cortas', '6 km total', '8 x 20 s cuesta fuerte', Z('N'), None,
    "Muy suave: esta semana entró un estímulo nuevo.", DESC_CUESTA_20)])

W('2027-02-01', 'Semana 19 · Carga alta', F['V'], [
  rec(8),
  D('cal', 'UMBRAL — bloques de 15', '13 km total', f"3 x 15 min a {RZ('Z4')}", Z('Z4'), None,
    "45 min en Z4 otra vez, y ahora con una sesión de VO2 en la misma semana. Si el tercer bloque no se "
    "sostiene en zona, se corta y se anota: es información, no un fallo.", '3 min de trote.'),
  base(11, 6),
  D('cal', 'VO2max', '13 km total', f"6 x 1000 m a {ro(-8)}-{ro(-3)}", Z('Z6'), None,
    "Seis reps. Si la última no puede ser la más rápida, se corta en cinco y no pasa nada — esa es la "
    "regla, no una concesión.", '2:30 de trote.'),
  OFF,
  fondo(19, 4),
  D('cuesta', 'CUESTAS cortas', '6 km total', '8 x 20 s cuesta fuerte', Z('N'), None,
    "Mantenimiento. La semana que viene es la más grande del bloque.", DESC_CUESTA_20)])

W('2027-02-08', 'Semana 20 · PICO DE VOLUMEN', F['V'], [
  rec(8, "Semana más grande del bloque: 78 nominales, ~62 reales. Tu máximo histórico fue 66.1 y lo "
         "siguió un desplome del 78%, así que esta semana se pasa UNA vez y no se repite. Si algo molesta "
         "hoy, se recorta HOY, no el fondo."),
  D('cal', 'UMBRAL — bloques de 20', '13 km total', f"2 x 20 min a {RZ('Z4')}", Z('Z4'), None,
    "40 min en dos bloques de 20: el formato más parecido a lo que exige un 5K rápido. Si el segundo no se "
    "puede sostener en zona, se corta en 15 y se anota.", '4 min de trote.'),
  base(10, 6),
  D('cal', 'VO2max', '13 km total', f"5 x 1200 m a {ro(-8)}-{ro(-3)}", Z('Z6'), None,
    "Reps más largas, una menos. Cuatro minutos por repetición es donde el VO2 se pasa de verdad.",
    '3 min de trote.'),
  OFF,
  fondo(22, 5, "Fondo más largo del bloque y el primer ladrillo de la maratón: 22 km con final progresivo. "
               "60-80 g de carbohidrato DURANTE, no después."),
  D('cuesta', 'CUESTAS cortas', '6 km total', '8 x 20 s cuesta fuerte', Z('N'), None,
    "Mantenimiento. Mañana empieza la descarga.", DESC_CUESTA_20)])

W('2027-02-15', 'Semana 21 · DESCARGA + zonas finales', F['V'], [
  rec(7, "Descarga de verdad: después de tres semanas de carga es aquí donde aparece la forma, no en el "
         "pico de la semana pasada."),
  D('cal', 'SUB-UMBRAL de mantenimiento', '10 km total', f"5 x 6 min a {RZ('Z4')}", Z('Z4'), None,
    "Mantener. El jueves hay test a tope.", '1 min de trote.'),
  base(10, 4),
  D('test', 'TEST A — Retest de 30 min (zonas finales)', '12 km total',
    'Máximo esfuerzo sostenible 30 min', 'zonas de la fase específica', None,
    "Último retest del proyecto, y el primero de toda su historia que se hace con LT1 y FCmax ya medidos. "
    "Estas zonas gobiernan las cinco semanas que deciden la carrera, así que se carga y se regenera el "
    "plan el mismo día. Mismo circuito, misma hora.", None, 'A'),
  OFF,
  fondo(16, 0),
  D('cuesta', 'CUESTAS cortas', '5 km total', '6 x 20 s cuesta fuerte', Z('N'), None,
    "Cortas.", DESC_CUESTA_20)])

W('2027-02-22', 'Semana 22 · Específico 5K', F['E'], [
  rec(7),
  D('cal', 'UMBRAL CONTINUO', '12 km total', f"3 x 12 min a {RZ('Z4')}", Z('Z4'), None,
    "El motor se mantiene mientras lo específico sube. A partir de hoy el umbral no crece más.",
    '2:30 de trote.'),
  base(10, 6),
  D('cal', 'SIMULACIÓN 5K PARTIDO', '13 km total',
    f"2000 + 1600 + 1000 + 400 a {ro()} · último a {ro(-8)}", Z('Z6'), None,
    f"La sesión más específica del bloque: 5000 m a ritmo objetivo ({ro()}/km) partidos en cuatro, con "
    f"recuperación decreciente. El 400 final a {ro(-8)}: así se cierra una carrera. Ese ritmo en CDMX "
    "equivale a 3:12/km a nivel del mar.", "3 min · 2:30 · 2 min de trote."),
  OFF,
  fondo(16, 4, "La fase específica no es de volumen: el fondo baja de 22 a 16 para que la simulación del "
               "jueves se corra entera."),
  D('cuesta', 'CUESTAS cortas', '5 km total', '6 x 20 s cuesta fuerte', Z('N'), None,
    "Mantenimiento.", DESC_CUESTA_20)])

W('2027-03-01', 'Semana 23 · Específico + marcador final', F['E'], [
  rec(6),
  D('cal', 'SUB-UMBRAL corto', '10 km total', f"4 x 6 min a {RZ('Z4')}", Z('Z4'), None,
    "Corta a propósito: el jueves es el test que fija las bandas del 21-mar.", '1 min de trote.'),
  base(9, 4),
  D('tt', 'TEST D — 3000 m contrarreloj FINAL', '11 km total', 'A tope, parciales cada 400 m', 'máxima',
    None,
    "De aquí salen las bandas de la carrera, no de una tabla. x1.75 = tu 5K en CDMX; -5.3% si fuera a "
    "nivel del mar. En septiembre la carrera no se perdió por falta de fitness —el modelo predecía 18:02 "
    "y corriste 17:47—: se perdió por una banda que los datos no sostenían. Este número es el que manda "
    "el 21 de marzo.", None, 'D'),
  OFF,
  fondo(14, 0, "Último fondo largo del bloque."),
  D('cuesta', 'CUESTAS cortas', '5 km total', '6 x 20 s cuesta fuerte', Z('N'), None,
    "Cortas y vivas.", DESC_CUESTA_20)])

W('2027-03-08', 'Semana 24 · Afinado', F['E'], [
  rec(6),
  D('cal', 'ESPECÍFICO — ritmo de carrera', '11 km total', f"5 x 1000 m a {ro()}", Z('Z6'), None,
    f"5000 m a ritmo de carrera partidos en cinco, con la banda que salió del 3000 de la semana pasada. Si "
    f"{ro()}/km se siente imposible hoy, el objetivo del 21-mar es el que sale del test, no el que estaba "
    "escrito en noviembre.", '2 min de trote.'),
  base(9, 4),
  D('cal', 'SUB-UMBRAL corto', '9 km total', f"3 x 8 min a {RZ('Z4')}", Z('Z4'), None,
    "Último trabajo de umbral del bloque, y última sesión de pesa con carga: nueve días hasta la carrera "
    "es el límite para que la fuerza máxima sume en vez de restar.", '1:30 de trote.'),
  OFF,
  fondo(12, 0, "Último fondo. Plano y alegre."),
  D('rec', 'Regenerativo + movilidad', '5 km', RZ('Z1'), Z('Z1'), 'MOV',
    "A partir de hoy solo movilidad: nada que deje las piernas pesadas a siete días de la carrera.")])

W('2027-03-15', 'Semana 25 · TAPER y CARRERA', F['T'], [
  rec(6, "Empieza el taper: volumen -35%, intensidad se mantiene. No inventes nada esta semana."),
  D('cal', 'AFILADO', '8 km total', f"5 x 400 m a {ro(-4)}", Z('Z6'), None,
    "Recordar el ritmo, NO fatigar. Debe sentirse fácil — y si se siente fácil, NO añadas repeticiones. "
    "Ese fue exactamente el error de septiembre.", '2 min completos de trote.'),
  base(6, 4, None, "Suave con 4 rectas. FC techo Z1."),
  D('cal', 'ACTIVACIÓN', '6 km total', f"3 x 300 m a {ro(-4)}", Z('Z6'), None,
    "Última sesión con ritmo. Ensaya AQUÍ el calentamiento completo de carrera, cronómetro en mano.",
    '2 min de trote.'),
  OFF,
  D('base', 'Trote pre-carrera + rectas', '4 km + 4 x 80 m', 'Muy suave', Z('Z1'), None,
    "Soltar nervios. Ropa, dorsal, alfileres, desayuno y gel listos HOY, no mañana."),
  D('carrera', '🏁 CARRERA 5K — objetivo de marzo', '5 km', f"{ro()}/km de media · NO en parciales iguales",
    'máxima', None,
    f"Cuatro meses desde el parón de octubre. La banda sale del 3000 m del 4 de marzo, no de esta línea: "
    f"{ro()}/km es lo que predicen las anclas de hoy, no un objetivo: el del día lo dice el test. "
    f"Los parciales NO deben ser "
    f"iguales — el primer km nunca más rápido que {ro(6)}, y lo que sobre se gasta en el último. Si el "
    "circuito es el de Reforma, la ida sube ~25 m hasta el retorno del km 2.5 y la vuelta baja: sal 4-6 "
    "s/km MÁS LENTO que el objetivo en la primera mitad y recupéralos abajo.",
    None, None)])

# ---------------------------------------------------------------- PM: dobles y umbral 2
SENAL5 = (f"FC {lim('Z5')[0]}-{lim('Z5')[1]}, 2-3 palabras seguidas como máximo. La FC debe estabilizarse "
          "en los primeros 90 s de cada rep y no subir más de 3 lpm entre la rep 2 y la última.")
DU = {
 '8x3':  (f"8 x 3 min a {RZ('Z5')}",  SENAL5, 9),
 '5x5':  (f"5 x 5 min a {RZ('Z5')}",  SENAL5, 9),
 '10x3': (f"10 x 3 min a {RZ('Z5')}", SENAL5, 10),
 '4x6':  (f"4 x 6 min a {RZ('Z5')}",  SENAL5, 9),
 '6x4':  (f"6 x 4 min a {RZ('Z5')}",  SENAL5, 9),
 '4x5':  (f"4 x 5 min a {RZ('Z5')}",  SENAL5, 8),
}


def resolver_pm(cod):
    """Devuelve (titulo, lineas, km_extra)."""
    if not cod:
        return '', [], 0
    if cod in PM:
        return PM[cod][0], PM[cod][1], 0
    if cod.startswith('DOB:'):
        km = int(cod.split(':')[1])
        t, l = doble(km)
        return t, l, km
    if cod.startswith('DU:'):
        det, senal, km = DU[cod.split(':')[1]]
        t, l = doble_umbral_pm(det, senal, km)
        return t, l, km
    raise KeyError(cod)


REGLAS = [
 "LAS DOBLES SE GANAN, NO SE PROGRAMAN. Pedido el 30-nov-2026: \"empezar a sumar un dia a "
 "doble jornada, 2, 3, a ver como nos llega a ir\". Primero el dato que casi nadie se dice: YA "
 "tienes cuatro jornadas dobles — jueves (FUERZA A), domingo (FUERZA B), viernes (movilidad) y "
 "ahora lunes (FUERZA C). Lo que falta por anadir no es una doble, es una segunda CARRERA, y esa "
 "es otra cosa. La escalera, y cada peldano con su condicion medida en analisis.json: "
 "(1) AHORA: cuatro dobles, ninguna de ellas corriendo. "
 "(2) SEGUNDA CARRERA FACIL, 5-6 km en Z1 por la tarde, cuando hayas cerrado 6 de 7 dias "
 "TRES semanas seguidas. Hoy vas por 4 de 7, asi que el peldano no esta. Va en martes o "
 "miercoles, nunca el dia del fondo. El codigo ya existe: DOB:<km>. "
 "(3) SEGUNDA CARRERA EN UN SEGUNDO DIA cuando la primera lleve cuatro semanas saliendo. "
 "(4) El DOBLE UMBRAL (dos sesiones de calidad el mismo dia) NO entra en este bloque, y la "
 "regla de abajo explica por que: tu historico dice 5-6 sesiones por semana, no 8. "
 "El orden importa: anadir una segunda sesion antes de que la primera ocurra de verdad no suma "
 "volumen, reparte el que ya falta. El limitante hoy es la adherencia, no el techo de carga.",
 "EL AVANCE SE MIDE EN RITMO A FC IGUALADA, NO EN UN TIEMPO. Pedido el 30-nov-2026: \"ya no quiero pensar tanto en un objetivo de tiempo, sino en como va avanzando todo\". La unica comparacion valida entre dos semanas con terreno distinto es el ritmo ajustado por pendiente a la misma FC. Un ritmo mas rapido con la FC por encima del techo no es progreso, es otra sesion; un ritmo mas lento con la FC en su banda no es un fallo. El tiempo de 5K es una consecuencia y se mide el dia del test.",
 "REGLA DEL TECHO — cada sesión tiene un techo de FC. Pasarlo más de 3 lpm durante más de 1 minuto "
 "INVALIDA la sesión, aunque el ritmo sea bueno. El bloque pasado se perdió por esto: 6x400 a 72.5 s "
 "cuando pedía 80-81, y 2x800 a 2:26.6 cuando pedía 2:39-2:42. Ir más rápido de lo prescrito no es disciplina: es cambiar de sesión.",
 "El ritmo es la CONSECUENCIA, no el objetivo. En Z1-Z5 se corre por FC. Solo Z6 y N se corren por ritmo, "
 "porque a esas duraciones la FC llega tarde.",
 "Si la última repetición no puede ser la más rápida de la serie, la sesión estuvo mal dosificada. Se corta y se anota.",
 "60-70% de los kilómetros de cada semana van en Z1-Z2. Si esa proporción baja, el volumen no está construyendo nada.",
 "Correr SIEMPRE antes de la pesa, con 4-6 h de separación. La fuerza MÁXIMA va el jueves, después de la calidad, para que el viernes regenerativo la absorba; la PLIOMETRÍA va el domingo con las cuestas, que ya es el día neuromuscular. Nunca en lunes, miércoles ni viernes: esos días existen para estar fáciles.",
 "FUERZA GUIADA EN COMANDO FUERZA — 2 sesiones por semana con carga, más el viernes de movilidad sin peso: 3 de los 20 días del mes, unos 13. Los 7 que sobran NO son días perdidos, son el margen para recolocar una sesión cuando la semana se mueve. Una cuarta sesión con carga tendría que caer en lunes, miércoles o viernes, y esos días son los que absorben el umbral: ahí la fuerza resta, no suma.",
 "Se entrena los 7 días, pero el VIERNES es el día ajustable: es el único que se puede convertir en descanso total sin recuperarlo, y el primero que se recorta cuando algo va mal. Los otros seis no se negocian.",
 "La semana perdida cuesta más que la sesión perdida. Piso mínimo: 5 sesiones y 60% del volumen semanal, aunque todo salga mal.",
 "LA SESIÓN GRANDE VA EN EL DÍA QUE APARECE. Adherencia medida del 21-sep al 29-nov, 68 sesiones "
 "prescritas y 34 corridas: martes 67%, lunes 67%, jueves 60%, miércoles 50%, viernes 40%, domingo 40%, "
 "sábado 30%. El sábado llevaba 124 de los 528 km del plan —el día con más volumen— y se corrieron 36: "
 "88 km de agujero, el mayor del bloque, con el fondo perdido dos semanas seguidas. Un plan no se "
 "arregla pidiendo el mismo día por tercera vez: el fondo se coloca en martes, miércoles o jueves, y "
 "sábado y domingo solo llevan sesiones cuya ausencia no rompe la semana.",
 "VOLVER DE UN PARÓN SE HACE POR TIEMPO, NO POR KILÓMETROS. El volumen plasmático cae ~5% en una semana "
 "sin correr y tarda otra en volver, así que la FC va 3-6 lpm alta para el mismo ritmo durante 3-5 sesiones. "
 "Un objetivo en km empuja a forzar el ritmo para cerrarlo; con los minutos contando y la FC de techo, el "
 "kilometraje es la consecuencia. Y los tests de deriva (B) y de FCmax (C) NO se corren en una re-entrada: "
 "miden justo lo que el parón acaba de mover y devuelven un ancla falsa.",
 "Sin lactómetro, el control de la sesión de umbral es la DERIVA DE FC: la frecuencia debe estabilizarse dentro de la zona en los primeros 90 s de cada repetición, y entre la rep 2 y la última no debe subir más de 3 lpm al mismo ritmo. Si sube más, ibas por encima de LT2 aunque la media pareciera correcta.",
 "Si aparece molestia: se recorta el fondo antes que la calidad. Dos días de molestia seguidos = parar y revisar.",
 "EL UMBRAL VA EN UNA SOLA SESIÓN. El doble umbral acumula más estímulo por día, pero tu histórico "
 "dice 5-6 sesiones por semana (6 · 6 · 6 · 5 en las últimas cuatro con dato), no 8: un plan con dobles "
 "se ejecuta como un plan sin dobles y la semana queda deformada. El volumen de umbral crece ALARGANDO "
 "la repetición — 6 → 10 → 12 → 15 → 20 min — no añadiendo una segunda sesión.",
 "Todo umbral se mide a 2,240 m. A nivel del mar la misma FC da un ritmo 5-6% más rápido: se trasladan las FC, no los ritmos.",
]


def construir():
    dias, resumen = [], []
    for n_sem, (lunes, etiqueta, fase, spec) in enumerate(S):
        # La semana 0 es reset post-carrera: ahi los descansos se convierten pero NO se
        # compensa, porque 34 km sigue estando muy por debajo de su media de 47.7.
        spec = [dict(x) for x in spec]
        # La carga al centro va ANTES de convertir el viernes y de colocar la pesa, para
        # que ambas vean la semana ya reordenada.
        if lunes >= CARGA_CENTRO:
            spec = carga_al_centro(spec)
        spec = a_siete_dias(spec, compensar=(n_sem > 0 and lunes < REPLAN))
        if n_sem < len(S) - 1:          # en la semana de carrera no hay pesa
            spec = (colocar_fuerza if lunes >= REPLAN else colocar_fuerza_b1)(spec)
        d0 = datetime.date.fromisoformat(lunes)
        km_sem = 0.0
        for i, s in enumerate(spec):
            f = d0 + datetime.timedelta(days=i)
            cal_cod, vc_cod = TIPO[s['t']]
            pm_t, pm_l, pm_km = resolver_pm(s['pm'])
            principal = list(s['princ'])
            if s['proto']:
                principal += PROTO[s['proto']]
            m = re.search(r'([\d.]+)\s*km', s['v'])
            km_sem += (float(m.group(1)) if m else 0.0) + pm_km
            dias.append({
                'fecha': f.isoformat(), 'dia': DIAS[f.weekday()], 'semana': etiqueta, 'fase': fase,
                'sesion': s['s'], 'volumen': s['v'], 'ritmo': s['r'], 'zona': s['z'],
                'cal_cod': cal_cod or '—', 'cal': CAL.get(cal_cod, []) if cal_cod else [],
                'vc_cod': vc_cod or '—', 'vc': VC.get(vc_cod, []) if vc_cod else [],
                'pm_titulo': pm_t, 'pm': pm_l, 'pm_km': pm_km, 'nota': s['n'], 'rutina': RUTINA,
                'descanso': s['desc'], 'principal': principal,
            })
        resumen.append((etiqueta, lunes, km_sem))
    return dias, resumen


def escribir(dias):
    plan = {'meta': {'proyecto': 'Progresion en 5K', 'meta': META,
                     'carrera_objetivo': '2027-03-21',
                     'generado': datetime.datetime.now().isoformat(timespec='seconds'),
                     'anclas': {k: A[k] for k in ('lt1', 'lt2', 'fcmax', 'fecha', 'metodo', 'provisional')},
                     # El nombre se queda porque gen_web_plan.py lo lee, pero NO es un
                     # objetivo: es lo que las anclas de hoy predicen. Ver RITMO_OBJ.
                     'ritmo_objetivo_cdmx': f'{ro()}/km',
                     'medida_de_progreso': 'ritmo ajustado por pendiente a FC igualada'},
            'dias': dias, 'reglas': REGLAS}
    json.dump(plan, open(os.path.join(BASE, 'plan_maestro.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    hdr = ['Fecha', 'Día', 'Semana', 'Fase', 'SESIÓN', 'Volumen', 'Ritmo objetivo', 'Zona FC',
           '1. CALENTAMIENTO (completo)', '2. SESIÓN PRINCIPAL', '3. VUELTA A LA CALMA (completo)',
           '4. PM — Fuerza o doble', 'Rutina diaria (8 min)', 'Nota del coach']
    def blq(cod, lineas):
        if not lineas:
            return ''
        return f'[{cod}]\n' + '\n'.join(f'{i}. {l}' for i, l in enumerate(lineas, 1))
    # Las fechas anteriores al bloque nuevo se conservan desde PLAN_HISTORICO.csv:
    # analiza.py cruza plan vs ejecutado por fecha, y borrarlas convertiría el historial
    # del bloque 1 en "días sin plan".
    historico = []
    hist_path = os.path.join(BASE, 'PLAN_HISTORICO.csv')
    inicio = dias[0]['fecha']
    if os.path.exists(hist_path):
        for r in csv.DictReader(open(hist_path, encoding='utf-8')):
            f = (r.get('Fecha') or '').strip()
            if f and f < inicio and r.get('SESIÓN'):
                historico.append([r.get(c, '') for c in hdr])

    with open(os.path.join(BASE, 'PLAN_MAESTRO.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(hdr)
        w.writerows(historico)
        for d in dias:
            principal = (f"{d['sesion']}\nVolumen: {d['volumen']}\nRitmo: {d['ritmo']}\nZona: {d['zona']}"
                         + (f"\nDescanso: {d['descanso']}" if d['descanso'] else '')
                         + ('\n' + '\n'.join(f'· {l}' for l in d['principal']) if d['principal'] else ''))
            pm = (d['pm_titulo'] + '\n' + '\n'.join(f'• {l}' for l in d['pm'])) if d['pm_titulo'] else ''
            w.writerow([d['fecha'], d['dia'], d['semana'], d['fase'], d['sesion'], d['volumen'],
                        d['ritmo'], d['zona'], blq(d['cal_cod'], d['cal']), principal,
                        blq(d['vc_cod'], d['vc']), pm, d['rutina'], d['nota']])
        w.writerow([])
        w.writerow(['REGLAS DE ORO DEL BLOQUE'])
        for r in REGLAS:
            w.writerow(['', r])

    # datos embebidos del visor
    ruta = os.path.join(BASE, 'sesiones.html')
    if os.path.exists(ruta):
        html = open(ruta, encoding='utf-8').read()
        nuevo = 'const D=' + json.dumps({'dias': dias, 'reglas': REGLAS}, ensure_ascii=False) + ';'
        html2 = re.sub(r'const D=\{.*?\};', lambda _: nuevo, html, count=1, flags=re.S)
        # el visor debe mostrar los pasos del protocolo cuando existan
        if 'x.principal' not in html2:
            html2 = html2.replace(
                "${x.descanso?`<div class=\"row\"><span>Descanso entre reps</span><span>${x.descanso}</span></div>`:''}</div></div>",
                "${x.descanso?`<div class=\"row\"><span>Descanso entre reps</span><span>${x.descanso}</span></div>`:''}"
                "${x.principal&&x.principal.length?`<ul style=\"margin-top:10px\">${li(x.principal)}</ul>`:''}</div></div>")
        open(ruta, 'w', encoding='utf-8').write(html2)


if __name__ == '__main__':
    dias, resumen = construir()
    escribir(dias)
    print(f"\nPROGRESION EN 5K · {META}")
    print(f"anclas: LT1 {A['lt1']} · LT2 {A['lt2']} · FCmax {A['fcmax']}"
          f"{'  ⚠ PROVISIONALES' if A.get('provisional') else ''}")
    print(f"ritmo objetivo de carrera en CDMX: {ro()}/km\n")
    print(f"{'semana':46}{'lunes':12}{'km':>7}")
    print('─' * 66)
    tot = 0
    for et, lun, km in resumen:
        tot += km
        print(f"{et:46}{lun:12}{km:7.0f}")
    print('─' * 66)
    n_sem = len(resumen)
    print(f"{f'TOTAL {n_sem} semanas':46}{'':12}{tot:7.0f} km   (media {tot / n_sem:.0f} km/sem)")
    # Calendario de la fuerza guiada: que dias reservar en el gimnasio, semana a semana.
    # El plan ya los coloca segun la regla (jueves la maxima, domingo la pliometria, y
    # martes cuando el martes PM no lo ocupa la 2a sesion de umbral), pero verlos juntos
    # es lo unico que sirve para apartar las clases.
    print(f"\nDÍAS DE {GYM} — qué reservar (2 con carga + viernes de movilidad):")
    print(f"{'semana':46}{'con carga':26}{'movilidad':10}")
    print('─' * 84)
    tot_carga = 0
    for et, lun, _km in resumen:
        dd = [d for d in dias if d['semana'] == et]
        carga = [f"{d['dia'][:3]} {d['fecha'][5:]}" for d in dd if d['pm_titulo'].startswith('FUERZA')]
        mov = [d['dia'][:3] for d in dd if d['pm_titulo'].startswith('Movilidad')]
        tot_carga += len(carga)
        if carga or mov:
            print(f"{et[:44]:46}{' · '.join(carga) or '—':26}{' · '.join(mov) or '—':10}")
    print('─' * 84)
    print(f"{f'TOTAL sesiones con carga en {n_sem} semanas':46}{tot_carga:>4}   "
          f"(~{tot_carga / n_sem * 4.3:.0f} al mes de los 20 disponibles)")

    print(f"\nhistórico del bloque 1 conservado en PLAN_MAESTRO.csv (desde PLAN_HISTORICO.csv)")
    print(f"días generados: {len(dias)}  ·  {dias[0]['fecha']} → {dias[-1]['fecha']}")
    print("salidas: plan_maestro.json · PLAN_MAESTRO.csv · sesiones.html")
