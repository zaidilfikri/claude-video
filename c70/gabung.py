"""Gabung render, suara dan sari kata jadi video 1080x1920.

python gabung.py --render DIR --suara DIR --font DIR --out video.mp4 [--tanpa-suara] [--pegun 12.5 out.png]
"""
import argparse
import functools
import json
import math
import os
import subprocess
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage, signal
from scipy.io import wavfile

from naskhah import EFEK, HOOK, TUTUP

W, H, FPS = 1080, 1920, 30
YEL, WHT, INK = (255, 214, 51), (255, 255, 255), (12, 14, 18)
A = None


# ------------------------------------------------------------ susunan masa
def timeline(info):
    """Masa datang dari panjang setiap klip suara."""
    clips, caps, shots, t = [], [], [], 0.12

    def say(key, cap, gap):
        nonlocal t
        d = info[key]
        clips.append((key, t))
        words = cap.split()
        n = [len(w) + 1.5 for w in words]
        s = [t + d * sum(n[:i]) / sum(n) for i in range(len(n))] + [t + d]
        k = math.ceil(len(words) / 3)                       # bahagi rata, elak satu patah tertinggal
        cuts = [round(q * len(words) / k) for q in range(k + 1)]
        for i, j in zip(cuts, cuts[1:]):
            caps.append([s[i], s[j] + (min(gap, 0.3) if j == len(words) else 0), words[i:j], s[i:j]])
        t += d + gap
        return t - d - gap

    for k, c in HOOK[:2]:
        say(k, c, 0.14)
    k, c = HOOK[2]
    sweep = say(k, c, 0.30)
    shots.append(dict(kind="hook", t0=0, t1=t, sweep=sweep + 0.25))
    for i, e in enumerate(EFEK):
        t0 = t
        t += 0.22
        say(e["id"] + "_0", e["cap"][0], 0.16)
        on = t - 0.42
        say(e["id"] + "_1", e["cap"][1], 0.34)
        if e["id"] == "volume":
            t += 0.5
        shots.append(dict(kind="fx", i=i, e=e, t0=t0, t1=t, on=on))
    t0 = t
    t += 0.15
    for (k, c), g in zip(TUTUP[:-1], (0.12, 0.35, 0.15, 0.30)):
        say(k, c, g)
    back = t
    say(*TUTUP[-1], 0.02)
    shots.append(dict(kind="end", t0=t0, t1=t, back=back))
    return clips, caps, shots, t


def timeline_penuh(info):
    """Untuk satu fail suara penuh: masa mula setiap perkataan, dan masa habis di hujung senarai."""
    m, caps, shots = info["mula"], [], []
    order = HOOK + [(f"{e['id']}_{k}", e["cap"][k]) for e in EFEK for k in (0, 1)] + TUTUP
    for q, (key, cap) in enumerate(order):
        words, s = cap.split(), m[key]
        assert len(s) == len(words) + 1, (key, len(s), len(words))
        nxt = m[order[q + 1][0]][0] if q + 1 < len(order) else info["panjang"]
        k = math.ceil(len(words) / 3)
        cuts = [round(i * len(words) / k) for i in range(k + 1)]
        for i, j in zip(cuts, cuts[1:]):
            caps.append([s[i], s[j] if j < len(words) else min(nxt, s[j] + 0.3), words[i:j], s[i:j]])
    cut = [m[e["id"] + "_0"][0] - 0.13 for e in EFEK] + [m["e1_0"][0] - 0.13]
    shots.append(dict(kind="hook", t0=0, t1=cut[0], sweep=m["h3_0"][0] + 0.25))
    for i, e in enumerate(EFEK):
        on = m[e["id"] + "_1"][0] - 0.42
        if e["id"] == "volume":                             # gelak dulu, asap terus keluar
            on = m["volume_0"][-1] + 0.05
        shots.append(dict(kind="fx", i=i, e=e, t0=cut[i], t1=cut[i + 1], on=on))
    shots.append(dict(kind="end", t0=cut[-1], t1=info["panjang"], back=m["e5_0"][0] - 0.05))
    return [("penuh", 0.0)], caps, shots, info["panjang"]


# ------------------------------------------------------------ lukisan
@functools.lru_cache(None)
def font(name, size):
    return ImageFont.truetype(os.path.join(A.font, name + ".ttf"), size)


@functools.lru_cache(8)
def still(name):
    im = np.asarray(Image.open(os.path.join(A.render, name + ".png")).convert("RGB")).astype(np.float32)
    return im


def bloom(im):
    """Cahaya melimpah dari bahagian paling terang, dan bayang sejuk sikit."""
    lum = im.max(axis=2, keepdims=True)
    hot = im * np.clip((lum - 205) / 50, 0, 1)
    small = Image.fromarray(np.clip(hot, 0, 255).astype(np.uint8)).resize((im.shape[1] // 4, im.shape[0] // 4))
    glow = sum(np.asarray(small.filter(ImageFilter.GaussianBlur(r)).resize(
        (im.shape[1], im.shape[0]), Image.BICUBIC)).astype(np.float32) * g for r, g in ((5, 0.5), (18, 0.75), (45, 0.9)))
    k = 1 - np.clip(lum / 120, 0, 1)
    tint = np.array([-5, 2, 9], np.float32) * k + np.array([7, 2, -6], np.float32) * (1 - k)
    return np.clip(im + glow * np.array([1, 0.86, 0.6], np.float32) + tint, 0, 255)


@functools.lru_cache(6)
def delta(cam, i):
    """Beza asap frame i berbanding frame 0 (keadaan dalam gambar penuh), dibesarkan."""
    d = os.path.join(A.render, f"anim_{cam}")
    a, z = (np.asarray(Image.open(os.path.join(d, f"{k:03d}.png")).convert("RGB")).astype(np.float32) for k in (i, 0))
    b, size = a - z, still(cam + "1").shape[1::-1]
    x0, y0, x1, y1 = (0.0, 0.25, 0.62, 0.95) if cam == "volume" else (0.0, 0.33, 0.24, 0.80)
    h, w = b.shape[:2]
    X = np.linspace(0, 1, w)[None, :]
    Y = 1 - np.linspace(0, 1, h)[:, None]

    def edge(v, a, c, soft):
        return np.clip((v - a) / soft, 0, 1) * np.clip((c - v) / soft, 0, 1)
    m = np.clip((x1 - 0.01 - X) / 0.05, 0, 1) * edge(Y, y0 + 0.01, y1 - 0.01, 0.05)
    b *= m[..., None]
    ch = [np.asarray(Image.fromarray(ndimage.gaussian_filter(b[..., c], 0.8)).resize(size, Image.BICUBIC))
          for c in range(3)]
    return np.stack(ch, -1)


@functools.lru_cache(4)
def graded(name):
    return bloom(still(name))


def picture(cam, after, zoom, t_local=0.0):
    name = f"{cam}{int(after)}"
    im = graded(name) if after and cam in ("dof", "wide") else still(name)
    n = {"volume": 54, "wide": 75}.get(cam) if after else None
    if n and os.path.exists(os.path.join(A.render, f"anim_{cam}", f"{n - 1:03d}.png")):
        fade = 12                                          # sambung hujung ke awal
        f = (t_local * 15) % (n - fade)
        i, u = int(f), f % 1
        d = delta(cam, i) * (1 - u) + delta(cam, i + 1) * u
        if f < fade:
            d = d * (f / fade) + delta(cam, min(n - 1, int(f) + n - fade)) * (1 - f / fade)
        im = im + d
    im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
    w, h = im.size
    cw, chh = w / zoom, h / zoom
    return im.transform((W, H), Image.EXTENT, ((w - cw) / 2, (h - chh) / 2, (w + cw) / 2, (h + chh) / 2), Image.BICUBIC)


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def split(before, after, x):
    """Kiri sebelum, kanan selepas, garisan kuning di x."""
    im = before.copy()
    x = int(x)
    if x < W:
        im.paste(after.crop((max(0, x), 0, W, H)), (max(0, x), 0))
    if -30 < x < W + 30:
        glow = Image.new("L", (121, 1))
        glow.putdata([int(150 * math.exp(-((k - 60) / 20) ** 2)) for k in range(121)])
        im.paste(YEL, (x - 60, 0), glow.resize((121, H)))
        ImageDraw.Draw(im).rectangle((x - 3, 0, x + 3, H), fill=(255, 240, 170))
    return im


def outlined(d, xy, s, f, fill, w=9, **k):
    d.text((xy[0], xy[1] + 4), s, font=f, fill=(0, 0, 0), stroke_width=w, stroke_fill=(0, 0, 0), **k)
    d.text(xy, s, font=f, fill=fill, stroke_width=w, stroke_fill=(0, 0, 0), **k)


def caption(im, caps, t):
    for a, b, words, st in caps:
        if a <= t < b:
            d = ImageDraw.Draw(im)
            ws = [w.upper() for w in words]
            size = 78
            while True:
                f = font("cap", size)
                sp = f.getlength(" ") * 1.15
                tot = sum(f.getlength(w) for w in ws) + sp * (len(ws) - 1)
                if tot <= 880 or size < 46:
                    break
                size -= 4
            x = (W - tot) / 2
            cur = max(i for i, s in enumerate(st) if s <= t + 1e-6)
            for i, w in enumerate(ws):
                outlined(d, (x, 1490), w, f, YEL if i == cur else WHT, anchor="lm")
                x += f.getlength(w) + sp
            return


def panel(im, box, r, alpha):
    ov = Image.new("L", im.size, 0)
    ImageDraw.Draw(ov).rounded_rectangle(box, r, fill=int(205 * alpha))
    im.paste(INK, (0, 0), ov)


def card(im, e, i, prog, on, alpha):
    if alpha <= 0:
        return
    base = im.copy()
    panel(im, (64, 190, 764, 400), 30, 1)
    d = ImageDraw.Draw(im)
    d.ellipse((92, 222, 172, 302), fill=YEL)
    d.text((132, 261), str(i + 1), font=font("cap", 50), fill=INK, anchor="mm")
    f1, f2 = font("bold", 46), font("ital", 50)
    a, b = e["nama"]
    while 196 + f1.getlength(a + " ") + f2.getlength(b) > 740:
        f1, f2 = font("bold", f1.size - 2), font("ital", f2.size - 2)
    d.text((196, 262), a, font=f1, fill=WHT, anchor="lm")
    d.text((196 + f1.getlength(a + " "), 259), b, font=f2, fill=YEL, anchor="lm")
    d.text((94, 345), e["nota"], font=font("mono", 27), fill=(200, 205, 212), anchor="lm")
    x0, y0 = 648, 322                                       # suis
    c = tuple(int(p + (q - p) * on) for p, q in zip((92, 97, 106), (255, 176, 32)))
    d.rounded_rectangle((x0, y0, x0 + 86, y0 + 46), 23, fill=c)
    kx = x0 + 5 + 40 * on
    d.ellipse((kx, y0 + 5, kx + 36, y0 + 41), fill=WHT)
    d.rounded_rectangle((94, 380, 94 + 640, 385), 2, fill=(70, 75, 84))
    if prog > 0.01:
        d.rounded_rectangle((94, 380, 94 + 640 * prog, 385), 2, fill=YEL)
    if alpha < 1:
        im.paste(Image.blend(base, im, alpha))


def callout(im, e, p, zoom):
    """Bulatan lukisan tangan dan nota kecil."""
    if p <= 0:
        return
    cx, cy, rx, ry, side = e["bulat"]
    cx, cy = (W / 2 + (cx * W - W / 2) * zoom), (H / 2 + (cy * H - H / 2) * zoom)
    rx, ry = rx * W * zoom, ry * W * zoom
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    n = int(70 * ease(p / 0.55))
    pts = []
    for k in range(n + 1):
        a = -2.0 + 6.9 * k / 70
        g = 1 + 0.05 * k / 70
        pts.append((cx + rx * g * math.cos(a), cy + ry * g * math.sin(a)))
    if len(pts) > 1:
        d.line(pts, fill=(0, 0, 0, 120), width=13, joint="curve")
        d.line(pts, fill=(*YEL, 255), width=7, joint="curve")
    if p > 0.5:
        al = int(255 * ease((p - 0.5) / 0.4))
        s = -1 if side == "atas" else 1
        y0, y1 = cy + s * (ry + 62), cy + s * (ry + 16)
        arrow = [(cx + 22 - 30 * (k / 12) ** 2, y0 + (y1 - y0) * k / 12) for k in range(13)]
        tip = arrow[-1]
        for col, wd in (((0, 0, 0, al // 2), 11), ((255, 255, 255, al), 5)):
            d.line(arrow, fill=col, width=wd, joint="curve")
            d.line([(tip[0] - 12, tip[1] + s * 18), tip, (tip[0] + 20, tip[1] + s * 12)], fill=col, width=wd, joint="curve")
        f = font("hand", 68)
        hw = f.getlength(e["tangan"]) / 2
        tx = min(W - 50 - hw, max(50 + hw, cx))
        d.text((tx, y0 + s * 36), e["tangan"], font=f, fill=(255, 255, 255, al), anchor="mm",
               stroke_width=5, stroke_fill=(0, 0, 0, al))
    im.paste(ov, (0, 0), ov)


def tag(im, s, x, alpha):
    if alpha <= 0:
        return
    f = font("mono", 30)
    w = f.getlength(s) / 2 + 22
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle((x - w, 1322, x + w, 1378), 14, fill=(*INK, int(200 * alpha)))
    d.text((x, 1350), s, font=f, fill=(255, 255, 255, int(255 * alpha)), anchor="mm")
    im.paste(ov, (0, 0), ov)


def title(im, t, alpha, strike, hint):
    """Tajuk hook; `strike` ialah kemajuan garisan potong."""
    if alpha <= 0:
        return
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    outlined(d, (W / 2, 262), "Jangan tulis", font("cap", 74), (*WHT, 255), 7, anchor="mm")
    f = font("ital", 88)
    s = "“bagi nampak real”"
    outlined(d, (W / 2, 364), s, f, (*YEL, 255), 6, anchor="mm")
    if strike > 0:
        w = f.getlength(s) + 30
        d.line(((W - w) / 2, 372, (W - w) / 2 + w * ease(strike), 366), fill=(232, 50, 40, 255), width=11)
    if hint > 0:
        e = ease(hint)
        f = font("bold", 46)
        w = f.getlength("Sebut nama efek dia") / 2 + 34
        y = 478 + 20 * (1 - e)
        d.rounded_rectangle((W / 2 - w, y - 42, W / 2 + w, y + 42), 22, fill=(*YEL, int(255 * e)))
        d.text((W / 2, y), "Sebut nama efek dia", font=f, fill=(*INK, int(255 * e)), anchor="mm")
    if alpha < 1:
        ov.putalpha(ov.getchannel("A").point(lambda v: int(v * alpha)))
    im.paste(ov, (0, 0), ov)


def checklist(im, p, alpha):
    if alpha <= 0:
        return
    base = im.copy()
    panel(im, (64, 180, 1016, 452), 30, 1)
    d = ImageDraw.Draw(im)
    for i, e in enumerate(EFEK):
        x, y = 96 + 462 * (i // 4), 224 + 62 * (i % 4)
        lit = p * 8 > i
        d.text((x, y), str(i + 1), font=font("cap", 34), fill=YEL if lit else (95, 90, 60), anchor="lm")
        d.text((x + 38, y), " ".join(e["nama"]), font=font("bold", 32), fill=WHT if lit else (100, 104, 112), anchor="lm")
    if alpha < 1:
        im.paste(Image.blend(base, im, alpha))


def frame(t, caps, shots):
    s = next((s for s in shots if s["t0"] <= t < s["t1"]), shots[-1])
    if s["kind"] == "hook":
        z = 1.0 + 0.012 * t
        k = (t - s["sweep"]) / 0.6
        x = W / 2 - 14 * math.sin(t * 1.3) if k < 0 else W / 2 * (1 - ease(k)) - 40 * ease(k)
        im = split(picture("wide", 0, z), picture("wide", 1, z, t), x)
        a = ease((t - 0.25) / 0.3) * (1 - ease(k * 2))
        tag(im, "sebelum", 170, a)
        tag(im, "selepas", 910, a)
        title(im, t, 1, (t - 1.15) / 0.35, (t - s["sweep"] + 0.1) / 0.3)
    elif s["kind"] == "fx":
        e, lt = s["e"], t - s["t0"]
        z = 1.0 + 0.085 * lt / (s["t1"] - s["t0"])
        k = (t - s["on"]) / 0.5
        if k <= 0:
            im = picture(e["id"], 0, z)
        elif k >= 1:
            im = picture(e["id"], 1, z, t - s["on"])
        else:
            im = split(picture(e["id"], 0, z), picture(e["id"], 1, z, t - s["on"]), W + 40 - (W + 80) * ease(k))
        callout(im, e, (t - s["on"] - 0.62) / 0.75, z)
        card(im, e, s["i"], ease(k), ease((t - s["on"] + 0.16) / 0.16), ease(lt / 0.18) * ease((s["t1"] - t) / 0.14))
    else:
        # zoom berakhir pada nilai yang sama dengan frame pertama hook
        z = 1.045 - 0.045 * ease((t - s["t0"]) / (s["t1"] - s["t0"]))
        im = picture("wide", 1, z, t - s["t1"] + 200)
        k = (t - s["back"]) / max(0.1, s["t1"] - s["back"] - 0.05)
        if k > 0:
            im = split(picture("wide", 0, z), im, -40 + (W / 2 + 40) * ease(k))
        checklist(im, (t - s["t0"] - 0.9) / 1.7, ease((t - s["t0"]) / 0.25) * (1 - ease(k * 3)))
        title(im, t, ease((k - 0.45) / 0.5), 0, 0)
    caption(im, caps, t)
    return im


# ------------------------------------------------------------ bunyi
def sound(clips, shots, T, sr=44100):
    n = int(T * sr)
    voice, fx = np.zeros(n + sr * 2), np.zeros(n + sr * 2)
    r = np.random.default_rng(3)

    def add(buf, t, w, g):
        i = max(0, int(t * sr))
        w = w[: len(buf) - i]
        buf[i:i + len(w)] += w * g

    for k, t in clips:
        s0, w = wavfile.read(os.path.join(A.suara, k + ".wav"))
        add(voice, t, signal.resample_poly(w / 32768, sr, s0), 1.0)

    def click():
        x = np.arange(int(0.05 * sr)) / sr
        return (np.sin(2 * np.pi * 2100 * x) * np.exp(-x * 190) + r.normal(0, 0.5, len(x)) * np.exp(-x * 420))

    def whoosh(d=0.55):
        x = np.arange(int(d * sr)) / sr / d
        w = signal.sosfilt(signal.butter(2, [500, 5200], "band", fs=sr, output="sos"), r.normal(0, 1, len(x)))
        return w * np.sin(np.pi * x) ** 2

    def pop():
        x = np.arange(int(0.09 * sr)) / sr
        return np.sin(2 * np.pi * (520 * x + 2600 * x ** 2)) * np.exp(-x * 45)

    night = None
    for s in shots:
        if s["kind"] == "hook":
            add(fx, s["sweep"], whoosh(), 0.11)
        elif s["kind"] == "fx":
            add(fx, s["on"] - 0.10, click(), 0.30)
            add(fx, s["on"], whoosh(), 0.11)
            add(fx, s["on"] + 0.9, pop(), 0.12)
            if s["e"]["id"] == "practical":
                night = s["on"]
            if s["e"]["id"] == "volume":                    # enjin empat lejang melahu
                d = s["t1"] - s["on"] + 0.25
                x = np.arange(int(d * sr)) / sr
                e, tt = np.zeros(len(x)), 0.0
                while tt < d - 0.1:
                    q = np.arange(int(0.085 * sr)) / sr
                    b = (np.sin(2 * np.pi * 88 * q) + 0.6 * np.sin(2 * np.pi * 176 * q + 1) + r.normal(0, 0.55, len(q))) * np.exp(-q * 46)
                    i = int(tt * sr)
                    m = min(len(q), len(e) - i)
                    e[i:i + m] += b[:m] * r.uniform(0.8, 1.1)
                    tt += (0.055 if tt < 0.5 else 0.082) * r.uniform(0.96, 1.05)
                e = signal.sosfilt(signal.butter(2, 1500, "low", fs=sr, output="sos"), e)
                e *= np.clip(x / 0.08, 0, 1) * np.clip((d - x) / 0.35, 0, 1)
                add(fx, s["on"] + 0.05, e, 0.08)
        else:
            for i in range(8):
                add(fx, s["t0"] + 0.9 + 1.7 * i / 8, click(), 0.14)
            add(fx, s["back"], whoosh(0.9), 0.09)
    x = np.arange(len(fx)) / sr                              # cengkerik bila malam
    chirp = np.sin(2 * np.pi * 4650 * x) * np.clip(np.sin(2 * np.pi * 27 * x), 0, 1) * (np.sin(2 * np.pi * 1.55 * x) > 0.25)
    chirp += 0.6 * np.sin(2 * np.pi * 5200 * x) * np.clip(np.sin(2 * np.pi * 31 * x), 0, 1) * (np.sin(2 * np.pi * 1.1 * x + 2) > 0.45)
    g = np.clip((x - night) / 0.4, 0, 1) + np.clip((shots[0]["t1"] - x) / 0.3, 0, 1)
    chirp = signal.sosfilt(signal.butter(1, 6000, "low", fs=sr, output="sos"), chirp)
    wind = signal.sosfilt(signal.butter(1, [150, 700], "band", fs=sr, output="sos"), r.normal(0, 1, len(x)))
    fx += chirp * g * 0.011 + wind * 0.012
    mix = (fx if A.tanpa_suara else voice * 0.9 + fx)[:n]
    mix = np.tanh(mix * 1.1)
    return (mix / max(0.5, np.abs(mix).max()) * 0.89 * 32767).astype(np.int16)


def init(a):
    global A
    A = a


def work(job):
    i0, i1, caps, shots, path = job
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-threads", "1",
                          "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for i in range(i0, i1):
        p.stdin.write(frame(i / FPS, caps, shots).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg gagal: " + path)
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("render", "suara", "font", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--tanpa-suara", action="store_true")
    ap.add_argument("--pegun", type=float, nargs="*")
    ap.add_argument("--audio-sahaja", action="store_true", help="guna semula gambar dari --out, tukar bunyi saja")
    A = ap.parse_args()
    info = json.load(open(os.path.join(A.suara, "info.json")))
    clips, caps, shots, T = (timeline_penuh if "mula" in info else timeline)(info)
    if A.pegun is not None:
        for t in A.pegun or [s["t1"] - 0.5 for s in shots]:
            frame(t, caps, shots).save(f"{A.out}_{t:05.2f}.png")
        raise SystemExit
    N = int(T * FPS)
    print("panjang", round(T, 2), "frame", N, flush=True)
    cut = [round(s["t0"] * FPS) for s in shots] + [N]
    jobs = [(a, b, caps, shots, f"{A.out}.part{i:02d}.mp4") for i, (a, b) in enumerate(zip(cut, cut[1:]))]
    vid = A.out + ".bisu.mp4"
    if not (A.audio_sahaja and os.path.exists(vid)):
        with Pool(4, init, (A,)) as pool:
            parts = pool.map(work, jobs, chunksize=1)
        with open(A.out + ".txt", "w") as f:
            f.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", A.out + ".txt", "-c", "copy", vid], check=True)
    wavfile.write(A.out + ".wav", 44100, sound(clips, shots, N / FPS))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", A.out + ".wav", "-c:v", "copy", "-af",
                    "loudnorm=I=-14:TP=-1.5" if not A.tanpa_suara else "anull", "-ar", "44100",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", A.out], check=True)
    print("siap", A.out)
