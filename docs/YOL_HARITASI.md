# Yol haritası

Her aşama tek başına çalışan bir sonuç bırakır. Bir sonrakine, "bitti" ölçütü sağlanınca geçilir.

## 1. Temel ✅
- [x] Yönetmeliği madde/fıkra/bent olarak ayrıştırma, hibrit arama
- [x] Dört ajan, şüpheci, hakem
- [x] Web, API, Telegram botu, Docker
- [x] Testler ve ilk ölçüm
- [x] Botu gerçek Telegram anahtarıyla başlatma
- [ ] Yönetmeliği Resmî Gazete metniyle karşılaştırma

## 2. Canlıya çıkış ve anlamsal inceleme
- [ ] Sunucuya kurulum, alan adı, HTTPS
- [ ] Web'de veri aktarımı bildirimi ve aydınlatma metni
- [x] Claude ajanlarını ölçme; kural motoruyla karşılaştırma (dolaylı: 1/11 → 10/11)
- [ ] Tek LLM çağrısı ile çok ajanlı yapıyı karşılaştırma
- [ ] Ek gösterilen maddeleri uzmana kontrol ettirme
- [ ] Türkçe embedding ve vektör veritabanı
- **Bitti:** dolaylı ifadelerde duyarlılık ≥ 0,70, kesinlik ≥ 0,80

## 3. Türkçe model
- [ ] En az 300 örneği uzmana etiketletme, ayrı test seti
- [ ] Açık model ile QLoRA SFT, ardından DPO (kiralık GPU; yereldeki 4 GB yetmez)
- [ ] Temel, SFT ve DPO modellerini aynı sette karşılaştırma
- **Bitti:** eğitilmiş model temel modeli test setinde geçer, sonuçlar yayımlanır

## 4. Production
- [ ] vLLM ve quantization, yük testi, P95 raporu
- [ ] Güven kalibrasyonu (ECE) ve eşik seçimi
- [ ] İnsan onay ekranı

## 5. Gelir
- [ ] Klinik paneli, üyelik, ödeme
- [ ] Ses kaydı: Türkçe ASR ve konuşmacı ayrımı
- [ ] Üç pilot klinik

Müşteri görüşmeleri 5. aşamayı beklemez; 2. aşamayla birlikte başlar.
