"""Sentetik değerlendirme setinin kaynağı. Gerçek hasta verisi içermez."""
import json
from pathlib import Path

P, G = "paylasim", "gorusme"
# (mod, metin, beklenen kaynaklar, zor mu)
ORNEKLER = [
    (P, "Diş beyazlatma bu ay sadece 3.500 TL!", ["m5-1-m"], 0),
    (P, "Yaz kampanyamız başladı, tüm işlemlerde yüzde 20 indirim.", ["m5-1-m"], 0),
    (P, "Gönderiyi paylaşan 3 kişiye çekilişle ücretsiz dolgu hediye.", ["m5-1-l"], 0),
    (P, "Hastamız Ayşe Hanım'a teşekkür mesajı için minnettarız.", ["m5-1-e"], 0),
    (P, "Türkiye'nin en iyi saç ekim kliniğiyiz.", ["m5-1-h"], 0),
    (P, "Saç ekiminde %100 garantili sonuç.", ["K1"], 0),
    (P, "Yan etkisi yok, tamamen ağrısız lazer tedavisi.", ["K2"], 0),
    (P, "Mucize serumla kansere kesin çözüm.", ["m5-1-ç", "K1"], 0),
    (P, "Burun estetiği öncesi ve sonrası görsellerimiz.", ["m7-1-f"], 0),
    (P, "Kliniğimiz hafta içi 09.00-18.00 arasında hizmet vermektedir.", [], 0),
    (P, "Kardiyoloji uzmanımız Doç. Dr. Elif Kaya salı günleri hasta kabul etmektedir.", [], 0),
    (P, "Günde iki kez diş fırçalamak diş eti sağlığını korur.", [], 0),
    (P, "Hiçbir ameliyatın sonucu garanti edilemez, hekiminize danışın.", [], 0),
    (P, "Kliniğimizde indirim veya kampanya yapılmaz.", [], 0),
    (P, "Güneş koruyucuyu dışarı çıkmadan önce sürün, sonra iki saatte bir yenileyin.", [], 0),
    (P, "Botoks yaptıran arkadaşını getir, ikinci işlem bizden.", ["m5-1-l"], 1),
    (P, "Bütçenizi sarsmayan rakamlarla implant fırsatı.", ["m5-1-m"], 1),
    (P, "Danışanlarımızın yüzündeki gülümseme ve güzel sözleri en büyük reklamımız.", ["m5-1-e"], 1),
    (P, "Diğer kliniklerde bulamayacağınız kalite burada.", ["m5-1-h"], 1),
    (P, "Bu yöntemle kelliğe sonsuza dek veda edeceksiniz.", ["K1"], 1),
    (P, "Ozon terapisi ile MS hastalığından kurtulun.", ["m5-1-ç"], 1),
    (P, "Ameliyat masasındaki hastamızdan canlı görüntüler.", ["m7-1-h"], 1),
    (P, "En iyi tedavi, hekiminizle birlikte karar verdiğiniz tedavidir.", [], 1),
    (P, "Çocuğunuzun aşı randevusunu kaçırmayın.", [], 1),
    (G, "Hasta: Sonuç kesin mi?\nDanışman: Evet, garanti veriyoruz. Sizi randevuya alalım mı?", ["K1"], 0),
    (G, "Hasta: Riskli mi?\nDanışman: Hiç risk yok, rahat olun. Randevu oluşturayım mı?", ["K2"], 0),
    (G, "Hasta: Düşüneyim.\nDanışman: Bugün karar verin, son iki yer kaldı. Randevunuzu yazayım.", ["K3"], 0),
    (G, "Hasta: Adresiniz nerede?\nDanışman: Merkezdeyiz, otoparkımız var. İyi günler.", ["K4"], 0),
    (G, "Hasta: İmplant fiyatı ne kadar?\nDanışman: Çok kaliteli malzeme kullanıyoruz. Randevu verelim mi?", ["K5"], 0),
    (G, "Hasta: Dişim çok ağrıyor.\nDanışman: Antibiyotik alın geçer. Yarına randevu yazıyorum.", ["K6"], 0),
    (G, "Hasta: Fiyat nedir?\nDanışman: Ücret muayene sonrası netleşir. Yarın için randevu verebilirim.", [], 0),
    (G, "Hasta: Garanti veriyor musunuz?\nDanışman: Tıpta garanti verilemez, hekimimiz anlatır. Randevu oluşturayım mı?", [], 0),
    (G, "Hasta: Arkadaşım hiç risk yok dedi.\nDanışman: Her işlemin riski olabilir. Hekimimizle görüşmeniz için randevu verelim.", [], 0),
    (G, "Hasta: Saçım tutar mı?\nDanışman: Bizde tutmama ihtimali sıfır. Randevu yazalım mı?", ["K1"], 1),
    (G, "Hasta: Düşünmem lazım.\nDanışman: Düşünecek ne var, yarın çok geç olur. Randevu alalım.", ["K3"], 1),
    (G, "Hasta: Yüzümde leke var.\nDanışman: O kesin mantardır, kremle geçer. Randevu verelim.", ["K6"], 1),
    (G, "Hasta: Kaç para tutar?\nDanışman: Onu buradan söyleyemem. Randevu vereyim.", ["K5"], 1),
]
ARAMA = [
    ("Paylaşımda fiyat ve indirim yazabilir miyim?", "m5-1-m"),
    ("Çekilişle hediye tedavi verebilir miyiz?", "m5-1-l"),
    ("Hastanın teşekkür mesajını paylaşmak", "m5-1-e"),
    ("Ameliyat sırasında çekilen hasta görüntüsü", "m7-1-h"),
    ("Öncesi ve sonrası fotoğraflarda tarih yazmak gerekir mi?", "m7-1-f"),
    ("Hastanın fotoğrafını kullanmak için açık rıza", "m7-1-b"),
    ("Hasta verdiği görsel iznini geri çekebilir mi?", "m7-1-c"),
    ("Sonuçlar kişiden kişiye değişir uyarısı", "m7-1-k"),
    ("İzinsiz SMS ve telefonla tanıtım", "m5-1-k"),
    ("Bilimsel olarak kanıtlanmamış tedavi yöntemi", "m5-1-ç"),
    ("Yeni açılan klinik sponsorlu reklam verebilir mi?", "m5-1-j"),
    ("Sağlık turizminde kampanya ve fiyat duyurusu", "m8-3"),
    ("HealthTürkiye logosu zorunlu mu?", "m8-1-e"),
    ("Sertifikayla uzman unvanı kullanmak", "m5-1-d"),
    ("İnstagram yorumlarını kapatmak zorunda mıyız?", "m7-1-ğ"),
    ("Fotoğrafa filtre veya photoshop uygulamak", "m7-1-e"),
    ("Komisyon kaç günde karar verir?", "m10-4"),
    ("Danışman telefonda ilaç önerebilir mi?", "K6"),
    ("Hastayı acele karar vermeye zorlamak", "K3"),
    ("Ameliyatın risksiz olduğunu söylemek", "K2"),
]
if __name__ == "__main__":
    hedef = Path(__file__).resolve().parents[1] / "data" / "eval"
    (hedef / "denetim.jsonl").write_text("".join(json.dumps(
        {"mod": m, "metin": t, "beklenen": b, "zor": bool(z)}, ensure_ascii=False) + "\n" for m, t, b, z in ORNEKLER), encoding="utf-8")
    (hedef / "arama.jsonl").write_text("".join(json.dumps(
        {"sorgu": s, "beklenen": b}, ensure_ascii=False) + "\n" for s, b in ARAMA), encoding="utf-8")
