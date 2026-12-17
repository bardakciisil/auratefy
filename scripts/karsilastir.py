"""Kural motoru ile Claude'u aynı sette karşılaştırır. ÜCRETLİDİR.

Ham çıktılar data/eval/sonuc-<motor>.jsonl dosyasına yazılır.
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from auratefy.claude_ajan import ClaudeAjan
from auratefy.denetim import denetle, kur

EVAL = Path(__file__).resolve().parents[1] / "data" / "eval"
ORNEKLER = [json.loads(s) for s in (EVAL / "denetim.jsonl").read_text(encoding="utf-8").splitlines()]
# Opus 5.5, dolar / 1M token: giriş, önbelleğe yazma (1,25x), önbellekten okuma, çıkış
FIYAT = (4.0, 5.0, 0.20, 20.0)


def calistir(ad, graf, isci):
    def tek(o):
        t = time.perf_counter()
        r = denetle(o["metin"], o["mod"], graf)
        return {**o, "bulunan": sorted({k.bulgu.kaynak_id for k in r.kararlar}), "puan": r.puan, "insan": r.insan_kontrolu,
                "sure": round(time.perf_counter() - t, 2), "ariza": any("yanıt alamadı" in u for u in r.uyarilar),
                "bulgular": [{"kaynak": k.bulgu.kaynak_id, "guven": k.guven, "durum": k.durum, "sorun": k.bulgu.sorun} for k in r.kararlar]}
    with ThreadPoolExecutor(isci) as h:
        sonuc = list(h.map(tek, ORNEKLER))
    (EVAL / f"sonuc-{ad}.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sonuc), encoding="utf-8")
    return sonuc


def ozet(ad, sonuc):
    for grup, zor in (("kolay", False), ("zor", True)):
        g = [s for s in sonuc if s["zor"] == zor]
        tp = sum(len(set(s["bulunan"]) & set(s["beklenen"])) for s in g)
        bulunan, beklenen = sum(len(s["bulunan"]) for s in g), sum(len(s["beklenen"]) for s in g)
        kotu, temiz = [s for s in g if s["beklenen"]], [s for s in g if not s["beklenen"]]
        print(f"{ad:<7}{grup:<6} madde: kesinlik {tp}/{bulunan} duyarlılık {tp}/{beklenen} | "
              f"metin: sorunluyu yakalama {sum(bool(s['bulunan']) for s in kotu)}/{len(kotu)} "
              f"yanlış alarm {sum(bool(s['bulunan']) for s in temiz)}/{len(temiz)} | insana {sum(s['insan'] for s in g)}/{len(g)}")
    sure = sorted(s["sure"] for s in sonuc)
    print(f"{ad:<7}süre: ortanca {sure[len(sure) // 2]:.1f} sn, P95 {sure[int(len(sure) * .95)]:.1f} sn | arızalı örnek: {sum(s['ariza'] for s in sonuc)}")


if __name__ == "__main__":
    ozet("kural", calistir("kural", kur(), 1))
    ajan, kilit, toplam = ClaudeAjan(), threading.Lock(), [0, 0, 0, 0]
    asil = ajan.istemci.beta.messages.parse

    def olc(**kw):
        y = asil(**kw)
        u = y.usage
        with kilit:
            for i, n in enumerate((u.input_tokens, u.cache_creation_input_tokens, u.cache_read_input_tokens, u.output_tokens)):
                toplam[i] += n or 0
        return y

    ajan.istemci.beta.messages.parse = olc
    sonuc = calistir("claude", kur(ajan), 3)
    ozet("claude", sonuc)
    print("token (giriş, yazma, okuma, çıkış):", toplam, f"≈ ${sum(t * f for t, f in zip(toplam, FIYAT)) / 1e6:.2f}")
    print("\nCLAUDE FARKLARI")
    for s in sonuc:
        if set(s["bulunan"]) != set(s["beklenen"]):
            print(f"- [{'zor' if s['zor'] else 'kolay'}] beklenen {s['beklenen']} bulunan {[(b['kaynak'], b['guven'], b['durum']) for b in s['bulgular']]}\n    {s['metin'][:110]!r}")
