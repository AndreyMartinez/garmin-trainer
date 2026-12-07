# Rutina semanal — cierre de semana y carga de la siguiente

Esto es el protocolo que se ejecuta cada domingo por la noche. Vive **en el repositorio**
a propósito: antes era una copia pegada dentro de una tarea programada local, y esa copia
envejecía sola (seguía diciendo "Reforma 24 ene 2027" meses después de que esa carrera
saliera del plan). Una sola fuente, versionada con el código que describe.

Lo ejecutan dos cosas distintas y es importante no confundirlas:

| quién | cuándo | qué hace | tiene credenciales |
|---|---|---|---|
| `.github/workflows/extraer-garmin.yml` | dom 19:10 CDMX | lee el reloj y commitea los datos | **sí** (secretos del repo) |
| rutina en la nube (Claude) | dom 21:20 CDMX | analiza, decide y reescribe el plan | **no** |
| `.github/workflows/subir-reloj.yml` | lun 01:10 CDMX | sube la semana al reloj | **sí** (secretos del repo) |

La rutina en la nube **no puede entrar a Garmin**: corre en un entorno limpio, sin `.env`,
y las credenciales nunca van en un repositorio público. El reparto es deliberado: lo que
necesita la contraseña lo hace GitHub Actions con secretos cifrados; lo que necesita
criterio lo hace Claude. Si lees esto como rutina en la nube, **no intentes `npm start`**:
vas a fallar y no es un error, es el diseño.

---

## Contexto del proyecto

Proyecto **sub-16 en 5K**. Carrera objetivo: **5K el 21-mar-2027** en CDMX (2 240 m).
Referencia: **17:47** en Reforma el 20-sep-2026. La Reforma del 24-ene salió del plan.

Bloque **replanificado el 17-nov-2026** tras un parón de 21 días (28-oct → 17-nov,
vacaciones): 18 semanas, 7 días por semana con el **viernes ajustable** — el único
convertible en descanso total sin recuperarlo —, sin doble umbral, y las descargas bajan
intensidad, no volumen.

**Anclas** (`zonas.json`, medidas el 1-oct-2026 con banda de pecho, Test A / CR 30 min):
LT2 183 lpm @ 3:47/km · LT1 153 (estimado) · FCmax 194 (observado).

Nada cablea las zonas: si las necesitas, `python3 zonas.py`. El plan está en
`plan_maestro.json` y lo genera `gen_plan_v4.py`.

### Dirección declarada más allá del 5K

Pedido el 30-nov-2026: subir el kilometraje por sesión y **apuntar a una media maratón en
2027**, después del 5K de marzo. Esto **no** es un conflicto con el sub-16: la base
aeróbica que exige un 5K rápido es la misma que sostiene un medio. El plan actual ya sube
el fondo hasta **22 km** (semana 20, 8-feb-2027) y el volumen semanal hasta **78 km**, así
que la distancia ya está dentro del bloque. Lo que falta es correrla.

Al cerrar cada semana, **reporta el fondo más largo de las últimas 4 semanas** y
compáralo con el del plan. Si el fondo se pierde dos semanas seguidas, dilo como hallazgo
principal: es el agujero que más cuesta en este proyecto, y está medido (ver más abajo).

---

## Flujo

### 0. Comprobar que los datos están frescos

La extracción la hizo el workflow dos horas antes. Verifica:

```
git log -1 --format='%ci %s' -- historial_entrenamientos.json
python3 -c "import json;h=json.load(open('historial_entrenamientos.json'));print(len(h), max(a['Fecha'][:10] for a in h.values()))"
```

Si la última actividad es de hace más de 8 días, o el commit de datos no es de hoy, la
extracción falló. **No inventes datos.** Sigue con el histórico que haya, di en el informe
hasta qué fecha llega, y revisa el workflow:
`gh run list --workflow=extraer-garmin.yml --limit 3`.

### 1. Recalcular

```
python3 analiza.py --dias 14
```

Sale `analisis.json`. Los scripts de Python son **solo stdlib**: no hay nada que instalar.

### 2. La regresión FC↔ritmo NO se re-ajusta

**No corras `zonas.py --refit`** mientras `zonas.json` no tenga registrado el Test A del
10-dic-2026. La razón está escrita en `regresion_fc_ritmo.no_reajustar_con`: los datos de
una re-entrada traen la FC inflada para el mismo ritmo (el volumen plasmático cae ~5 % en
una semana sin correr y tarda otra en volver) y acuestan la pendiente **justo donde se
prescribe el umbral**. Es el error que costó el bloque anterior. Di en el informe que la
curva sigue siendo la del 18-oct y por qué.

Una vez cargado el Test A, el refit va **anclado al punto del test**, nunca suelto:

```
python3 zonas.py --lt2 <lpm> --ritmo-lt2 <m:ss> --fecha <ISO> --metodo "CR 30 min" --refit
```

**Hasta el Test A, los ritmos de la tabla son una referencia alta, no un objetivo.** El
umbral como %FCmax es estable; el ritmo derivado, no. A 183 lpm el ritmo real estará cerca
de 4:00/km y no en 3:47. Ir más lento que la tabla con la FC en su banda **es la sesión
correcta**: dilo así y no lo cuentes como incumplimiento.

### 3. Las tres reglas que cambian el informe

1. **El ritmo es consecuencia, no objetivo.** En Z1-Z5 la sesión se juzga por FC. Ir más
   rápido de lo prescrito con la FC sobre el techo no es superarla: es otra sesión.
   `analiza.py` marca los días con `excedio_techo` y el `pct_km_faciles` (regla: 60-70 %
   en Z1-Z2). Nómbralos.
2. **"Omitido" ≠ "sin datos".** `analiza.py` los separa: omitido es un día del plan sin
   actividad dentro de la cobertura; sin datos es anterior a `cobertura_desde` y no
   permite concluir nada. Un día de 0 km tampoco es omitido: es descanso. Los 28 días
   omitidos del 28-oct al 15-nov son el parón y ya están explicados — no los re-litigues.
3. **Di lo que no es verificable.** Garmin agrupa repeticiones por tipo, así que no se
   puede comprobar un final progresivo desde el resumen. En cuestas usa el **ritmo
   ajustado por pendiente** (`Ritmo_Ajustado_Grado`) y etiquétalo. En reps de menos de
   ~20 s la FC no sube a tiempo: una media baja no prueba poco esfuerzo. Si la sesión no
   fue la prescrita, reporta lo que ocurrió.

**La única comparación válida de forma física es el ritmo ajustado por pendiente a FC
igualada.** Volumen y ritmo bruto no comparan nada entre semanas con terreno distinto.

### 4. Lo que ya está decidido y no se vuelve a litigar

- **EL FONDO VA EN JUEVES, no en sábado.** Adherencia del 21-sep al 29-nov, 68 sesiones
  prescritas y 34 corridas: martes 67 %, lunes 67 %, jueves 60 %, miércoles 50 %, viernes
  40 %, domingo 40 %, **sábado 30 %**. El sábado cargaba 124 de los 528 km del plan y se
  corrieron 36: 88 km de agujero, el mayor del bloque. El sábado se queda con un rodaje
  base cuya ausencia no rompe la semana. **No lo devuelvas al sábado**, y si una semana
  futura vuelve a poner la sesión grande en sábado o domingo, dilo.
- **LA CALIDAD VA EN Z3 (153-174), no en Z4, hasta el retest.** Las cuatro sesiones de
  umbral del bloque se prescribieron en Z4 (175-182) y las cuatro salieron con FC media
  172-174 y las reps partidas a la mitad: 5x5 → 9x2:53, 6x6 → 10x2:30, 2x12 → 6x3:34,
  4x6 → 8x3:08, con FC máxima 186-188 (por encima de LT2). Una rep de 3 min no alcanza FC
  estable: los primeros 90 s son la subida, así que la media se queda fuera por abajo.
  Ahora se prescribe Z3 con 90 s de recuperación, y la progresión **alarga la rep al mismo
  techo** (3 → 6 → 10 min) en vez de subir la FC. Si una sesión sale a 4:05-4:25/km con la
  FC dentro de Z3, **es la sesión correcta**: no la cuentes como fallada.
- **NINGÚN DESCANSO VA A GOLPE DE BOTÓN** (pedido explícito: «no dejes que yo tome cuando
  descansar»). Toda recuperación de rectas y cuestas es un paso **cronometrado**, y la
  duración vive en el campo `descanso` del plan (`DESC_RECTAS`, `DESC_CUESTA_20`,
  `DESC_CUESTA_60` en `gen_plan_v4.py`), nunca cableada en `sube_garmin.js`:

  | estímulo | descanso | techo de FC |
  |---|---|---|
  | Rectas 100 m (fin de rodaje) | 90 s caminando | 90-140 |
  | Rectas 80 m (calentamiento) | 60 s caminando | ninguno |
  | Cuestas 20 s | 2 min caminando | 90-140 |
  | Cuestas 60 s | 3 min caminando | 90-140 |

  Medido: con 47-57 s de trote la FC del descanso se quedaba en 148-166 (por encima de
  LT1) y los cinco días con rectas del histórico puntuaron efecto anaeróbico 1.5-2.5,
  contra 0.0 en 19 de 20 días fáciles sin rectas. Las únicas excepciones legítimas son las
  **2 subidas de aproximación del calentamiento C4**, cuya frontera es un sitio y no una
  duración. El workflow de subida lo verifica solo y **falla** si aparece otra.

  **Actualizado el 7-dic-2026: ya no hay excepciones.** Sobre el domingo de cuestas dijo:
  «tenía que decidir yo cuánto era el tiempo de descanso o de subida; siempre define los
  tiempos». Las 2 aproximaciones de C4 son ahora **30 s de subida + 2 min bajando
  caminando**, cronometradas, y la movilidad, los drills y los estiramientos de la vuelta a
  la calma también van por tiempo. El único paso que se cierra con el botón es el de la
  **carrera**, porque termina en la meta. `subir-reloj.yml` falla si aparece cualquier otro
  paso «hasta pulsar vuelta». No vuelvas a meter un paso a golpe de botón por ningún
  motivo, ni siquiera si su frontera es un sitio y no una duración.

  **El techo de Z1 solo va donde el descanso es CAMINANDO.** Entre reps de umbral o VO2 el
  descanso es trote y va sin objetivo de FC: pedir ≤140 lpm dos minutos después de seis en
  Z3 es inalcanzable, y una alarma imposible enseña a ignorar las alarmas.

### 5. Revisión de literatura (acotada)

Pedido explícito: incorporar lo que haya de nuevo que **haga match con su fisiología**, no
lo que esté de moda. Dedica a esto una búsqueda corta y escríbela en el informe sólo si
cambia algo. Lo que sí es pertinente a este caso:

- corredor de 5K entrenando a **2 240 m** (altitud moderada: VO2max cae ~6-8 % por cada
  1 000 m sobre 1 500, y el ritmo a FC igualada se degrada aunque la FC no mienta);
- **re-entrada tras un parón** de 2-3 semanas (volumen plasmático, desacople aeróbico);
- distribución **polarizada vs umbral** en atletas con 5-6 sesiones semanales;
- **adherencia** y colocación de la sesión larga en la semana.

Reglas: cita lo que uses, distingue estudio de opinión, y **no cambies un ancla ni una
zona por un paper**. Si una idea contradice un dato propio suyo, gana el dato propio.
Fuente de autoridad en este proyecto: sus propios números.

### 6. Escribir `narrativa.json`

Es lo único a mano. Claves exactas:

`pronostico` (una frase hacia el 21-mar-2027) · `banda_objetivo` `["m:ss","m:ss"]` ·
`nota_ritmo` · `ritmos` (filas del gráfico: `etiqueta`, `detalle`, `ritmo`, opcional
`destaca`/`referencia` — escala 3:00-4:10/km, **solo tramos activos**, nunca rodajes) ·
`veredictos` (por fecha ISO: `marca` de 2-3 palabras, `tipo` `supera`/`cumple`/`corto`,
`texto`) · `hallazgos` (3-5: `marcador`, `titulo`, `cuerpo`) · `veredicto_titulo`,
`veredicto_cuerpo`, `a_favor`, `en_contra`.

### 7. Informe y publicación

```
python3 informe.py          # -> informe_5k.html
```

Publícalo **en la página que ya existe**, sin crear otra: lee
`https://claude.ai/code/artifact/80f3285e-9613-4b80-b19a-87eb2f04cafd` y vuelve a
publicar `informe_5k.html` con esa misma `url`. Sin `favicon`.

### 8. Ajustar el plan y commitear

Si el análisis cambia algo, **edítalo en `gen_plan_v4.py`** (nunca a mano en
`plan_maestro.json`, que es generado) y regenera:

```
python3 gen_plan_v4.py && python3 analiza.py --dias 14
```

Toda modificación de una semana va con un comentario que diga **qué dato la justifica**,
como el bloque `AJUSTE DEL 30-NOV-2026`. Luego commitea y empuja a `main`:

```
git add -A && git commit -m "<qué cambió y por qué>" && git push origin main
```

Si tocaste `gen_plan_v4.py`, incluye `plan_maestro.json` y `PLAN_MAESTRO.csv`
regenerados. **No commitees** `analisis.json`, `informe_5k.html` ni `plan_web.html`: están
en `.gitignore` porque se reconstruyen.

### 9. Mandar la semana al reloj

El workflow `subir-reloj.yml` corre solo a la 01:10 del lunes. Para que el reloj reciba el
plan que acabas de escribir sin esperar, dispáralo:

```
gh workflow run subir-reloj.yml --ref main
```

Es **idempotente**: compara la huella del plan contra lo que ya está en el reloj y salta
lo idéntico, así que dispararlo y que además corra el cron no duplica nada. Si falla
porque no tienes permiso de `workflow`, no pasa nada: el cron lo hará.

Durante la re-entrada las sesiones van **por tiempo** (`30 min continuos a FC 115-140`).
Eso es correcto y baja como un paso de duración con objetivo de FC. Si el ensayo las
convierte en kilómetros o les pone un ritmo, hay un bug: dilo y no subas.

### 10. Tests del bloque

**Test A** contrarreloj de 30 min (jue **10-dic**, reubica LT2) — **con condición de
entrada**: su nota original suponía «23 días de correr seguido» y entre el 17 y el 29 de
noviembre hubo 7 carreras en 13 días. Hacen falta **5 de los 7 días de la semana del
30-nov y 4 de los 7 de la del 23-nov**; si no, el test mide los días que faltaron y **se
mueve al jueves 17-dic**, repitiendo la semana 11. Comprueba el recuento en
`analisis.json` y dilo en el informe del 6-dic.

Luego: **Test B** deriva aeróbica (sáb **19-dic**, LT1 real) · **Test C** FCmax en cuesta
(dom **3-ene**) · **Test D** 3000 m (jue **14-ene**) · **Test A** retest (jue **18-feb**,
zonas finales) · **Test D** 3000 m final (jue **4-mar**).

Si la fecha de uno ya pasó y `zonas.json` no lo tiene, dilo y deja el comando exacto para
cargarlo (`zonas.py --deriva`, `--fcmax`, `--lt2 ... --ritmo-lt2 ...`). **No cargues un
ancla por tu cuenta: un test mal ejecutado mueve todo el sistema.** Si ya está cargado,
corre `gen_plan_v4.py` **antes** de la subida, para que el reloj reciba los objetivos
nuevos.

Los tests B y C **no se corren nunca dentro de una re-entrada**: miden al parón, no al
atleta. Si uno cae en una semana marcada `RE-ENTRADA`, dilo y no lo propongas.

---

## Cierra con

Actividades nuevas · volumen de la semana contra la anterior y contra lo planificado ·
% en Z1-Z2 · días que excedieron el techo · el fondo más largo de las últimas 4 semanas ·
cuántos entrenamientos se subieron o reemplazaron · el hallazgo principal en una o dos
frases · la URL del informe.

## Lo que nunca se hace

- Subir credenciales al repositorio, en ningún archivo y de ninguna forma.
- `zonas.py --refit` sin ancla, o con datos de re-entrada.
- Cargar un ancla de un test que no se ejecutó como manda el protocolo.
- Editar `plan_maestro.json` a mano.
- Devolver la sesión grande al sábado o al domingo.
- Contar como fallada una sesión que salió lenta con la FC en su banda.

---

# Añadido el 30-nov-2026 — la semana rediseñada y el encuadre nuevo

## La forma de la semana

El atleta dijo por qué no salían los sábados: **«últimamente he estado un poco vago los días
viernes, he salido de fiesta»**. El sábado no está bloqueado por nada fijo — es la
consecuencia del viernes. Un día al 30 % no se arregla pidiéndolo otra vez, se arregla no
poniendo nada importante detrás de su viernes. Pidió exactamente eso: cargar entre semana y
ablandar el fin de semana. La semana queda así, y lo hace `carga_al_centro()` en
`gen_plan_v4.py`, no a mano:

| día | qué lleva | adherencia medida |
|---|---|---|
| Lunes | rodaje fácil | 67 % |
| **Martes** | **CALIDAD — umbral** | 67 % |
| Miércoles | base + rectas | 50 % |
| **Jueves** | **FONDO**, con final progresivo en semanas de carga | 60 % |
| Viernes | ajustable, y de hecho el día libre | 40 % |
| Sábado | rodaje corto, **el prescindible** | 30 % |
| **Domingo** | **CUESTAS en Chapultepec** | 40 %, y lo ofreció él |

**Tres sesiones clave, no cuatro.** Hay tres días fiables y había cuatro días duros: con
50 % de adherencia salían dos, y dos *cualesquiera*. Prescribir tres y que salgan tres da
más estímulo que prescribir cuatro y sortear.

Cómo se reparte lo que había en jueves, por orden de prioridad:

- **Umbral (Z3/Z4)** → se fusiona en el fondo como final progresivo. Ahí sí es el mismo
  estímulo, y hecho sobre piernas cansadas vale más para un 5K.
- **VO2 / reps a Z5** → se corre **en cuesta el domingo**. No se borra ni se degrada: 8 min
  a esfuerzo de 5K cuesta arriba a 2 240 m son trabajo de VO2max de verdad, y más
  específicos para un 5K que los mismos minutos en llano. Y caen en el día que él ofreció.
- **Simulación de 5K y trabajo específico** → se quedan en jueves y en llano. Dependen del
  ritmo exacto; son el ensayo de la carrera.
- **Tests** → al jueves siempre. Un test que no se corre no cuesta una sesión, cuesta el
  bloque de datos que cuelga de él. Si un test cae en sábado, muévelo.
- **En semana de test no hay segunda sesión grande**: el fondo del sábado baja a rodaje. Un
  largo 48 h después de una contrarreloj era mala sesión antes de mover nada.

El fondo sigue subiendo: **15 → 16 → 15 → 17 → 19 → 22 km, todos en jueves**, con el pico el
11-feb-2027. Esa es la dirección hacia la media maratón y no hay que tocarla.

**No devuelvas nada de esto al fin de semana.** Si una semana futura pone una sesión clave en
sábado, es un bug: dilo.

## El objetivo ya no es un tiempo

Pedido el mismo día: **«ya no quiero pensar tanto en un objetivo de tiempo, sino en cómo va
avanzando todo»**. El encuadre cambió en `gen_plan_v4.py` y en el informe:

- `RITMO_OBJ` (3:23/km) **no es un objetivo**: es lo que las anclas de hoy predicen para 5K
  en CDMX. Se queda porque hace falta un número para prescribir las sesiones específicas y
  de VO2, y se mueve cuando los tests mueven las anclas.
- `banda_objetivo` de `narrativa.json` **dejó de ser una meta**. Es la banda que las anclas
  actuales predicen, y así hay que describirla en `nota_ritmo`. No la presentes como algo
  que haya que alcanzar.
- **La medida de progreso es el RITMO AJUSTADO POR PENDIENTE A FC IGUALADA**, y es la única
  que no se puede discutir: si a FC 147 el rodaje sale a 5:21/km hoy y a 5:10 en seis
  semanas, el motor mejoró, y eso es cierto aunque no haya carrera cerca y aunque el ritmo
  bruto diga otra cosa por el terreno.

**Cada informe abre con esa comparación**: el ritmo ajustado a FC igualada de esta semana
contra el de hace 4 semanas, con la FC y los vatios al lado. No con un pronóstico de tiempo.
Si una semana no tiene un esfuerzo comparable, dilo en vez de rellenar. No proyectes un
tiempo de 5K salvo que un test lo mida.

## Cuando avisa de una salida

Pidió poder avisar antes: **«me gustaría que antes de plantear una salida te lo pueda
anunciar para que también puedas hacerme el llamado de atención o lo que se necesite»**. El
protocolo, y la llamada de atención es la del dato, no la moral:

1. **Mira qué sesión viene detrás**, porque el costo depende solo de eso:
   - Noche del **viernes** → no hay nada que ajustar. La semana está construida para eso: el
     viernes es el día libre y el sábado es el prescindible. Dilo así y no cobres nada.
   - Noche del **miércoles** → pone en riesgo el fondo del jueves, la sesión de la semana.
   - Noche del **lunes** → pone en riesgo la calidad del martes.
   - Noche del **sábado** → pone en riesgo las cuestas del domingo.
2. **Si la sesión en riesgo es clave, ofrece moverla** antes, no después: adelantar el fondo
   al miércoles, o cambiarlo con el rodaje fácil. Decidirlo antes cuesta un día de orden;
   decidirlo después cuesta la sesión.
3. **Marca la sesión del día siguiente como NO COMPARABLE**, y esto es lo que de verdad
   importa para este proyecto. El alcohol fragmenta la segunda mitad de la noche y suprime
   REM, y es diurético: baja el volumen plasmático, así que al día siguiente **la misma FC
   compra un ritmo más lento**. Eso no sólo empeora la sesión — contamina la única métrica
   con la que estamos midiendo el avance. Una sesión así no es un fallo de forma física y no
   se debe leer como tal: es un dato que no se puede usar. Déjalo escrito en el informe.
4. **No moralices y no lo cuentes como incumplimiento.** Es información que dio él para que
   el plan la use, y usarla bien es responderle qué cuesta y qué se mueve.

---

# Añadido el 30-nov-2026 — fuerza, hipertrofia y la escalera de las dobles

## FUERZA C, y por qué es solo tren superior

Pidió: *«si hay días que quiero subir como fuerza, un poquito para marcarme, para ponerme un
poquito más grande y también tener potencia»*. Entra `FUERZA C` (lunes por la tarde, en casa
con bandas y mini gym), y es la **única sesión del bloque que busca tamaño**.

Va solo al tren superior y al tronco, y la razón es económica: masa en las piernas se carga
5 km el día de la carrera y no compra economía; masa en espalda, pecho y hombro casi no
cuesta y sostiene la postura cuando llega el cansancio. Además **«marcarse» es sobre todo
composición corporal, no hipertrofia**: a su volumen de carrera la definición sale del lado
de la grasa, no del músculo. Hay que decírselo así si vuelve a salir el tema, sin adornarlo.

Va en lunes, y eso contradice **en apariencia** la regla de «nunca lunes, miércoles ni
viernes» del bloque de fuerza. No la contradice: esa regla existe porque la fuerza de
**pierna** cerca de un día de calidad se la come. FUERZA C no toca las piernas, así que el
martes amanece intacto.

Las otras dos no cambian de intención y no hay que confundirlas con esta:

| sesión | día | qué busca | por qué |
|---|---|---|---|
| **A — Máxima** | jueves | economía | a la misma velocidad, cada zancada pide un % menor de tu fuerza máxima |
| **B — Pliometría** | domingo | rebote | enseña al tendón a devolver energía en vez de absorberla |
| **C — Tren superior** | lunes | tamaño y postura | lo único que busca volumen, y donde no cuesta |

La guía cronometrada y con voz de las tres está en
<https://claude.ai/artifact/UmLDz8h6ZEegjWpuaj3XKW>. Las cargas las guarda el navegador de
su dispositivo, no el repositorio.

### Las ilustraciones de los ejercicios

Las figuras de palotes dibujadas por código no se entendían (*«las imágenes no me quedan
claras»*, 1-dic-2026), así que los 21 ejercicios llevan ahora una ilustración real en
`fuerza_img/<id>.webp`, generada en Gemini con la cuenta del atleta. Cada archivo pesa
10-21 KB y los 21 juntos 322 KB; el `id` vive en el campo `img` de cada ejercicio de
`fuerza_guiada.html` y hay que publicarlos junto a la página (`files` en el publish).

Tres cosas que costaron y conviene no volver a descubrir:

- **No se pueden sacar las imágenes por descarga ni por red.** Chrome bloquea las descargas
  de gemini.google.com después de la primera, la página no alcanza un servidor en
  `127.0.0.1` (ni con `fetch`, ni `sendBeacon`, ni `<img>`), y el resultado de
  `javascript_tool` se trunca a ~1 000 caracteres, así que tampoco sirve el base64. Lo que
  **sí** funciona es el botón *Copiar imagen* de Gemini más
  `osascript -e 'write (the clipboard as «class PNGf») to f'`, y luego `cwebp -q 82`.
- **Los prompts largos y enfáticos cuelgan el generador.** Con mayúsculas de énfasis y
  negaciones («NO es una sentadilla») Gemini se queda en *Creando tu imagen* y devuelve
  *«No puedo ayudarte porque solo soy un modelo de lenguaje»*. El formato que no falla es
  corto: estilo, «la misma figura dos veces lado a lado», izquierda y derecha.
- **Hay que mirar cada imagen.** De 21, tres salieron mal y no por el estilo sino por la
  técnica: la flexión con los pies elevados salió con las *manos* en el cajón, el pallof
  press salió como otro puente de glúteo y la plancha lateral salió frontal dos veces. El
  dibujo no manda: **las claves de texto de cada ejercicio son la referencia**, y así lo
  dice el pie de la página.

## La escalera de las dobles

Pidió pensar en *«empezar a sumar un día a doble jornada, 2 días, 3, a ver cómo nos llega a
ir»*. El dato que hay que darle primero: **ya tiene cuatro jornadas dobles** — jueves
(FUERZA A), domingo (FUERZA B), viernes (movilidad) y ahora lunes (FUERZA C). Lo que falta
por añadir no es una doble, es una **segunda carrera**, y eso es otra cosa.

La escalera, con la condición de cada peldaño medida en `analisis.json`:

1. **Ahora** — cuatro dobles, ninguna de ellas corriendo.
2. **Segunda carrera fácil** (5-6 km en Z1 por la tarde) cuando haya cerrado **6 de 7 días
   tres semanas seguidas**. El 23-29 de noviembre fueron 4 de 7, así que el peldaño no está.
   Va en martes o miércoles, **nunca el día del fondo**. El código ya existe: `DOB:<km>`.
3. **Segunda carrera en un segundo día** cuando la primera lleve cuatro semanas saliendo.
4. **Doble umbral** — no entra en este bloque. Su histórico dice 5-6 sesiones por semana, no
   8, y un plan con dobles de calidad se ejecuta como un plan sin ellas y deforma la semana.

**El orden importa y hay que sostenerlo:** añadir una segunda sesión antes de que la primera
ocurra de verdad no suma volumen, reparte el que ya falta. El limitante hoy es la
adherencia, no el techo de carga. Cada semana, al cerrar, **di en qué peldaño está** y qué
le falta exactamente para el siguiente.
