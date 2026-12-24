#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robots que Bucean Solos — histórico del Golfo (v1.4)
© 2026 Héctor Valencia. Código original; datos públicos del Programa Argo.

Qué hace:
  Consulta el ERDDAP público de Ifremer (conjunto ArgoFloats, el mismo de
  scripts/actualizar-datos.py) y genera historico.json: temperatura cerca
  de la superficie en la caja del Golfo (lat 18–31, lon -98…-80) por
  periodo, para que la app la grafique.

Muestreo honesto y liviano (NO es todo el archivo Argo):
  - Solo dos meses fijos al año por defecto: febrero (invierno) y agosto
    (verano), desde 2010 hasta el año actual. Son 2 consultas por año en
    vez de 12; configurable con --meses (p. ej. --meses 1,4,7,10 para
    trimestres) y --desde/--hasta.
  - Solo muestras con pres <= 10 dbar (aprox. primeros 10 m) y temp
    válida (-3 a 40 °C).
  - Primero se promedia la temp de cada perfil (un robot puede traer
    varias muestras <= 10 dbar y no debe pesar más que otro), y luego
    tempProm/tempMediana se calculan sobre perfiles. n = perfiles.
  - Un periodo sin perfiles queda con n=0 y temperaturas null: hueco
    honesto en la gráfica, nunca un cero inventado.
  - El mes en curso, si es uno de los meses de muestreo, se incluye
    marcado "parcial": true.

Reglas de seguridad de datos (mismo patrón que actualizar-datos.py):
  - Si la fuente cae, responde vacío/corrupto o trae mucho menos que la
    copia anterior, NO se toca historico.json si ya hay una copia: se
    conserva y el script sale con código 0 (sin commit en Actions).
  - Si todavía no existe historico.json y la fuente no responde, se
    escribe una semilla honesta: estado
    "sin_datos_fuente_no_disponible", periodos [] y ninguna cifra
    inventada. La app debe mostrar ese estado, no una gráfica vacía
    como si fuera un dato real.
  - Solo se reescribe si los periodos cambiaron de verdad (la fecha
    "generado" sola no cuenta como cambio).
  - Escritura atómica (archivo temporal + renombrar).
  - Sin secretos, sin llaves, solo biblioteca estándar de Python 3.
  - No se usa Open-Meteo ni ninguna otra fuente: solo Argo/Ifremer.

Formato exacto de historico.json:
  {
    "version": 1,
    "estado": "ok" | "sin_datos_fuente_no_disponible",
    "generado": "2026-12-24T09:30:00Z",      // ISO 8601 UTC
    "fuente": {
      "nombre": "Programa Internacional Argo vía ERDDAP de Ifremer",
      "conjunto": "ArgoFloats",
      "url": "https://erddap.ifremer.fr/erddap",
      "caja_golfo": {"lat": [18, 31], "lon": [-98, -80]},
      "muestreo": "febrero y agosto de cada año, 2010–2026, pres <= 10 dbar…"
    },
    "credito": "These data were collected and made freely available by …",
    "doi": "10.17882/42182",
    "cita": "Argo (2000). Argo float data and metadata … https://doi.org/10.17882/42182",
    "caveat": "Muestreo parcial… robots distintos cada año… no es una
               serie climática oficial…",
    "unidadTemp": "°C",
    "conteos": {"periodos": 34, "periodosConDatos": 33, "perfiles": 1234,
                "muestras": 4567, "robotsDistintos": 210},
    "periodos": [
      {"etiqueta": "ago 2024", "anio": 2024, "mes": 8,
       "mesNombre": "agosto", "fechaInicio": "2024-08-01",
       "fechaFinExclusiva": "2024-09-01", "parcial": false,
       "n": 87, "robots": 31, "nMuestras": 402,
       "tempProm": 29.41, "tempMediana": 29.55,
       "tempMin": 27.9, "tempMax": 30.8}
      // n=0 => tempProm/tempMediana/tempMin/tempMax en null
    ]
  }
  En la semilla sin datos: "periodos": [], "conteos" en ceros y un
  campo "nota" con el motivo. La app debe revisar "estado" antes de
  graficar.

Uso:
  python3 scripts/historico-golfo.py                  # corrida normal
  python3 scripts/historico-golfo.py --meses 1,4,7,10 # trimestres
  python3 scripts/historico-golfo.py --salida /tmp/historico.json
  python3 scripts/historico-golfo.py --fixture /tmp/fixture.json
      # sin red; fixture = {"2024-08": {"table": {"rows": [...] }}, …}
      # o {"2024-08": [filas…]}; un periodo ausente = periodo vacío.
      # Filas en el orden pedido a ERDDAP:
      # platform_number,cycle_number,time,pres,temp
  python3 scripts/historico-golfo.py --base-url http://127.0.0.1:9/erddap \
      --intentos 1 --timeout 3                        # simular caída
"""
import argparse
import json
import math
import os
import re
import statistics
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

# ---------------------------------------------------------------- constantes
BASE_ERDDAP = "https://erddap.ifremer.fr/erddap"
# Solo lo necesario para agregar: lat/lon van como restricción de la caja,
# no se piden de vuelta (respuesta más liviana).
VARS = "platform_number,cycle_number,time,pres,temp"
CREDITO_ARGO = (
    "These data were collected and made freely available by the International "
    "Argo Program and the national programs that contribute to it "
    "(https://argo.ucsd.edu, https://www.ocean-ops.org). The Argo Program is "
    "part of the Global Ocean Observing System."
)
DOI_ARGO = "10.17882/42182"
CITA_ARGO = (
    "Argo (2000). Argo float data and metadata from Global Data Assembly "
    "Centre (Argo GDAC). SEANOE. https://doi.org/10.17882/42182"
)
USER_AGENT = (
    "RobotsQueBuceanSolos/1.4 (+https://argo.ucsd.edu; app educativa de "
    "Hector Valencia; historico publico Argo del Golfo, muestreo feb/ago)"
)

# Misma caja del Golfo que actualizar-datos.py / la app.
CAJA_GOLFO = "latitude%3E=18&latitude%3C=31&longitude%3E=-98&longitude%3C=-80"
PRES_MAX = 10  # dbar, aprox. primeros 10 m
ANIO_DESDE_DEFECTO = 2010
MESES_DEFECTO = (2, 8)  # febrero y agosto: invierno y verano comparables

MESES_NOMBRE = {
    1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo",
    6: "junio", 7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre",
    11: "noviembre", 12: "diciembre",
}
MESES_CORTO = {
    1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun",
    7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic",
}

# Cordura: si lo nuevo trae menos del 40 % de perfiles que la copia buena,
# sospechamos respuesta parcial y conservamos la copia anterior.
FRACCION_MINIMA_VS_ANTERIOR = 0.4
MIN_PERIODOS_CON_DATOS = 4


class FuenteCaida(Exception):
    """La fuente no respondió bien; hay que conservar la copia anterior."""


# ------------------------------------------------------------------ utilidades
def ahora_utc():
    return datetime.now(timezone.utc)


def iso_z(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def numero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def temp_valida(t):
    return numero(t) and -3 <= t <= 40


def pres_valida(p):
    return numero(p) and 0 <= p <= PRES_MAX


def pn_valido(pn):
    return isinstance(pn, str) and re.fullmatch(r"\d{7}", pn) is not None


def fecha_valida(s):
    if not isinstance(s, str):
        return False
    try:
        datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")
        return True
    except ValueError:
        return False


def siguiente_mes(anio, mes):
    return (anio + 1, 1) if mes == 12 else (anio, mes + 1)


def periodos_a_consultar(desde, hasta, meses, cuando):
    """[(anio, mes, parcial)] sin periodos futuros; el mes en curso va
    marcado parcial. Orden cronológico."""
    salida = []
    for anio in range(desde, hasta + 1):
        for mes in sorted(meses):
            inicio = datetime(anio, mes, 1, tzinfo=timezone.utc)
            if inicio > cuando:
                continue
            sig_anio, sig_mes = siguiente_mes(anio, mes)
            fin = datetime(sig_anio, sig_mes, 1, tzinfo=timezone.utc)
            salida.append((anio, mes, fin > cuando))
    return salida


def descripcion_muestreo(desde, hasta, meses):
    nombres = " y ".join(MESES_NOMBRE[m] for m in sorted(meses))
    return (
        f"{nombres} de cada año, {desde}–{hasta}, caja del Golfo "
        f"lat 18–31, lon -98…-80, muestras con pres <= {PRES_MAX} dbar "
        "(aprox. primeros 10 m); promedio por perfil primero y luego "
        "promedio/mediana entre perfiles"
    )


CAVEAT = (
    "Muestreo parcial y educativo: solo los meses indicados de cada año, "
    "no todo el archivo Argo. Cada año hay robots distintos, en lugares "
    "distintos dentro de la caja del Golfo y con cobertura desigual; un "
    "periodo con n chico pesa menos y uno con n=0 es un hueco sin datos, "
    "no una temperatura de cero. La temperatura es cerca de la superficie "
    "(pres <= 10 dbar), no la piel exacta del mar. Esto NO es una serie "
    "climática oficial ni prueba una tendencia: para comparar años, "
    "compara el mismo mes (febrero con febrero, agosto con agosto) y "
    "tómalo como una foto de lo que midieron los robots que andaban ahí."
)


# ---------------------------------------------------------------------- URLs
def url_periodo(base, anio, mes):
    sig_anio, sig_mes = siguiente_mes(anio, mes)
    inicio = f"{anio:04d}-{mes:02d}-01T00:00:00Z"
    fin = f"{sig_anio:04d}-{sig_mes:02d}-01T00:00:00Z"
    return (
        f"{base}/tabledap/ArgoFloats.json?{VARS}"
        f"&time%3E={inicio}&time%3C{fin}&{CAJA_GOLFO}"
        f"&pres%3C={PRES_MAX}"
    )


# ------------------------------------------------------------------ descarga
# ERDDAP responde 404 tanto si la consulta no trae filas como si el
# conjunto no existe; solo el primer caso es un periodo vacío honesto.
_MARCAS_SIN_FILAS = ("no matching", "nrows = 0", "nrows=0", "no data")


def descargar_filas(url, timeout=120, intentos=3, espera_base=5):
    """Descarga una respuesta ERDDAP .json y devuelve table.rows.

    Devuelve [] si ERDDAP dice que la consulta no produjo filas (periodo
    sin robots: hueco honesto). Lanza FuenteCaida ante caída, 429/5xx
    persistente, conjunto desconocido o JSON corrupto.
    """
    ultimo_error = "sin respuesta"
    for intento in range(1, intentos + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                crudo = resp.read()
            datos = json.loads(crudo.decode("utf-8"))
            filas = datos.get("table", {}).get("rows")
            if not isinstance(filas, list):
                raise FuenteCaida(f"respuesta sin table.rows: {url}")
            return filas
        except FuenteCaida:
            raise
        except urllib.error.HTTPError as e:
            ultimo_error = f"HTTP {e.code}"
            if e.code == 404:
                try:
                    cuerpo = e.read().decode("utf-8", "replace").lower()
                except Exception:
                    cuerpo = ""
                if any(marca in cuerpo for marca in _MARCAS_SIN_FILAS):
                    return []
                raise FuenteCaida(f"HTTP 404 (¿conjunto desconocido?) en {url}") from e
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


def filas_de_fixture(fixture, anio, mes):
    """Fixture: {"AAAA-MM": {"table": {"rows": [...]}}} o {"AAAA-MM": [...]}.
    Un periodo ausente es un periodo vacío (n=0), para probar huecos."""
    entrada = fixture.get(f"{anio:04d}-{mes:02d}")
    if entrada is None:
        return []
    if isinstance(entrada, list):
        return entrada
    if isinstance(entrada, dict):
        filas = entrada.get("table", {}).get("rows")
        if isinstance(filas, list):
            return filas
    raise FuenteCaida(f"fixture {anio:04d}-{mes:02d} con formato no válido")


# ----------------------------------------------------------------- agregación
def agregar_periodo(anio, mes, parcial, filas):
    """Filas ERDDAP de un mes -> periodo agregado + robots del periodo.

    Primero promedio por perfil (pn, ciclo, time); luego promedio,
    mediana, mínimo y máximo entre perfiles. n = perfiles con temp
    válida; nMuestras = muestras <= 10 dbar que entraron.
    """
    perfiles = {}
    n_muestras = 0
    for r in filas if isinstance(filas, list) else []:
        if not isinstance(r, list) or len(r) < 5:
            continue
        pn, ciclo, tiempo, pres, temp = r[:5]
        if not pn_valido(pn) or not fecha_valida(tiempo):
            continue
        # La consulta ya acota el mes; si algo viniera fuera, no se cuela.
        if tiempo[:7] != f"{anio:04d}-{mes:02d}":
            continue
        if not pres_valida(pres) or not temp_valida(temp):
            continue
        perfiles.setdefault((pn, ciclo, tiempo), []).append(temp)
        n_muestras += 1

    temps_perfil = [sum(ts) / len(ts) for ts in perfiles.values()]
    robots = {pn for pn, _ciclo, _tiempo in perfiles}
    sig_anio, sig_mes = siguiente_mes(anio, mes)
    periodo = {
        "etiqueta": f"{MESES_CORTO[mes]} {anio}",
        "anio": anio,
        "mes": mes,
        "mesNombre": MESES_NOMBRE[mes],
        "fechaInicio": f"{anio:04d}-{mes:02d}-01",
        "fechaFinExclusiva": f"{sig_anio:04d}-{sig_mes:02d}-01",
        "parcial": bool(parcial),
        "n": len(temps_perfil),
        "robots": len(robots),
        "nMuestras": n_muestras,
        "tempProm": round(sum(temps_perfil) / len(temps_perfil), 2)
        if temps_perfil else None,
        "tempMediana": round(statistics.median(temps_perfil), 2)
        if temps_perfil else None,
        "tempMin": round(min(temps_perfil), 2) if temps_perfil else None,
        "tempMax": round(max(temps_perfil), 2) if temps_perfil else None,
    }
    return periodo, robots


def construir_payload(periodos, robots_distintos, generado, desde, hasta,
                      meses, estado="ok", nota=None):
    payload = {
        "version": 1,
        "estado": estado,
        "generado": generado,
        "fuente": {
            "nombre": "Programa Internacional Argo vía ERDDAP de Ifremer",
            "conjunto": "ArgoFloats",
            "url": BASE_ERDDAP,
            "caja_golfo": {"lat": [18, 31], "lon": [-98, -80]},
            "muestreo": descripcion_muestreo(desde, hasta, meses),
        },
        "credito": CREDITO_ARGO,
        "doi": DOI_ARGO,
        "cita": CITA_ARGO,
        "caveat": CAVEAT,
        "unidadTemp": "°C",
        "conteos": {
            "periodos": len(periodos),
            "periodosConDatos": sum(1 for p in periodos if p["n"] > 0),
            "perfiles": sum(p["n"] for p in periodos),
            "muestras": sum(p["nMuestras"] for p in periodos),
            "robotsDistintos": robots_distintos,
        },
        "periodos": periodos,
    }
    if nota:
        payload["nota"] = nota
    return payload


def validar(periodos, anterior):
    con_datos = [p for p in periodos if p["n"] > 0]
    perfiles = sum(p["n"] for p in periodos)
    if len(con_datos) < MIN_PERIODOS_CON_DATOS or perfiles == 0:
        raise FuenteCaida(
            f"histórico sospechosamente vacío: {len(con_datos)} periodos "
            f"con datos, {perfiles} perfiles")
    if anterior and anterior.get("estado") == "ok":
        antes = (anterior.get("conteos") or {}).get("perfiles") or 0
        if antes and perfiles < FRACCION_MINIMA_VS_ANTERIOR * antes:
            raise FuenteCaida(
                f"histórico parcial: {perfiles} perfiles vs {antes} "
                "de la copia buena")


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
    fd, temporal = tempfile.mkstemp(dir=directorio, prefix=".historico-",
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


def conservar_o_semilla(args, anterior, generado, desde, hasta, meses, motivo):
    """Fuente caída/vacía: conserva la copia que haya (buena o semilla);
    solo si no existe ninguna escribe la semilla honesta sin cifras."""
    print(f"::warning::Fuente no disponible o datos no confiables: {motivo}.",
          file=sys.stderr)
    if anterior is not None:
        print(f"CONSERVADO: no se modificó {args.salida} "
              f"(estado anterior: {anterior.get('estado')}, "
              f"generado {anterior.get('generado')})")
        return 0
    semilla = construir_payload(
        [], 0, generado, desde, hasta, meses,
        estado="sin_datos_fuente_no_disponible",
        nota=(f"Semilla honesta sin cifras: el {generado} la fuente Argo "
              f"(ERDDAP Ifremer) no respondió o vino vacía ({motivo}). "
              "No hay temperaturas inventadas; la próxima corrida buena "
              "reemplaza este archivo sola."))
    tamano = escribir_atomico(args.salida, semilla)
    print(f"SEMILLA: {args.salida} ({tamano} bytes, generado {generado}, "
          "sin periodos: la fuente no respondió)")
    return 0


# ------------------------------------------------------------------------ main
def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Histórico Argo del Golfo (feb/ago) -> historico.json")
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser.add_argument("--salida", default=os.path.join(raiz, "historico.json"),
                        help="ruta de historico.json (defecto: junto al proyecto)")
    parser.add_argument("--base-url", default=os.environ.get("RBS_ERDDAP_BASE",
                                                             BASE_ERDDAP),
                        help="base ERDDAP (para simular caída en pruebas)")
    parser.add_argument("--fixture", default=None,
                        help="archivo JSON de fixture por periodo (sin red)")
    parser.add_argument("--desde", type=int, default=ANIO_DESDE_DEFECTO,
                        help="primer año del muestreo (defecto 2010)")
    parser.add_argument("--hasta", type=int, default=None,
                        help="último año (defecto: año actual UTC)")
    parser.add_argument("--meses", default=",".join(str(m) for m in MESES_DEFECTO),
                        help="meses fijos a muestrear, p. ej. 2,8 o 1,4,7,10")
    parser.add_argument("--ahora", default=None,
                        help="fecha ISO UTC a usar como 'generado' (pruebas)")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--intentos", type=int, default=3)
    parser.add_argument("--pausa", type=float, default=0.3,
                        help="segundos entre consultas (cortesía con Ifremer)")
    args = parser.parse_args(argv)

    try:
        meses = tuple(sorted({int(m) for m in args.meses.split(",") if m.strip()}))
    except ValueError:
        parser.error("--meses debe ser una lista como 2,8")
    if not meses or any(m < 1 or m > 12 for m in meses):
        parser.error("--meses debe traer meses entre 1 y 12")

    cuando = ahora_utc()
    if args.ahora:
        cuando = datetime.strptime(args.ahora, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
    generado = iso_z(cuando)
    desde = args.desde
    hasta = args.hasta if args.hasta is not None else cuando.year
    if hasta < desde:
        parser.error("--hasta no puede ser menor que --desde")
    anterior = leer_anterior(args.salida)
    a_consultar = periodos_a_consultar(desde, hasta, meses, cuando)

    try:
        fixture = None
        if args.fixture:
            with open(args.fixture, "r", encoding="utf-8") as f:
                fixture = json.load(f)
            if not isinstance(fixture, dict):
                raise FuenteCaida("fixture no es un objeto JSON por periodo")

        periodos = []
        robots_todos = set()
        for i, (anio, mes, parcial) in enumerate(a_consultar):
            if fixture is not None:
                filas = filas_de_fixture(fixture, anio, mes)
            else:
                print(f"Consultando ERDDAP Ifremer ({MESES_CORTO[mes]} {anio}, "
                      f"{i + 1}/{len(a_consultar)})…")
                filas = descargar_filas(url_periodo(args.base_url, anio, mes),
                                        args.timeout, args.intentos)
                if args.pausa > 0 and i + 1 < len(a_consultar):
                    time.sleep(args.pausa)
            periodo, robots = agregar_periodo(anio, mes, parcial, filas)
            periodos.append(periodo)
            robots_todos |= robots
            print(f"  {periodo['etiqueta']}: n={periodo['n']} perfiles, "
                  f"{periodo['robots']} robots, "
                  f"tempProm={periodo['tempProm']}")

        validar(periodos, anterior)
    except FuenteCaida as e:
        return conservar_o_semilla(args, anterior, generado, desde, hasta,
                                   meses, str(e))
    except Exception as e:
        return conservar_o_semilla(
            args, anterior, generado, desde, hasta, meses,
            f"error inesperado ({type(e).__name__}: {e})")

    payload = construir_payload(periodos, len(robots_todos), generado,
                                desde, hasta, meses)
    if (anterior and anterior.get("estado") == "ok"
            and anterior.get("periodos") == payload["periodos"]):
        print("SIN_CAMBIOS: los periodos son idénticos a la copia actual; "
              "no se reescribe historico.json")
        return 0

    tamano = escribir_atomico(args.salida, payload)
    c = payload["conteos"]
    print(f"ACTUALIZADO: {args.salida} ({tamano} bytes, generado {generado})")
    print(f"  {c['periodosConDatos']}/{c['periodos']} periodos con datos, "
          f"{c['perfiles']} perfiles, {c['muestras']} muestras, "
          f"{c['robotsDistintos']} robots distintos "
          f"({descripcion_muestreo(desde, hasta, meses)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
