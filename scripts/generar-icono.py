#!/usr/bin/env python3
"""Genera el ícono launcher de Android desde el logo propio de la app.

Recrea con PIL el robot flotante del logo SVG de index.html (dibujo original
de la app, sin copiar imágenes de nadie): círculo azul profundo, ola, robot
amarillo con antena verde y burbujas. Salida: mipmap-xxxhdpi/ic_launcher.png
(512×512). © 2026 Héctor Valencia.
"""
import math
import pathlib

from PIL import Image, ImageDraw

S = 512
K = S / 100.0  # el logo SVG vive en un viewBox de 100×100


def xy(x, y):
    return (x * K, y * K)


def box(x0, y0, x1, y1):
    return [x0 * K, y0 * K, x1 * K, y1 * K]


img = Image.new("RGB", (S, S), (4, 38, 59))  # #04263b, theme-color de la app
d = ImageDraw.Draw(img, "RGBA")

# Círculo del logo
d.ellipse(box(3, 3, 97, 97), fill=(8, 61, 99, 255))            # #083d63
d.ellipse(box(3, 3, 97, 97), outline=(255, 210, 63, 255), width=int(3 * K))

# Ola inferior, recortada al círculo
wave = Image.new("RGBA", (S, S), (0, 0, 0, 0))
wd = ImageDraw.Draw(wave)
pts = []
for x in range(8, 93):
    y = 66 - 4 * math.sin((x - 8) / 56.0 * 2 * math.pi)
    pts.append(xy(x, y))
pts += [xy(92, 92), xy(8, 92)]
wd.polygon(pts, fill=(11, 110, 168, 217))                       # #0b6ea8 al 85%
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).ellipse(box(3, 3, 97, 97), fill=255)
img.paste(Image.alpha_composite(img.convert("RGBA"), wave).convert("RGB"),
          (0, 0), mask)
d = ImageDraw.Draw(img, "RGBA")
d.ellipse(box(3, 3, 97, 97), outline=(255, 210, 63, 255), width=int(3 * K))

# Brazos del robot (detrás del cuerpo)
for sign in (-1, 1):
    arm = [xy(50 + sign * 10, 58), xy(50 + sign * 20, 62), xy(50 + sign * 23, 72)]
    d.line(arm, fill=(255, 210, 63, 255), width=int(4 * K), joint="curve")
    d.ellipse(box(50 + sign * 23 - 2, 70, 50 + sign * 23 + 2, 74),
              fill=(255, 210, 63, 255))

# Cuerpo: cápsula amarilla con banda naranja y ojo
d.rounded_rectangle(box(40, 26, 60, 68), radius=10 * K, fill=(255, 210, 63, 255))
d.rectangle(box(40, 40, 60, 47), fill=(255, 122, 89, 255))      # #ff7a59
d.ellipse(box(45.5, 29.5, 54.5, 38.5), fill=(8, 61, 99, 255))

# Antena verde
d.line([xy(50, 26), xy(50, 15)], fill=(46, 230, 168, 255), width=int(3.5 * K))
d.ellipse(box(46, 8, 54, 16), fill=(46, 230, 168, 255))

# Burbujas
for cx, cy, r in ((26, 40, 3.4), (74, 32, 2.6), (70, 48, 2.0)):
    d.ellipse(box(cx - r, cy - r, cx + r, cy + r),
              outline=(191, 227, 245, 255), width=max(2, int(1.8 * K)))

out = (pathlib.Path(__file__).resolve().parent.parent
       / "android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png")
out.parent.mkdir(parents=True, exist_ok=True)
img.save(out, optimize=True)
print("icono", out, out.stat().st_size, "bytes")
