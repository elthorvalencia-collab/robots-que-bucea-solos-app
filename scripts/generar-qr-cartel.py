#!/usr/bin/env python3
"""Genera el QR y el cartel de difusión cuando el link ya esté verificado.

Uso:  python3 scripts/generar-qr-cartel.py [URL]
Sin URL usa la versión web prevista. NO generar el QR final hasta verificar
que el link abre la app v1.2 publicada. Requiere segno o qrcode:
  pip install segno   (o: pip install qrcode)
© 2026 Héctor Valencia.
"""
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

URL = sys.argv[1] if len(sys.argv) > 1 else \
    "https://elthorvalencia-collab.github.io/robots-que-bucea-solos-app/"
root = pathlib.Path(__file__).resolve().parent.parent


def make_qr(url, size=720):
    try:
        import segno
        import io
        buf = io.BytesIO()
        segno.make(url, error="m").save(buf, kind="png", scale=16,
                                        border=2, dark="#04263b")
        buf.seek(0)
        return Image.open(buf).convert("RGB").resize((size, size),
                                                      Image.NEAREST)
    except ImportError:
        pass
    try:
        import qrcode
        img = qrcode.make(url, border=2).convert("RGB")
        return img.resize((size, size), Image.NEAREST)
    except ImportError:
        sys.exit("Falta la librería de QR. Instala una: pip install segno")


def font(size, bold=True):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for folder in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts"):
        path = pathlib.Path(folder) / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


qr = make_qr(URL)
qr_path = root / "qr-robots-que-bucea-solos.png"
qr.save(qr_path, optimize=True)
print("qr", qr_path.name, qr_path.stat().st_size, "bytes ->", URL)

# Cartel vertical 1080×1350 con los colores de la app.
W, H = 1080, 1350
poster = Image.new("RGB", (W, H), (4, 38, 59))
d = ImageDraw.Draw(poster)
for y in range(H):  # degradado azul profundo
    t = y / H
    d.line([(0, y), (W, y)],
           fill=(int(10 - 8 * t), int(91 - 71 * t), int(138 - 107 * t)))

icon_path = root / "android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png"
if icon_path.exists():
    icon = Image.open(icon_path).convert("RGB").resize((240, 240))
    poster.paste(icon, ((W - 240) // 2, 56))

d.text((W // 2, 330), "ROBOTS QUE", font=font(92), anchor="mm",
       fill=(242, 251, 255))
d.text((W // 2, 432), "BUCEAN SOLOS", font=font(92), anchor="mm",
       fill=(255, 210, 63))
d.text((W // 2, 512), "Sigue la flota mundial de robots del océano profundo",
       font=font(34, bold=False), anchor="mm", fill=(191, 227, 245))

card = 560
x0, y0 = (W - card) // 2, 572
d.rounded_rectangle([x0, y0, x0 + card, y0 + card], radius=36,
                    fill=(255, 255, 255))
poster.paste(qr.resize((card - 56, card - 56), Image.NEAREST),
             (x0 + 28, y0 + 28))

d.text((W // 2, y0 + card + 62), "Escanea y entra gratis",
       font=font(46), anchor="mm", fill=(46, 230, 168))
d.text((W // 2, y0 + card + 122), URL.replace("https://", ""),
       font=font(30, bold=False), anchor="mm", fill=(191, 227, 245))
d.text((W // 2, H - 44), "© 2026 Héctor Valencia · Tampico, Tamaulipas",
       font=font(28, bold=False), anchor="mm", fill=(223, 244, 255))

poster_path = root / "cartel-robots-que-bucea-solos.png"
poster.save(poster_path, optimize=True)
print("cartel", poster_path.name, poster_path.stat().st_size, "bytes")
