# Auratefy – Proje Analiz ve Gereksinim Dokümanı

| | |
|---|---|
| Sürüm | 0.1 |
| Tarih | 17 Aralık 2026 |
| Durum | 1. aşama (çalışan temel) |

## 1. Özet

Auratefy, Türkçe sağlık tanıtımlarını ve hasta görüşmelerini kontrol eder. Riskli ifadeyi bulur, dayanağını gösterir, düzeltme önerir ve emin olmadığında puan vermeyip insana yönlendirir. Web sitesinden ve Telegram botundan kullanılır.

## 2. Amaç

Kliniklerin, hekimlerin ve ajansların bir metni yayımlamadan önce saniyeler içinde kontrol edebilmesi; kliniklerin hasta görüşmelerini aynı ölçütlerle değerlendirebilmesi.

## 3. Çözdüğü sorun

| Sorun | Auratefy'ın yanıtı |
|---|---|
| 12 Kasım 2025'te yönetmelik değişti; paylaşımı hazırlayan kişi kuralı bilmeyebilir | Metni güncel yönetmelikle karşılaştırır, ilgili maddeyi gösterir |
| Paylaşımda fiyat, indirim, hediye veya hasta teşekkürü kullanılması yaptırıma yol açabilir | Yayımdan önce uyarır ve düzeltme önerir |
| Yönetici tüm görüşmeleri tek tek okuyamaz | Her görüşmeyi aynı ölçütlerle inceler, sorunlu cümleyi gösterir |
| Yapay zekâ yanlış ama kendinden emin konuşabilir | Alıntısı veya kaynağı doğrulanmayan bulguyu atar, belirsizi insana bırakır |

## 4. Hedef kitle

| Kullanıcı | Neden kullanır? | Nereden? |
|---|---|---|
| Hekim, diş hekimi | Paylaşımını yayımlamadan kontrol etmek için | Telegram |
| Klinik sosyal medya sorumlusu, ajans | Her müşteri metnini hızlıca taramak için | Telegram, web |
| Klinik yöneticisi | Danışman görüşmelerini değerlendirmek için | Web, ileride panel |
| Sağlık turizmi kuruluşu | Yurt içi ve yurt dışı kurallarını ayırmak için | Web |
| Hasta | Gördüğü reklamdaki abartılı vaadi fark etmek için | Telegram |

**Ödeme yapması beklenen kesim:** klinikler ve ajanslar. Bireysel kullanım ücretsizdir.

## 5. Nasıl kullanılır?

1. Kullanıcı botu veya siteyi açar, metnin türünü seçer: **paylaşım** ya da **görüşme**.
2. Metni gönderir.
3. Puanı, sorunlu cümleyi, dayanağı ve öneriyi görür.
4. Sistem emin değilse puan yerine "insan kontrolü gerekli" sonucunu görür.

Tür ayrımı önemlidir: yönetmelik tanıtım faaliyetlerini düzenler. Örneğin paylaşımda fiyat yazmak yasaktır (5/1-m), hastanın sorusuna telefonda yanıt vermek ise bu kapsamda işaretlenmez.

## 6. Kapsam dışı

- Teşhis, tedavi önerisi veya tıbbi karar desteği
- Hukuki görüş; sonuç yalnızca ön kontroldür
- Görselin kendisinin incelenmesi (1. aşamada yalnızca metin)

## 7. Gereksinimler

### 7.1 İşlevsel

| No | Gereksinim | Durum |
|---|---|---|
| F1 | Metni paylaşım veya görüşme olarak inceleme | ✅ |
| F2 | Her bulguda alıntı, dayanak ve öneri gösterme | ✅ |
| F3 | Mevzuat ile kalite ölçütünü ayrı gösterme | ✅ |
| F4 | Dört uzman ajan, bir şüpheci, bir hakem | ✅ |
| F5 | Belirsiz sonucu insana yönlendirme | ✅ uzman kontrol ekranı dahil |
| F6 | Telegram botu | ✅ Telegram bağlantısı doğrulandı |
| F7 | Web sitesi ve API | ✅ |
| F8 | Claude ile anlamsal inceleme | ✅ ölçüldü, bkz. bölüm 9 |
| F9 | Ses kaydı yükleme | ⬜ 5. aşama |
| F10 | Üyelik, klinik paneli, ödeme | ⬜ 5. aşama |

### 7.2 İşlevsel olmayan

| No | Gereksinim | Durum |
|---|---|---|
| N1 | Metin kaydedilmez; yalnızca kullanıcı uzman kontrolünü kabul ederse maskelenerek saklanır | ✅ bekleyenler 30 günden eskiyse yeni kayıt gelince silinir |
| N2 | Telefon, TC no, IBAN ve e-posta incelemeden önce gizlenir | ✅ isimler otomatik gizlenmez |
| N3 | Kişi başı ve günlük kullanım sınırı | ✅ |
| N4 | Yapay zekâ servisi çökerse kurallarla devam etme | ✅ |
| N5 | P95 yanıt süresi: kural motorunda 100 ms altı | ✅ ölçüm: 6 ms (geliştirme bilgisayarı) |
| N6 | Claude kullanılınca verinin yurt dışına çıktığını bildirme | ✅ bot ve web |

## 8. Mimari

```
Telegram ─┐
          ├→ hazırla ─→ mevzuat  ─┐
Web / API ┘  (maske,    tıbbi     ├→ şüpheci → hakem ─→ puan ve rapor
              arama)    iletişim  │                 └─→ insan kontrolü
                        satış    ─┘
```

- **Orkestrasyon:** LangGraph. Şema çok ajanlı yapıdır; varsayılan yapıda dört ajan ve şüphecinin yerini tek Claude çağrısı alır (bölüm 9).
- **Hiyerarşik arama:** yönetmelik madde → fıkra → bent olarak bölünür. BM25 ve karakter n-gram sıralamaları RRF ile birleşir. Embedding + Qdrant isteğe bağlıdır.
- **Çelişki yönetimi:** şüpheci ajan karşı kanıt arar, güveni düşürür. Aynı kaynağı gösteren bağımsız ajanlar güveni artırır.
- **Karar:** güven ≥ 0,70 kabul; 0,40–0,70 insan; altı elenir. Eşikler başlangıç değeridir, henüz kalibre edilmedi.

## 9. İşe yarıyor mu?

17 Aralık 2026 ölçümü: 37 sentetik örnek, `claude-opus-5-5`, tek koşu.

| Ölçüt | Kurallar | Tek Claude çağrısı | Çok ajanlı (4 ajan + şüpheci) |
|---|---|---|---|
| Açık ihlali yakalama | 15/15 | 15/15 | 15/15 |
| **Dolaylı ihlali yakalama** | 1/11 | **11/11** | 10/11 |
| Temiz metinde yanlış alarm | 1/11 | 0/11 | 0/11 |
| Madde düzeyinde kesinlik | 17/18 | 27/51 | 26/43 |
| Süre, ortanca / P95 | 1 sn altı | 3,5 / 6,4 sn | 7,4 / 14,0 sn |
| İnceleme başına maliyet | 0 | yaklaşık 0,013 dolar | yaklaşık 0,04 dolar |

**Çok ajanlı yapı bu sette kazanç sağlamadı.** Tek çağrı aynı işi yaklaşık üçte bir maliyetle ve yarı sürede yaptı; bu yüzden varsayılan yapı tek çağrıdır. Çok ajanlı yapı madde seçiminde biraz daha kesindi (26/43'e karşı 27/51), ama fark bu kadar küçük bir sette sonuç çıkarmaya yetmez. `AURATEFY_YAPI=cok` ile açılabilir. Asıl kazancı sağlayan, mevzuatın doğru maddelerinin modele verilmesi ve Claude'un kendisidir.

| Arama (Recall@5) | Soru cümleleri (20) | Dolaylı ihlal metinleri (11) |
|---|---|---|
| BM25 + n-gram | 1,00 | 0,27 |
| Embedding (multilingual-e5-small, Qdrant) | 1,00 | **0,64** |
| Üçü birden | 1,00 | 0,45 |

**Güven kalibrasyonu:** ECE tek çağrıda 0,32, çok ajanlıda 0,33; model olduğundan emin görünüyor. Etiketler yalnızca ana ihlali içerdiği için bu değer gerçekte olduğundan kötü çıkıyor olabilir. Eşikler, uzman etiketleri gelmeden değiştirilmedi.

**Ölçümün sınırı:** Set küçük ve sentetiktir; sistemi geliştirenle örnekleri yazan aynıdır. Dolaylı 11 örnekten 2'si sistem düzeltilirken görülmüştü. Madde kesinliğinin düşük görünmesi, sorunlu metinlerde etiketlenenden fazla madde gösterilmesindendir; bunların ne kadarının haklı olduğunu uzman söyleyecek.

Sonradan üretilen bağımsız 84 örneklik sentetik testte kural motoru sorunlu metinlerin yalnızca 9/55'ini yakaladı ve 8/29 yanlış alarm verdi; yukarıdaki kural sonuçları iyimserdir.

Ham çıktılar: `data/eval/sonuc-*.jsonl`.

## 10. Gelir modeli (doğrulanmamış varsayım)

| Paket | İçerik |
|---|---|
| Ücretsiz | Telegram botu ve web, günlük sınırla |
| Klinik / Ajans | Ekip kullanımı, geçmiş, rapor, özel kurallar; aylık abonelik |
| Kurumsal | Klinik sunucusuna kurulum, çağrı merkezi bağlantısı |

Doğrulama: 10 klinik veya ajansla görüşme. Hedef, en az 3'ünün ücretli denemeyi kabul etmesi.

## 11. Riskler

| Risk | Önlem |
|---|---|
| Kullanıcı sonucu hukuki onay sanabilir | Her sonuçta uyarı; temiz metne "100 puan" gösterilmez |
| Yönetmelik değişebilir | Metin tarihli dosyada; değişiklikler düzenli kontrol edilmeli |
| Gerçek hasta verisi gönderilmesi | Uyarı ve maskeleme; ticari kullanımdan önce KVKK danışmanlığı |
| Yapay zekâ maliyeti | Günlük sınır, varsayılan olarak ücretsiz kural motoru |

## 12. Teknik kapsam

| Konu | Nerede? | Durum |
|---|---|---|
| Çok ajanlı mimari, çelişki, uzlaşma | `src/auratefy/denetim.py` | ✅ |
| Hiyerarşik RAG, Precision/Recall ölçümü | `bilgi.py`, `scripts/degerlendir.py` | ✅ |
| Gerekçe, belirsizlik, insana yönlendirme | Hakem düğümü | 🟡 ölçüldü, uzman etiketi bekliyor |
| SFT, QLoRA, DPO | `egitim/`, [EGITIM.md](EGITIM.md) | 🟡 hat çalışıyor, model ürün için yeterli değil |
| vLLM, quantization, P95 | 4. aşama | ⬜ |
| Ses işleme | 5. aşama | ⬜ |

## Kaynaklar

- [Resmî Gazete, 12 Kasım 2025, sayı 33075](https://www.resmigazete.gov.tr/eskiler/2025/11/20251112-2.htm)
