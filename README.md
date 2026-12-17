# Auratefy

**Türkçe sağlık tanıtımlarını ve hasta görüşmelerini denetleyen çok ajanlı yapay zekâ sistemi.** Riskli ifadeyi bulur, dayandığı yönetmelik maddesini gösterir, düzeltme önerir. Emin olmadığında puan vermez, insana yönlendirir.

> **In English:** Auratefy is a multi-agent LLM system that audits Turkish healthcare ads and patient conversations. Four specialist agents run in parallel (LangGraph), a skeptic agent challenges their findings, and a deterministic referee merges evidence, drops unverifiable claims and routes uncertain cases to a human. Findings are grounded in the current Turkish regulation through hierarchical retrieval. On a first 37-sample synthetic test, detection of *indirect* violations rose from 1/11 (rules only) to 10/11 (rules + Claude), with 0/11 false alarms on clean texts. Early-stage project; see [limitations](#sınırlar).

## Hangi sorunu çözüyor?

Sağlık tanıtımı kuralları 12 Kasım 2025'te yenilendi. Paylaşımda fiyat, indirim, hediye veya hasta teşekkürü kullanmak yasak, ama metni hazırlayan kişi bunu bilmeyebilir. Üstelik ihlal çoğu zaman açık yazılmaz:

| Metin | Kelime araması | Auratefy |
|---|---|---|
| "Diş beyazlatma 3.500 TL!" | Yakalar | Yakalar |
| "**Bütçenizi sarsmayan rakamlarla** implant fırsatı" | Kaçırır | Madde 5/1-m: ücret ve kampanya bilgisi |
| "Hiçbir ameliyatın sonucu **garanti edilemez**" | Yanlış alarm verebilir | Sorun yok: cümle olumsuz |

Hekimler, klinikler ve ajanslar metni yayımlamadan önce; klinik yöneticileri de hasta görüşmelerini değerlendirmek için kullanabilir.

## Nasıl çalışıyor?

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

| Ölçüt | Yalnızca kurallar | Kurallar + Claude |
|---|---|---|
| Açık ihlali yakalama | 15/15 | 15/15 |
| **Dolaylı ihlali yakalama** | **1/11** | **10/11** |
| Temiz metinde yanlış alarm | 1/11 | 0/11 |
| Madde düzeyinde kesinlik | 17/18 | 26/43 |
| Süre, ortanca / P95 | 1 sn altı | 7,4 sn / 14,0 sn |
| İnceleme başına maliyet | 0 | yaklaşık 0,04 dolar |

Mevzuat aramasında (20 soru) Recall@1 0,90, Recall@5 1,00.

**Ölçümün düzelttirdiği hata:** İlk sürümde Claude dolaylı ifadeleri kaçırıyordu. Sorun modelde değil aramadaydı: "bütçenizi sarsmayan" ifadesi ücret maddesini getirmiyordu. Temel maddeler her paylaşım incelemesine eklendi ve maliyet için önbelleğe alındı.

### Sınırlar

- Set küçük ve sentetik; sistemi geliştirenle örnekleri yazan aynı. Dolaylı örneklerin 2'si yukarıdaki düzeltmede görülmüştü; onlarsız sonuç 8/9.
- Claude etiketlenenden fazla madde gösteriyor. Bunların ne kadarının haklı olduğunu uzman değerlendirmeli.
- Tek LLM çağrısıyla karşılaştırma yapılmadı; kazancın çok ajanlı yapıdan geldiği henüz kanıtlanmadı.
- Güven eşikleri gerçek veriyle kalibre edilmedi. Yönetmelik metni ikincil kaynaktan alındı.
- Ön kontrol aracıdır; hukuki veya tıbbi görüş yerine geçmez.

## Durum

| Çalışıyor | Planlanan |
|---|---|
| Çok ajanlı orkestrasyon, çelişki yönetimi | Türkçe embedding ve vektör veritabanı |
| Hiyerarşik mevzuat araması | QLoRA SFT ve DPO ile Türkçe model |
| Web, API, Telegram botu, Docker | vLLM, quantization, yük testi |
| 28 otomatik test, ölçüm betikleri | Güven kalibrasyonu, insan onay ekranı, ses |

Ayrıntılar: [Analiz ve gereksinimler](docs/ANALIZ.md) · [Yol haritası](docs/YOL_HARITASI.md)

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

**Test ve ölçüm:**

```bash
.venv/Scripts/python -m pytest
.venv/Scripts/python scripts/degerlendir.py              # ücretsiz (varsayılan kural motoruyla)
```

## Kod haritası

| Dosya | Görevi |
|---|---|
| [`denetim.py`](src/auratefy/denetim.py) | LangGraph akışı, hakem, puanlama |
| [`claude_ajan.py`](src/auratefy/claude_ajan.py) | Claude ajanları, yapılandırılmış çıktı, önbellek |
| [`bilgi.py`](src/auratefy/bilgi.py) | Mevzuat ayrıştırma ve hibrit arama |
| [`kurallar.py`](src/auratefy/kurallar.py) | Kural motoru ve kural tabanlı itirazlar |
| [`metin.py`](src/auratefy/metin.py) | Türkçe metin işleme ve maskeleme |
| [`api.py`](src/auratefy/api.py), [`bot.py`](src/auratefy/bot.py) | Web/API ve Telegram |
| [`data/eval`](data/eval) | Değerlendirme seti ve ham sonuçlar |

**Teknolojiler:** Python, LangGraph, Claude API, Pydantic, FastAPI, python-telegram-bot, Docker, pytest

Mevzuat kaynağı: [Sağlık Hizmetlerinde Tanıtım ve Bilgilendirme Faaliyetleri Hakkında Yönetmelik, 12 Kasım 2025](https://www.alomaliye.com/2025/11/12/saglik-hizmetlerinde-tanitim-ve-bilgilendirme-faaliyetleri-hakkinda-yonetmelik-2025/)
