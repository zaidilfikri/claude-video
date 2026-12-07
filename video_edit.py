#!/usr/bin/env python3
"""
video_edit.py — alat edit video ringkas guna FFmpeg.

Arahan:
  potong   Potong (trim) video dari masa mula ke masa tamat
  gabung   Gabung beberapa video jadi satu
  teks     Letak teks (kapsyen) atas video
  muzik    Tambah lagu latar (boleh campur dengan audio asal)
  tiktok   Tukar video ke saiz menegak 9:16 (1080x1920) dengan latar kabur
  laju     Percepat / perlahankan video
  slaid    Buat video TikTok dari gambar + teks + suara (fail projek JSON)

Contoh:
  python video_edit.py potong input.mp4 --mula 0:05 --tamat 0:20 -o klip.mp4
  python video_edit.py slaid projek.json -o tiktok.mp4

Perlu: ffmpeg + ffprobe dalam PATH, dan Pillow (pip install Pillow).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:  # pragma: no cover
    sys.exit("Pillow tiada. Pasang dulu:  pip install Pillow")

FPS = 30
SAIZ_TIKTOK = (1080, 1920)
ENCODE_VIDEO = ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
ENCODE_AUDIO = ["-c:a", "aac", "-b:a", "192k", "-ar", "44100"]

FON_CALON = [
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    # Windows
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    # macOS
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]


# ---------------------------------------------------------------- utiliti

def ralat(msg: str) -> None:
    sys.exit(f"Ralat: {msg}")


def semak_ffmpeg() -> None:
    for prog in ("ffmpeg", "ffprobe"):
        if shutil.which(prog) is None:
            ralat(f"'{prog}' tak jumpa. Pasang FFmpeg dulu (https://ffmpeg.org/download.html).")


def jalan(cmd: list[str]) -> None:
    """Jalankan ffmpeg; tunjuk log hanya bila gagal."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *cmd]
    hasil = subprocess.run(cmd, capture_output=True, text=True)
    if hasil.returncode != 0:
        sys.stderr.write(hasil.stderr)
        ralat("ffmpeg gagal (lihat mesej di atas).")


def probe(fail: str | Path) -> dict:
    hasil = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(fail)],
        capture_output=True, text=True)
    if hasil.returncode != 0:
        ralat(f"Tak boleh baca fail '{fail}'.")
    return json.loads(hasil.stdout)


def durasi(fail: str | Path) -> float:
    return float(probe(fail)["format"]["duration"])


def ada_audio(fail: str | Path) -> bool:
    return any(s["codec_type"] == "audio" for s in probe(fail)["streams"])


def saiz_video(fail: str | Path) -> tuple[int, int]:
    for s in probe(fail)["streams"]:
        if s["codec_type"] == "video":
            w, h = int(s["width"]), int(s["height"])
            rot = int(s.get("tags", {}).get("rotate", 0) or 0)
            for sd in s.get("side_data_list", []):
                rot = int(sd.get("rotation", rot) or rot)
            return (h, w) if abs(rot) in (90, 270) else (w, h)
    ralat(f"Tiada stream video dalam '{fail}'.")
    raise AssertionError


def masa(teks: str) -> float:
    """'83', '1:23', '00:01:23.5' -> saat."""
    try:
        bahagian = [float(x) for x in str(teks).split(":")]
    except ValueError:
        raise argparse.ArgumentTypeError(f"format masa tak sah: {teks!r}")
    saat = 0.0
    for b in bahagian:
        saat = saat * 60 + b
    return saat


def pastikan_wujud(*fail: str | Path) -> None:
    for f in fail:
        if not Path(f).is_file():
            ralat(f"fail tak wujud: {f}")


def genap(n: float) -> int:
    n = int(round(n))
    return n - (n % 2)


# ---------------------------------------------------------------- teks -> PNG

def muat_fon(saiz: int, fon: str | None = None):
    for f in ([fon] if fon else []) + FON_CALON:
        if f and Path(f).is_file():
            return ImageFont.truetype(f, saiz)
    if fon:
        ralat(f"fon tak jumpa: {fon}")
    return ImageFont.load_default(size=saiz)


def balut_teks(teks: str, fon, lebar_max: int, draw: ImageDraw.ImageDraw) -> list[str]:
    baris_akhir: list[str] = []
    for perenggan in teks.split("\n"):
        perkataan = perenggan.split()
        if not perkataan:
            baris_akhir.append("")
            continue
        semasa = perkataan[0]
        for p in perkataan[1:]:
            cuba = f"{semasa} {p}"
            if draw.textlength(cuba, font=fon) <= lebar_max:
                semasa = cuba
            else:
                baris_akhir.append(semasa)
                semasa = p
        baris_akhir.append(semasa)
    return baris_akhir


def buat_png_teks(teks: str, lebar: int, tinggi: int, keluar: Path, *,
                  saiz: int = 64, posisi: str = "bawah", warna: str = "white",
                  kotak: bool = False, fon: str | None = None) -> Path:
    """Lukis teks (gaya TikTok: putih + garis hitam) atas PNG lutsinar sebesar video."""
    img = Image.new("RGBA", (lebar, tinggi), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    f = muat_fon(saiz, fon)
    garis = max(2, saiz // 12)
    baris = balut_teks(teks, f, int(lebar * 0.86), draw)
    jarak = int(saiz * 1.25)
    tinggi_blok = jarak * len(baris)

    if posisi == "atas":
        y0 = int(tinggi * 0.12)
    elif posisi == "tengah":
        y0 = (tinggi - tinggi_blok) // 2
    else:  # bawah — elak kawasan butang/kapsyen TikTok
        y0 = int(tinggi * 0.72) - tinggi_blok // 2

    if kotak and baris:
        lebar_maks = max(draw.textlength(b, font=f) for b in baris)
        pad = saiz // 2
        x1 = (lebar - lebar_maks) / 2 - pad
        draw.rounded_rectangle(
            [x1, y0 - pad, lebar - x1, y0 + tinggi_blok + pad // 2],
            radius=pad, fill=(0, 0, 0, 150))

    for i, b in enumerate(baris):
        y = y0 + i * jarak
        draw.text((lebar / 2, y), b, font=f, fill=warna, anchor="ma",
                  stroke_width=0 if kotak else garis, stroke_fill="black")
    img.save(keluar)
    return keluar


def gambar_cover(sumber: str | Path, lebar: int, tinggi: int, keluar: Path) -> Path:
    """Potong & besarkan gambar supaya penuh skrin (macam CSS object-fit: cover)."""
    with Image.open(sumber) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im = ImageOps.fit(im, (lebar, tinggi), Image.LANCZOS)
        im.save(keluar)
    return keluar


# ---------------------------------------------------------------- arahan

def cmd_potong(a) -> None:
    pastikan_wujud(a.input)
    if a.tamat is not None and a.tamat <= a.mula:
        ralat("--tamat mesti lebih besar dari --mula")
    cmd = ["-ss", f"{a.mula}", "-i", a.input]
    if a.tamat is not None:
        cmd += ["-t", f"{a.tamat - a.mula}"]
    if a.cepat:  # tanpa encode semula — laju tapi potongan ikut keyframe
        cmd += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
    else:
        cmd += [*ENCODE_VIDEO, *ENCODE_AUDIO]
    jalan([*cmd, a.output])


def cmd_gabung(a) -> None:
    pastikan_wujud(*a.input)
    if len(a.input) < 2:
        ralat("perlu sekurang-kurangnya 2 video untuk digabung")
    w, h = SAIZ_TIKTOK if a.tiktok else saiz_video(a.input[0])
    w, h = genap(w), genap(h)

    cmd, penapis, label = [], [], []
    for i, f in enumerate(a.input):
        cmd += ["-i", f]
    idx_senyap = len(a.input)
    cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]

    for i, f in enumerate(a.input):
        penapis.append(
            f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS},format=yuv420p[v{i}]")
        if ada_audio(f):
            penapis.append(f"[{i}:a]aformat=sample_rates=44100:channel_layouts=stereo[a{i}]")
        else:
            penapis.append(f"[{idx_senyap}:a]atrim=0:{durasi(f)},asetpts=PTS-STARTPTS[a{i}]")
        label.append(f"[v{i}][a{i}]")
    penapis.append(f"{''.join(label)}concat=n={len(a.input)}:v=1:a=1[v][a]")

    jalan([*cmd, "-filter_complex", ";".join(penapis), "-map", "[v]", "-map", "[a]",
           *ENCODE_VIDEO, *ENCODE_AUDIO, a.output])


def cmd_teks(a) -> None:
    pastikan_wujud(a.input)
    w, h = saiz_video(a.input)
    with tempfile.TemporaryDirectory() as tmp:
        png = buat_png_teks(a.teks.replace("\\n", "\n"), w, h, Path(tmp) / "teks.png",
                            saiz=a.saiz or max(24, w // 17), posisi=a.posisi,
                            warna=a.warna, kotak=a.kotak, fon=a.fon)
        bila = ""
        if a.mula is not None or a.tamat is not None:
            mula = a.mula or 0
            tamat = a.tamat if a.tamat is not None else 1e9
            bila = f":enable='between(t,{mula},{tamat})'"
        jalan(["-i", a.input, "-i", str(png),
               "-filter_complex", f"[0:v][1:v]overlay=0:0{bila},format=yuv420p[v]",
               "-map", "[v]", "-map", "0:a?", *ENCODE_VIDEO, *ENCODE_AUDIO, a.output])


def cmd_muzik(a) -> None:
    pastikan_wujud(a.input, a.lagu)
    panjang = durasi(a.input)
    fade = min(2.0, panjang / 4)
    lagu = (f"[1:a]volume={a.volum},afade=t=in:d=0.5,"
            f"afade=t=out:st={max(0, panjang - fade)}:d={fade}[m]")
    if ada_audio(a.input) and not a.ganti:
        penapis = f"{lagu};[0:a][m]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        penapis = lagu.replace("[m]", "[a]")
    jalan(["-i", a.input, "-stream_loop", "-1", "-i", a.lagu,
           "-filter_complex", penapis, "-map", "0:v", "-map", "[a]",
           "-t", f"{panjang}", "-c:v", "copy", *ENCODE_AUDIO, a.output])


def cmd_tiktok(a) -> None:
    pastikan_wujud(a.input)
    w, h = SAIZ_TIKTOK
    if a.latar == "hitam":
        penapis = (f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
                   f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[v]")
    elif a.latar == "penuh":
        penapis = (f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                   f"crop={w}:{h},setsar=1[v]")
    else:  # kabur
        penapis = (f"[0:v]split[a][b];"
                   f"[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                   f"boxblur=25:3,eq=brightness=-0.08[bg];"
                   f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];"
                   f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]")
    jalan(["-i", a.input, "-filter_complex", penapis, "-map", "[v]", "-map", "0:a?",
           "-r", str(FPS), *ENCODE_VIDEO, *ENCODE_AUDIO, a.output])


def rantai_atempo(k: float) -> str:
    """atempo hanya terima 0.5–2.0 setiap satu; rantaikan kalau perlu."""
    bahagian = []
    while k > 2.0:
        bahagian.append("atempo=2.0")
        k /= 2.0
    while k < 0.5:
        bahagian.append("atempo=0.5")
        k /= 0.5
    bahagian.append(f"atempo={k:.6f}")
    return ",".join(bahagian)


def cmd_laju(a) -> None:
    pastikan_wujud(a.input)
    if a.kadar <= 0:
        ralat("--kadar mesti lebih dari 0")
    cmd = ["-i", a.input, "-filter:v", f"setpts=PTS/{a.kadar}"]
    if ada_audio(a.input):
        cmd += ["-filter:a", rantai_atempo(a.kadar), *ENCODE_AUDIO]
    jalan([*cmd, *ENCODE_VIDEO, a.output])


# ---------------------------------------------------------------- slaid

def cmd_slaid(a) -> None:
    projek_fail = Path(a.projek)
    pastikan_wujud(projek_fail)
    projek = json.loads(projek_fail.read_text(encoding="utf-8"))
    asas = projek_fail.parent

    def laluan(p):
        return str((asas / p).resolve()) if p else None

    w, h = (genap(x) for x in projek.get("saiz", SAIZ_TIKTOK))
    babak = projek.get("babak") or ralat("projek perlu senarai 'babak'")
    suara, lagu = laluan(projek.get("suara")), laluan(projek.get("muzik"))
    for b in babak:
        pastikan_wujud(laluan(b.get("gambar")) or ralat("setiap babak perlu 'gambar'"))
    pastikan_wujud(*[f for f in (suara, lagu) if f])

    # --- kira durasi setiap babak
    tetap = sum(float(b["durasi"]) for b in babak if "durasi" in b)
    tanpa = [b for b in babak if "durasi" not in b]
    if tanpa:
        if suara:
            baki = durasi(suara) + 0.5 - tetap
            if baki <= 0.5 * len(tanpa):
                ralat("durasi babak yang ditetapkan sudah melebihi panjang suara")
            lalai = baki / len(tanpa)
        else:
            lalai = float(projek.get("durasi_lalai", 4))
    durasi_babak = [float(b.get("durasi", lalai if tanpa else 0)) for b in babak]
    jumlah = sum(durasi_babak)
    T = float(projek.get("peralihan", 0.5))
    T = max(0.0, min(T, min(durasi_babak) / 2))
    zoom = projek.get("zoom", True)
    saiz_teks = int(projek.get("saiz_teks", w // 16))

    print(f"{len(babak)} babak, jumlah {jumlah:.1f}s")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        klip = []
        for i, (b, d) in enumerate(zip(babak, durasi_babak)):
            print(f"  babak {i + 1}: {d:.1f}s")
            panjang = d + (T if i < len(babak) - 1 else 0)  # tambah masa untuk crossfade
            bingkai = max(1, round(panjang * FPS))
            skala = 2 if zoom else 1  # besarkan dulu supaya zoom tak bergegar
            img = gambar_cover(laluan(b["gambar"]), w * skala, h * skala, tmp / f"g{i}.png")

            if zoom:
                masuk = (i % 2 == 0)  # selang-seli zoom masuk / keluar
                z = f"1+0.12*on/{bingkai}" if masuk else f"1.12-0.12*on/{bingkai}"
                vf = (f"zoompan=z='{z}':d={bingkai}:s={w}x{h}:fps={FPS}"
                      f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'")
                cmd = ["-i", str(img)]
            else:
                vf = f"fps={FPS}"
                cmd = ["-loop", "1", "-i", str(img)]

            if b.get("teks"):
                png = buat_png_teks(b["teks"], w, h, tmp / f"t{i}.png", saiz=saiz_teks,
                                    posisi=b.get("posisi", projek.get("posisi_teks", "bawah")),
                                    kotak=b.get("kotak", projek.get("kotak", False)),
                                    fon=laluan(projek.get("fon")))
                cmd += ["-i", str(png)]
                penapis = f"[0:v]{vf},setsar=1[bg];[bg][1:v]overlay=0:0,format=yuv420p[v]"
            else:
                penapis = f"[0:v]{vf},setsar=1,format=yuv420p[v]"
            keluar = tmp / f"k{i}.mp4"
            jalan([*cmd, "-filter_complex", penapis, "-map", "[v]",
                   "-frames:v", str(bingkai), "-r", str(FPS), *ENCODE_VIDEO, str(keluar)])
            klip.append(keluar)

        # --- sambung semua klip (dengan crossfade)
        senyap = tmp / "senyap.mp4"
        cmd = []
        for k in klip:
            cmd += ["-i", str(k)]
        if len(klip) == 1:
            penapis, akhir = "[0:v]null[v]", "[v]"
        elif T > 0:
            bahagian, sebelum, offset = [], "[0:v]", 0.0
            for i in range(1, len(klip)):
                offset += durasi_babak[i - 1]
                lbl = f"[x{i}]"
                bahagian.append(f"{sebelum}[{i}:v]xfade=transition=fade:"
                                f"duration={T}:offset={offset:.3f}{lbl}")
                sebelum = lbl
            penapis, akhir = ";".join(bahagian), sebelum
        else:
            penapis = "".join(f"[{i}:v]" for i in range(len(klip))) + \
                      f"concat=n={len(klip)}:v=1:a=0[v]"
            akhir = "[v]"
        jalan([*cmd, "-filter_complex", penapis, "-map", akhir,
               "-t", f"{jumlah}", *ENCODE_VIDEO, str(senyap)])

        # --- audio: suara + muzik latar
        if not suara and not lagu:
            shutil.copy(senyap, a.output)
        else:
            cmd, input_audio = ["-i", str(senyap)], []
            if suara:
                cmd += ["-i", suara]
                input_audio.append(f"[{len(input_audio) + 1}:a]apad[s]")
            if lagu:
                cmd += ["-stream_loop", "-1", "-i", lagu]
                vol = float(projek.get("volum_muzik", 0.15 if suara else 0.8))
                fade = min(2.0, jumlah / 4)
                input_audio.append(
                    f"[{len(input_audio) + 1}:a]volume={vol},"
                    f"afade=t=out:st={max(0, jumlah - fade)}:d={fade}[m]")
            if suara and lagu:
                campur = ";".join(input_audio) + ";[s][m]amix=inputs=2:duration=longest:normalize=0[a]"
            else:
                campur = input_audio[0].rsplit("[", 1)[0] + "[a]"
            jalan([*cmd, "-filter_complex", campur, "-map", "0:v", "-map", "[a]",
                   "-t", f"{jumlah}", "-c:v", "copy", *ENCODE_AUDIO, a.output])
    print(f"Siap: {a.output}")


# ---------------------------------------------------------------- CLI

def bina_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="video_edit.py",
        description="Alat edit video ringkas (guna FFmpeg).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Masa boleh ditulis sebagai saat (75), mm:ss (1:15) atau hh:mm:ss (0:01:15.5).
            Taip  python video_edit.py <arahan> -h  untuk bantuan setiap arahan."""))
    sub = p.add_subparsers(dest="arahan", required=True, metavar="arahan")

    s = sub.add_parser("potong", help="potong video (trim)")
    s.add_argument("input")
    s.add_argument("--mula", type=masa, default=0.0, help="masa mula (lalai 0)")
    s.add_argument("--tamat", type=masa, help="masa tamat (lalai: hujung video)")
    s.add_argument("--cepat", action="store_true",
                   help="tanpa encode semula (sangat laju, tapi potongan kurang tepat)")
    s.add_argument("-o", "--output", required=True)
    s.set_defaults(fn=cmd_potong)

    s = sub.add_parser("gabung", help="gabung beberapa video")
    s.add_argument("input", nargs="+")
    s.add_argument("--tiktok", action="store_true", help="hasil dalam saiz 1080x1920")
    s.add_argument("-o", "--output", required=True)
    s.set_defaults(fn=cmd_gabung)

    s = sub.add_parser("teks", help="letak teks atas video")
    s.add_argument("input")
    s.add_argument("--teks", required=True, help=r"teks; guna \n untuk baris baru")
    s.add_argument("--posisi", choices=["atas", "tengah", "bawah"], default="bawah")
    s.add_argument("--saiz", type=int, help="saiz huruf (lalai ikut lebar video)")
    s.add_argument("--warna", default="white")
    s.add_argument("--kotak", action="store_true", help="letak kotak gelap di belakang teks")
    s.add_argument("--fon", help="laluan fail fon .ttf")
    s.add_argument("--mula", type=masa, help="teks muncul pada masa ini")
    s.add_argument("--tamat", type=masa, help="teks hilang pada masa ini")
    s.add_argument("-o", "--output", required=True)
    s.set_defaults(fn=cmd_teks)

    s = sub.add_parser("muzik", help="tambah lagu latar")
    s.add_argument("input")
    s.add_argument("--lagu", required=True, help="fail audio (mp3/wav/m4a)")
    s.add_argument("--volum", type=float, default=0.2, help="volum lagu 0.0–1.0 (lalai 0.2)")
    s.add_argument("--ganti", action="store_true", help="buang audio asal, guna lagu sahaja")
    s.add_argument("-o", "--output", required=True)
    s.set_defaults(fn=cmd_muzik)

    s = sub.add_parser("tiktok", help="tukar ke 9:16 (1080x1920)")
    s.add_argument("input")
    s.add_argument("--latar", choices=["kabur", "hitam", "penuh"], default="kabur",
                   help="kabur = latar video kabur, hitam = jalur hitam, penuh = crop penuh skrin")
    s.add_argument("-o", "--output", required=True)
    s.set_defaults(fn=cmd_tiktok)

    s = sub.add_parser("laju", help="ubah kelajuan video")
    s.add_argument("input")
    s.add_argument("--kadar", type=float, required=True,
                   help="2 = dua kali ganda laju, 0.5 = separuh laju")
    s.add_argument("-o", "--output", required=True)
    s.set_defaults(fn=cmd_laju)

    s = sub.add_parser("slaid", help="buat video dari gambar + teks + suara (projek JSON)")
    s.add_argument("projek", help="fail projek .json (lihat contoh/projek.json)")
    s.add_argument("-o", "--output", required=True)
    s.set_defaults(fn=cmd_slaid)
    return p


def main() -> None:
    a = bina_parser().parse_args()
    semak_ffmpeg()
    if hasattr(a, "output"):
        Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    a.fn(a)
    if a.arahan != "slaid":
        print(f"Siap: {a.output}")


if __name__ == "__main__":
    main()
