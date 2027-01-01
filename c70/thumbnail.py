"""Thumbnail 1080x1920. python thumbnail.py RENDERDIR FONTDIR OUT.png
Teks penting duduk dalam kawasan tengah 3:4, sebab grid profil TikTok potong atas dan bawah."""
import argparse
import sys

from PIL import Image, ImageDraw, ImageEnhance

import gabung as g

r, f, out = sys.argv[1:4]
g.init(argparse.Namespace(render=r, font=f))


def crop(im, z=1.10, dy=40):
    w, h = im.size
    cw, ch = w / z, h / z
    x, y = (w - cw) / 2 + 12, (h - ch) / 2 + dy
    return im.transform((g.W, g.H), Image.EXTENT, (x, y, x + cw, y + ch), Image.BICUBIC)


before = crop(Image.open(f"{r}/wide0.png").convert("RGB"))
before = ImageEnhance.Brightness(ImageEnhance.Color(before).enhance(0.55)).enhance(1.08)
after = crop(Image.fromarray(g.graded("wide1").astype("uint8")))
after = ImageEnhance.Brightness(ImageEnhance.Color(after).enhance(1.18)).enhance(1.22)
im = g.split(before, after, 500)

# gelapkan sikit belakang tajuk supaya teks jelas
sh = Image.new("L", (1, g.H))
sh.putdata([int(165 * max(0, min(1, (700 - y) / 260))) for y in range(g.H)])
im.paste((0, 0, 0), (0, 0), sh.resize(im.size))

d = ImageDraw.Draw(im)
g.outlined(d, (g.W / 2, 392), "8 EFEK", g.font("cap", 232), g.YEL, 16, anchor="mm")
g.outlined(d, (g.W / 2, 562), "BAGI NAMPAK REAL", g.font("cap", 92), g.WHT, 12, anchor="mm")
for s, x, bg, fg in (("SEBELUM", 250, (60, 64, 70), g.WHT), ("SELEPAS", 790, g.YEL, g.INK)):
    ft = g.font("cap", 62)
    w = ft.getlength(s) / 2 + 34
    d.rounded_rectangle((x - w, 1472, x + w, 1572), 26, fill=bg, outline=(0, 0, 0), width=6)
    d.text((x, 1520), s, font=ft, fill=fg, anchor="mm")
im.save(out)
