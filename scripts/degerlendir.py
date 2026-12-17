"""Ölçüm: python scripts/degerlendir.py  (AURATEFY_MOTOR=claude ile ücretli çalışır)"""
import json
import sys
import time
from pathlib import Path

from auratefy.bilgi import bilgi_tabani
from auratefy.denetim import denetle

sys.stdout.reconfigure(encoding="utf-8")
EVAL = Path(__file__).resolve().parents[1] / "data" / "eval"
oku = lambda ad: [json.loads(s) for s in (EVAL / ad).read_text(encoding="utf-8").splitlines()]

kb, arama = bilgi_tabani(), oku("arama.jsonl")
# Dolaylı ihlal cümlesinden doğru maddeyi bulmak, soru cümlesinden bulmaktan çok daha zordur.
dolayli = [{"sorgu": o["metin"], "beklenen": b} for o in oku("denetim.jsonl") if o["zor"] for b in o["beklenen"]]
yontemler = {"bm25": ("bm25",), "ngram": ("ngram",), "bm25+ngram": ("bm25", "ngram")}
if kb._anlam:
    yontemler |= {"embedding": ("anlam",), "üçü birden": ("bm25", "ngram", "anlam")}
for baslik, sorular in (("soru cümleleri", arama), ("dolaylı ihlal metinleri", dolayli)):
    print(f"ARAMA: {baslik} ({len(sorular)})\n  yöntem       R@1   R@3   R@5   R@10  MRR@10")
    for ad, y in yontemler.items():
        siralar = []
        for a in sorular:
            idler = [k.id for k in kb.ara(a["sorgu"], 10, y)]
            siralar.append(idler.index(a["beklenen"]) + 1 if a["beklenen"] in idler else 99)
        r = [sum(s <= k for s in siralar) / len(siralar) for k in (1, 3, 5, 10)]
        mrr = sum(1 / s for s in siralar if s < 99) / len(siralar)
        print(f"  {ad:<11}  " + "  ".join(f"{x:.2f}" for x in (*r, mrr)))

sureler, hatalar = [], []
print("\nDENETİM          örnek  kesinlik  duyarlılık  F1    insana giden")
for ad, zor in (("kolay", False), ("zor", True)):
    tp = fp = fn = insan = n = 0
    for o in oku("denetim.jsonl"):
        if o["zor"] != zor:
            continue
        n += 1
        t = time.perf_counter()
        r = denetle(o["metin"], o["mod"])
        sureler.append(time.perf_counter() - t)
        bulunan, beklenen = {k.bulgu.kaynak_id for k in r.kararlar}, set(o["beklenen"])
        tp, fp, fn, insan = tp + len(bulunan & beklenen), fp + len(bulunan - beklenen), fn + len(beklenen - bulunan), insan + r.insan_kontrolu
        if bulunan != beklenen:
            hatalar.append(f"  beklenen {sorted(beklenen)} bulunan {sorted(bulunan)}: {o['metin'][:70]!r}")
    p, d = tp / (tp + fp) if tp + fp else 0, tp / (tp + fn) if tp + fn else 0
    print(f"  {ad:<14} {n:>5}  {p:>8.2f}  {d:>10.2f}  {2*p*d/(p+d) if p+d else 0:.2f}  {insan:>6}")
sureler.sort()
print(f"\nP95 süre: {sureler[int(len(sureler) * .95)] * 1000:.0f} ms\n\nHATALAR\n" + "\n".join(hatalar))
