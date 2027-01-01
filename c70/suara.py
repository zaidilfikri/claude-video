"""Suara panduan BM. python suara.py OUTDIR
Model facebook/mms-tts-zlm ialah CC-BY-NC: untuk panduan sahaja, bukan untuk video berbayar."""
import json, os, sys
import numpy as np, torch
from scipy.io import wavfile
from transformers import AutoTokenizer, VitsModel

# (id, sebutan untuk model, sari kata)
BARIS = [
    ("h1", "jangan tulis bagi nampak riyal je", "Jangan tulis 'bagi nampak real' je"),
    ("h2", "ei ai tak faham pun", "AI tak faham pun"),
    ("h3", "sebut nama efek dia", "Sebut nama efek dia"),
    ("key", "satu sof boks, ki lait|motor pak samad terus ada bayang", "Satu, softbox key light.|Motor Pak Samad terus ada bayang"),
    ("noise", "dua prosijural nois|cat dia pudar karat pun keluar", "Dua, procedural noise.|Cat dia pudar, karat pun keluar"),
    ("bump", "tiga, bamp meping|tanah licin jadi kasar", "Tiga, bump mapping.|Tanah licin jadi kasar"),
    ("scatter", "empat instens sketering|rumput tumbuh serumpun serumpun", "Empat, instance scattering.|Rumput tumbuh serumpun serumpun"),
    ("rough", "lima, rafnes verieysyen|ekzos krom dia berkilat balik", "Lima, roughness variation.|Ekzos krom dia berkilat balik"),
    ("practical", "enam prektikal laits|lampu motor sendiri terangkan malam", "Enam, practical lights.|Lampu motor sendiri terangkan malam"),
    ("volume", "tujuh volumetrik smouk|hidup enjin asap pun keluar", "Tujuh, volumetric smoke.|Hidup enjin, asap pun keluar"),
    ("dof", "lapan, dep of fild|belakang kabur motor jadi bintang", "Lapan, depth of field.|Belakang kabur, motor jadi bintang"),
    ("e1", "motor yang sama", "Motor yang sama"),
    ("e2", "cuma lapan suis je yang dibuka", "Cuma lapan suis je yang dibuka"),
    ("e3", "korang paling suka nombor berapa", "Korang paling suka nombor berapa?"),
    ("e4", "komen kat bawah", "Komen kat bawah"),
    ("e5", "dan lepas ni", "Dan lepas ni,"),
]
if __name__ == "__main__":
    torch.set_num_threads(2)
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    m = VitsModel.from_pretrained("facebook/mms-tts-zlm")
    tk = AutoTokenizer.from_pretrained("facebook/mms-tts-zlm")
    m.noise_scale = 0.5
    sr, info = m.config.sampling_rate, {"sr": m.config.sampling_rate}
    for id_, say, _ in BARIS:
        for k, part in enumerate(say.split("|")):
            torch.manual_seed(7)
            m.speaking_rate = 1.0 if "|" in say and k == 0 else 1.1      # istilah Inggeris lebih perlahan
            with torch.no_grad():
                w = m(**tk(part, return_tensors="pt")).waveform[0].numpy()
            on = np.where(np.abs(w) > 0.02)[0]
            w = w[max(0, on[0] - 300):on[-1] + 900]
            w = w / np.abs(w).max() * 0.85
            wavfile.write(f"{out}/{id_}_{k}.wav", sr, (w * 32767).astype(np.int16))
            info[f"{id_}_{k}"] = round(len(w) / sr, 3)
    json.dump(info, open(f"{out}/info.json", "w"), indent=1)
    print(info, "jumlah", round(sum(v for k, v in info.items() if k != "sr"), 1))
