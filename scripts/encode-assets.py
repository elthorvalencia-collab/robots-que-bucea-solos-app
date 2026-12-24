#!/usr/bin/env python3
"""Prepara los binarios como texto base64 para subirlos con el conector.

El conector de subida solo acepta texto UTF-8, así que iconos, QR, cartel,
ícono launcher e imágenes van en assets.b64.json y el APK firmado en
apk.b64; GitHub Actions los restaura con scripts/decode-assets.py.
La carpeta keys/ (llave y contraseña) jamás entra aquí ni al repo.
© 2026 Héctor Valencia.
"""
import base64
import json
import pathlib

root = pathlib.Path(__file__).resolve().parent.parent
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico"}

candidates = []
for folder in ("icons", "img"):
    base = root / folder
    if base.is_dir():
        candidates += [p for p in sorted(base.rglob("*"))
                       if p.is_file() and p.suffix.lower() in BINARY_SUFFIXES]
candidates += sorted(root.glob("qr-*.png"))
candidates += sorted(root.glob("cartel-*.png"))
launcher = root / "android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png"
if launcher.exists():
    candidates.append(launcher)

manifest = {}
for path in candidates:
    rel = path.relative_to(root).as_posix()
    assert not rel.startswith("keys/"), rel
    manifest[rel] = base64.b64encode(path.read_bytes()).decode("ascii")
    print("asset", rel, path.stat().st_size)

(root / "assets.b64.json").write_text(
    json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
print("assets.b64.json", (root / "assets.b64.json").stat().st_size, "bytes")

apk = root / "robots-que-bucea-solos.apk"
if apk.exists():
    (root / "apk.b64").write_text(
        base64.b64encode(apk.read_bytes()).decode("ascii"), encoding="utf-8")
    print("apk.b64", (root / "apk.b64").stat().st_size, "bytes",
          "desde", apk.stat().st_size, "bytes de APK")
else:
    print("AVISO: no hay robots-que-bucea-solos.apk; compílalo antes con",
          "scripts/build-apk.sh")
