#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robots que Bucean Solos — actualizador de datos (v1.2)
© 2026 Héctor Valencia. Código original; datos públicos del Programa Argo.

Qué hace:
  Consulta el ERDDAP público de Ifremer (conjuntos ArgoFloats y
  ArgoFloats-index, los mismos que usa la app v1.1) y guarda una copia
  compacta en data.json, en el mismo formato de filas que la app ya
  procesa (gulf / deep / world), más BGC opcional (oxígeno/clorofila)
  del conjunto ArgoFloats-synthetic-BGC si la fuente responde.

Reglas de seguridad de datos:
  - Si la fuente cae, responde vacío/corrupto o trae muy pocos datos,
    NO se toca data.json: se conserva la última copia buena y el
    script sale con código 0 (sin commit en GitHub Actions).
  - Solo se reescribe data.json si las filas cambiaron de verdad
    (la fecha "generado" sola no cuenta como cambio).
  - Escritura atómica (archivo temporal + renombrar).
  - Sin secretos, sin llaves, solo biblioteca estándar de Python 3.

Uso:
  python3 scripts/actualizar-datos.py                 # corrida normal
  python3 scripts/actualizar-datos.py --salida /tmp/data.json
  python3 scripts/actualizar-datos.py --fixture-dir DIR   # pruebas sin red
  python3 scripts/actualizar-datos.py --base-url http://127.0.0.1:9/erddap
                                                          # simular caída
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
from datetime import datetime, timedelta, timezone

# ---------------------------------------------------------------- constantes
BASE_ERDDAP = "https://erddap.ifremer.fr/erddap"
VARS = "platform_number,cycle_number,time,latitude,longitude,pres,temp,psal"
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
    "RobotsQueBuceanSolos/1.2 (+https://argo.ucsd.edu; app educativa de "
    "Hector Valencia; consulta publica Argo cada 6 h)"
)

# Caja del Golfo y ventanas: idénticas a las de la app v1.1 (index.html).
CAJA_GOLFO = "latitude%3E=18&latitude%3C=31&longitude%3E=-98&longitude%3C=-80"
DIAS_GOLFO = 45
DIAS_MUNDO = 10

# Umbrales mínimos de cordura: por debajo, se trata como respuesta
# vacía/corrupta y se conserva la copia anterior.
MIN_PERFILES_GOLFO = 10
MIN_ROBOTS_GOLFO = 5
MIN_PROFUNDIDAD = 5
MIN_MUNDO = 500
# Si lo nuevo trae menos del 40 % de robots/mundo que la copia buena,
# sospechamos respuesta parcial y conservamos la copia anterior.
FRACCION_MINIMA_VS_ANTERIOR = 0.4


class FuenteCaida(Exception):
    """La fuente no respondió bien; hay que conservar la copia anterior."""


# ------------------------------------------------------------------ utilidades
def ahora_utc():
    return datetime.now(timezone.utc)


def iso_z(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_dias_atras(dias, base=None):
    return iso_z((base or ahora_utc()) - timedelta(days=dias))


def fecha_valida(s):
    if not isinstance(s, str):
        return False
    try:
        datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")
        return True
    except ValueError:
        return False


def numero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def temp_valida(t):
    return numero(t) and -3 <= t <= 40


def psal_valida(s):
    return numero(s) and 2 <= s <= 42


def pres_valida(p):
    return numero(p) and 0 <= p <= 7000


def pn_valido(pn):
    return isinstance(pn, str) and re.fullmatch(r"\d{7}", pn) is not None


def redondea(x, decimales):
    return round(x, decimales) if numero(x) else None


# ---------------------------------------------------------------------- URLs
# Las mismas consultas que gulfSurfaceUrl/gulfDeepUrl/worldUrl de la v1.1.
def url_golfo_superficie(base, cuando):
    return (
        f"{base}/tabledap/ArgoFloats.json?{VARS}"
        f"&time%3E={iso_dias_atras(DIAS_GOLFO, cuando)}&{CAJA_GOLFO}"
        "&pres%3E=4&pres%3C=6"
    )


def url_golfo_profundidad(base, cuando):
    return (
        f"{base}/tabledap/ArgoFloats.json?{VARS}"
        f"&time%3E={iso_dias_atras(DIAS_GOLFO, cuando)}&{CAJA_GOLFO}"
        '&orderByMax("platform_number,pres")'
    )


def url_mundo(base, cuando):
    return (
        f"{base}/tabledap/ArgoFloats-index.json?"
        "file,date,latitude,longitude,ocean,institution"
        f"&date%3E={iso_dias_atras(DIAS_MUNDO, cuando)}"
        "&latitude%3E=-90&latitude%3C=90&longitude%3E=-180&longitude%3C=180"
    )


def url_bgc(base, cuando, completo=True):
    """BGC-Argo Golfo: oxígeno (doxy) y clorofila (chla) cerca de superficie.

    Se pide la banda 2–10 dbar (los BGC no siempre muestrean justo a 5 m)
    y luego se promedia por perfil. Con completo=True se piden también
    valores ajustados y banderas de calidad; si el conjunto no tuviera
    alguna variable, el llamador reintenta con completo=False.
    """
    variables = "platform_number,cycle_number,time,latitude,longitude,pres,doxy,chla"
    if completo:
        variables += ",doxy_adjusted,doxy_adjusted_qc,chla_adjusted,chla_adjusted_qc"
    return (
        f"{base}/tabledap/ArgoFloats-synthetic-BGC.json?{variables}"
        f"&time%3E={iso_dias_atras(DIAS_GOLFO, cuando)}&{CAJA_GOLFO}"
        "&pres%3E=2&pres%3C=10"
    )


# ------------------------------------------------------------------ descarga
def descargar_filas(url, timeout=120, intentos=3, espera_base=10):
    """Descarga una respuesta ERDDAP .json y devuelve table.rows.

    Reintenta con espera creciente ante 429/5xx o errores de red.
    Lanza FuenteCaida si al final no hay filas utilizables.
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
                # ERDDAP usa 404 cuando la consulta no trae filas.
                raise FuenteCaida(f"HTTP 404 (sin filas) en {url}") from e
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


def filas_de_fixture(directorio, nombre):
    ruta = os.path.join(directorio, nombre)
    with open(ruta, "r", encoding="utf-8") as f:
        datos = json.load(f)
    filas = datos.get("table", {}).get("rows") if isinstance(datos, dict) else None
    if not isinstance(filas, list):
        raise FuenteCaida(f"fixture {nombre} sin table.rows")
    return filas


# ------------------------------------------------- compactación (igual que v1.1)
def compactar_superficie(filas):
    """Filas ERDDAP superficie -> [pn, ciclo, time, lat, lon, tempSup, psalSup].

    Réplica de compactSurface() de la app: promedio de temp/psal de las
    muestras entre 4 y 6 dbar de cada perfil, redondeado a 2 decimales.
    """
    perfiles = {}
    for r in filas if isinstance(filas, list) else []:
        if not isinstance(r, list) or len(r) < 8:
            continue
        pn, ciclo, tiempo, lat, lon, _pres, temp, psal = r[:8]
        if not pn_valido(pn) or not numero(lat) or not numero(lon):
            continue
        if abs(lat) > 90 or abs(lon) > 180 or not fecha_valida(tiempo):
            continue
        clave = (pn, ciclo, tiempo)
        p = perfiles.setdefault(
            clave, {"pn": pn, "ciclo": ciclo, "time": tiempo, "lat": lat,
                    "lon": lon, "temps": [], "psals": []})
        if temp_valida(temp):
            p["temps"].append(temp)
        if psal_valida(psal):
            p["psals"].append(psal)

    def promedio(xs):
        return round(sum(xs) / len(xs), 2) if xs else None

    salida = [[p["pn"], p["ciclo"], p["time"], p["lat"], p["lon"],
               promedio(p["temps"]), promedio(p["psals"])]
              for p in perfiles.values()]
    salida.sort(key=lambda r: (r[2], r[0]))
    return salida


def compactar_profundidad(filas):
    """Filas orderByMax -> [pn, ciclo, time, lat, lon, maxPres] (compactDeep)."""
    salida = []
    for r in filas if isinstance(filas, list) else []:
        if not isinstance(r, list) or len(r) < 6:
            continue
        pn, ciclo, tiempo, lat, lon, pres = r[:6]
        if not pn_valido(pn) or not pres_valida(pres):
            continue
        if not numero(lat) or not numero(lon) or not fecha_valida(tiempo):
            continue
        salida.append([pn, ciclo, tiempo, lat, lon, round(pres, 1)])
    salida.sort(key=lambda r: r[0])
    return salida


_RE_ARCHIVO = re.compile(r"/(\d{7})/profiles/[A-Z]*\1_(\d+)")


def compactar_mundo(filas):
    """Filas del índice -> [pn, ciclo, date, lat, lon], último por robot
    (compactWorld de la v1.1), ordenado del más reciente al más viejo."""
    mundo = {}
    for r in filas if isinstance(filas, list) else []:
        if not isinstance(r, list) or len(r) < 4:
            continue
        archivo, fecha, lat, lon = r[:4]
        if not fecha_valida(fecha) or not numero(lat) or not numero(lon):
            continue
        if abs(lat) > 90 or abs(lon) > 180:
            continue
        m = _RE_ARCHIVO.search(archivo or "")
        if not m:
            continue
        pn = m.group(1)
        fila = [pn, int(m.group(2), 10), fecha, round(lat, 3), round(lon, 3)]
        if pn not in mundo or fecha > mundo[pn][2]:
            mundo[pn] = fila
    return sorted(mundo.values(), key=lambda r: r[2], reverse=True)


def _valor_bgc(crudo, ajustado, qc, minimo, maximo):
    """Prefiere el valor ajustado; descarta banderas de calidad malas.

    Calidad BGC aceptable según la práctica argopy: 1, 2, 5 u 8
    (bueno, probablemente bueno, valor cambiado, interpolado).
    """
    valor = ajustado if numero(ajustado) else crudo
    if numero(ajustado) and qc is not None and str(qc).strip() not in (
            "", "1", "2", "5", "8"):
        # Ajustado con mala bandera: mejor null que un valor dudoso.
        valor = None
    if not numero(valor) or not (minimo <= valor <= maximo):
        return None
    return valor


def compactar_bgc(filas):
    """Filas BGC -> [pn, ciclo, time, lat, lon, doxy, chla] por perfil.

    doxy = oxígeno disuelto en µmol/kg; chla = clorofila-a en mg/m³.
    Promedio de la banda 2–10 dbar; null si el robot no mide eso.
    Solo se conservan perfiles con al menos un valor real.
    """
    perfiles = {}
    for r in filas if isinstance(filas, list) else []:
        if not isinstance(r, list) or len(r) < 8:
            continue
        pn, ciclo, tiempo, lat, lon, _pres, doxy, chla = r[:8]
        doxy_adj = r[8] if len(r) > 8 else None
        doxy_qc = r[9] if len(r) > 9 else None
        chla_adj = r[10] if len(r) > 10 else None
        chla_qc = r[11] if len(r) > 11 else None
        if not pn_valido(pn) or not numero(lat) or not numero(lon):
            continue
        if abs(lat) > 90 or abs(lon) > 180 or not fecha_valida(tiempo):
            continue
        d = _valor_bgc(doxy, doxy_adj, doxy_qc, 0, 600)
        c = _valor_bgc(chla, chla_adj, chla_qc, 0, 50)
        if d is None and c is None:
            continue
        clave = (pn, ciclo, tiempo)
        p = perfiles.setdefault(
            clave, {"pn": pn, "ciclo": ciclo, "time": tiempo, "lat": lat,
                    "lon": lon, "doxy": [], "chla": []})
        if d is not None:
            p["doxy"].append(d)
        if c is not None:
            p["chla"].append(c)

    def promedio(xs, dec):
        return round(sum(xs) / len(xs), dec) if xs else None

    salida = [[p["pn"], p["ciclo"], p["time"], p["lat"], p["lon"],
               promedio(p["doxy"], 1), promedio(p["chla"], 3)]
              for p in perfiles.values()]
    salida.sort(key=lambda r: (r[2], r[0]))
    return salida


# ------------------------------------------------------------------ data.json
def construir_payload(gulf, deep, world, bgc, generado, fuente_extra=None,
                      bgc_generado=None, bgc_estado="ok"):
    robots_golfo = len({r[0] for r in gulf} | {r[0] for r in deep})
    fuente = {
        "nombre": "Programa Internacional Argo vía ERDDAP de Ifremer",
        "conjuntos": ["ArgoFloats", "ArgoFloats-index", "ArgoFloats-synthetic-BGC"],
        "url": "https://erddap.ifremer.fr/erddap",
        "caja_golfo": {"lat": [18, 31], "lon": [-98, -80], "dias": DIAS_GOLFO},
        "mundo_dias": DIAS_MUNDO,
    }
    if fuente_extra:
        fuente.update(fuente_extra)
    return {
        "version": 1,
        "generado": generado,
        "generated": generado,  # alias: mismo nombre que usa SNAPSHOT en v1.1
        "fuente": fuente,
        "credito": CREDITO_ARGO,
        "doi": DOI_ARGO,
        "cita": CITA_ARGO,
        "columnas": {
            "gulf": ["platform_number", "cycle_number", "time", "latitude",
                     "longitude", "temp_superficie_C", "psal_superficie"],
            "deep": ["platform_number", "cycle_number", "time", "latitude",
                     "longitude", "pres_max_dbar"],
            "world": ["platform_number", "cycle_number", "time",
                      "latitude", "longitude"],
            "bgc": ["platform_number", "cycle_number", "time", "latitude",
                    "longitude", "doxy_umol_kg", "chla_mg_m3"],
        },
        "conteos": {
            "robots_golfo": robots_golfo,
            "perfiles_golfo": len(gulf),
            "profundidad": len(deep),
            "mundo": len(world),
            "bgc_perfiles": len(bgc),
            "bgc_robots": len({r[0] for r in bgc}),
        },
        "bgc_generado": bgc_generado or generado,
        "bgc_estado": bgc_estado,
        "gulf": gulf,
        "deep": deep,
        "world": world,
        "bgc": bgc,
    }


def leer_anterior(ruta):
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, dict) else None
    except Exception:
        return None


def filas_iguales(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    return all(a.get(k) == b.get(k) for k in ("gulf", "deep", "world", "bgc"))


def escribir_atomico(ruta, payload):
    directorio = os.path.dirname(os.path.abspath(ruta))
    os.makedirs(directorio, exist_ok=True)
    texto = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    fd, temporal = tempfile.mkstemp(dir=directorio, prefix=".data-", suffix=".tmp")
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


def validar(gulf, deep, world, anterior):
    robots = len({r[0] for r in gulf} | {r[0] for r in deep})
    if len(gulf) < MIN_PERFILES_GOLFO or robots < MIN_ROBOTS_GOLFO:
        raise FuenteCaida(
            f"Golfo sospechosamente vacío: {len(gulf)} perfiles, {robots} robots")
    if len(deep) < MIN_PROFUNDIDAD:
        raise FuenteCaida(f"profundidad sospechosamente vacía: {len(deep)} filas")
    if len(world) < MIN_MUNDO:
        raise FuenteCaida(f"mundo sospechosamente vacío: {len(world)} robots")
    if anterior:
        antes_mundo = len(anterior.get("world") or [])
        antes_golfo = len(anterior.get("gulf") or [])
        if antes_mundo and len(world) < FRACCION_MINIMA_VS_ANTERIOR * antes_mundo:
            raise FuenteCaida(
                f"mundo parcial: {len(world)} vs {antes_mundo} de la copia buena")
        if antes_golfo and len(gulf) < FRACCION_MINIMA_VS_ANTERIOR * antes_golfo:
            raise FuenteCaida(
                f"Golfo parcial: {len(gulf)} vs {antes_golfo} de la copia buena")


# ------------------------------------------------------------------------ main
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[2])
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser.add_argument("--salida", default=os.path.join(raiz, "data.json"),
                        help="ruta de data.json (defecto: junto al proyecto)")
    parser.add_argument("--base-url", default=os.environ.get("RBS_ERDDAP_BASE",
                                                             BASE_ERDDAP),
                        help="base ERDDAP (para simular caída en pruebas)")
    parser.add_argument("--fixture-dir",
                        default=os.environ.get("RBS_FIXTURE_DIR"),
                        help="carpeta con superficie.json/profundidad.json/"
                             "mundo.json/bgc.json en formato ERDDAP (sin red)")
    parser.add_argument("--ahora", default=None,
                        help="fecha ISO UTC a usar como 'generado' (pruebas)")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--intentos", type=int, default=3)
    args = parser.parse_args(argv)

    cuando = ahora_utc()
    if args.ahora:
        cuando = datetime.strptime(args.ahora, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
    generado = iso_z(cuando)
    anterior = leer_anterior(args.salida)

    try:
        if args.fixture_dir:
            filas_sup = filas_de_fixture(args.fixture_dir, "superficie.json")
            filas_prof = filas_de_fixture(args.fixture_dir, "profundidad.json")
            filas_mundo = filas_de_fixture(args.fixture_dir, "mundo.json")
        else:
            print("Consultando ERDDAP Ifremer (Golfo superficie)…")
            filas_sup = descargar_filas(url_golfo_superficie(args.base_url, cuando),
                                        args.timeout, args.intentos)
            print("Consultando ERDDAP Ifremer (Golfo profundidad)…")
            filas_prof = descargar_filas(url_golfo_profundidad(args.base_url, cuando),
                                         args.timeout, args.intentos)
            print("Consultando ERDDAP Ifremer (mundo, índice 10 días)…")
            filas_mundo = descargar_filas(url_mundo(args.base_url, cuando),
                                          args.timeout, args.intentos)

        gulf = compactar_superficie(filas_sup)
        deep = compactar_profundidad(filas_prof)
        world = compactar_mundo(filas_mundo)
        validar(gulf, deep, world, anterior)

        # BGC es opcional: si falla, se conserva el BGC anterior (con su
        # fecha) y el resto sí se actualiza. Nunca inventa valores.
        bgc, bgc_generado, bgc_estado = [], generado, "sin datos BGC en el Golfo"
        try:
            if args.fixture_dir:
                filas_bgc = filas_de_fixture(args.fixture_dir, "bgc.json")
            else:
                print("Consultando ERDDAP Ifremer (BGC Golfo, opcional)…")
                try:
                    filas_bgc = descargar_filas(
                        url_bgc(args.base_url, cuando, completo=True),
                        args.timeout, args.intentos)
                except FuenteCaida:
                    filas_bgc = descargar_filas(
                        url_bgc(args.base_url, cuando, completo=False),
                        args.timeout, 1)
            bgc = compactar_bgc(filas_bgc)
            if bgc:
                bgc_estado = "ok"
        except Exception as e:
            if anterior and anterior.get("bgc"):
                bgc = anterior["bgc"]
                bgc_generado = anterior.get("bgc_generado") or anterior.get(
                    "generado", generado)
                bgc_estado = f"conservado de la copia anterior ({e})"
            else:
                bgc_estado = f"no disponible ({e})"
            print(f"::warning::BGC no actualizado: {bgc_estado}", file=sys.stderr)

    except FuenteCaida as e:
        # La regla de oro: conservar la última copia buena, salir sin commit.
        print(f"::warning::Fuente no disponible o datos no confiables: {e}. "
              f"Se conserva {args.salida} sin tocar.", file=sys.stderr)
        print("CONSERVADO: no se modificó data.json")
        return 0
    except Exception as e:
        print(f"::warning::Error inesperado ({type(e).__name__}: {e}). "
              f"Se conserva {args.salida} sin tocar.", file=sys.stderr)
        print("CONSERVADO: no se modificó data.json")
        return 0

    payload = construir_payload(gulf, deep, world, bgc, generado,
                                bgc_generado=bgc_generado, bgc_estado=bgc_estado)
    if anterior and filas_iguales(anterior, payload):
        print("SIN_CAMBIOS: las filas son idénticas a la copia actual; "
              "no se reescribe data.json")
        return 0

    tamano = escribir_atomico(args.salida, payload)
    c = payload["conteos"]
    print(f"ACTUALIZADO: {args.salida} ({tamano} bytes, generado {generado})")
    print(f"  Golfo: {c['robots_golfo']} robots, {c['perfiles_golfo']} perfiles, "
          f"{c['profundidad']} con profundidad | Mundo: {c['mundo']} robots | "
          f"BGC: {c['bgc_robots']} robots, {c['bgc_perfiles']} perfiles "
          f"({bgc_estado})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
