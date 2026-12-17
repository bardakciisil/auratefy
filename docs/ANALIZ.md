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
| F5 | Belirsiz sonucu insana yönlendirme | ✅ yönlendirme var, onay ekranı 4. aşamada |
| F6 | Telegram botu | ✅ Telegram bağlantısı doğrulandı |
| F7 | Web sitesi ve API | ✅ |
| F8 | Claude ile anlamsal inceleme | ✅ ölçüldü, bkz. bölüm 9 |
| F9 | Ses kaydı yükleme | ⬜ 5. aşama |
| F10 | Üyelik, klinik paneli, ödeme | ⬜ 5. aşama |

### 7.2 İşlevsel olmayan

| No | Gereksinim | Durum |
|---|---|---|
| N1 | Uygulama gelen metni kaydetmez, günlüğe yazmaz | ✅ |
| N2 | Telefon, TC no, IBAN ve e-posta incelemeden önce gizlenir | ✅ isimler otomatik gizlenmez |
| N3 | Kişi başı ve günlük kullanım sınırı | ✅ |
| N4 | Yapay zekâ servisi çökerse kurallarla devam etme | ✅ |
| N5 | P95 yanıt süresi: kural motorunda 100 ms altı | ✅ ölçüm: 6 ms (geliştirme bilgisayarı) |
| N6 | Claude kullanılınca verinin yurt dışına çıktığını bildirme | ✅ botta; web için canlıya çıkmadan eklenecek |

## 8. Mimari

```
Telegram ─┐
          ├→ hazırla ─→ mevzuat  ─┐
Web / API ┘  (maske,    tıbbi     ├→ şüpheci → hakem ─→ puan ve rapor
              arama)    iletişim  │                 └─→ insan kontrolü
                        satış    ─┘
```

- **Orkestrasyon:** LangGraph; dört ajan paralel çalışır.
- **Hiyerarşik arama:** yönetmelik madde → fıkra → bent olarak bölünür. BM25 ve karakter n-gram sıralamaları RRF ile birleşir. Anlamsal embedding henüz yoktur.
- **Çelişki yönetimi:** şüpheci ajan karşı kanıt arar, güveni düşürür. Aynı kaynağı gösteren bağımsız ajanlar güveni artırır.
- **Karar:** güven ≥ 0,70 kabul; 0,40–0,70 insan; altı elenir. Eşikler başlangıç değeridir, henüz kalibre edilmedi.

## 9. İşe yarıyor mu?

17 Aralık 2026 ölçümü: 37 sentetik örnek, `claude-opus-5-5`, tek koşu.

| Ölçüt | Kural motoru | Kural + Claude |
|---|---|---|
| Açık ihlali yakalama | 15/15 | 15/15 |
| **Dolaylı ihlali yakalama** | **1/11** | **10/11** |
| Temiz metinde yanlış alarm | 1/11 | 0/11 |
| Madde düzeyinde kesinlik | 17/18 | 26/43 |
| Süre, ortanca / P95 | 1 sn altı | 7,4 sn / 14,0 sn |
| İnceleme başına maliyet | 0 | yaklaşık 0,04 dolar |

Mevzuat araması (20 soru): Recall@1 0,90 · Recall@5 1,00.

**Yorum:** Claude ajanları dolaylı anlatımda belirgin fark yaratıyor ve temiz metinlerde yanlış alarm vermedi. Madde kesinliğinin düşük görünmesinin nedeni, sorunlu metinlerde etiketlenenden fazla madde göstermesidir. Bu ek maddelerin ne kadarının haklı olduğunu uzman değerlendirmelidir. Kaçırılan tek örnek dolaylı hasta memnuniyeti ifadesidir.

**Ölçümün sınırı:** Set küçük ve sentetiktir; sistemi geliştirenle örnekleri yazan aynıdır. Dolaylı 11 örnekten 2'si, çekirdek maddeleri ekleme düzeltmesi sırasında görülmüştü; onlar çıkarılınca sonuç 8/9'dur. Tek LLM çağrısıyla karşılaştırma henüz yapılmadı, bu yüzden kazancın çok ajanlı yapıdan geldiği söylenemez.

Ham çıktılar: `data/eval/sonuc-kural.jsonl`, `data/eval/sonuc-claude.jsonl`.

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
| Yönetmelik metni ikincil kaynaktan alındı | Canlıya çıkmadan Resmî Gazete (12.11.2025, sayı 33075) ile karşılaştırılmalı |
| Gerçek hasta verisi gönderilmesi | Uyarı ve maskeleme; ticari kullanımdan önce KVKK danışmanlığı |
| Yapay zekâ maliyeti | Günlük sınır, varsayılan olarak ücretsiz kural motoru |

## 12. Teknik kapsam

| Konu | Nerede? | Durum |
|---|---|---|
| Çok ajanlı mimari, çelişki, uzlaşma | `src/auratefy/denetim.py` | ✅ |
| Hiyerarşik RAG, Precision/Recall ölçümü | `bilgi.py`, `scripts/degerlendir.py` | 🟡 embedding ve vektör veritabanı eksik |
| Gerekçe, belirsizlik, insana yönlendirme | Hakem düğümü | 🟡 kalibrasyon eksik |
| SFT, QLoRA, DPO | 3. aşama | ⬜ |
| vLLM, quantization, P95 | 4. aşama | ⬜ |
| Ses işleme | 5. aşama | ⬜ |

## Kaynaklar

- [Yönetmelik metni, 12 Kasım 2025 (Alomaliye)](https://www.alomaliye.com/2025/11/12/saglik-hizmetlerinde-tanitim-ve-bilgilendirme-faaliyetleri-hakkinda-yonetmelik-2025/)
