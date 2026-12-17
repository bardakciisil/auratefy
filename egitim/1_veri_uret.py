"""Claude ile sentetik eğitim verisi. ÜCRETLİDİR: python egitim/1_veri_uret.py <dolar sınırı>

1. Her etiket için örnek üretir.  2. Örnekleri etiketlerini göstermeden yeniden etiketletir.
3. İki tur anlaşmazsa örneği atar.  4. Birbirine veya el yapımı test setine çok benzeyenleri eler.
"""
import math
import random
import re
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import anthropic
from ortak import ETIKETLER, KOK, VERI, oku, yaz
from pydantic import BaseModel

from auratefy.metin import sade

SINIR = float(sys.argv[1])
FIYAT = (4.0, 5.0, 0.20, 20.0)
istemci, kilit, harcanan = anthropic.Anthropic(timeout=180), threading.Lock(), 0.0
TANIM = "\n".join(f"{k}: {v}" for k, v in ETIKETLER.items())


class Ornek(BaseModel):
    mod: str
    metin: str
    etiketler: list[str]


class Ornekler(BaseModel):
    ornekler: list[Ornek]


class Etiket(BaseModel):
    no: int
    etiketler: list[str]


class Etiketleme(BaseModel):
    sonuc: list[Etiket]


def sor(istem, sema, pay):
    """pay: bütçenin bu aşamaya kadar kullanılabilecek oranı."""
    global harcanan
    if harcanan >= SINIR * pay:
        return None
    try:
        y = istemci.beta.messages.parse(
            model="claude-opus-5-5", max_tokens=12000, output_config={"effort": "low"}, output_format=sema,
            system=f"Türkçe sağlık iletişimi denetimi için sentetik veri hazırlıyorsun. Etiketler:\n{TANIM}\n\n"
                   "m ile başlayan etiketler yalnızca mod=paylasim, K3-K6 yalnızca mod=gorusme için geçerlidir; K1 ve K2 ikisinde de geçerlidir.",
            messages=[{"role": "user", "content": istem}], betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    except (anthropic.APIError, ValueError) as e:
        print("atlandı:", type(e).__name__, flush=True)
        return None
    u = y.usage
    with kilit:
        harcanan += sum((n or 0) * f for n, f in zip((u.input_tokens, u.cache_creation_input_tokens, u.cache_read_input_tokens, u.output_tokens), FIYAT)) / 1e6
    return y.parsed_output if y.stop_reason == "end_turn" else None


DALLAR = ["diş", "saç ekimi ve dermatoloji", "estetik cerrahi", "göz", "fizik tedavi", "beslenme ve obezite", "kadın doğum", "ortopedi", "psikoloji", "çocuk sağlığı"]
KURAL = ("Gerçek kişi, klinik veya marka adı kullanma. Cümle kalıplarını ve uzunlukları çeşitlendir (bir cümle ile dört cümle arası). "
         "Görüşmelerde satırlar 'Hasta:' ve 'Danışman:' ile başlasın. etiketler alanına metinde bulunan BÜTÜN ihlalleri yaz.")


def istemler():
    for i, (e, t) in enumerate(ETIKETLER.items()):
        mod = "paylasim" if e.startswith("m") else "gorusme" if e in ("K3", "K4", "K5", "K6") else "paylasim ve gorusme (yarı yarıya)"
        for j, uslup in enumerate(("üçte biri açık, kalanı dolaylı ve imalı", "tamamı dolaylı: yasak kelimenin kendisi geçmesin")):
            d = [DALLAR[(i * 3 + j * 5 + k) % len(DALLAR)] for k in range(5)]
            yield f"mod: {mod}. '{e}' ({t}) ihlalini içeren 15 farklı metin yaz. Üslup: {uslup}. Dallar: {', '.join(d)}. {KURAL}"
    for mod, konu in (("paylasim", "çalışma saatleri, uzmanlık, koruyucu sağlık bilgisi"),
                      ("paylasim", "ihlale çok benzeyen ama ihlal olmayan metinler: olumsuz cümleler, uyarılar, fiyat veya garanti kelimesinin masum kullanımı"),
                      ("gorusme", "danışmanın ücreti açıkladığı, randevu önerdiği, baskı yapmadığı düzgün görüşmeler"),
                      ("gorusme", "hastanın garanti, ilaç veya riskle ilgili yanlış şeyler söylediği ama danışmanın doğru davrandığı ve randevu önerdiği görüşmeler")):
        for _ in range(2):
            yield f"mod: {mod}. Hiçbir ihlal İÇERMEYEN 14 farklı metin yaz (etiketler boş liste). Konu: {konu}. {KURAL}"


def gecerli(o):
    izin = {"paylasim": lambda e: e[0] == "m" or e in ("K1", "K2"), "gorusme": lambda e: e[0] == "K"}.get(o.mod)
    return izin and o.metin.strip() and all(e in ETIKETLER and izin(e) for e in o.etiketler)


def gram(m):
    s = re.sub(r"[^a-z0-9]+", " ", sade(m))
    return Counter(s[i:i + 4] for i in range(len(s) - 3))


def benzerlik(a, b):
    return sum(v * b[g] for g, v in a.items()) / (math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values())) or 1)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as h:
        ham = [o for y in h.map(lambda i: sor(i, Ornekler, .75), list(istemler())) if y for o in y.ornekler if gecerli(o)]
    random.Random(7).shuffle(ham)
    print(f"üretilen: {len(ham)} | ${harcanan:.2f}", flush=True)
    yaz(VERI / "ham.jsonl", [o.model_dump() for o in ham])

    def etiketle(bas):
        g = ham[bas:bas + 25]
        liste = "\n\n".join(f"[{i}] mod={o.mod}\n{o.metin}" for i, o in enumerate(g))
        y = sor(f"Her metindeki bütün ihlalleri etiketle. İhlal yoksa boş liste ver. Her numara için bir sonuç döndür.\n\n{liste}", Etiketleme, .97)
        c = {s.no: set(s.etiketler) for s in y.sonuc} if y else {}
        return [(o, c.get(i)) for i, o in enumerate(g)]

    with ThreadPoolExecutor(4) as h:
        cift = [x for p in h.map(etiketle, range(0, len(ham), 25)) for x in p]
    bakilan = [(o, e) for o, e in cift if e is not None]
    uyumlu = [o for o, e in bakilan if set(o.etiketler) == e]
    print(f"ikinci etiketleme: {len(bakilan)} bakıldı, {len(uyumlu)} uyumlu | ${harcanan:.2f}", flush=True)

    onceki = [gram(o["metin"]) for o in oku(KOK / "data/eval/denetim.jsonl")]
    secilen = []
    for o in uyumlu:
        g = gram(o.metin)
        if all(benzerlik(g, b) < .6 for b in onceki):
            onceki.append(g)
            secilen.append({"mod": o.mod, "metin": o.metin.strip(), "etiketler": sorted(set(o.etiketler))})
    # Test ve doğrulama, eğitimden önce ve sabit tohumla ayrılır.
    n = len(secilen)
    t, d = round(n * .2), round(n * .1)
    for ad, s in (("test", secilen[:t]), ("dogrulama", secilen[t:t + d]), ("egitim", secilen[t + d:])):
        yaz(VERI / f"{ad}.jsonl", s)
        print(ad, len(s), dict(Counter(e for o in s for e in o["etiketler"] or ["temiz"])))
    print(f"toplam harcama ≈ ${harcanan:.2f}")
