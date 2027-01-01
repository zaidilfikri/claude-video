"""Naskhah video: ayat, nama efek, dan tempat bulatan kuning.

bulat = (x, y, jejari x, jejari y, nota di atas/bawah), semua nisbah kepada lebar/tinggi skrin.
"""
HOOK = [("h1_0", "Jangan tulis 'bagi nampak real' je"), ("h2_0", "AI tak faham pun"), ("h3_0", "Sebut nama efek dia")]

EFEK = [
    dict(id="key", nama=("Softbox", "Key Light"), nota="cahaya dari satu sisi",
         cap=("Satu, softbox key light.", "Motor Pak Samad terus ada bayang"),
         tangan="bayang dah ada", bulat=(0.40, 0.685, 0.24, 0.07, "atas")),
    dict(id="noise", nama=("Procedural", "Noise"), nota="noise > warna cat",
         cap=("Dua, procedural noise.", "Cat dia pudar, karat pun keluar"),
         tangan="karat!", bulat=(0.42, 0.47, 0.10, 0.08, "atas")),
    dict(id="bump", nama=("Bump", "Mapping"), nota="noise > permukaan",
         cap=("Tiga, bump mapping.", "Tanah licin jadi kasar"),
         tangan="tanah betul", bulat=(0.35, 0.66, 0.20, 0.06, "atas")),
    dict(id="scatter", nama=("Instance", "Scattering"), nota="rumpun ditabur rawak",
         cap=("Empat, instance scattering.", "Rumput tumbuh serumpun serumpun"),
         tangan="rumput dah naik", bulat=(0.32, 0.66, 0.20, 0.07, "atas")),
    dict(id="rough", nama=("Roughness", "Variation"), nota="kilat sini, kusam sana",
         cap=("Lima, roughness variation.", "Ekzos krom dia berkilat balik"),
         tangan="berkilat!", bulat=(0.42, 0.67, 0.27, 0.07, "atas")),
    dict(id="practical", nama=("Practical", "Lights"), nota="lampu dalam scene",
         cap=("Enam, practical lights.", "Lampu motor sendiri terangkan malam"),
         tangan="lampu hidup", bulat=(0.63, 0.40, 0.085, 0.085, "atas")),
    dict(id="volume", nama=("Volumetric", "Smoke"), nota="asap ada isi",
         cap=("Tujuh, volumetric smoke.", "Hidup enjin, asap pun keluar"),
         tangan="asap ekzos", bulat=(0.20, 0.52, 0.15, 0.17, "atas")),
    dict(id="dof", nama=("Depth of Field", "+ Bloom"), nota="aperture dibuka luas",
         cap=("Lapan, depth of field.", "Belakang kabur, motor jadi bintang"),
         tangan="ini je yang tajam", bulat=(0.42, 0.52, 0.34, 0.24, "atas")),
]

TUTUP = [("e1_0", "Motor yang sama,"), ("e2_0", "cuma lapan suis je yang dibuka"),
         ("e3_0", "Korang paling suka nombor berapa?"), ("e4_0", "Komen kat bawah"), ("e5_0", "Dan lepas ni,")]
