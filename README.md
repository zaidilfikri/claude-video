# claude-video

Video *kinetic typography* (gaya sinematik merah/hitam) yang dibina dengan **HTML + CSS + JavaScript**, kemudian dirender ke MP4 untuk TikTok / Reels / Shorts (1080×1920).

| Fail | Apa dia |
|---|---|
| `animation.html` | Animasi itu sendiri. Buka dalam browser untuk tengok (klik untuk ulang). |
| `render.js` | Tukar `animation.html` jadi `output.mp4`, bingkai demi bingkai. |
| `output.mp4` | Contoh hasil (16 saat, 30 fps). |

## Render

```bash
npm i playwright && npx playwright install chromium   # sekali sahaja
node render.js output.mp4                              # perlukan ffmpeg
```

## Cara ia berfungsi (ringkas)

1. Setiap babak ialah satu `<div class="scene">` dengan masa mula dan tamat dalam senarai `scenes`.
2. `renderAt(t)` melukis bingkai pada masa `t` (saat). Semua pergerakan dikira daripada `t`, jadi tiada yang rawak dan tiada lag.
3. `render.js` buka page dalam browser tersembunyi, panggil `renderAt(0)`, `renderAt(1/30)`, `renderAt(2/30)`… dan ambil screenshot setiap kali. `ffmpeg` kemudian cantumkan semua screenshot jadi MP4.

## Ubah video dengan Claude

Minta sahaja, contohnya:

- "Tukar teks NO WAY jadi TAK MUNGKIN"
- "Tambah babak baru selepas STRETCH dengan perkataan BOOM yang meletup keluar"
- "Tukar warna merah jadi emas"
- "Panjangkan video jadi 20 saat"
