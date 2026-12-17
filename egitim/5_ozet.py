"""Kayıtlı tahminlerden sonuç tablosu (ekran kartı gerekmez). Kural motoru ve kayıtlı Claude sonuçları da eklenir."""
import json
import re

from ortak import ETIKETLER, KOK, VERI, coz, olc, oku

from auratefy.denetim import denetle, kur

el = [{"mod": o["mod"], "metin": o["metin"], "etiketler": o["beklenen"]} for o in oku(KOK / "data/eval/denetim.jsonl")]
setler = {"dogrulama": oku(VERI / "dogrulama.jsonl"), "sentetik-test": oku(VERI / "test.jsonl"), "el-yapimi": el}
graf, ozet = kur(), {}


def hosgorulu(c):
    """Biçime uymayan çıktıda geçen kodları da kabul eder; eğitimsiz modele adil davranmak için."""
    return {k for k in ETIKETLER if re.search(rf"(?<![\w-]){re.escape(k.lower())}(?![\w-])", c.lower())}, True


for s, o in setler.items():
    ozet[f"kural/{s}"] = olc(o, [({k.bulgu.kaynak_id for k in denetle(x["metin"], x["mod"], graf).kararlar} & set(ETIKETLER), True) for x in o])
    for m in ("taban", "sft", "dpo"):
        ham = [t["cikti"] for t in oku(VERI / f"tahmin-{m}-{s}.jsonl")]
        ozet[f"{m}/{s}"] = olc(o, [coz(h) for h in ham])
        if m == "taban":
            ozet[f"taban-hosgorulu/{s}"] = olc(o, [hosgorulu(h) for h in ham])
# Claude'un 13 kod dışındaki ek maddeleri bu tabloda sayılmaz; aksi hâlde etiket kümesi eşit olmaz.
ozet["claude-tek/el-yapimi"] = olc(el, [(set(c["bulunan"]) & set(ETIKETLER), True) for c in oku(KOK / "data/eval/sonuc-tek.jsonl")])
for k, r in ozet.items():
    print(f"{k:<32}", json.dumps(r, ensure_ascii=False))
(VERI / "sonuclar.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
