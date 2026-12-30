# Robots que Bucean Solos v1.8 REGALOS

PWA original de **Héctor Valencia** (© 2026) para seguir los robots flotantes
públicos (Argo) que bucean en el Golfo de México y el mundo, miden el agua y
reportan por satélite, explicados fácil desde Tampico. Posición = último
reporte en superficie, **no** ubicación en vivo.

## Cómo se usa
Servir la carpeta con cualquier servidor estático (o GitHub Pages) y abrir
`index.html`. También abre como archivo suelto con la foto real de datos
incluida, pero PWA/perfiles completos van mejor servida por https.

## Datos: orden de carga
1. Foto real incluida en la app + caché del celular (instantáneo, con fecha).
2. **`data.json` propio, mismo origen** (lo genera el agente de datos).
   Si su fecha `generado` es de hace ≤48 h se usa como fuente principal y no
   se golpea ERDDAP; el botón «Actualizar» también lo lee primero.
3. Cadena de siempre: ERDDAP de Ifremer directo → puente AllOrigins →
   lector r.jina.ai → foto/caché con fecha. Solo consultas públicas:
   sin datos personales, contraseñas ni llaves.

Indicador de frescura/fuente visible arriba, siempre con fecha.

### Formato `data.json` que espera la app (preferido)
```json
{
  "generado": "2026-12-24T12:00:00Z",
  "fuente": "Programa Internacional Argo vía ERDDAP de Ifremer",
  "credito": "These data were collected and made freely available by the International Argo Program...",
  "doi": "10.17882/42182",
  "golfo": {
    "superficie": [["4903551", 258, "2026-12-20T04:49:49Z", 20.74, -96.51, 25.3, 36.5]],
    "profundo":   [["4903551", 258, "2026-12-20T04:49:49Z", 20.74, -96.51, 1998.0]],
    "perfiles":   {"4903551": {"cycle": 258, "time": "...", "lat": 20.74, "lon": -96.51,
                    "type": "S2A", "project": "...", "pi": "...", "center": "AO",
                    "pts": [[1, 25.26, 36.45], [200, 18.1, 36.6]]}},
    "bgc":        [{"pn": "4903551", "time": "...", "lat": 20.74, "lon": -96.51,
                    "doxy": 210.5, "doxyUnit": "µmol/kg", "chla": 0.42, "chlaUnit": "mg/m³"}]
  },
  "mundo": [["4903551", 258, "2026-12-20T04:49:49Z", 20.74, -96.51]]
}
```
- `superficie`: `[pn, ciclo, ISO, lat, lon, tempSup, psalSup, doxy?, chla?]`
  (temp/psal pueden ser `null`).
- `profundo`: `[pn, ciclo, ISO, lat, lon, maxPres]`.
- `perfiles[].pts`: `[pres, temp, psal]`; se usa antes que bajar el perfil.
- `bgc`: solo robots con sensores reales de oxígeno/clorofila; si no viene,
  la app muestra la tarjeta honesta «buscando robots con estos sensores».

La app además es **tolerante**: acepta el formato real del agente de datos
(`generado`, `fuente` objeto, `credito`, `doi`, arreglos arriba
`gulf`/`deep`/`world`/`bgc` con `bgc` = `[pn,ciclo,ISO,lat,lon,doxy_umol_kg,chla_mg_m3]`),
`generated/gulf/deep/world/profiles`
(estilo foto interna), `golfo` como arreglo de superficie, filas como objetos
(`{pn|platform_number, cycle|cycle_number, time, lat|latitude, lon|longitude,
temp, psal, pres|maxPres, doxy, chla}`), `perfiles` como arreglo de objetos
compactos, y estilo ERDDAP `{table:{columnNames,rows}}` o `{rows:[[...]]}`
con orden `platform_number,cycle_number,time,latitude,longitude,pres,temp,psal`.
Mundo estilo índice ERDDAP `[file,date,lat,lon,...]` también se acepta.

## Funciones v1.5 PROPIETARIO
- Salto visual de cine: imágenes originales (robot en el Golfo, costa de Tampico,
  fondo profundo), buceo cinematográfico con capas y luz.
- Cerebro que predice: próximos reportes estimados, deriva promedio y comparación
  de calor del Golfo en 45 días, todo marcado estimación y sin inventar años.
- Adopta tu robot: apodo por perfil, diario-relato con reportes reales y avisos.
- Juego completo: niveles Grumete→Capitán del Golfo→Leyenda, misiones con
  puntos/sonido/vibración, reto semanal, ranking familiar local y álbum de sellos.
- Escuelas y negocios: panel maestro, código y QR de salón generado en la app,
  tarea imprimible y vitrina de patrocinador ejemplo por confirmar.
- Cuentas que te siguen: Google en producción y Facebook registrado a nombre
  de Héctor (activo para el dueño; para todos cuando Meta verifique el
  negocio), respaldo exportar/importar entre celulares sin PIN ni número.
- Precios sin subir: Gratis / Vecino $29 / Familia $49 / Negocio-Escuela $149,
  todo gratis en prueba.

## Funciones v1.2
Todo lo de v1.1 (inicio, mapa Golfo/mundo propio, lista/buscador/filtros,
cerebro, rankings, comparador, ficha con modo buceo/gráficas/voz/compartir,
fuentes) más:

- **PWA instalable**: `manifest.webmanifest`, íconos propios desde el logo
  (192/512/maskable/apple-touch), `sw.js` offline con aviso de actualización,
  `descarga.html`, `privacidad.html`, `terminos.html`,
  `eliminacion-datos.html`, `fuentes.html`.
- **Entrada y perfiles locales separados**: invitado con nombre+avatar,
  usuario personal con PIN (huella SHA-256 con sal, nunca plano, nunca sale
  del celular), WhatsApp (número solo local, se ven últimos 4, sin SMS),
  Google/Facebook vía `js/auth-config.js` (solo IDs públicos ya puestos;
  Facebook sin publicar en Meta hasta verificación del negocio; en WebView
  Android abre la versión web segura).
  Favoritos, sellos, puntos, avisos, último robot y reto **por perfil**;
  favoritos de v1.1 migran al primer perfil sin perderse. Descargar mis
  datos (JSON sin PIN ni número completo) y borrar datos/perfil.
- **Avisos de favoritos**: permiso de notificaciones, revisión al abrir y
  cada 15 min con la app abierta, «ya reportó» y «ya toca que suba»
  (estimación). Sin servidor de avisos: con la app cerrada no se promete.
- **Ciencia**: BGC oxígeno/clorofila solo si viene en los datos; modo
  huracanes educativo con calor real del agua, sin pronósticos propios.
  Oleaje/viento **fuera por licencia**: Open-Meteo gratuito es solo uso no
  comercial (datos CC BY 4.0) y esta app tendrá planes/patrocinadores.
- **Robot del día** determinista desde los datos reales, **modo escuela**
  con reto diario y sellos por perfil, **tarjeta PNG** propia para
  WhatsApp/Facebook.
- **Planes visibles**: Gratis / Vecino $29 / Familia $49 /
  Negocio-Escuela $149 patrocinador del Golfo, **todo gratis en prueba**,
  sin cobros ni datos bancarios; espacios patrocinador ejemplo por confirmar.
- **Kit Play Store** en `play-store/` sin publicar (ver su checklist).

## Estructura (zona app)
- `index.html` — la app (foto real Argo incluida como respaldo).
- `manifest.webmanifest`, `sw.js`, `icons/` — PWA e íconos propios.
- `js/auth-config.js` — IDs públicos de Google/Facebook ya encendidos.
- `descarga.html`, `privacidad.html`, `terminos.html`,
  `eliminacion-datos.html`, `fuentes.html` — páginas públicas.
- `play-store/` — ficha, ícono 512, gráfico 1024×500, privacidad, checklist.
- `kit-para-compartir.md`, `AUTORIA.md`, `LICENSE` — difusión y derechos.
- Fuera de esta zona (otros agentes): `data.json`, `scripts/`, `.github/`,
  `android/`, `keys/`.

## Novedades v1.5 PROPIETARIO
- 🌍 Globo 3D propio en canvas (sin librerías/teselas), flota mundial tocable.
- 🎙️ Voz que conversa: reconocimiento es-MX del navegador con respaldo de
  botones y respuesta hablada; honesto si el celular no lo soporta.
- 📈 Memoria de años: `historico.json` real de Argo (muestreo con caveats).
- 🌀 Huracanes: `huracanes.json`, copia fechada del feed oficial NOAA/NHC
  (dominio público); educativo, no sustituye avisos oficiales SMN/NHC.
- 🌐 Servidor **encendido compartido** (tablas `robots_*` separadas en el
  servidor existente de Héctor; `servidor/schema.sql`) y pagos en activación (`pagos/KIT-PAGOS.md`):
  sin cobrar todavía, todo gratis en prueba. Kit de ventas en `kit-ventas.md`.

## Novedades v1.6

- Intro oficial Héctor Valencia v22.3 al abrir: un solo ovni, música «Brisa del Golfo», sin saludo, final suave, orientación automática vertical/horizontal, sonido al primer toque, botón Saltar y sin bloquear la app. © 2026 Héctor Valencia.

## Novedades v1.7
- Intro oficial Héctor Valencia v22.4: fluida en celular modesto (calidad adaptativa), audio limpio con entrada suave y vertical completa sin zoom exagerado; misma escena, un solo ovni y «Brisa del Golfo». Arregla trabas, audio raro y zoom vertical de la v22.3.

## Novedades v1.8 REGALOS
- 🎁 Códigos de regalo para la familia (orden de Héctor 2026-12-29): en el panel 👑 de dueño genera pases gratis eligiendo plan (Vecino/Familia/Negocio-Escuela), duración (30 días/6 meses/1 año/sin vencimiento), usos y nota; código `HV-XXXX-XXXX` grande con copiar, WhatsApp y compartir mensaje listo; lista de códigos y apagarlos. La familia canjea en Mi perfil → «🎁 Tengo un código de regalo»; el plan queda gratis guardado con su vencimiento. Validación en servidor (`robots_codigos_regalo`, canje atómico, sin reuso de más); código inválido/usado/apagado y sin internet avisan derecho. Todo sigue gratis en prueba.

## Enlaces v1.8
- App web / iPhone: https://elthorvalencia-collab.github.io/robots-que-bucea-solos-app/
- APK Android v1.8: https://github.com/elthorvalencia-collab/robots-que-bucea-solos-app/releases/download/v1.8/robots-que-bucea-solos.apk

## Nota INDAUTOR / IMPI
`AUTORIA.md` deja constancia de autoría y fecha; **no** es registro ante
INDAUTOR ni IMPI. La consulta informativa en Marcanet 2.0 (2026-12-23/24)
no encontró «Robots que Bucean Solos» como denominación exacta, sin que eso
sea dictamen legal. Registrar (obra en INDAUTOR, marca en IMPI) cuando
Héctor lo decida; no se ha registrado ni pagado nada.
