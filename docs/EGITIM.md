# Model eğitimi: QLoRA SFT ve DPO

**Özet:** 0,5 milyar parametreli açık bir model, 4 GB'lık bir dizüstü ekran kartında baştan sona eğitildi. SFT belirgin ilerleme sağladı, DPO sonucu kötüleştirdi. Model **üründe kullanılmıyor**; Claude'un çok gerisinde.

## Görev

Metindeki ihlalleri 13 koddan seçip yazmak (`m5-1-m, K1`) ya da `temiz` demek.

## Veri

| Adım | Sonuç |
|---|---|
| Claude ile sentetik üretim | 502 metin |
| Etiketler gizlenerek ikinci etiketleme, yalnızca uyuşanlar | 429 |
| Birbirine veya el yapımı sete benzeyenlerin elenmesi | 421 |
| Eğitim / doğrulama / test | 295 / 42 / 84 |

Maliyet yaklaşık 1,86 dolar. El yapımı 37 örnek eğitime girmedi. Etiketler uzman onaylı değildir. Veri Claude ile üretildiği için yeniden kullanmadan önce Anthropic'in kullanım koşullarına bakın.

## Eğitim

| | SFT | DPO |
|---|---|---|
| Taban | Qwen2.5-0.5B-Instruct, 4-bit NF4 | SFT modeli |
| Ayar | LoRA r=16, 6 tur, öğrenme hızı 2e-4 | β=0,1, 2 tur, öğrenme hızı 2e-5 |
| Veri | 295 örnek | 244 çift: modelin kendi hatası ile doğru yanıt |
| Süre (GTX 1650 Ti, 4 GB) | 45 dakika | 33 dakika + 17 dakika çift üretimi |
| Doğrulama kaybı | 0,48 → 0,32 | 0,79 → 0,89 (kötüleşti) |

## Sonuçlar

| Model | Sentetik test F1 (84) | El yapımı F1 (37) | El yapımı: sorunluyu yakalama | El yapımı: yanlış alarm |
|---|---|---|---|---|
| Eğitimsiz, hoşgörülü puanlama* | 0,06 | 0,11 | 17/26 | 5/11 |
| Kural motoru | 0,17 | 0,76** | 16/26 | 1/11 |
| **SFT** | **0,39** | 0,46 | 25/26 | 6/11 |
| DPO | 0,31 | 0,40 | 26/26 | 7/11 |
| Claude, tek çağrı | ölçülmedi | 0,82 | 26/26 | 0/11 |

\* Eğitimsiz model istenen biçimi hiç tutturamadı (katı puanlamada 0). Çıktıda geçen kodlar yine de sayıldı.
\*\* Kurallar bu setle aynı kişi tarafından yazıldı. Bağımsız sentetik testte 0,17'ye düşmesi, bu değerin ne kadar iyimser olduğunu gösteriyor.

## Yorum

- **SFT işe yaradı:** Model biçimi öğrendi (84/84 geçerli çıktı) ve sentetik testte F1 0,06'dan 0,39'a çıktı.
- **Ama yeterli değil:** Sorun olduğunu seziyor, hangi madde olduğunu sık karıştırıyor. El yapımı temiz metinlerin 6/11'ine yanlış alarm verdi.
- **DPO zarar verdi:** Doğrulamada tercih doğruluğu %40'ta kaldı, model fazla etiket yazmaya başladı. Olası nedenler: az sayıda çift ve ret yanıtlarının yüksek sıcaklıkla üretilmesi. Doğrulama setine göre seçilen model SFT'dir (F1 0,49'a karşı 0,46).
- **Sıradaki deneme:** 1,5-3 milyar parametreli taban model, uzman etiketli daha çok veri, daha çok zor temiz örnek.

## Karşılaşılan sorunlar

| Sorun | Çözüm |
|---|---|
| `datasets` özet hesabı yeni `dill`/`numpy` ile hata veriyor | Önbellek kimliği rastgele üretildi |
| DPO çift üretiminde bellek yetmedi (48 eşzamanlı yanıt) | Grup 12 yanıta düşürüldü, 3,6 GB → 1,6 GB |
| GTX 16xx'te fp16 sayısal hata riski | Hesaplama fp32, ağırlıklar 4-bit |
| Ölçüm, bozuk çıktıyı temiz metinde doğru sayıyordu | Biçim koşulu ve test eklendi |

## Tekrarlama

CUDA destekli Linux veya Docker (`python:3.13`) içinde:

```bash
pip install -r egitim/requirements.txt
cd egitim
python 2_sft.py --deneme   # 2 adımlık kontrol
python 2_sft.py && python 3_dpo.py && python 4_olc.py
python 5_ozet.py           # auratefy paketi kurulu ortamda, ekran kartı gerekmez
```

`1_veri_uret.py <dolar sınırı>` veriyi yeniden üretir ve **ücretlidir**. Ham tahminler ve tablo: `data/egitim/`.
