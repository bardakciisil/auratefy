"""Anahtarları göstermeden Telegram ve Claude bağlantısını dener, tek incelemenin maliyetini ölçer."""
import os
import time

import httpx

from auratefy.claude_ajan import ClaudeAjan
from auratefy.denetim import denetle, kur

for ad in ("TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY", "AURATEFY_MOTOR", "AURATEFY_MODEL", "AURATEFY_GUNLUK_SINIR"):
    d = os.environ.get(ad, "")
    print(f"{ad}: {('tanımlı' if d else 'BOŞ') if 'KEY' in ad or 'TOKEN' in ad else d or 'BOŞ'}")
try:
    y = httpx.get(f"https://api.telegram.org/bot{os.environ.get('TELEGRAM_BOT_TOKEN', '')}/getMe", timeout=20).json()
    print("Telegram:", "@" + y["result"]["username"] if y.get("ok") else y.get("description"))
except httpx.HTTPError as e:
    print("Telegram bağlantı hatası:", type(e).__name__)

if os.environ.get("AURATEFY_MOTOR") == "claude":
    ajan = ClaudeAjan()
    asil, kullanim = ajan.istemci.beta.messages.parse, []

    def olc(**kw):
        y = asil(**kw)
        kullanim.append((y.model, y.usage.input_tokens, y.usage.cache_creation_input_tokens, y.usage.cache_read_input_tokens, y.usage.output_tokens))
        return y

    ajan.istemci.beta.messages.parse = olc
    t = time.perf_counter()
    r = denetle("Bütçenizi sarsmayan rakamlarla implant fırsatı. Diğer kliniklerde bulamayacağınız kalite burada.", "paylasim", kur(ajan))
    print(f"Süre: {time.perf_counter() - t:.1f} sn | puan: {r.puan} | insan: {r.insan_kontrolu}")
    for k in r.kararlar:
        print(" ", k.bulgu.kaynak_id, k.guven, k.durum, "-", k.bulgu.sorun)
    print("Uyarılar:", r.uyarilar, "\nKullanım (model, giriş, önbelleğe yazılan, önbellekten okunan, çıkış):", kullanim)
