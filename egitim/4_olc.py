"""Taban, SFT ve DPO modellerini aynı iki test setinde ölçer.

sentetik-test: eğitimle aynı yöntemle üretildi, eğitimde görülmedi.
el-yapimi: farklı yoldan yazılmış 37 örnek; asıl genelleme ölçüsü budur.
"""
import json
import time

import torch
from modelyol import CIKTI, MODEL, adaptorlu, tokenizer_yukle, uret
from ortak import KOK, VERI, coz, olc, oku, yaz

tok = tokenizer_yukle()
el = [{"mod": o["mod"], "metin": o["metin"], "etiketler": o["beklenen"], "zor": o["zor"]} for o in oku(KOK / "data/eval/denetim.jsonl")]
setler = {"dogrulama": oku(VERI / "dogrulama.jsonl"), "sentetik-test": oku(VERI / "test.jsonl"), "el-yapimi": el}
ozet = {"model": MODEL}
for ad in ("", "sft", "dpo"):
    if ad and not (CIKTI / ad).exists():
        continue
    model = adaptorlu(ad)
    for s, ornekler in setler.items():
        t = time.perf_counter()
        ham = [y[0] for y in uret(model, tok, ornekler)]
        sure = (time.perf_counter() - t) / len(ornekler)
        sonuc = [coz(h) for h in ham]
        r = olc(ornekler, sonuc) | {"sn_ornek": round(sure, 2)}
        if s == "el-yapimi":
            zor = [(o, t_) for o, t_ in zip(ornekler, sonuc) if o["zor"]]
            r["dolayli_yakalama"] = olc([o for o, _ in zor], [t_ for _, t_ in zor])["yakalama"]
        ozet[f"{ad or 'taban'}/{s}"] = r
        print(f"{ad or 'taban':<6}{s:<14}", json.dumps(r, ensure_ascii=False), flush=True)
        yaz(VERI / f"tahmin-{ad or 'taban'}-{s}.jsonl", [{"metin": o["metin"], "beklenen": o["etiketler"], "cikti": h} for o, h in zip(ornekler, ham)])
    del model
    torch.cuda.empty_cache()
(VERI / "sonuclar.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
