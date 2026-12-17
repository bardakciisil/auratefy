"""Tek Claude çağrısı ile çok ajanlı yapıyı aynı sette karşılaştırır. ÜCRETLİDİR.

Adil olması için tek çağrı da aynı modeli, aynı kaynakları, aynı görev tanımlarını ve aynı hakemi kullanır.
Eksik olan yalnızca iş bölümü ve şüphecidir. Çok ajanlı sonuçlar kayıtlı dosyadan okunur.
"""
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from karsilastir import EVAL, FIYAT, ORNEKLER, ozet

from auratefy import kurallar
from auratefy.claude_ajan import ClaudeAjan
from auratefy.denetim import AJANLAR, _hakem, _hazirla

BUTCE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.5
ajan, kilit, toplam = ClaudeAjan(), threading.Lock(), [0, 0, 0, 0]
asil = ajan.istemci.beta.messages.parse
harcanan = lambda: sum(t * f for t, f in zip(toplam, FIYAT)) / 1e6


def olc(**kw):
    if harcanan() > BUTCE:
        raise SystemExit("Bütçe doldu")
    y = asil(**kw)
    u = y.usage
    with kilit:
        for i, n in enumerate((u.input_tokens, u.cache_creation_input_tokens, u.cache_read_input_tokens, u.output_tokens)):
            toplam[i] += n or 0
    return y


ajan.istemci.beta.messages.parse = olc


def tek(o):
    t = time.perf_counter()
    d = {"ham": o["metin"], "mod": o["mod"], **_hazirla({"ham": o["metin"]})}
    llm = ajan.incele("tek", d["metin"], o["mod"], d["kaynaklar"])
    sure = round(time.perf_counter() - t, 2)
    kural = [b for a in AJANLAR for b in kurallar.incele(a, d["cumleler"], o["mod"])]
    cikti = []
    for bulgular, itirazlar in ((llm, []), (kural + llm, kurallar.itiraz_et(kural, d["metin"]))):
        s = _hakem({**d, "bulgular": bulgular, "itirazlar": itirazlar})
        cikti.append({**o, "bulunan": sorted({k.bulgu.kaynak_id for k in s["kararlar"]}), "insan": bool(s["neden"]), "sure": sure, "ariza": False,
                      "bulgular": [{"kaynak": k.bulgu.kaynak_id, "guven": k.guven, "durum": k.durum, "sorun": k.bulgu.sorun} for k in s["kararlar"]]})
    return cikti


ilk = [tek(ORNEKLER[0])]  # önbelleği doldurur
with ThreadPoolExecutor(3) as h:
    hepsi = ilk + list(h.map(tek, ORNEKLER[1:]))
for i, ad in enumerate(("tek", "tek-kural")):
    s = [c[i] for c in hepsi]
    (EVAL / f"sonuc-{ad}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in s), encoding="utf-8")
    ozet(ad, s)
ozet("cok", [json.loads(x) for x in (EVAL / "sonuc-claude.jsonl").read_text(encoding="utf-8").splitlines()])
print("token:", toplam, f"≈ ${harcanan():.2f}")
for c in hepsi:
    s = c[0]
    if bool(s["bulunan"]) != bool(s["beklenen"]) or not set(s["beklenen"]) <= set(s["bulunan"]):
        print("-", s["beklenen"], s["bulunan"], repr(s["metin"][:90]))
