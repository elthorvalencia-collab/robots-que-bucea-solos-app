#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robots que Bucean Solos — huracanes / tormentas activas (v1.4)
© 2026 Héctor Valencia. Código original; datos públicos NOAA/NHC.

Qué hace:
  Lee el feed público del National Hurricane Center (NHC, NOAA, EE. UU.)
  https://www.nhc.noaa.gov/CurrentStorms.json — sin llave, dominio
  público — y guarda una copia compacta en huracanes.json para la app.
  Va por script/workflow (no directo desde el navegador) porque ese
  feed no garantiza permiso CORS.

Reglas de honestidad y seguridad de datos (mismo patrón que
scripts/actualizar-datos.py):
  - Solo tormentas reales que vengan en el feed. Cero tormentas es un
    resultado válido y honesto (p. ej. en diciembre, fuera de
    temporada): estado "ok" con tormentas [] y su fecha.
  - Si el feed cae, responde corrupto o trae tormentas imposibles de
    leer, NO se toca huracanes.json si ya hay una copia: se conserva la
    última buena y el script sale con código 0 (sin commit en Actions).
  - Si todavía no existe huracanes.json y el feed no responde, se
    escribe una semilla honesta: estado
    "sin_datos_fuente_no_disponible" y tormentas []. Ojo: esa semilla
    NO significa "no hay tormentas"; la app debe revisar "estado"
    antes de decir que el mar está tranquilo.
  - Solo se reescribe si las tormentas cambiaron de verdad (la fecha
    "generado" sola no cuenta como cambio); así no hay commits vacíos
    cada corrida. "generado" es la fecha de la última actualización
    con cambios reales: mostrarla siempre junto a los datos.
  - Escritura atómica (archivo temporal + renombrar).
  - Sin secretos, sin llaves, solo biblioteca estándar de Python 3.
  - No se usa Open-Meteo ni ninguna otra fuente: solo NHC/NOAA.

Formato exacto de huracanes.json:
  {
    "version": 1,
    "estado": "ok" | "sin_datos_fuente_no_disponible",
    "generado": "2026-12-24T09:30:00Z",       // ISO 8601 UTC
    "fuente": {
      "nombre": "National Hurricane Center (NHC), NOAA, EE. UU.",
      "url": "https://www.nhc.noaa.gov/CurrentStorms.json",
      "sitio": "https://www.nhc.noaa.gov/"
    },
    "credito": "Datos públicos del National Hurricane Center (NHC)…",
    "avisoOficial": "Información oficial del NHC/NOAA… no sustituye
                     los avisos oficiales ni a las autoridades locales…",
    "conteo": 1,
    "tormentas": [
      {
        "id": "al092024",                  // id del NHC, tal cual
        "nombre": "HELENE",                // nombre tal cual del feed
        "clasificacion": "Huracán",        // texto en español
        "clasificacionCodigo": "HU",       // código original del NHC
        "cuenca": "Atlántico",             // o Pacífico oriental/central
        "lat": 24.5, "lon": -85.3,         // grados; null si no viene
        "vientoKt": 85,                    // viento sostenido, nudos
        "presionMb": 970,                  // presión central, milibares
        "movimiento": {
          "direccionGrados": 20,           // hacia dónde se mueve
          "velocidadKt": 12,
          "texto": "hacia el NNE a 12 kt"  // listo para mostrar
        },
        "dentroCajaGolfo": true,           // lat 18–31, lon -98…-80;
                                           // null si falta lat/lon.
                                           // Solo es la caja de la app,
                                           // NO una zona oficial de aviso.
        "ultimaActualizacion": "2024-09-26T15:00:00.000Z", // del feed
        "enlaceOficial": "https://www.nhc.noaa.gov/text/…" // aviso
                                           // público del NHC; null si
                                           // el feed no lo trae
      }
    ]
  }
  Cualquier campo que el feed no traiga va en null, nunca inventado.
  En la semilla sin datos va además "nota" con el motivo.

Uso:
  python3 scripts/huracanes.py                    # corrida normal
  python3 scripts/huracanes.py --salida /tmp/huracanes.json
  python3 scripts/huracanes.py --fixture /tmp/CurrentStorms.json
                                                  # sin red, feed guardado
  python3 scripts/huracanes.py --url http://127.0.0.1:9/CurrentStorms.json \
      --intentos 1 --timeout 3                    # simular caída
"""
import argparse
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

# ---------------------------------------------------------------- constantes
URL_NHC = "https://www.nhc.noaa.gov/CurrentStorms.json"
SITIO_NHC = "https://www.nhc.noaa.gov/"
CREDITO_NHC = (
    "Datos públicos del National Hurricane Center (NHC), NOAA, EE. UU. "
    "(dominio público), tomados de su feed CurrentStorms.json: "
    "https://www.nhc.noaa.gov/CurrentStorms.json"
)
AVISO_OFICIAL = (
    "Información oficial del Centro Nacional de Huracanes (NHC/NOAA). "
    "Esta copia es solo para la app y puede ir minutos u horas detrás "
    "del aviso más reciente: no sustituye los avisos oficiales del NHC "
    "ni las indicaciones de las autoridades locales. Ante una tormenta, "
    "sigue el enlace oficial de cada tormenta y a Protección Civil."
)
USER_AGENT = (
    "RobotsQueBuceanSolos/1.4 (+https://www.nhc.noaa.gov; app educativa "
    "de Hector Valencia; copia publica de tormentas activas NHC)"
)

# Misma caja del Golfo que el resto de la app, solo para resaltar.
CAJA_GOLFO = {"lat": (18, 31), "lon": (-98, -80)}

# Códigos de clasificación del NHC -> texto en español. Un código que no
# esté aquí se muestra tal cual, sin inventarle significado.
CLASIFICACIONES = {
    "TD": "Depresión tropical",
    "TS": "Tormenta tropical",
    "HU": "Huracán",
    "MH": "Huracán mayor",
    "STD": "Depresión subtropical",
    "STS": "Tormenta subtropical",
    "PTC": "Ciclón tropical potencial",
    "EX": "Ciclón extratropical",
    "LO": "Sistema de baja presión",
    "WV": "Onda tropical",
    "DB": "Perturbación",
}

CUENCAS = {
    "AT": "Atlántico", "AL": "Atlántico",
    "EP": "Pacífico oriental",
    "CP": "Pacífico central",
}

RUMBOS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
          "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]


class FuenteCaida(Exception):
    """El feed no respondió bien; hay que conservar la copia anterior."""


# ------------------------------------------------------------------ utilidades
def ahora_utc():
    return datetime.now(timezone.utc)


def iso_z(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def a_numero(x):
    """Número del feed (a veces viene como texto) o None si no es válido."""
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return x if math.isfinite(x) else None
    if isinstance(x, str):
        try:
            valor = float(x.strip())
        except ValueError:
            return None
        return valor if math.isfinite(valor) else None
    return None


def entero_o_none(x):
    valor = a_numero(x)
    if valor is None:
        return None
    return int(valor) if float(valor).is_integer() else round(valor, 1)


def coordenada(numerica, texto, positivo, negativo, limite):
    """latitudeNumeric/longitudeNumeric si vienen; si no, parsea el texto
    del feed tipo "24.5N" / "85.3W". None si no se puede leer."""
    valor = a_numero(numerica)
    if valor is None and isinstance(texto, str):
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([NSEW])\s*", texto.upper())
        if m and m.group(2) in (positivo, negativo):
            valor = float(m.group(1))
            if m.group(2) == negativo:
                valor = -valor
    if valor is None or abs(valor) > limite:
        return None
    return round(valor, 3)


def rumbo_texto(grados):
    if grados is None:
        return None
    return RUMBOS[int((grados % 360) / 22.5 + 0.5) % 16]


def texto_movimiento(direccion, velocidad):
    rumbo = rumbo_texto(direccion)
    if rumbo is not None and velocidad is not None:
        return f"hacia el {rumbo} a {velocidad:g} kt"
    if rumbo is not None:
        return f"hacia el {rumbo}"
    if velocidad is not None:
        return f"a {velocidad:g} kt (rumbo no viene en la fuente)"
    return "movimiento no viene en la fuente"


def cuenca_de(tormenta):
    for campo in ("binNumber", "id"):
        valor = tormenta.get(campo)
        if isinstance(valor, str) and len(valor) >= 2:
            cuenca = CUENCAS.get(valor[:2].upper())
            if cuenca:
                return cuenca
    return None


def enlace_oficial(tormenta):
    for campo in ("publicAdvisory", "forecastDiscussion", "forecastAdvisory"):
        bloque = tormenta.get(campo)
        if isinstance(bloque, dict):
            url = bloque.get("url")
            if isinstance(url, str) and url.startswith("https://www.nhc.noaa.gov/"):
                return url
    return None


# ----------------------------------------------------------------- conversión
def convertir_tormenta(cruda):
    """Una tormenta del feed NHC -> formato de la app, o None si no trae
    ni nombre (no se inventa una tormenta sin identificar)."""
    if not isinstance(cruda, dict):
        return None
    nombre = cruda.get("name")
    if not isinstance(nombre, str) or not nombre.strip():
        return None
    codigo = cruda.get("classification")
    codigo = codigo.strip().upper() if isinstance(codigo, str) and codigo.strip() else None
    lat = coordenada(cruda.get("latitudeNumeric"), cruda.get("latitude"),
                     "N", "S", 90)
    lon = coordenada(cruda.get("longitudeNumeric"), cruda.get("longitude"),
                     "E", "W", 180)
    direccion = entero_o_none(cruda.get("movementDir"))
    velocidad = entero_o_none(cruda.get("movementSpeed"))
    if lat is None or lon is None:
        dentro = None
    else:
        dentro = (CAJA_GOLFO["lat"][0] <= lat <= CAJA_GOLFO["lat"][1]
                  and CAJA_GOLFO["lon"][0] <= lon <= CAJA_GOLFO["lon"][1])
    ultima = cruda.get("lastUpdate")
    return {
        "id": cruda.get("id") if isinstance(cruda.get("id"), str) else None,
        "nombre": nombre.strip(),
        "clasificacion": CLASIFICACIONES.get(codigo, codigo)
        if codigo else "sin clasificación en la fuente",
        "clasificacionCodigo": codigo,
        "cuenca": cuenca_de(cruda),
        "lat": lat,
        "lon": lon,
        "vientoKt": entero_o_none(cruda.get("intensity")),
        "presionMb": entero_o_none(cruda.get("pressure")),
        "movimiento": {
            "direccionGrados": direccion,
            "velocidadKt": velocidad,
            "texto": texto_movimiento(direccion, velocidad),
        },
        "dentroCajaGolfo": dentro,
        "ultimaActualizacion": ultima if isinstance(ultima, str) else None,
        "enlaceOficial": enlace_oficial(cruda),
    }


def convertir_feed(datos):
    """Feed CurrentStorms completo -> lista de tormentas de la app.
    [] es válido (sin tormentas activas). Lanza FuenteCaida si el feed
    no trae la lista esperada o trae tormentas ilegibles."""
    if not isinstance(datos, dict) or not isinstance(datos.get("activeStorms"), list):
        raise FuenteCaida("el feed no trae la lista activeStorms esperada")
    crudas = datos["activeStorms"]
    tormentas = [t for t in (convertir_tormenta(c) for c in crudas) if t]
    if crudas and not tormentas:
        raise FuenteCaida(
            f"el feed trae {len(crudas)} tormentas pero ninguna se pudo leer")
    if len(tormentas) < len(crudas):
        print(f"::warning::Se descartaron {len(crudas) - len(tormentas)} "
              "entradas del feed sin nombre legible.", file=sys.stderr)
    # Atlántico/Golfo primero, luego por viento: lo más cercano e intenso
    # arriba para la app. Sin viento conocido va al final de su grupo.
    def clave(t):
        return (0 if t["dentroCajaGolfo"] else 1,
                0 if t["cuenca"] == "Atlántico" else 1,
                -(t["vientoKt"] or 0),
                t["nombre"])
    return sorted(tormentas, key=clave)


def construir_payload(tormentas, generado, estado="ok", nota=None):
    payload = {
        "version": 1,
        "estado": estado,
        "generado": generado,
        "fuente": {
            "nombre": "National Hurricane Center (NHC), NOAA, EE. UU.",
            "url": URL_NHC,
            "sitio": SITIO_NHC,
        },
        "credito": CREDITO_NHC,
        "avisoOficial": AVISO_OFICIAL,
        "conteo": len(tormentas),
        "tormentas": tormentas,
    }
    if nota:
        payload["nota"] = nota
    return payload


# ------------------------------------------------------------------ descarga
def descargar_feed(url, timeout=30, intentos=3, espera_base=5):
    ultimo_error = "sin respuesta"
    for intento in range(1, intentos + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                crudo = resp.read()
            return json.loads(crudo.decode("utf-8"))
        except urllib.error.HTTPError as e:
            ultimo_error = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                raise FuenteCaida(f"HTTP {e.code} en {url}") from e
        except Exception as e:  # red, timeout, JSON corrupto…
            ultimo_error = f"{type(e).__name__}: {e}"
        if intento < intentos:
            espera = espera_base * (3 ** (intento - 1))
            print(f"  aviso: {ultimo_error}; reintento {intento + 1}/{intentos} "
                  f"en {espera} s…", file=sys.stderr)
            time.sleep(espera)
    raise FuenteCaida(f"{ultimo_error} tras {intentos} intentos: {url}")


# -------------------------------------------------------------------- archivo
def leer_anterior(ruta):
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, dict) else None
    except Exception:
        return None


def escribir_atomico(ruta, payload):
    directorio = os.path.dirname(os.path.abspath(ruta))
    os.makedirs(directorio, exist_ok=True)
    texto = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    fd, temporal = tempfile.mkstemp(dir=directorio, prefix=".huracanes-",
                                    suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temporal, 0o644)
        os.replace(temporal, ruta)
    except BaseException:
        try:
            os.unlink(temporal)
        except OSError:
            pass
        raise
    return len(texto.encode("utf-8"))


def conservar_o_semilla(args, anterior, generado, motivo):
    """Feed caído/corrupto: conserva la copia que haya (buena o semilla);
    solo si no existe ninguna escribe la semilla honesta, que NO afirma
    que no haya tormentas."""
    print(f"::warning::Feed NHC no disponible o no confiable: {motivo}.",
          file=sys.stderr)
    if anterior is not None:
        print(f"CONSERVADO: no se modificó {args.salida} "
              f"(estado anterior: {anterior.get('estado')}, "
              f"generado {anterior.get('generado')}, "
              f"conteo {anterior.get('conteo')})")
        return 0
    semilla = construir_payload(
        [], generado, estado="sin_datos_fuente_no_disponible",
        nota=(f"Semilla honesta sin datos: el {generado} el feed del NHC "
              f"no respondió o vino corrupto ({motivo}). Esto NO significa "
              "que no haya tormentas; la próxima corrida buena reemplaza "
              "este archivo sola."))
    tamano = escribir_atomico(args.salida, semilla)
    print(f"SEMILLA: {args.salida} ({tamano} bytes, generado {generado}, "
          "sin datos: el feed no respondió)")
    return 0


# ------------------------------------------------------------------------ main
def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Tormentas activas NHC/NOAA -> huracanes.json")
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser.add_argument("--salida", default=os.path.join(raiz, "huracanes.json"),
                        help="ruta de huracanes.json (defecto: junto al proyecto)")
    parser.add_argument("--url", default=os.environ.get("RBS_NHC_URL", URL_NHC),
                        help="URL del feed (para simular caída en pruebas)")
    parser.add_argument("--fixture", default=None,
                        help="archivo CurrentStorms.json guardado (sin red)")
    parser.add_argument("--ahora", default=None,
                        help="fecha ISO UTC a usar como 'generado' (pruebas)")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--intentos", type=int, default=3)
    args = parser.parse_args(argv)

    cuando = ahora_utc()
    if args.ahora:
        cuando = datetime.strptime(args.ahora, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
    generado = iso_z(cuando)
    anterior = leer_anterior(args.salida)

    try:
        if args.fixture:
            with open(args.fixture, "r", encoding="utf-8") as f:
                datos = json.load(f)
        else:
            print("Consultando NHC/NOAA (CurrentStorms.json)…")
            datos = descargar_feed(args.url, args.timeout, args.intentos)
        tormentas = convertir_feed(datos)
    except FuenteCaida as e:
        return conservar_o_semilla(args, anterior, generado, str(e))
    except Exception as e:
        return conservar_o_semilla(
            args, anterior, generado,
            f"error inesperado ({type(e).__name__}: {e})")

    payload = construir_payload(tormentas, generado)
    if (anterior and anterior.get("estado") == "ok"
            and anterior.get("tormentas") == payload["tormentas"]):
        print("SIN_CAMBIOS: las tormentas son idénticas a la copia actual; "
              "no se reescribe huracanes.json")
        return 0

    tamano = escribir_atomico(args.salida, payload)
    print(f"ACTUALIZADO: {args.salida} ({tamano} bytes, generado {generado})")
    if not tormentas:
        print("  0 tormentas activas en el feed del NHC (válido fuera de "
              "temporada; no es un error)")
    for t in tormentas:
        print(f"  {t['nombre']} ({t['clasificacion']}, {t['cuenca']}) "
              f"lat={t['lat']} lon={t['lon']} viento={t['vientoKt']} kt "
              f"presión={t['presionMb']} mb, {t['movimiento']['texto']}, "
              f"en caja del Golfo: {t['dentroCajaGolfo']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
