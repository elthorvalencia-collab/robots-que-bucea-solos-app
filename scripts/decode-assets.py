#!/usr/bin/env python3
"""Decodifica imágenes/APK guardados como texto base64 en el repo.

El conector de subida solo acepta texto UTF-8; los iconos, QR, cartel y el
APK ya firmado con la llave fija de Héctor viajan como base64
(assets.b64.json + apk.b64, generados por scripts/encode-assets.py) y
GitHub Actions los restaura antes de publicar Pages/Release.
La llave y su contraseña NUNCA viajan: el workflow no firma nada.
© 2026 Héctor Valencia.
"""
import base64
import json
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parent.parent
site = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else root / "_site"
site.mkdir(parents=True, exist_ok=True)

manifest_path = root / "assets.b64.json"
if manifest_path.exists():
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for rel, encoded in manifest.items():
        # El ícono launcher vuelve a su sitio en android/, no al sitio web.
        target = (root / rel) if rel.startswith("android/") else (site / rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(encoded))
        print("asset", rel, target.stat().st_size)
else:
    print("AVISO: no hay assets.b64.json; iconos/QR/cartel no se restauran")

apk_b64 = root / "apk.b64"
if apk_b64.exists():
    apk = root / "robots-que-bucea-solos.apk"
    apk.write_bytes(base64.b64decode(apk_b64.read_text(encoding="utf-8")))
    print("apk", apk.stat().st_size)
else:
    print("AVISO: no hay apk.b64; el paso de Release fallará sin APK firmado")
