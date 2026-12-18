# Auratefy

**Türkçe sağlık tanıtımlarını ve hasta görüşmelerini denetleyen yapay zekâ sistemi.** Çok ajanlı ve tek çağrılı iki yapıyı aynı testte karşılaştırır. Riskli ifadeyi bulur, dayandığı yönetmelik maddesini gösterir, düzeltme önerir. Emin olmadığında puan vermez, insana yönlendirir.

## Hemen deneyin

| | Adres | Nasıl |
|---|---|---|
| 🌐 Web | **[auratefy.com](https://www.auratefy.com)** | Metin türünü seçin, metni yapıştırın, "Kontrol et"e basın. "Örnek doldur" hazır bir örnek koyar. |
| 💬 Telegram | **[@Auratefy_bot](https://t.me/Auratefy_bot)** | Metni gönderin, türünü seçin; rapor birkaç saniyede gelir. |

**Durum (18 Aralık 2026):** Web ve Telegram botu canlı ve herkese açık; Claude (`claude-opus-5-5`) ile çalışır. Sunucusuz olarak Vercel'de barınır, bot webhook ile bağlıdır, yani hiçbir kişisel bilgisayara bağlı değildir. Uzman kontrol ekranı hazırdır; uzman etiketleri bekleniyor. Gönderilen metin kaydedilmez. Ön kontrol aracıdır; hukuki veya tıbbi görüş yerine geçmez.

> **In English:** Auratefy is an LLM system that audits Turkish healthcare ads and patient conversations. It ships two architectures on LangGraph: a single-call pipeline, and a multi-agent one with four parallel specialists and a skeptic. In both, a deterministic referee drops unverifiable claims and routes uncertain cases to a human. Findings are grounded in the current Turkish regulation through hierarchical retrieval. On a first 37-sample synthetic test, detection of *indirect* violations rose from 1/11 (rules) to 10/11 (multi-agent) and 11/11 (single call), with no Claude false alarms on clean texts. Since the single call matched the agents at about a third of the cost, it is the default. A QLoRA SFT + DPO pipeline for Qwen2.5-0.5B runs on a 4 GB laptop GPU: SFT raised F1 from 0.06 to 0.39 on held-out synthetic data, while DPO hurt it. Live at [auratefy.com](https://www.auratefy.com) and [@Auratefy_bot](https://t.me/Auratefy_bot) (Vercel, serverless, Telegram webhook). Early-stage project; see [limitations](#sınırlar).

## Hangi sorunu çözüyor?

Sağlık tanıtımı kuralları 12 Kasım 2025'te yenilendi. Paylaşımda fiyat, indirim, hediye veya hasta teşekkürü kullanmak yasak, ama metni hazırlayan kişi bunu bilmeyebilir. Üstelik ihlal çoğu zaman açık yazılmaz:

| Metin | Kelime araması | Auratefy |
|---|---|---|
| "Diş beyazlatma 3.500 TL!" | Yakalar | Yakalar |
| "**Bütçenizi sarsmayan rakamlarla** implant fırsatı" | Kaçırır | Madde 5/1-m: ücret ve kampanya bilgisi |
| "Hiçbir ameliyatın sonucu **garanti edilemez**" | Yanlış alarm verebilir | Sorun yok: cümle olumsuz |

Hekimler, klinikler ve ajanslar metni yayımlamadan önce; klinik yöneticileri de hasta görüşmelerini değerlendirmek için kullanabilir.

## Nasıl çalışıyor?

Şema çok ajanlı yapıyı gösterir. Varsayılan tek çağrılı yapıda dört ajan ve şüphecinin yerini tek Claude çağrısı alır; hazırlık, hakem ve insan kontrolü aynıdır.

```mermaid
flowchart LR
    A[Web / API / Telegram] --> B[Hazırlık<br/>kişisel veri maskeleme<br/>+ mevzuat arama]
    B --> C1[Mevzuat ajanı]
    B --> C2[Tıbbi ajan]
    B --> C3[İletişim ajanı]
    B --> C4[Satış ajanı]
    C1 & C2 & C3 & C4 --> D[Şüpheci ajan<br/>bulguları çürütmeye çalışır]
    D --> E[Hakem<br/>kanıtı doğrular, güveni hesaplar]
    E -->|emin| F[Puan ve gerekçeli rapor]
    E -->|emin değil| G[İnsan kontrolü]
```

1. **Hazırlık.** Telefon, TC no, IBAN ve e-posta gizlenir. Yönetmelik madde → fıkra → bent olarak bölünmüştür; ilgili parçalar BM25 ve karakter n-gram sıralamalarının birleşimiyle (RRF) bulunur.
2. **Uzman ajanlar.** Paralel çalışırlar. Her biri açıklanabilir kuralları ve Claude'u birlikte kullanır.
3. **Şüpheci.** Olumsuz cümle, hastanın kendi sözü veya mevzuat istisnası gibi karşı kanıt arar.
4. **Hakem.** Kod ile çalışır, LLM değildir. Metinde geçmeyen alıntıyı ve var olmayan maddeyi atar, uzlaşan ajanlarda güveni artırır, itirazda düşürür.
5. **Karar.** Güven yeterliyse puan verilir; değilse sonuç insana bırakılır.

### Tasarım kararları

| Karar | Neden |
|---|---|
| Puanı LLM değil kod hesaplar | Aynı bulgular her zaman aynı puanı verir |
| Her alıntı özgün metinde aranır | Uydurma bulgu rapora giremez |
| Paylaşım ve görüşme ayrı incelenir | Yönetmelik tanıtımı düzenler; hastanın fiyat sorusunu yanıtlamak aynı şey değildir |
| Mevzuat ile kalite ölçütü ayrı gösterilir | "Garanti" gibi bir ifade, açık bir madde yoksa kanun ihlali diye sunulmaz |
| Claude'a ulaşılamazsa kurallar devam eder | Servis kesintisi sistemi durdurmaz |

## Sonuçlar

17 Aralık 2026, 37 sentetik örnek, `claude-opus-5-5`, tek koşu:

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

Dolaylı metinlerde embedding belirgin biçimde daha iyi, ama tek başına yeterli değil. Bu nedenle paylaşımın temel maddeleri aramadan bağımsız olarak hep verilir; embedding isteğe bağlıdır (`AURATEFY_EMBEDDING=1`).

**Güven kalibrasyonu:** ECE tek çağrıda 0,32, çok ajanlıda 0,33; model olduğundan emin görünüyor. Etiketler yalnızca ana ihlali içerdiği için bu değer gerçekte olduğundan kötü çıkıyor olabilir. Eşikler, uzman etiketleri gelmeden değiştirilmedi.

**Yük testi** (kural motoru, tek süreç, geliştirme bilgisayarı): 20 eşzamanlı istekte 152 istek/sn, P95 154 ms.

**Ölçümün düzelttirdiği hata:** İlk sürümde Claude dolaylı ifadeleri kaçırıyordu. Sorun modelde değil aramadaydı: "bütçenizi sarsmayan" ifadesi ücret maddesini getirmiyordu. Temel maddeler her paylaşım incelemesine eklendi ve maliyet için önbelleğe alındı.

### Kendi modelimizi eğittik

Qwen2.5-0.5B, 295 sentetik eğitim örneğiyle (toplam 421; kalanı doğrulama ve test) ve 4 GB'lık dizüstü ekran kartıyla QLoRA SFT ve DPO'dan geçirildi:

| | Eğitimsiz | SFT | DPO |
|---|---|---|---|
| Sentetik test F1 (84 örnek) | 0,06 | **0,39** | 0,31 |

SFT işe yaradı, DPO sonucu kötüleştirdi. Model, Claude'un gerisinde olduğu için (el yapımı sette 0,46'ya karşı 0,82) üründe kullanılmıyor. Nedenleri ve bütün ayrıntılar: [Model eğitimi](docs/EGITIM.md).

### Sınırlar

- Set küçük ve sentetik; sistemi geliştirenle örnekleri yazan aynı. Dolaylı örneklerin 2'si yukarıdaki düzeltmede görülmüştü; onlarsız sonuç 8/9.
- Claude etiketlenenden fazla madde gösteriyor. Bunların ne kadarının haklı olduğunu uzman değerlendirmeli.
- Sonradan üretilen bağımsız 84 örneklik sentetik testte kural motoru sorunlu metinlerin yalnızca 9/55'ini yakaladı ve 8/29 yanlış alarm verdi; yukarıdaki kural sonuçları iyimserdir.
- Sonuçlar tek koşudan; 10/11 ile 11/11 arasındaki fark rastlantı olabilir.
- Güven eşikleri gerçek veriyle kalibre edilmedi; bunun için uzman etiketi gerekiyor.
- Ön kontrol aracıdır; hukuki veya tıbbi görüş yerine geçmez.

## Geliştirme süreci

Proje 17–18 Aralık 2026'da, her adımda ölçüp bir sonrakine karar verilerek geliştirildi. Kodlamada yapay zekâ asistanı Claude Code ile çalışıldı (commit'lerde ortak yazar olarak görünür).

| Adım | Ne yapıldı | Ne öğrenildi |
|---|---|---|
| 1. Problem ve gereksinim | Hedef kullanıcı, sorun, yasal çerçeve ve ölçülebilir gereksinimler yazıldı ([analiz](docs/ANALIZ.md)) | Asıl zorluk açık değil dolaylı ihlaller |
| 2. Temel çizgi | Yönetmelik madde/fıkra/bent olarak ayrıştırıldı; kural motoru ve 37 örneklik test seti hazırlandı | Kurallar açık ihlalleri yakalıyor, dolaylılarda 1/11 kalıyor |
| 3. Çok ajanlı sistem | LangGraph üzerinde dört uzman ajan, şüpheci ve kodla çalışan hakem kuruldu | İlk ölçümde Claude da dolaylı ifadeleri kaçırdı |
| 4. Hata analizi | Sorunun modelde değil aramada olduğu bulundu; temel maddeler her incelemeye eklendi | Dolaylı yakalama 10/11'e çıktı |
| 5. Karşılaştırma | Aynı sette tek Claude çağrısı ölçüldü | Tek çağrı aynı başarıyı üçte bir maliyetle verdi; varsayılan oldu |
| 6. Anlamsal arama | Çok dilli embedding ve Qdrant eklendi, Recall@5 ölçüldü | Dolaylı metinlerde 0,27'den 0,64'e çıktı, ama tek başına yetmiyor |
| 7. Model eğitimi | 4 GB ekran kartında Qwen2.5-0.5B ile QLoRA SFT ve DPO ([ayrıntı](docs/EGITIM.md)) | SFT işe yaradı, DPO kötüleştirdi; model Claude'un gerisinde |
| 8. İnsan kontrolü | Uzmanın önce önerileri görmeden karar verdiği iki adımlı kontrol ekranı | Ekranı deneyen kişi önerilerin hepsini onaylayınca, önerilere kapılmayı önlemek için ekran iki adıma bölündü |
| 9. Yayın | Web, API, Telegram botu, Docker, yük testi; Vercel'de sunucusuz yayın, botun webhook'a taşınması, 46 otomatik test | Sunucusuz ortamda bellek kalıcı değil: bot, seçilen metin türünü kaybetse de yanıtlanan mesajdan okuyacak biçimde değiştirildi |

Her adımın olumsuz sonuçları da yukarıdaki tablolarda ve [Sınırlar](#sınırlar) bölümünde olduğu gibi bırakıldı.

## Durum

| Çalışıyor | Planlanan |
|---|---|
| Tek çağrılı ve çok ajanlı yapı, çelişki yönetimi | Uzman etiketli veri ve eşik kalibrasyonu |
| Hiyerarşik arama, embedding + Qdrant | Daha büyük taban modelle eğitim |
| QLoRA SFT ve DPO eğitim hattı | Üründe kullanılabilecek yerel model |
| auratefy.com'da canlı: web, API, Telegram botu (Vercel) | vLLM ve quantization |
| Uzman kontrol ekranı, Docker, 46 otomatik test | Ses kaydı, klinik paneli |

Ayrıntılar: [Analiz ve gereksinimler](docs/ANALIZ.md) · [Model eğitimi](docs/EGITIM.md) · [Yol haritası](docs/YOL_HARITASI.md)

## Çalıştırma

Python 3.11+ gerekir. Varsayılan kural motoru ücretsizdir ve anahtar istemez.

```bash
git clone https://github.com/bardakciisil/auratefy.git
cd auratefy
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"          # Linux/macOS: .venv/bin/python
.venv/Scripts/python -m uvicorn auratefy.api:app         # http://127.0.0.1:8000
```

**Claude ve Telegram ile:** `.env.example` dosyasını `.env` olarak kopyalayın, `AURATEFY_MOTOR=claude`, `ANTHROPIC_API_KEY` ve `TELEGRAM_BOT_TOKEN` (@BotFather) değerlerini girin, sonra `docker compose up -d --build` çalıştırın. Claude kullanımı ücretlidir ve maskelenmiş metin Anthropic'e gönderilir.

**Uzman kontrolü:** `AURATEFY_ONAY_SIFRE` tanımlanınca `/onay` sayfası açılır. Emin olunmayan metinler, yalnızca kullanıcı kabul ederse ve maskelenerek buraya düşer. Kararlar `/api/onay/disa-aktar` adresinden etiketli veri olarak alınır. Uzman önce yapay zekânın önerilerini görmeden kendi kararını verir (önerilere kapılmayı önlemek için), sonra önerileri görüp isterse ekler; iki karar da saklanır. Uzman kararsız kaldığı metni "emin değilim" diye işaretler ve son kararını geri alabilir. 37 değerlendirme metnini kuyruğa almak için `scripts/etiketlemeye_yukle.py` bir kez çalıştırılır; sonuç `scripts/uzman_sonuc.py` (bizim etiketlerle uyum, Claude'un uzmana göre başarısı) ve `scripts/kalibrasyon.py` (eşikler) ile okunur.

**Vercel (canlı kurulum):** `app.py` giriş noktasıdır; `.vercelignore` yalnızca kodu ve mevzuatı yükler. Ortam değişkenleri Vercel'de tanımlanır, bot bir kez `python -m auratefy.bot --webhook https://ALAN/telegram/webhook` ile webhook'a bağlanır. Sunucusuz ortamda dosya kalıcı olmadığı için uzman kontrol ekranı orada kapalıdır ve kullanım sınırları her örnek için ayrı sayılır.

**Kendi sunucunuzda:** Alan adını sunucuya yönlendirip `.env` içinde `ALAN_ADI` değerini yazın, `docker compose --profile canli up -d --build` çalıştırın. HTTPS sertifikasını Caddy alır.

**Test ve ölçüm:**

```bash
.venv/Scripts/python -m pytest
.venv/Scripts/python scripts/degerlendir.py              # ücretsiz (varsayılan kural motoruyla)
.venv/Scripts/python scripts/kalibrasyon.py              # ücretsiz, kayıtlı sonuçlardan
.venv/Scripts/python scripts/tek_cagri.py 1.5            # ÜCRETLİ: tek çağrı karşılaştırması, dolar sınırıyla
```

## Kod haritası

| Dosya | Görevi |
|---|---|
| [`denetim.py`](src/auratefy/denetim.py) | LangGraph akışı, hakem, puanlama |
| [`claude_ajan.py`](src/auratefy/claude_ajan.py) | Claude ajanları, yapılandırılmış çıktı, önbellek |
| [`bilgi.py`](src/auratefy/bilgi.py) | Mevzuat ayrıştırma ve hibrit arama |
| [`kurallar.py`](src/auratefy/kurallar.py) | Kural motoru ve kural tabanlı itirazlar |
| [`metin.py`](src/auratefy/metin.py) | Türkçe metin işleme ve maskeleme |
| [`anlam.py`](src/auratefy/anlam.py) | Embedding ve Qdrant araması |
| [`onay.py`](src/auratefy/onay.py) | Uzman kontrol kuyruğu ve etiketli veri çıkışı |
| [`api.py`](src/auratefy/api.py), [`bot.py`](src/auratefy/bot.py) | Web/API ve Telegram |
| [`egitim/`](egitim) | Veri üretimi, SFT, DPO ve model ölçümü |
| [`data/eval`](data/eval) | Değerlendirme seti ve ham sonuçlar |

**Teknolojiler:** Python, LangGraph, Claude API, Qdrant, sentence-transformers, PyTorch, TRL, PEFT, bitsandbytes, Pydantic, FastAPI, python-telegram-bot, Docker, pytest

Mevzuat kaynağı: [Resmî Gazete, 12 Kasım 2025, sayı 33075](https://www.resmigazete.gov.tr/eskiler/2025/11/20251112-2.htm). Depodaki metin bu sayfayla kelime kelime karşılaştırıldı (17 Aralık 2026).
