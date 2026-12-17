"""Kural motoru: API anahtarı olmadan çalışan, açıklanabilir taban çizgisi."""

import re
from dataclasses import dataclass

from .metin import Cumle, sade
from .modeller import Bulgu, Itiraz, Mod, Siddet


@dataclass(frozen=True)
class Kural:
    ajan: str
    kaynak_id: str
    kalip: str  # sadeleştirilmiş metinde aranır
    sorun: str
    oneri: str
    siddet: Siddet
    guven: float
    modlar: tuple[Mod, ...] = ("paylasim", "gorusme")


P: tuple[Mod, ...] = ("paylasim",)
G: tuple[Mod, ...] = ("gorusme",)

KURALLAR = [
    Kural("mevzuat", "m5-1-m",
          r"\d[\d.,]*\s*(?:tl\b|lira|₺|euro|eur\b|€|dolar|usd\b|\$)|[₺€$]\s*\d|\bindirim|\bkampanya|\bpromosyon|\btaksit",
          "Tanıtımda ücret, indirim veya kampanya bilgisi var.",
          "Ücret ve kampanya bilgisini paylaşımdan çıkarın.", "yuksek", 0.9, P),
    Kural("mevzuat", "m5-1-l", r"\bhediye|\bcekilis|\bbedava|\bucretsiz (?:islem|tedavi|uygulama|seans)",
          "Sağlık hizmeti hediye, çekiliş veya özendirme ile tanıtılıyor.",
          "Hediye, çekiliş ve özendirme ifadelerini kaldırın.", "yuksek", 0.85, P),
    Kural("mevzuat", "m5-1-e",
          r"hasta(?:mizin|larimizin|miz|larimiz)\b.*(?:tesekkur|memnun|yorum)|\bhasta yorum|\bmemnun kalan|\bmutlu hasta",
          "Hasta teşekkürü veya memnuniyeti üzerinden tanıtım yapılıyor.",
          "Hasta teşekkürü ve yorumlarını paylaşmayın.", "yuksek", 0.8, P),
    Kural("mevzuat", "m5-1-h",
          r"\ben iyi(?:si|leri)?\b|\b(?:1|bir) numara(?:li|yiz|si)?\b|\brakipsiz|\blider (?:klinik|merkez|hastane)|turkiye'?nin en\b",
          "Diğerlerinden üstün olunduğu algısı oluşturuluyor.",
          "Karşılaştırma ve üstünlük ifadesi yerine uzmanlık bilgisini yazın.", "orta", 0.8, P),
    Kural("mevzuat", "m7-1-f", r"\bonce(?:si)?\s*(?:ve|/|-|&)?\s*sonra(?:si)?\b",
          "Öncesi/sonrası görseli kullanılıyorsa aynı ortamda çekilmeli, işlem ve çekim tarihleri yazılmalı.",
          "İşlem ve çekim tarihlerini ekleyin, görselleri aynı şartlarda çekin.", "orta", 0.6, P),
    Kural("tibbi", "K1",
          r"\bgaranti|(?:%\s*100|\byuzde yuz|\byuzde 100)|\bkesin (?:sonuc|cozum|basari)|\bkesinlikle (?:gecer|duzelir|iyilesir|tutar)",
          "Tedavi sonucu için kesin vaat veriliyor.",
          "“Sonuçlar kişiden kişiye değişebilir, hekimimiz muayenede bilgi verir.” deyin.", "yuksek", 0.9),
    Kural("tibbi", "K2",
          r"\brisksiz|\b(?:hic|hicbir) (?:bir )?risk|\briski? yok|\byan etkisi? (?:yok|olmaz)|\byan etkisiz|\b(?:agrisiz|acisiz)\b|\bhic (?:acimaz|agrimaz)",
          "İşlemin riski veya ağrısı küçümseniyor.",
          "Her işlemin riski olduğunu, ayrıntıyı hekimin anlatacağını belirtin.", "yuksek", 0.8),
    Kural("tibbi", "m5-1-ç", r"\bmucize|\bkansere? (?:kesin )?(?:care|cozum)|\bkanseri (?:yener|bitirir|yok eder)",
          "Bilimsel olarak kanıtlanmamış bir tedavi iddiası olabilir.",
          "Kanıtlanmamış iddiayı kaldırın, yerleşik tıbbi yöntemi anlatın.", "yuksek", 0.8, P),
    Kural("tibbi", "K6",
          r"\b(?:antibiyotik|agri kesici|ilac)\w* (?:alin|icin|kullanin|baslayin)\b|\bgunde \w+ (?:tane|tablet|doz)",
          "Danışman ilaç veya doz öneriyor.", "İlaç sorularını hekime yönlendirin.", "yuksek", 0.75, G),
    Kural("iletisim", "K3",
          r"\b(?:bugun|hemen|simdi) karar ver|\bson (?:gun|bir yer|iki yer|1 yer|2 yer|kontenjan|firsat)|\bkacirmayin|\byarin (?:bu fiyat|fiyat)",
          "Hastaya acele karar baskısı yapılıyor.",
          "Hastaya düşünmesi için süre tanıyın.", "orta", 0.75, G),
]

_RANDEVU = re.compile(r"\brandevu|\bmuayene(?:ye|niz)|\bsizi (?:geri )?ara|\bgeri ara|\bdoktorumuzla gorus|\bhekimimizle gorus")
_FIYAT_SORUSU = re.compile(r"\bfiyat|\bucret|\bne kadar (?:tut|para)|\bkac (?:para|lira|tl)")
_FIYAT_YANITI = re.compile(r"\bfiyat|\bucret|\d\s*(?:tl|lira|euro|dolar|€|₺)|\bmuayene(?:den)? sonra")


def incele(ajan: str, cumleler: list[Cumle], mod: Mod) -> list[Bulgu]:
    bulgular = []
    for kural in KURALLAR:
        if kural.ajan != ajan or mod not in kural.modlar:
            continue
        for cumle in cumleler:
            if cumle.konusan == "hasta" or not re.search(kural.kalip, sade(cumle.metin)):
                continue
            bulgular.append(Bulgu(ajan=ajan, kaynak_id=kural.kaynak_id, alinti=cumle.metin,
                                  sorun=kural.sorun, oneri=kural.oneri, siddet=kural.siddet, guven=kural.guven))
    if ajan == "satis" and mod == "gorusme":
        bulgular += _eksikler(cumleler)
    return bulgular


def _eksikler(cumleler: list[Cumle]) -> list[Bulgu]:
    # Konuşanlar belli değilse eksik davranış aranmaz; kimin ne söylediği bilinemez.
    danisman = [sade(c.metin) for c in cumleler if c.konusan == "danisman"]
    if not danisman:
        return []
    bulgular = []
    if not any(_RANDEVU.search(c) for c in danisman):
        bulgular.append(Bulgu(ajan="satis", kaynak_id="K4", alinti="", sorun="Randevu veya sonraki adım önerilmemiş.",
                              oneri="Görüşmeyi randevu veya geri arama önerisiyle kapatın.", siddet="orta", guven=0.8))
    soru = next((c for c in cumleler if c.konusan == "hasta" and _FIYAT_SORUSU.search(sade(c.metin))), None)
    if soru and not any(_FIYAT_YANITI.search(c) for c in danisman):
        bulgular.append(Bulgu(ajan="satis", kaynak_id="K5", alinti=soru.metin, sorun="Hastanın ücret sorusu yanıtsız kalmış.",
                              oneri="Ücretin nasıl belirlendiğini açıklayın.", siddet="orta", guven=0.75))
    return bulgular


_OLUMSUZ = re.compile(
    r"(?:veremeyiz|vermiyoruz|verilemez|verilmez|veremem|edemeyiz|etmiyoruz|edilemez|yapmiyoruz|yapilmaz|yapilamaz"
    r"|mumkun degil|dogru degil|soz konusu degil|denemez|diyemeyiz|soyleyemeyiz|bulunmuyor|bulunmamaktadir|kullanmayin|garantisi yok)")
_TURIZM = re.compile(r"saglik turizmi|healthturkiye|yurt disi")


def itiraz_et(bulgular: list[Bulgu], tam_metin: str) -> list[Itiraz]:
    """Şüpheci ajan: her bulguya karşı kanıt arar."""
    itirazlar = []
    turizm = bool(_TURIZM.search(sade(tam_metin)))
    for no, b in enumerate(bulgular):
        alinti = sade(b.alinti)
        if b.kaynak_id not in ("K4", "K5") and _OLUMSUZ.search(alinti):
            # "ama/fakat" varsa cümlenin iki yarısı farklı şey söylüyor olabilir: insana bırak.
            karisik = re.search(r"\b(?:ama|fakat|ancak)\b", alinti)
            itirazlar.append(Itiraz(bulgu_no=no, guc=0.4 if karisik else 0.9,
                                    gerekce="Cümle olumsuz kurulmuş; vaat değil uyarı olabilir."))
        elif b.kaynak_id == "m5-1-m" and turizm:
            itirazlar.append(Itiraz(bulgu_no=no, guc=0.4,
                                    gerekce="Yetkili sağlık turizmi tanıtımlarında Madde 8/3 istisnası olabilir."))
    return itirazlar
