"""QLoRA ile SFT: 4-bit taban model, yalnızca LoRA katmanları eğitilir. 4 GB ekran kartına sığar."""
import sys

import torch
from datasets import Dataset
from modelyol import CIKTI, MODEL, lora, taban_model, tokenizer_yukle
from ortak import VERI, hedef, mesajlar, oku
from trl import SFTConfig, SFTTrainer

DENEME = "--deneme" in sys.argv
tok = tokenizer_yukle()


def hazirla(ad):
    # prompt/completion biçiminde kayıp yalnızca yanıt üzerinden hesaplanır.
    s = [{"prompt": mesajlar(o), "completion": [{"role": "assistant", "content": hedef(o["etiketler"])}]} for o in oku(VERI / f"{ad}.jsonl")]
    return Dataset.from_list(s[:16] if DENEME else s)


ayar = SFTConfig(
    output_dir=str(CIKTI / "sft-ara"), num_train_epochs=6, max_steps=2 if DENEME else -1, seed=7,
    per_device_train_batch_size=2, gradient_accumulation_steps=4, per_device_eval_batch_size=2,
    learning_rate=2e-4, lr_scheduler_type="cosine", warmup_steps=10, max_length=1024, gradient_checkpointing=True,
    # GTX 16xx kartlarda fp16 sayısal hata verebildiği için tam duyarlık kullanılır.
    fp16=False, bf16=False, logging_steps=10, report_to=[],
    eval_strategy="epoch", save_strategy="epoch", save_total_limit=1, load_best_model_at_end=True, metric_for_best_model="eval_loss", greater_is_better=False,
)
egitici = SFTTrainer(model=taban_model(), args=ayar, train_dataset=hazirla("egitim"), eval_dataset=hazirla("dogrulama"),
                     processing_class=tok, peft_config=lora())
egitici.train()
if not DENEME:
    egitici.save_model(str(CIKTI / "sft"))
    egitici.state.save_to_json(str(CIKTI / "sft-gecmis.json"))
print(MODEL, "en yüksek GPU belleği:", round(torch.cuda.max_memory_allocated() / 2**30, 2), "GB", "en iyi eval_loss:", egitici.state.best_metric)
