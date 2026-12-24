# Robots que Bucean Solos — Autoría

- **Obra:** «Robots que Bucean Solos», aplicación web/PWA (`index.html` y
  archivos propios de la carpeta: manifest, service worker, íconos, páginas).
- **Autor y titular:** Héctor Valencia.
- **Fecha de creación:** 2026-12-24 (v1.0). Versión actual: **v1.4 SIN LÍMITES** (2026-12-24)
  (2026-12-24: PWA instalable, perfiles locales con entrada
  invitado/PIN/WhatsApp/Google/Facebook en registro, avisos de favoritos,
  ciencia BGC/huracanes educativo, robot del día, modo escuela, tarjeta PNG,
  planes todo gratis en prueba y kit Play Store sin publicar; sobre la v1.1
  auditada el mismo día).
- **Aviso:** © 2026 Héctor Valencia. Todos los derechos reservados (ver `LICENSE`).

## Qué es original de esta obra

El nombre «Robots que Bucean Solos», el logo y los íconos generados desde él,
el código, los textos en español, el diseño, el mapa esquemático, las
gráficas, la animación de buceo, la tarjeta compartible PNG y el gráfico de
Play Store fueron creados expresamente para esta aplicación. No se copió
ninguna imagen, logo, texto ni código de terceros, y la app no contiene
ninguna llave de API ni secreto: en `js/auth-config.js` solo irían
identificadores públicos de Google/Facebook (hoy vacíos, botón «en registro»).

## Datos de terceros usados con crédito

Los datos de los robots flotantes son datos públicos del Programa Internacional
Argo. La app primero lee su propio `data.json` (mismo sitio, generado de esa
fuente con crédito y fecha) y, si hace falta, consulta el servicio público
ERDDAP de Ifremer (conjuntos `ArgoFloats` y `ArgoFloats-index`). Como ese
servidor no manda el permiso CORS que el navegador exige, la consulta pública
a veces pasa por un puente público (AllOrigins) o un lector público
(r.jina.ai), que solo transportan la consulta: no se manda ningún dato
personal, contraseña ni llave. Oxígeno/clorofila (BGC) solo se muestran si
vienen en los datos cargados. El oleaje de Open-Meteo quedó fuera: su API
gratuita es solo uso no comercial y esta app tendrá planes/patrocinadores. Esos
datos pertenecen a su programa y a los programas nacionales que contribuyen;
esta app solo los muestra con el reconocimiento que Argo pide:

> These data were collected and made freely available by the International
> Argo Program and the national programs that contribute to it
> (https://argo.ucsd.edu, https://www.ocean-ops.org). The Argo Program is
> part of the Global Ocean Observing System.

Cita de los datos: Argo (2000). Argo float data and metadata from Global Data
Assembly Centre (Argo GDAC). SEANOE. https://doi.org/10.17882/42182

El mapa de la app es un dibujo esquemático propio (sin teselas ni librerías
de mapas de terceros); las posiciones de los robots sí son las coordenadas
reales de su último reporte en superficie, no su ubicación en vivo bajo el agua.

Las estimaciones que muestra la app (por ejemplo, cuándo podría volver a
reportar un robot) se marcan siempre como estimación y no son datos oficiales.

## Nota

Este archivo deja constancia de autoría y fecha. No es un registro ante
INDAUTOR ni ante el IMPI; esos trámites se harán cuando Héctor Valencia lo
decida. La consulta informativa en Marcanet 2.0 del IMPI (2026-12-23/24) no
encontró «Robots que Bucean Solos» como denominación exacta, pero eso no es
un dictamen legal de registrabilidad.

## Imágenes v1.4
Las imágenes `img/hero-robot.jpg`, `img/tampico-golfo.jpg` y
`img/fondo-profundo.jpg` fueron creadas para esta app como obra original de
Héctor Valencia; no son fotos copiadas de terceros.
