"""Model yükleme ve üretim."""
import os

import datasets
import torch
from datasets.fingerprint import generate_random_fingerprint
from ortak import KOK, coz, mesajlar
from peft import LoraConfig, PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

# datasets'in veri özeti (yalnızca önbellek için) dill/numpy'nin yeni sürümlerinde hata veriyor; rastgele kimlik yeterli.
datasets.arrow_dataset.generate_fingerprint = lambda _: generate_random_fingerprint()

MODEL = os.environ.get("TABAN_MODEL", "Qwen/Qwen2.5-0.5B-Instruct")
CIKTI = KOK / ".egitim" / "cikti"
CIKTI.mkdir(parents=True, exist_ok=True)


def tokenizer_yukle():
    tok = AutoTokenizer.from_pretrained(MODEL)
    tok.pad_token = tok.pad_token or tok.eos_token
    return tok


def taban_model():
    return AutoModelForCausalLM.from_pretrained(MODEL, device_map={"": 0}, dtype=torch.float32, quantization_config=BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float32))


def lora():
    return LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])


def adaptorlu(ad, egitilebilir=False):
    m = taban_model()
    return PeftModel.from_pretrained(m, str(CIKTI / ad), is_trainable=egitilebilir) if ad else m


@torch.inference_mode()
def uret(model, tok, ornekler, adet=1, sicaklik=None, grup=8):
    """Her örnek için `adet` ham çıktı döndürür. sicaklik yoksa en olası yanıt üretilir."""
    model.eval()
    model.config.use_cache = True
    tok.padding_side = "left"
    cikti = []
    secenek = {"do_sample": True, "temperature": sicaklik, "top_p": 0.95} if sicaklik else {"do_sample": False, "temperature": None, "top_p": None, "top_k": None}
    for i in range(0, len(ornekler), grup):
        metin = [tok.apply_chat_template(mesajlar(o), tokenize=False, add_generation_prompt=True) for o in ornekler[i:i + grup]]
        g = tok(metin, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
        y = model.generate(**g, max_new_tokens=48, num_return_sequences=adet, repetition_penalty=1.0, pad_token_id=tok.pad_token_id, **secenek)
        t = tok.batch_decode(y[:, g["input_ids"].shape[1]:], skip_special_tokens=True)
        cikti += [t[j:j + adet] for j in range(0, len(t), adet)]
        if adet > 1 and i % 40 == 0:
            print(f"üretim {i + len(metin)}/{len(ornekler)}", flush=True)
    return cikti


__all__ = ["MODEL", "CIKTI", "adaptorlu", "coz", "lora", "taban_model", "tokenizer_yukle", "uret"]
