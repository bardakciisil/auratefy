"""Uzman kararlarını özetler: bizim etiketlerimizle uyum ve Claude'un uzmana göre başarısı. Ücretsizdir.

Kullanım: python scripts/uzman_sonuc.py uzman-kararlari.jsonl
Ardından eşikler için: python scripts/kalibrasyon.py uzman-kararlari.jsonl
"""
import json
import sys
from pathlib import Path

from auratefy.metin import maskele

sys.stdout.reconfigure(encoding="utf-8")
kok = Path(__file__).resolve().parents[1]
uzman = [json.loads(x) for x in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if x.strip()]
bizim = {maskele(s["metin"])[0]: set(s["beklenen"]) for s in map(json.loads, (kok / "data/eval/denetim.jsonl").read_text(encoding="utf-8").splitlines())}

emin = [s for s in uzman if s.get("emin", True)]
print(f"{len(uzman)} karar, {len(uzman) - len(emin)} tanesi 'emin değilim'")

eslesen = [(set(s.get("ilk", s["beklenen"])), bizim[s["metin"]], s) for s in emin if s["metin"] in bizim]
if eslesen:
    ayni = sum(u == b for u, b, _ in eslesen)
    temiz = sum((not u) == (not b) for u, b, _ in eslesen)
    print(f"\nÖnerisiz kararlar, bizim etiketlerle: {ayni}/{len(eslesen)} metinde birebir aynı, {temiz}/{len(eslesen)} metinde 'sorunlu mu' kararı aynı")
    for u, b, s in eslesen:
        if u != b:
            print(f"  - {s['metin'][:70]!r}\n    uzman: {sorted(u) or 'temiz'}  bizim: {sorted(b) or 'temiz'}" + (f"  not: {s['not']}" if s.get("not") else ""))

degisen = [s for s in emin if set(s.get("ilk", s["beklenen"])) != set(s["beklenen"])]
print(f"\nÖnerileri görünce kararı değişen: {len(degisen)}/{len(emin)} metin")


def basari(alan):
    dp = yp = yn = 0
    for s in emin:
        bulunan, dogru = {b["kaynak"] for b in s["bulgular"]}, set(s.get(alan, s["beklenen"]))
        dp, yp, yn = dp + len(bulunan & dogru), yp + len(bulunan - dogru), yn + len(dogru - bulunan)
    k, d = dp / (dp + yp) if dp + yp else 0, dp / (dp + yn) if dp + yn else 0
    return f"kesinlik {k:.2f}, duyarlılık {d:.2f}, F1 {2 * k * d / (k + d) if k + d else 0:.2f}  (doğru {dp}, fazla {yp}, kaçan {yn})"


print("Claude, uzmanın önerisiz kararına göre:", basari("ilk"))
print("Claude, uzmanın son kararına göre:     ", basari("beklenen"))
