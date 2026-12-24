# Fuentes de datos — «Robots que Bucean Solos»

© 2026 Héctor Valencia. La app, su código, textos y diseño son obra original.
Los datos de los robots son datos públicos del Programa Internacional Argo,
mostrados con el crédito que Argo pide (abajo). Ninguna llave de API, ningún
secreto y ningún dato personal se usan en la actualización de datos.

## 1. Fuente principal: Programa Argo vía ERDDAP de Ifremer

- Servicio público: `https://erddap.ifremer.fr/erddap`
- Conjuntos usados (los mismos que ya consultaba la v1.1 desde la app):
  - `ArgoFloats` — perfiles con `platform_number, cycle_number, time,
    latitude, longitude, pres, temp, psal`.
  - `ArgoFloats-index` — índice mundial de perfiles (`file, date, latitude,
    longitude, ocean, institution`).
  - `ArgoFloats-synthetic-BGC` — BGC-Argo (oxígeno/clorofila), ver §4.
- Ese servidor no manda permiso CORS, así que el navegador a veces no puede
  leerlo directo. Por eso, desde la v1.2, la copia se hace **del lado del
  repo**: GitHub Actions corre `scripts/actualizar-datos.py` cada 6 horas
  (minuto 17 UTC) o a mano, y guarda `data.json` junto a la app. La app lee
  esa copia propia (mismo origen, sin CORS) y solo como respaldo intenta la
  fuente en vivo / la foto guardada.

### Crédito obligatorio de Argo (textual)

> These data were collected and made freely available by the International
> Argo Program and the national programs that contribute to it
> (https://argo.ucsd.edu, https://www.ocean-ops.org). The Argo Program is
> part of the Global Ocean Observing System.

Cita: Argo (2000). *Argo float data and metadata from Global Data Assembly
Centre (Argo GDAC).* SEANOE. DOI: [10.17882/42182](https://doi.org/10.17882/42182)

Este crédito y el DOI viajan dentro de `data.json` (`credito`, `doi`, `cita`)
para que nunca se pierdan, y deben seguir visibles en la pantalla de Fuentes
de la app.

### Qué se consulta exactamente

Las mismas consultas que la v1.1 (`gulfSurfaceUrl`, `gulfDeepUrl`,
`worldUrl` en `index.html`), replicadas en el script:

| Bloque | Consulta | Ventana |
|---|---|---|
| Golfo superficie | `ArgoFloats`, variables `VARS`, caja lat 18–31, lon −98…−80, `pres` entre 4 y 6 dbar | últimos 45 días |
| Golfo profundidad | `ArgoFloats`, misma caja, `orderByMax("platform_number,pres")` | últimos 45 días |
| Mundo | `ArgoFloats-index`, todo el planeta | últimos 10 días |
| BGC Golfo (opcional) | `ArgoFloats-synthetic-BGC`, misma caja, `pres` 2–10 dbar | últimos 45 días |

La compactación también replica la de la app (`compactSurface`,
`compactDeep`, `compactWorld`): promedio de temperatura/salinidad cerca de
5 m por perfil, presión máxima por robot, y último reporte por robot en el
mundo.

### Reglas si la fuente falla

Ifremer a veces se cae (503/502) o recarga sus conjuntos (404 «unknown
datasetID»); pasó el 2026-12-24 por la mañana UTC, cuando `ArgoFloats` y
`ArgoFloats-synthetic-BGC` aparecían como desconocidos y el índice solo
llegaba al 2026-12-17. Por eso el script:

1. Reintenta 3 veces con espera creciente ante errores de red o 429/5xx.
2. Si algo falla, viene vacío/corrupto o trae mucho menos que la copia
   anterior (menos del 40 % de perfiles del Golfo o de robots del mundo, o
   bajo los mínimos: 10 perfiles/5 robots en el Golfo, 5 de profundidad,
   500 del mundo), **no toca `data.json`**: conserva la última copia buena,
   avisa con `::warning::` en el registro de Actions y sale sin commit.
3. Solo reescribe (de forma atómica) si las filas cambiaron de verdad; que
   cambie solo la fecha no cuenta, así no hay commits vacíos.
4. BGC es opcional: si solo falla BGC, se actualiza lo demás y se conserva
   el BGC anterior con su propia fecha (`bgc_generado`, `bgc_estado`).

El workflow `.github/workflows/actualizar-datos.yml` usa el permiso mínimo
`contents: write`, sin secretos (solo el `GITHUB_TOKEN` automático), con
concurrencia para que dos corridas no se pisen, y commitea únicamente si
`data.json` cambió. Ojo: el horario solo corre en la rama por defecto
(`main`) y GitHub puede pausarlo tras ~60 días sin actividad en el repo;
un commit o correrlo a mano («Run workflow») lo despierta.

## 2. Formato exacto de `data.json`

JSON compacto en una línea (para que pese poco en el celular). Las filas
`gulf` / `deep` / `world` tienen **exactamente el mismo formato que el
`SNAPSHOT` que la v1.1 ya procesa**, para que la app las use tal cual:

```jsonc
{
  "version": 1,
  "generado": "2026-12-24T06:35:00Z",   // ISO 8601 UTC de la última actualización real
  "generated": "2026-12-24T06:35:00Z",  // alias, mismo nombre que SNAPSHOT.generated
  "fuente": {
    "nombre": "Programa Internacional Argo vía ERDDAP de Ifremer",
    "conjuntos": ["ArgoFloats", "ArgoFloats-index", "ArgoFloats-synthetic-BGC"],
    "url": "https://erddap.ifremer.fr/erddap",
    "caja_golfo": {"lat": [18, 31], "lon": [-98, -80], "dias": 45},
    "mundo_dias": 10
    // la copia inicial trae además "nota" explicando su origen
  },
  "credito": "These data were collected and made freely available by …",
  "doi": "10.17882/42182",
  "cita": "Argo (2000). Argo float data and metadata … https://doi.org/10.17882/42182",
  "columnas": {                          // qué significa cada posición
    "gulf":  ["platform_number","cycle_number","time","latitude","longitude",
              "temp_superficie_C","psal_superficie"],
    "deep":  ["platform_number","cycle_number","time","latitude","longitude",
              "pres_max_dbar"],
    "world": ["platform_number","cycle_number","time","latitude","longitude"],
    "bgc":   ["platform_number","cycle_number","time","latitude","longitude",
              "doxy_umol_kg","chla_mg_m3"]
  },
  "conteos": {"robots_golfo": 38, "perfiles_golfo": 298, "profundidad": 38,
              "mundo": 4065, "bgc_perfiles": 0, "bgc_robots": 0},
  "bgc_generado": "2026-12-24T06:35:00Z", // fecha propia del bloque BGC
  "bgc_estado": "ok",                     // o por qué quedó conservado/pendiente

  // [pn, ciclo, time ISO UTC, lat, lon, temp °C|null, psal|null]
  // temp/psal = promedio de muestras 4–6 dbar del perfil, 2 decimales.
  // Ordenado por time ascendente. 45 días, caja del Golfo.
  "gulf":  [["4903551", 258, "2026-12-20T04:49:49Z", 20.7443, -96.5135, 25.28, 36.47]],

  // [pn, ciclo, time, lat, lon, pres_max dbar]  (≈ metros, 1 decimal)
  "deep":  [["4903551", 258, "2026-12-20T04:49:49Z", 20.7443, -96.5135, 2000.0]],

  // [pn, ciclo, time, lat, lon] último reporte de cada robot, 10 días,
  // ordenado del más reciente al más viejo, lat/lon a 3 decimales.
  "world": [["1902808", 30, "2026-12-24T04:34:12Z", -57.082, -47.675]],

  // [pn, ciclo, time, lat, lon, doxy µmol/kg|null, chla mg/m³|null]
  // Promedio 2–10 dbar por perfil; solo perfiles con al menos un valor real.
  // Puede venir [] si la fuente BGC no respondió o no hay BGC en el Golfo.
  "bgc":   []
}
```

Notas para quien lea el archivo en la app:

- `generado` es la fecha de la última actualización **con cambios reales**;
  si la fuente cae, la fecha queda vieja a propósito: es la señal honesta de
  «esta copia es de tal día». Mostrarla siempre junto a los datos.
- `platform_number` es texto de 7 dígitos; `cycle_number` es entero.
- `temp`/`psal`/`doxy`/`chla` pueden ser `null` (el robot no lo midió o el
  valor no pasó calidad): la app debe decir «no viene en la fuente», nunca
  inventar.
- No incluye perfiles completos por profundidad (`profiles` del SNAPSHOT de
  la v1.1): esos se siguen pidiendo en vivo al abrir la ficha de un robot.
- La copia inicial de `data.json` en el repo es la foto real que ya traía la
  v1.1 en `index.html` (generada 2026-12-24T06:35:00Z: 38 robots del Golfo
  contando superficie+profundidad, 298 perfiles, 4 065 robots del mundo,
  BGC vacío pendiente), porque Ifremer estaba caído/recargando al crearla.
  La primera corrida buena de Actions la reemplaza sola.

## 3. Lo honesto de los datos Argo

- La posición es el **último reporte en superficie**, no ubicación en vivo
  bajo el agua.
- La profundidad es aproximada (1 decibar ≈ 1 metro).
- Los robots reportan más o menos cada 10 días; un dato puede tardar en
  publicarse. Fechas futuras o imposibles se descartan al compactar.
- Temperatura/salinidad de «superficie» son el promedio cerca de 5 m, no la
  piel exacta del mar.

## 4. BGC-Argo: oxígeno y clorofila (investigado 2026-12-24)

Hechos verificados en fuentes públicas:

- El conjunto existe en el mismo ERDDAP: **`ArgoFloats-synthetic-BGC`**
  (perfiles «sintéticos» que juntan variables físicas y biogeoquímicas).
  Variables en minúscula estilo ERDDAP, p. ej. `doxy`, `chla`,
  `doxy_adjusted`, `chla_adjusted`, `chla_adjusted_qc`, `pres_adjusted`
  (uso documentado por argopy y por el taller NMFS HackHours 2026 de
  Bio-Argo en R). Unidades Argo: **DOXY = oxígeno disuelto en µmol/kg**,
  **CHLA = clorofila-a en mg/m³**. También hay nitrato, pH, BBP700, CDOM,
  irradiancia, etc., que aquí no se piden para no inflar.
- Calidad: la práctica de argopy acepta banderas QC 1, 2, 5 y 8 para
  variables BGC y prefiere el valor ajustado cuando el modo de datos es
  A/D. Nuestro script simplifica sin inventar: prefiere `*_adjusted` si
  viene, descarta el valor si su bandera ajustada no es 1/2/5/8, y acota
  rangos físicos (doxy 0–600 µmol/kg, chla 0–50 mg/m³). Si el conjunto no
  tuviera alguna variable ajustada, reintenta pidiendo solo `doxy,chla`.
- **Sí hay BGC-Argo en el Golfo de México**: los primeros 4 robots BGC del
  Golfo se desplegaron a fines de 2021 (y más en junio de 2023), con
  sensores de oxígeno, nitrato, pH, clorofila-a y retrodispersión,
  perfilando 0–2 000 m cada ~10 días en el Golfo abierto (>1 000 m de
  columna de agua) — artículo en *Frontiers in Marine Science* (2024),
  «A neural network algorithm for quantifying seawater pH using
  Biogeochemical-Argo floats in the open Gulf of Mexico». Son pocos robots
  y en mar abierto, lejos de la costa de Tampico: puede haber temporadas
  sin ningún BGC dentro de la caja, y eso se muestra como «sin datos»,
  nunca se rellena.
- **No se pudo verificar en vivo el 2026-12-24** cuántos BGC recientes hay
  en la caja: Ifremer estaba recargando y el conjunto respondía 404
  «unknown datasetID». Por eso la copia inicial trae `"bgc": []` con
  `bgc_estado` explicándolo; el script ya incluye la consulta BGC y la
  primera corrida buena dirá el conteo real en `conteos.bgc_robots`.
  El bloque BGC es chico (pocos robots × ~4–5 perfiles en 45 días), así que
  no infla `data.json`.

## 5. Open-Meteo Marine API: licencia y límites (verificado 2026-12-24)

Para una futura función de oleaje/temperatura del mar en Tampico
(`https://marine-api.open-meteo.com/v1/marine`), según las páginas
oficiales de Open-Meteo (términos, licencia y precios, consultadas el
2026-12-24):

- **Los datos son CC BY 4.0** (Attribution 4.0 International): se pueden
  compartir y adaptar, incluso comercialmente, **dando crédito**, enlazando
  la licencia e indicando si hubo cambios. Open-Meteo pide un enlace junto
  a donde se muestren los datos, p. ej.:
  `<a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>`
  (para datos marinos, un texto equivalente tipo «Datos del mar por
  Open-Meteo.com» junto al dato, además del crédito en Fuentes).
- **Pero la API gratuita es solo para uso no comercial.** Los términos lo
  dicen textual: «You may only use the free API services for non-commercial
  purposes». Ejemplos de uso comercial según Open-Meteo: apps/sitios con
  suscripciones o publicidad, productos comerciales o promociones. Una app
  gratuita, sin anuncios ni suscripción, entra en no comercial (como las
  apps privadas/sin fines de lucro o contenido educativo que ellos listan).
  Si «Robots que Bucean Solos» algún día cobra, trae anuncios o se usa para
  vender, hay que pasar a un plan de pago (Standard/Professional/Enterprise,
  con llave y endpoint de cliente) **antes** de seguir usando la API
  gratuita. La licencia CC BY 4.0 de los datos no quita esa condición del
  servicio gratuito: son dos cosas distintas.
- **Límites gratuitos:** menos de 10 000 llamadas/día, 5 000/hora,
  600/minuto y 300 000/mes, por IP y aplicación, sin garantía de
  disponibilidad. Para esta app sobra: basta pedir el dato de Tampico unas
  veces al día y guardarlo en caché (o meterlo en la misma corrida de
  Actions cada 6 h), en vez de que cada celular pregunte por su cuenta.
- Sin garantía de exactitud; en costa la precisión es limitada y **no es
  para navegación**. Si se muestra, que sea como «oleaje aproximado de
  modelo», con su fecha y crédito, igual de honesto que el resto.

Fuentes de esta sección: https://open-meteo.com/en/terms ·
https://open-meteo.com/en/licence · https://open-meteo.com/en/pricing

## 6. Cómo probar el actualizador a mano

```bash
python3 scripts/actualizar-datos.py            # corrida real contra Ifremer
python3 scripts/actualizar-datos.py --base-url http://127.0.0.1:9/erddap \
    --intentos 1 --timeout 3                   # simula fuente caída: conserva
python3 scripts/actualizar-datos.py --fixture-dir CARPETA --salida /tmp/data.json
# CARPETA con superficie.json / profundidad.json / mundo.json / bgc.json
# en formato ERDDAP ({"table": {"rows": [...]}}), para probar sin red.
```

Salida esperada: `ACTUALIZADO …`, `SIN_CAMBIOS …` o `CONSERVADO …`
(siempre código 0; el aviso va a stderr y al registro de Actions).

## 7. Imágenes y QR v1.3

- `img/hero-robot.jpg`, `img/tampico-golfo.jpg` y `img/fondo-profundo.jpg`:
  imágenes creadas para esta app como obra original de Héctor Valencia.
  No son fotos copiadas de terceros ni traen marcas.
- El QR del salón se genera en el propio celular con un codificador QR
  escrito para esta app (modo byte, corrección M): ningún servicio externo
  recibe el enlace del salón.
- El diario de cada robot es un relato construido solo con sus reportes
  reales Argo; edad, próximo reporte y deriva son estimaciones marcadas.
