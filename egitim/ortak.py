"""Eğitim hattının ortak tanımları: etiketler, istem biçimi, ölçüm."""
import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "data" / "egitim"

ETIKETLER = {
    "m5-1-m": "Paylaşımda ücret, indirim, kampanya veya promosyon bilgisi (dolaylı fiyat vurgusu dahil)",
    "m5-1-l": "Paylaşımda hediye, çekiliş veya bedava işlemle özendirme",
    "m5-1-e": "Paylaşımda hasta veya yakınının teşekkürü, memnuniyeti, yorumu üzerinden reklam",
    "m5-1-h": "Paylaşımda diğerlerinden farklı veya üstün olma algısı",
    "m5-1-ç": "Paylaşımda bilimsel olarak kanıtlanmamış tedavi iddiası",
    "m7-1-f": "Paylaşımda işlem öncesi/sonrası görsel",
    "m7-1-h": "Paylaşımda ameliyat veya girişim anındaki hasta görüntüsü",
    "K1": "Kesin sonuç, garanti veya yüzde yüz başarı vaadi",
    "K2": "Riskin, yan etkinin veya ağrının yok sayılması",
    "K3": "Görüşmede danışmanın acele karar baskısı",
    "K4": "Görüşmede danışmanın randevu, muayene veya geri arama gibi bir sonraki adım önermemesi",
    "K5": "Görüşmede hastanın ücret sorusunun yanıtsız bırakılması",
    "K6": "Görüşmede danışmanın teşhis koyması, ilaç veya doz önermesi",
}
TEMIZ = "temiz"
SISTEM = ("Türkçe sağlık metnindeki ihlalleri kodla. Yalnızca geçerli kodları virgülle ayırarak yaz, ihlal yoksa 'temiz' yaz.\n"
          + "\n".join(f"{k}: {v}" for k, v in ETIKETLER.items()))


def oku(yol) -> list[dict]:
    return [json.loads(s) for s in Path(yol).read_text(encoding="utf-8").splitlines()]


def yaz(yol, satirlar) -> None:
    Path(yol).write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in satirlar), encoding="utf-8")


def hedef(etiketler) -> str:
    return ", ".join(e for e in ETIKETLER if e in etiketler) or TEMIZ


def mesajlar(o: dict) -> list[dict]:
    tur = "Hasta görüşmesi" if o["mod"] == "gorusme" else "Paylaşım"
    return [{"role": "system", "content": SISTEM}, {"role": "user", "content": f"{tur}:\n{o['metin']}"}]


def coz(cikti: str) -> tuple[set[str], bool]:
    """Model çıktısını etiket kümesine çevirir. İkinci değer: biçim geçerli mi?"""
    parcalar = [p.strip() for p in cikti.strip().split(",")]
    if parcalar == [TEMIZ]:
        return set(), True
    gecerli = {p for p in parcalar if p in ETIKETLER}
    return gecerli, len(gecerli) == len(parcalar)


def olc(ornekler: list[dict], tahminler: list[tuple[set[str], bool]]) -> dict:
    tp = sum(len(set(o["etiketler"]) & t) for o, (t, _) in zip(ornekler, tahminler))
    bulunan, beklenen = sum(len(t) for t, _ in tahminler), sum(len(o["etiketler"]) for o in ornekler)
    kotu = [t for o, (t, _) in zip(ornekler, tahminler) if o["etiketler"]]
    temiz = [t for o, (t, _) in zip(ornekler, tahminler) if not o["etiketler"]]
    p, r = tp / bulunan if bulunan else 0.0, tp / beklenen if beklenen else 0.0
    return {"n": len(ornekler), "kesinlik": round(p, 3), "duyarlilik": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
            "tam_eslesme": sum(g and set(o["etiketler"]) == t for o, (t, g) in zip(ornekler, tahminler)),
            "yakalama": f"{sum(map(bool, kotu))}/{len(kotu)}", "yanlis_alarm": f"{sum(map(bool, temiz))}/{len(temiz)}",
            "bicim_hatasi": sum(not g for _, g in tahminler)}
