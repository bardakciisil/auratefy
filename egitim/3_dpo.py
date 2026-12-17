"""DPO: SFT modelinin kendi hataları 'reddedilen', doğru etiket 'tercih edilen' yanıt olur.

Çiftler yalnızca eğitim bölümünden çıkar; doğrulama ve test setine dokunulmaz.
"""
import sys

import torch
from datasets import Dataset
from modelyol import CIKTI, adaptorlu, tokenizer_yukle, uret
from ortak import VERI, coz, hedef, mesajlar, oku, yaz
from trl import DPOConfig, DPOTrainer

DENEME = "--deneme" in sys.argv
tok = tokenizer_yukle()
model = adaptorlu("sft", egitilebilir=True)


def ciftler(ad, adet):
    ornekler = oku(VERI / f"{ad}.jsonl")[:16 if DENEME else None]
    satir = []
    for o, yanitlar in zip(ornekler, uret(model, tok, ornekler, adet=adet, sicaklik=1.0, grup=2)):
        dogru = hedef(o["etiketler"])
        for y in sorted({y.strip() for y in yanitlar}):
            if y and (coz(y)[0] != set(o["etiketler"]) or not coz(y)[1]):
                satir.append({"prompt": mesajlar(o), "chosen": [{"role": "assistant", "content": dogru}],
                              "rejected": [{"role": "assistant", "content": y}]})
    return satir


torch.manual_seed(7)
egitim, dogrulama = ciftler("egitim", 6), ciftler("dogrulama", 4)
print("tercih çifti:", len(egitim), "doğrulama:", len(dogrulama), flush=True)
yaz(VERI / "tercih.jsonl", [{"metin": c["prompt"][1]["content"], "tercih": c["chosen"][0]["content"], "ret": c["rejected"][0]["content"]} for c in egitim])
if len(egitim) < 20 and not DENEME:
    sys.exit("Yeterli hata çifti yok; DPO atlandı.")
model.config.use_cache = False
torch.cuda.empty_cache()
model.train()
ayar = DPOConfig(
    output_dir=str(CIKTI / "dpo-ara"), num_train_epochs=2, max_steps=2 if DENEME else -1, seed=7, beta=0.1,
    per_device_train_batch_size=1, gradient_accumulation_steps=8, per_device_eval_batch_size=1, learning_rate=2e-5, warmup_steps=5,
    max_length=1024, gradient_checkpointing=True, fp16=False, bf16=False, logging_steps=5, report_to=[],
    eval_strategy="epoch", save_strategy="no",
)
tok.padding_side = "right"
egitici = DPOTrainer(model=model, args=ayar, train_dataset=Dataset.from_list(egitim), eval_dataset=Dataset.from_list(dogrulama or egitim[:8]), processing_class=tok)
egitici.train()
if not DENEME:
    egitici.save_model(str(CIKTI / "dpo"))
    egitici.state.save_to_json(str(CIKTI / "dpo-gecmis.json"))
print("en yüksek GPU belleği:", round(torch.cuda.max_memory_allocated() / 2**30, 2), "GB")
