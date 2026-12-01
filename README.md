# Bloque 5K · Garmin

Herramientas personales para entrenar hacia un **5K sub-16** desde CDMX (2,240 m): extracción de datos de Garmin Connect, generación del plan de entrenamiento y un visor web de sesiones.

## Contenido

| Archivo | Qué hace |
|---|---|
| `garmin.js` | Extrae las actividades de Garmin Connect, las fusiona en `historial_entrenamientos.json` y reconstruye `entrenamientos_performance.csv`. |
| `analiza.py` | Cruza lo ejecutado contra el plan y escribe `analisis.json` con todos los números calculados. |
| `narrativa.json` | La lectura de la semana. Lo único escrito a mano. |
| `informe.py` | Combina plantilla + `analisis.json` + `narrativa.json` → `informe_5k.html`. |
| `informe_plantilla.html` | Estructura y estilos del informe (con marcadores `__DATOS__` / `__NARRATIVA__`). |
| `zonas.json` | **Fuente de verdad del sistema**: las anclas LT1/LT2/FCmax, los seis protocolos de test y el histórico de lo medido. |
| `zonas.py` | Tabla de zonas, `--refit` de la regresión FC↔ritmo, `--garmin`, `--deriva` (Test B), `--protocolo`. |
| `gen_plan_v4.py` | Genera el plan de 18 semanas desde las anclas (`plan_maestro.json` / `PLAN_MAESTRO.csv` / datos de `sesiones.html`). Sustituye a `gen_plan.py`. |
| `sube_garmin.js` | Compila cada día del plan a un entrenamiento estructurado de Garmin y lo agenda. Ensayo por defecto. |
| `config_garmin.js` | Lee y escribe el umbral de lactato y las zonas de FC en la cuenta de Garmin. |
| `gen_web_plan.py` + `plan_web_plantilla.html` | Las 126 sesiones como página publicable (`plan_web.html`, derivado). |
| `proyecto_sub16.html` | La página de estrategia del bloque. |
| `PLAN_HISTORICO.csv` | El plan del bloque 1, que se antepone al generado para que `analiza.py` no pierda el historial. |
| `gen_plan.py` | Generador del bloque 1. **Obsoleto**, se conserva como referencia. |
| `sesiones.html` | Visor del plan por día/semana (abrir en el navegador). |
| `run_garmin.sh` | Lanza la extracción de Garmin. |
| `com.raphael.garmin.plist` | Agente launchd (macOS), **no instalado**: su ruta apunta a `Desktop/código` (con acento) y la carpeta real es `Desktop/codigo`. La automatización actual no lo usa. |
| `*.csv`, `plan_maestro.json` | Datos del plan y de entrenamientos. |
| `docs/rutina-semanal.md` | **El protocolo del cierre de semana.** Lo lee la rutina en la nube cada domingo; es la fuente de verdad del flujo, no una copia. |
| `.github/workflows/` | `extraer-garmin.yml` (lee el reloj los domingos) y `subir-reloj.yml` (sube la semana los lunes). Son las dos piezas que llevan credenciales. |

`entrenamientos_performance.csv` se **reconstruye completo desde `historial_entrenamientos.json`** en cada corrida. Garmin solo devuelve los últimos `DAYS_BACK` días, así que el histórico es lo que impide perder las semanas anteriores; la deduplicación va por `Activity_ID` (o por fecha-hora en los registros anteriores a ese campo).

`entrenamientos_performance.csv` incluye `Descanso_Entre_Reps`: el descanso **promedio** entre repeticiones cuando la sesión tuvo series (Garmin agrupa las repeticiones por tipo y solo entrega el total + cuántas se sumaron, no cada una por separado, así que no hay descanso rep-por-rep exacto).

## Uso

### 1. Extraer datos de Garmin

    npm install
    cp .env.example .env   # y rellena tus credenciales
    npm start              # o: ./run_garmin.sh

Variables en `.env`:

- `GARMIN_USERNAME`, `GARMIN_PASSWORD` — credenciales de Garmin Connect.
- `DAYS_BACK` — días hacia atrás a extraer (por defecto 9).

### 2. Anclar las zonas a un test

Todo cuelga de tres anclas medidas en campo. Sin lactómetro, LT2 sale de la contrarreloj
de 30 min (Test A) y LT1 de la deriva aeróbica (Test B):

    python3 zonas.py                                   # tabla de zonas vigente
    python3 zonas.py --protocolo A                     # el protocolo completo
    python3 zonas.py --lt2 183 --ritmo-lt2 3:47 --fecha 2026-10-01 --metodo "CR 30 min" --refit

**Los ritmos no son un ancla**: se derivan de la regresión `FC = a·v + b` ajustada con los
esfuerzos continuos reales. Con `--ritmo-lt2` la recta pasa obligada por el punto del test y
solo se ajusta la pendiente; sin anclar, la nube de rodajes fáciles la acuesta y deja el
umbral varios lpm bajo, que es justo donde se prescriben las series.

Dos filtros protegen esa regresión, y los dos existen por un error real que ya ocurrió:

- `MAX_DESNIVEL_M_KM` — una cuesta infla la FC para el ritmo, y un punto lento e inclinado
  arrastra la recta por apalancamiento sin que el descarte por desviaciones lo vea.
- `FC_DESCARTADA` — la FC óptica de muñeca se descuelga en esfuerzo duro y devuelve ritmo
  alto con FC baja. Un solo punto así tumbó la pendiente 12 lpm en umbral.

### 3. Generar el plan

    python3 gen_plan_v4.py

### 4. Ver las sesiones

Abre `sesiones.html` en el navegador, o genera la página publicable con `python3 gen_web_plan.py`.

### 5. Llevarlo al reloj

    node sube_garmin.js                 # ENSAYO: imprime lo que subiría
    node sube_garmin.js --diff          # entra a Garmin solo a LEER y dice qué crearía o reemplazaría
    node sube_garmin.js --semana --subir

Cada entrenamiento lleva una huella `[plan:<sha1>]` en su descripción. Si un test mueve las
zonas y el plan se regenera, el que ya está en el reloj conserva los objetivos viejos: la
huella detecta ese caso y lo reemplaza en vez de saltárselo por nombre.

El calentamiento y la vuelta a la calma bajan **como pasos**, no como una frase en la
descripción: los códigos `C1..C6` y `VC1..VC6` del plan se traducen a tramos con su duración
y su objetivo de FC, y los bloques sin ritmo medible (movilidad, drills, estiramiento) van a
golpe de botón de vuelta, como lista de control. Lo que no es un paso no se ejecuta.

### 6. Zonas en la cuenta de Garmin

    node config_garmin.js               # LEER: compara lo que Garmin tiene contra zonas.json
    node config_garmin.js --aplicar     # ESCRIBIR umbral, techo y los cinco pisos

La API no acepta zonas en lpm absolutos: rechaza `trainingMethod: 'BPM'` y convierte
`'CUSTOM'` en `'HR_MAX'`. Los cinco pisos **sí** se escriben en lpm si van en el mismo PUT que
la FCmax, pero a partir de ahí Garmin los lee como porcentajes de ella, así que **cualquier
cambio de FCmax los desplaza solos**. De ahí tres reglas: la FCmax se cambia siempre con este
script, la detección automática de FCmax y de umbral se queda apagada en el reloj, y el modo
lectura avisa si los pisos se han movido.

### 7. Informe semanal

    npm start                      # extrae y fusiona en el histórico
    python3 analiza.py --dias 14   # -> analisis.json
    # python3 zonas.py --refit     # OJO: NO hasta el Test A del 10-dic-2026, y siempre
                                   # anclado al punto del test. Ver "Anclar las zonas".
    # (reescribir narrativa.json con la lectura de la semana)
    python3 informe.py             # -> informe_5k.html

La página se republica siempre sobre la misma URL:
<https://claude.ai/code/artifact/80f3285e-9613-4b80-b19a-87eb2f04cafd>

### 8. Automatización semanal, sin la computadora encendida

El protocolo completo vive en **[`docs/rutina-semanal.md`](docs/rutina-semanal.md)**, en el
repositorio y no dentro de una tarea: antes era una copia pegada en una tarea programada
local y esa copia envejecía sola (siguió diciendo «Reforma 24 ene 2027» meses después de
que esa carrera saliera del plan). Una sola fuente, versionada con el código que describe.

Lo ejecutan tres piezas, y el reparto es deliberado — **lo que necesita la contraseña lo
hace GitHub Actions con secretos cifrados; lo que necesita criterio lo hace Claude**:

| pieza | cuándo | qué hace | credenciales |
|---|---|---|---|
| `.github/workflows/extraer-garmin.yml` | dom 19:10 CDMX | lee el reloj, commitea los datos | **sí** |
| rutina en la nube `Informe 5K semanal` | dom 21:20 CDMX | analiza, decide, reescribe el plan | no |
| `.github/workflows/subir-reloj.yml` | lun 01:10 CDMX | sube la semana al reloj | **sí** |

Nada de esto necesita la Mac encendida, que es el motivo del cambio: la tarea local sólo
corría con la app de Claude abierta.

Puesta en marcha, una sola vez (la contraseña no pasa por el repositorio ni por el chat):

    gh secret set GARMIN_USERNAME --repo AndreyMartinez/garmin-trainer
    gh secret set GARMIN_PASSWORD --repo AndreyMartinez/garmin-trainer

Comprobar a mano, sin esperar al domingo:

    gh workflow run extraer-garmin.yml --ref main
    gh workflow run subir-reloj.yml   --ref main
    gh run list --limit 5

`subir-reloj.yml` no se fía de nadie: antes de subir corre el ensayo y **falla** si
aparece un descanso a golpe de botón fuera de las dos aproximaciones del calentamiento C4,
o si el ensayo no produjo ninguna sesión. La regla del 30-nov-2026 quedó así convertida en
un control automático y no en una buena intención.

Los dos workflows calculan la semana con `date -d monday`, que devuelve el lunes siguiente
o **hoy si hoy ya es lunes**. Por eso un retraso del cron de GitHub —que es habitual y
puede ser de una hora— no se salta el lunes, como sí haría `--semana`, que significa
«mañana». Ambos fijan `TZ=America/Mexico_City`: una carrera del domingo por la noche en
CDMX ya es lunes en UTC y caería en la semana que el informe está cerrando.

#### Distinción que el informe no debe romper

`analiza.py` separa dos cosas que parecen iguales y no lo son:

- **`omitidos`** — días del plan dentro de la cobertura del histórico, sin ninguna actividad.
- **`sin_datos`** — días anteriores a `cobertura_desde`, nunca extraídos. No permiten concluir nada.

Mezclarlas convierte un hueco de extracción en un entrenamiento perdido que quizá sí ocurrió.

## Seguridad

- **Las credenciales nunca se suben.** El patrón es `.env*` con `!.env.example`, no `.env` exacto:
  el Desktop está sincronizado con iCloud y los conflictos dejan copias `nombre 2.ext`. Ya apareció
  un `.env 2` con las credenciales dentro, que la regla exacta no tapaba y un `git add -A` se habría
  llevado. Por lo mismo se ignora el patrón `* [0-9].*`.
- `node_modules/` tampoco se versiona; se reinstala con `npm install`.
- **Los secretos de Actions y el repo público conviven porque ningún workflow se dispara
  desde un PR.** `extraer-garmin.yml` y `subir-reloj.yml` sólo escuchan `schedule` y
  `workflow_dispatch`, nunca `pull_request` ni `pull_request_target`: así los secretos sólo
  los ve una ejecución de la rama por defecto lanzada por el calendario o por alguien con
  permiso de escritura, y no un PR venido de un fork. Si alguna vez se añade un disparador
  de PR a estos workflows, hay que mover la extracción fuera de Actions.
- **La rutina en la nube no lleva conectores.** Se creó con `clear_mcp_connections`, porque
  corre sin supervisión y lee páginas web: no tiene por qué alcanzar el correo ni el Drive.
- **Este repo es público y los datos de entrenamiento van dentro a propósito** (decisión tomada):
  los CSV y `historial_entrenamientos.json` contienen frecuencias cardiacas, ritmos y los nombres
  de las alcaldías donde se corrió. No hay coordenadas. Quien clone el repo ve todo eso.
- Las salidas derivadas no se versionan y se regeneran: `analisis.json`, `informe_5k.html`,
  `plan_web.html`.
- El informe publicado es un artifact **privado**; solo se comparte si tú lo compartes desde el menú de la página.

## Contexto del atleta

Carrera objetivo: **un 5K el 21-mar-2027** en CDMX (2,240 m). La referencia es el 17:47 de
Reforma del 20-sep-2026; la Reforma del 24-ene salió del plan al replanificar el bloque el
17-nov-2026, tras un parón de 21 días. El sub-16 es el proyecto largo.

Dirección declarada el 30-nov-2026, más allá del 5K: **subir el kilometraje por sesión y
apuntar a una media maratón en 2027**, después de marzo. No compite con el sub-16 — la base
aeróbica de un 5K rápido es la misma — y el plan actual ya sube el fondo hasta **22 km** y
el volumen semanal hasta **78 km** en la semana 20. La distancia ya está dentro del bloque;
lo que falta es correrla.

Anclas vigentes, medidas el 1-oct-2026 con banda de pecho (Test A, contrarreloj de 30 min):

| | |
|---|---|
| LT2 | **183 lpm a 3:47/km** — media de los últimos 20 min, que es la definición del protocolo |
| LT1 | 153 lpm — **estimado**, pendiente del Test B |
| FCmax | 194 — **observada**, no medida; pendiente del Test C |

Se entrena **7 días**, con el viernes como día ajustable: el único convertible en descanso
total sin recuperarlo. La fuerza es guiada y va siempre **después** de correr, con 4-6 h de
separación: la máxima el jueves tras la calidad, la pliometría el domingo con las cuestas.
Nunca lunes, miércoles ni viernes — esos días existen para absorber el umbral.
