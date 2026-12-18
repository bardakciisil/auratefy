# Yol haritası

Her aşama tek başına çalışan bir sonuç bırakır. Bir sonrakine, "bitti" ölçütü sağlanınca geçilir.

## 1. Temel ✅
- [x] Yönetmeliği madde/fıkra/bent olarak ayrıştırma, hibrit arama
- [x] Dört ajan, şüpheci, hakem
- [x] Web, API, Telegram botu, Docker
- [x] Testler ve ilk ölçüm
- [x] Botu gerçek Telegram anahtarıyla başlatma
- [x] Yönetmeliği Resmî Gazete metniyle karşılaştırma

## 2. Canlıya çıkış ve anlamsal inceleme
- [x] Sunucu ve HTTPS ayar dosyaları
- [x] Canlı kurulum: auratefy.com, Vercel, Telegram webhook
- [x] Web'de veri aktarımı bildirimi
- [ ] KVKK aydınlatma metni (veri sorumlusu bilgisi gerekir)
- [x] Claude ajanlarını ölçme; kural motoruyla karşılaştırma (dolaylı: 1/11 → 10/11)
- [x] Tek LLM çağrısı ile çok ajanlı yapıyı karşılaştırma (tek çağrı varsayılan oldu)
- [x] İki adımlı uzman kontrol ekranı: önce önerisiz karar, sonra yapay zekâ önerileri
- [ ] Ek gösterilen maddeleri uzmana kontrol ettirme (37 metin kuyrukta, uzman bekleniyor)
- [x] Çok dilli embedding ve vektör veritabanı
- **Bitti:** dolaylı ifadelerde duyarlılık ≥ 0,70, kesinlik ≥ 0,80

## 3. Türkçe model
- [ ] En az 300 örneği uzmana etiketletme, ayrı test seti
- [x] 295 sentetik eğitim örneğiyle 0,5B modelde QLoRA SFT ve DPO (4 GB ekran kartı yetti)
- [x] Temel, SFT ve DPO modellerini aynı sette karşılaştırma: SFT kazandı, DPO kötüleştirdi ([ayrıntı](EGITIM.md))
- [ ] Daha büyük taban model ve uzman etiketli veriyle yeniden eğitim
- **Bitti:** eğitilmiş model temel modeli test setinde geçer, sonuçlar yayımlanır

## 4. Production
- [x] Kural motoruyla yük testi
- [ ] vLLM ve quantization, P95 raporu
- [x] ECE ölçümü
- [ ] Uzman etiketleriyle eşik seçimi
- [x] İnsan onay ekranı

## 5. Gelir
- [ ] Klinik paneli, üyelik, ödeme
- [ ] Ses kaydı: Türkçe ASR ve konuşmacı ayrımı
- [ ] Üç pilot klinik

Müşteri görüşmeleri 5. aşamayı beklemez; 2. aşamayla birlikte başlar.
