"""Yük testi: python scripts/yuk_testi.py [adres] [istek] [eşzamanlı]

Yalnızca kural motoruyla çalıştırın (Claude ücretlidir). Sunucuda AURATEFY_DAKIKA_SINIR ve
AURATEFY_GUNLUK_SINIR yüksek olmalı, yoksa istek sınırını ölçersiniz.
"""
import itertools
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

adres, n, es = (sys.argv[1:] + ["http://127.0.0.1:8000", "500", "20"][len(sys.argv) - 1:])[:3]
ornekler = [json.loads(s) for s in (Path(__file__).resolve().parents[1] / "data/eval/denetim.jsonl").read_text(encoding="utf-8").splitlines()]
with httpx.Client(base_url=adres, timeout=30, limits=httpx.Limits(max_connections=int(es))) as c:
    if c.get("/api/bilgi").json()["yapay_zeka"]:
        sys.exit("Sunucu Claude kullanıyor; test ücret doğurur. Durduruldu.")

    def tek(o):
        t = time.perf_counter()
        kod = c.post("/api/denetle", json={"metin": o["metin"], "mod": o["mod"]}).status_code
        return kod, (time.perf_counter() - t) * 1000

    bas = time.perf_counter()
    with ThreadPoolExecutor(int(es)) as h:
        s = list(h.map(tek, itertools.islice(itertools.cycle(ornekler), int(n))))
    gecen = time.perf_counter() - bas
ms = sorted(x for _, x in s)
print(f"{n} istek, {es} eşzamanlı | {int(n) / gecen:.0f} istek/sn | ortanca {ms[len(ms) // 2]:.0f} ms, P95 {ms[int(len(ms) * .95)]:.0f} ms | yanıtlar {dict(Counter(k for k, _ in s))}")
