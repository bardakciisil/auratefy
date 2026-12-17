"""Hiyerarşik bilgi tabanı (madde → fıkra → bent) ve hibrit arama.

Sıralamalar RRF ile birleştirilir:
  1. BM25: kelime kökü (ilk 5 harf) eşleşmesi
  2. Karakter n-gram TF-IDF: Türkçe eklere ve yazım hatasına dayanıklı
  3. İsteğe bağlı: anlamsal embedding + Qdrant (AURATEFY_EMBEDDING=1)
"""

import json
import math
import os
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .metin import sade
from .modeller import Kaynak

KB = Path(os.environ.get("AURATEFY_KB", Path(__file__).resolve().parents[2] / "data" / "kb"))

_MADDE = re.compile(r"^MADDE (\d+)-\s*(.*)$")
_FIKRA = re.compile(r"^\((\d+)\)\s*(.*)$")
_BENT = re.compile(r"^([a-zçğıöşü])\)\s*(.*)$")


def mevzuati_ayristir(metin: str) -> list[Kaynak]:
    parcalar: dict[str, list[str]] = {}
    basliklar: dict[str, str] = {}
    madde = fikra = konu = onceki = ""
    anahtar = ""
    for satir in metin.splitlines():
        satir = satir.strip()
        if m := _MADDE.match(satir):
            madde, konu, satir, fikra = m[1], onceki, m[2], ""
        if not madde:
            onceki = satir
            continue
        if m := _FIKRA.match(satir):
            fikra = m[1]
            anahtar = f"m{madde}-{fikra}"
            parcalar[anahtar] = [m[2]]
            basliklar[anahtar] = f"Madde {madde}/{fikra} – {konu}"
        elif m := _BENT.match(satir):
            anahtar = f"m{madde}-{fikra}-{m[1]}"
            parcalar[anahtar] = [m[2]]
            basliklar[anahtar] = f"Madde {madde}/{fikra}-{m[1]} – {konu}"
        elif satir and anahtar:
            onceki = satir
            # Sonraki maddenin başlığı kısa olur ve noktalama ile bitmez.
            if satir[-1] in ".,;:" or satir[0].isdigit():
                parcalar[anahtar].append(satir)
    return [Kaynak(id=k, baslik=basliklar[k], metin=" ".join(v), tur="mevzuat") for k, v in parcalar.items()]


def _kokler(metin: str) -> list[str]:
    return [k[:5] for k in re.findall(r"[a-z0-9%]+", sade(metin)) if len(k) > 2]


def _ngramlar(metin: str) -> Counter:
    s = re.sub(r"[^a-z0-9]+", " ", sade(metin))
    return Counter(s[i:i + 4] for i in range(len(s) - 3))


class BilgiTabani:
    def __init__(self, kaynaklar: list[Kaynak], anlam=None):
        self._anlam = anlam
        self.kaynaklar = {k.id: k for k in kaynaklar}
        self._idler = [k.id for k in kaynaklar]
        metinler = [f"{k.baslik} {k.metin}" for k in kaynaklar]
        n = len(metinler)
        self._tf = [Counter(_kokler(m)) for m in metinler]
        self._uzunluk = [sum(t.values()) for t in self._tf]
        self._ort = sum(self._uzunluk) / n
        df = Counter(k for t in self._tf for k in t)
        self._idf = {k: math.log(1 + (n - v + 0.5) / (v + 0.5)) for k, v in df.items()}
        gramlar = [_ngramlar(m) for m in metinler]
        gdf = Counter(g for s in gramlar for g in s)
        self._gidf = {g: math.log((1 + n) / (1 + v)) + 1 for g, v in gdf.items()}
        self._vektor = [self._vektorle(s) for s in gramlar]

    def _vektorle(self, sayim: Counter) -> dict[str, float]:
        v = {g: (1 + math.log(c)) * self._gidf[g] for g, c in sayim.items() if g in self._gidf}
        boy = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {g: x / boy for g, x in v.items()}

    def _bm25(self, sorgu: str) -> list[float]:
        kokler = set(_kokler(sorgu))
        return [
            sum(
                self._idf[k] * tf[k] * 2.5 / (tf[k] + 1.5 * (0.25 + 0.75 * uz / self._ort))
                for k in kokler if k in tf
            )
            for tf, uz in zip(self._tf, self._uzunluk)
        ]

    def _ngram(self, sorgu: str) -> list[float]:
        s = self._vektorle(_ngramlar(sorgu))
        return [sum(x * v.get(g, 0.0) for g, x in s.items()) for v in self._vektor]

    def _sirala(self, yontem: str, sorgu: str) -> list[int]:
        if yontem == "anlam":
            return self._anlam.sirala(sorgu)
        puan = self._bm25(sorgu) if yontem == "bm25" else self._ngram(sorgu)
        return sorted((i for i, p in enumerate(puan) if p > 0), key=lambda i: -puan[i])

    def ara(self, sorgu: str, k: int = 5, yontemler: tuple[str, ...] | None = None) -> list[Kaynak]:
        yontemler = yontemler or (("bm25", "ngram", "anlam") if self._anlam else ("bm25", "ngram"))
        rrf: dict[int, float] = {}
        for yontem in yontemler:
            for sira, i in enumerate(self._sirala(yontem, sorgu)):
                rrf[i] = rrf.get(i, 0.0) + 1 / (60 + sira)
        return [self.kaynaklar[self._idler[i]] for i in sorted(rrf, key=lambda i: -rrf[i])[:k]]


@lru_cache(maxsize=1)
def bilgi_tabani() -> BilgiTabani:
    mevzuat = mevzuati_ayristir((KB / "yonetmelik-2025-11-12.txt").read_text(encoding="utf-8"))
    olcutler = json.loads((KB / "kalite-olcutleri.json").read_text(encoding="utf-8"))["olcutler"]
    kaynaklar = mevzuat + [Kaynak(tur="kalite", **o) for o in olcutler]
    anlam = None
    if os.environ.get("AURATEFY_EMBEDDING") == "1":
        from .anlam import AnlamArama
        anlam = AnlamArama(kaynaklar)
    return BilgiTabani(kaynaklar, anlam)
