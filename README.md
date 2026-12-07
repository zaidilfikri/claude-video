# claude-video

Alat edit video ringkas dari command line, guna **FFmpeg** + Python.
Sesuai untuk video TikTok gaya "gambar + teks + suara".

## Pasang

1. Pasang [FFmpeg](https://ffmpeg.org/download.html) (pastikan `ffmpeg` dan `ffprobe` boleh dijalankan dari terminal).
   - Windows: `winget install ffmpeg`
   - macOS: `brew install ffmpeg`
2. Pasang Python 3.9+ dan Pillow:

```bash
pip install -r requirements.txt
```

## Arahan

| Arahan   | Fungsi |
|----------|--------|
| `potong` | Potong video dari masa mula ke masa tamat |
| `gabung` | Gabung beberapa video jadi satu |
| `teks`   | Letak teks / kapsyen atas video |
| `muzik`  | Tambah lagu latar (campur dengan audio asal, atau ganti) |
| `tiktok` | Tukar ke saiz menegak 9:16 (1080x1920) |
| `laju`   | Percepat atau perlahankan video |
| `slaid`  | Buat video dari gambar + teks + suara (fail projek JSON) |

Masa boleh ditulis `75`, `1:15` atau `0:01:15.5`. Taip `python video_edit.py <arahan> -h` untuk semua pilihan.

### Contoh

```bash
# Potong saat 5 hingga 20
python video_edit.py potong input.mp4 --mula 0:05 --tamat 0:20 -o klip.mp4

# Gabung 3 video, hasil saiz TikTok
python video_edit.py gabung a.mp4 b.mp4 c.mp4 --tiktok -o gabung.mp4

# Letak teks di atas, muncul dari saat 1 hingga 4
python video_edit.py teks klip.mp4 --teks "Part 1:\nKisah aku" --posisi atas --mula 1 --tamat 4 -o teks.mp4

# Tambah lagu latar perlahan (volum 15%)
python video_edit.py muzik teks.mp4 --lagu lagu.mp3 --volum 0.15 -o siap.mp4

# Video landskap -> 9:16 dengan latar kabur
python video_edit.py tiktok landskap.mp4 -o menegak.mp4

# 1.5x laju
python video_edit.py laju input.mp4 --kadar 1.5 -o laju.mp4
```

## Mod `slaid` — video TikTok dari gambar

Sediakan satu folder dengan gambar, rakaman suara (voiceover) dan lagu latar, kemudian tulis fail projek
seperti [`contoh/projek.json`](contoh/projek.json):

```json
{
  "suara": "suara.mp3",
  "muzik": "lagu.mp3",
  "volum_muzik": 0.15,
  "babak": [
    { "gambar": "1.jpg", "teks": "Tahun 2015, aku keluar rumah dengan RM50.", "durasi": 4 },
    { "gambar": "2.jpg", "teks": "Kerja pertama aku? Cuci pinggan." },
    { "gambar": "3.jpg", "teks": "Tapi malam tu...", "posisi": "tengah", "kotak": true }
  ]
}
```

```bash
python video_edit.py slaid folder-projek/projek.json -o tiktok.mp4
```

Apa yang berlaku:
- Setiap gambar dipotong supaya penuh skrin 1080x1920, dengan kesan zoom perlahan (Ken Burns).
- Teks putih bergaris hitam dilukis di setiap babak (boleh `atas` / `tengah` / `bawah`, dan `kotak` gelap di belakang).
- Babak tanpa `durasi` berkongsi baki masa suara secara sama rata, jadi video ikut panjang voiceover.
- Peralihan crossfade antara babak, lagu latar diulang dan di-fade-out di hujung.

Pilihan projek lain: `saiz` (lalai `[1080, 1920]`), `zoom` (`true`/`false`), `peralihan` (saat, `0` untuk potong terus),
`posisi_teks`, `kotak`, `saiz_teks`, `fon` (fail `.ttf`), `durasi_lalai` (bila tiada suara, lalai 4s).
Semua laluan fail dalam projek dikira dari folder fail JSON itu.
