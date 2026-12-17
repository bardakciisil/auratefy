"""Orkestratör (LangGraph).

Çok ajanlı: hazirla → [mevzuat | tibbi | iletisim | satis] (paralel) → supheci → hakem → insan? → rapor
Tek çağrı:  hazirla → tek → hakem → insan? → rapor
"""

import logging
import operator
import os
from functools import lru_cache
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from . import kurallar
from .bilgi import bilgi_tabani
from .claude_ajan import AjanHatasi, ClaudeAjan
from .metin import Cumle, cumlelere_bol, maskele, sade
from .modeller import Bulgu, Itiraz, Karar, Kaynak, Mod, Rapor

log = logging.getLogger(__name__)

AJANLAR = ("mevzuat", "tibbi", "iletisim", "satis")
CEZA = {"dusuk": 5, "orta": 12, "yuksek": 25}
# Başlangıç eşikleri. Etiketli gerçek veriyle kalibre edilmedi.
KABUL = 0.70
INSAN = 0.40
EN_AZ_KELIME = 4
EN_COK_KARAKTER = 12_000


class Durum(TypedDict, total=False):
    ham: str
    mod: Mod
    metin: str
    maskelenen: int
    cumleler: list[Cumle]
    kaynaklar: list[Kaynak]
    bulgular: Annotated[list[Bulgu], operator.add]
    itirazlar: list[Itiraz]
    uyarilar: Annotated[list[str], operator.add]
    kararlar: list[Karar]
    neden: str
    rapor: Rapor


def _hazirla(d: Durum) -> dict:
    metin, adet = maskele(d["ham"])
    cumleler = cumlelere_bol(metin)
    kb = bilgi_tabani()
    bulunan: dict[str, Kaynak] = {}
    for cumle in cumleler:
        for k in kb.ara(cumle.metin, k=3):
            bulunan.setdefault(k.id, k)
    # Kalite ölçütleri kısa; eksik davranışlar aramayla bulunamayacağı için hepsi eklenir.
    for k in kb.kaynaklar.values():
        if k.tur == "kalite":
            bulunan.setdefault(k.id, k)
    return {"metin": metin, "maskelenen": adet, "cumleler": cumleler, "kaynaklar": list(bulunan.values())}


def _ajan_dugumu(ajan: str, claude: ClaudeAjan | None):
    def dugum(d: Durum) -> dict:
        bulgular = kurallar.incele(ajan, d["cumleler"], d["mod"])
        if claude is None or (d["mod"] == "paylasim" and ajan in ("iletisim", "satis")):
            return {"bulgular": bulgular}
        bulgular = [b.model_copy(update={"ajan": f"{ajan}:kural"}) for b in bulgular]
        try:
            return {"bulgular": bulgular + claude.incele(ajan, d["metin"], d["mod"], d["kaynaklar"])}
        except AjanHatasi as e:
            log.warning("%s ajanı çalışmadı: %s", ajan, e)
            return {"bulgular": bulgular, "uyarilar": [f"{ajan} ajanı yapay zekâdan yanıt alamadı, yalnızca kurallar kullanıldı."]}
    return dugum


def _tek_dugumu(claude: ClaudeAjan):
    def dugum(d: Durum) -> dict:
        try:
            return {"bulgular": claude.incele("tek", d["metin"], d["mod"], d["kaynaklar"]), "itirazlar": []}
        except AjanHatasi as e:
            log.warning("tek çağrı çalışmadı: %s", e)
            bulgular = [b for a in AJANLAR for b in kurallar.incele(a, d["cumleler"], d["mod"])]
            return {"bulgular": bulgular, "itirazlar": kurallar.itiraz_et(bulgular, d["metin"]),
                    "uyarilar": ["Yapay zekâdan yanıt alınamadı; yalnızca bilinen kalıplar tarandı, dolaylı ifadeler gözden kaçabilir."]}
    return dugum


def _gecerli(b: Bulgu, metin: str, kaynaklar: dict[str, Kaynak]) -> bool:
    """Uydurma kaynak veya metinde geçmeyen alıntı varsa bulgu atılır."""
    if b.kaynak_id not in kaynaklar:
        return False
    sikistir = lambda s: " ".join(sade(s).split())
    return not b.alinti or sikistir(b.alinti) in sikistir(metin)


def _supheci_dugumu(claude: ClaudeAjan | None):
    def dugum(d: Durum) -> dict:
        kaynaklar = bilgi_tabani().kaynaklar
        itirazlar = kurallar.itiraz_et(d["bulgular"], d["metin"])
        gecerli = [(i, b) for i, b in enumerate(d["bulgular"]) if _gecerli(b, d["metin"], kaynaklar)]
        if claude is None or not gecerli:
            return {"itirazlar": itirazlar}
        try:
            yeni = claude.itiraz_et([b for _, b in gecerli], d["metin"], kaynaklar)
        except AjanHatasi as e:
            log.warning("şüpheci ajan çalışmadı: %s", e)
            return {"itirazlar": itirazlar, "uyarilar": ["Şüpheci ajan yapay zekâdan yanıt alamadı."]}
        return {"itirazlar": itirazlar + [i.model_copy(update={"bulgu_no": gecerli[i.bulgu_no][0]}) for i in yeni]}
    return dugum


def _hakem(d: Durum) -> dict:
    """Aynı kaynağa dayanan bulguları birleştirir, itirazı düşer, belirsizi insana ayırır."""
    kaynaklar = bilgi_tabani().kaynaklar
    itiraz: dict[int, Itiraz] = {}
    for i in d["itirazlar"]:
        if i.bulgu_no not in itiraz or i.guc > itiraz[i.bulgu_no].guc:
            itiraz[i.bulgu_no] = i

    gruplar: dict[str, list[tuple[float, Bulgu, Itiraz | None]]] = {}
    for no, b in enumerate(d["bulgular"]):
        if not _gecerli(b, d["metin"], kaynaklar):
            continue
        it = itiraz.get(no)
        gruplar.setdefault(b.kaynak_id, []).append((b.guven * (1 - (it.guc if it else 0.0)), b, it))

    kararlar = []
    for kaynak_id, adaylar in gruplar.items():
        adaylar.sort(key=lambda a: -a[0])
        guven, b, it = adaylar[0]
        # Bağımsız ajanlar aynı kaynağı gösteriyorsa güven artar.
        en_iyi: dict[str, float] = {}
        for g, aday, _ in adaylar:
            en_iyi[aday.ajan] = max(g, en_iyi.get(aday.ajan, 0.0))
        destek = [a for a, g in en_iyi.items() if g >= INSAN]
        if len(destek) > 1:
            kalan = 1.0
            for a in destek:
                kalan *= 1 - en_iyi[a]
            guven = min(0.99, 1 - kalan)
        if guven < INSAN:
            continue
        k = kaynaklar[kaynak_id]
        kararlar.append(Karar(bulgu=b, kaynak_baslik=k.baslik, kaynak_metin=k.metin, kaynak_turu=k.tur,
                              destekleyen=destek, guven=round(guven, 2),
                              durum="kabul" if guven >= KABUL else "insan", itiraz=it.gerekce if it else ""))
    # İfade zaten kesin bir bulguyla işaretliyse, aynı yerdeki belirsiz bulgu insanı gereksiz yormasın.
    kesin = [k for k in kararlar if k.durum == "kabul"]
    kararlar = [k for k in kararlar if k.durum == "kabul" or not any(_ayni_yer(k, s) for s in kesin)]
    kararlar.sort(key=lambda k: (-CEZA[k.bulgu.siddet], -k.guven))

    neden = ""
    if len(d["metin"].split()) < EN_AZ_KELIME:
        neden = "Metin değerlendirme için çok kısa."
    elif any(k.durum == "insan" for k in kararlar):
        neden = "Ajanlar bazı bulgularda emin değil veya anlaşamadı."
    return {"kararlar": kararlar, "neden": neden}


def _ayni_yer(a: Karar, b: Karar) -> bool:
    x, y = sade(a.bulgu.alinti), sade(b.bulgu.alinti)
    return bool(x and y) and (x in y or y in x)


def _toplam_ceza(kararlar: list[Karar]) -> int:
    """Aynı ifade birden çok maddeye takılsa da bir kez, en ağır şiddetiyle cezalandırılır."""
    sayilan: list[Karar] = []
    for k in kararlar:  # ağırdan hafife sıralı gelir
        if not any(_ayni_yer(k, s) for s in sayilan):
            sayilan.append(k)
    return sum(CEZA[k.bulgu.siddet] for k in sayilan)


def _raporla(d: Durum, motor: str, insan: bool) -> dict:
    uyarilar = list(d.get("uyarilar", []))
    if motor == "kural":
        uyarilar.append("Yalnızca bilinen kalıplar tarandı; dolaylı ifadeler gözden kaçabilir.")
    puan = None if insan else max(0, 100 - _toplam_ceza(d["kararlar"]))
    return {"rapor": Rapor(mod=d["mod"], puan=puan, insan_kontrolu=insan, neden=d["neden"], kararlar=d["kararlar"],
                           maskelenen=d["maskelenen"], motor=motor, uyarilar=uyarilar)}


def kur(claude: ClaudeAjan | None = None, tek: bool = False):
    motor = "kural" if claude is None else claude.model if tek else f"kural+{claude.model}"
    g = StateGraph(Durum)
    g.add_node("hazirla", _hazirla)
    g.add_node("hakem", _hakem)
    g.add_node("otomatik", lambda d: _raporla(d, motor, insan=False))
    g.add_node("insan", lambda d: _raporla(d, motor, insan=True))
    g.add_edge(START, "hazirla")
    if claude and tek:
        g.add_node("tek", _tek_dugumu(claude))
        g.add_edge("hazirla", "tek")
        g.add_edge("tek", "hakem")
    else:
        g.add_node("supheci", _supheci_dugumu(claude))
        for ajan in AJANLAR:
            g.add_node(ajan, _ajan_dugumu(ajan, claude))
            g.add_edge("hazirla", ajan)
        g.add_edge(list(AJANLAR), "supheci")
        g.add_edge("supheci", "hakem")
    g.add_conditional_edges("hakem", lambda d: "insan" if d["neden"] else "otomatik", ["insan", "otomatik"])
    g.add_edge("otomatik", END)
    g.add_edge("insan", END)
    return g.compile()


@lru_cache(maxsize=1)
def _varsayilan():
    motor = os.environ.get("AURATEFY_MOTOR", "kural")
    if motor not in ("kural", "claude"):
        raise ValueError("AURATEFY_MOTOR 'kural' veya 'claude' olmalı")
    yapi = os.environ.get("AURATEFY_YAPI") or "tek"
    if yapi not in ("tek", "cok"):
        raise ValueError("AURATEFY_YAPI 'tek' veya 'cok' olmalı")
    return kur(ClaudeAjan() if motor == "claude" else None, tek=yapi == "tek")


def denetle(metin: str, mod: Mod, graf=None) -> Rapor:
    metin = metin.strip()
    if not metin:
        raise ValueError("Metin boş.")
    if len(metin) > EN_COK_KARAKTER:
        raise ValueError(f"Metin en fazla {EN_COK_KARAKTER} karakter olabilir.")
    return (graf or _varsayilan()).invoke({"ham": metin, "mod": mod, "bulgular": [], "uyarilar": []})["rapor"]
