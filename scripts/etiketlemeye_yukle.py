"""Claude'un kayıtlı sonuçlarını uzman kontrol kuyruğuna ekler (bir kez çalıştırın).

Uzman, önceki etiketleri görmez; böylece kararı etkilenmez.
"""
import json
from pathlib import Path

from auratefy.onay import ekle

yol = Path(__file__).resolve().parents[1] / "data" / "eval" / "sonuc-tek.jsonl"
for n, s in enumerate(map(json.loads, yol.read_text(encoding="utf-8").splitlines()), 1):
    ekle(s["metin"], s["mod"], [{"kaynak_id": b["kaynak"], "sorun": b["sorun"], "guven": b["guven"]} for b in s["bulgular"]], "degerlendirme")
print(n, "metin eklendi")
