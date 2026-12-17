"""Türkçe metin yardımcıları: sadeleştirme, kişisel veri maskeleme, cümleye bölme."""

import re
from dataclasses import dataclass

_TABLO = str.maketrans("çğıöşüâîûÇĞİIÖŞÜÂÎÛ", "cgiosuaiuCGIIOSUAIU")


def sade(metin: str) -> str:
    """Küçük harfli ve aksansız hâl. Uzunluk değişmez, konumlar özgün metinle aynı kalır."""
    cikti = []
    for harf in metin.translate(_TABLO):
        kucuk = harf.lower()
        cikti.append(kucuk if len(kucuk) == 1 else harf)
    return "".join(cikti)


# Sıra önemli: uzun ve özgül kalıplar önce gelir.
_KISISEL = [
    ("[E-POSTA]", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("[IBAN]", re.compile(r"\bTR\s?\d{2}(?:\s?\d){22}\b", re.I)),
    ("[TELEFON]", re.compile(r"(?<!\d)(?:\+?90[\s-]?|0)?\(?[2-5]\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)")),
    ("[TC-NO]", re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)")),
]


def maskele(metin: str) -> tuple[str, int]:
    """Telefon, TC no, IBAN ve e-postayı gizler. İsimleri YAKALAMAZ."""
    adet = 0
    for etiket, kalip in _KISISEL:
        metin, n = kalip.subn(etiket, metin)
        adet += n
    return metin, adet


@dataclass(frozen=True)
class Cumle:
    metin: str
    konusan: str  # "hasta", "danisman" veya "" (bilinmiyor)


_KONUSAN = re.compile(r"^\s*(hasta|musteri|danisan|arayan|danisman|temsilci|klinik|asistan|doktor|hekim)\s*[:\-]\s*")
_HASTA = {"hasta", "musteri", "danisan", "arayan"}


def cumlelere_bol(metin: str) -> list[Cumle]:
    cumleler = []
    for satir in metin.splitlines():
        konusan = ""
        if eslesme := _KONUSAN.match(sade(satir)):
            konusan = "hasta" if eslesme.group(1) in _HASTA else "danisman"
            satir = satir[eslesme.end():]
        for parca in re.split(r"(?<=[.!?…])\s+", satir):
            if parca.strip():
                cumleler.append(Cumle(parca.strip(), konusan))
    return cumleler
