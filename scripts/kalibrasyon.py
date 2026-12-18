"""Kayıtlı sonuçlardan güven kalibrasyonu: ECE ve eşik tablosu. Ücretsizdir.

Kullanım: python scripts/kalibrasyon.py [sonuc-dosyasi.jsonl]
Uzman dışa aktarımı da verilebilir; "emin değilim" denen metinler atlanır.
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
yol = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data/eval/sonuc-claude.jsonl"
cift = [(b["guven"], b["kaynak"] in s["beklenen"]) for s in map(json.loads, yol.read_text(encoding="utf-8").splitlines()) if s.get("emin", True) for b in s["bulgular"]]
n = len(cift)
print(f"{yol.name}: {n} bulgu\n aralık      adet  ort.güven  doğru")
ece = 0.0
for a, u in ((.4, .7), (.7, .85), (.85, .95), (.95, 1.01)):
    g = [c for c in cift if a <= c[0] < u]
    if g:
        guven, dogru = sum(x for x, _ in g) / len(g), sum(d for _, d in g) / len(g)
        ece += len(g) / n * abs(guven - dogru)
        print(f" {a:.2f}-{min(u, 1):.2f}  {len(g):>5}  {guven:>9.2f}  {dogru:.2f}")
print(f"ECE: {ece:.2f}\n\n eşik  kabul  kesinlik  kalan doğru")
for e in (.7, .8, .9, .95, .98):
    g = [d for x, d in cift if x >= e]
    print(f" {e:.2f}  {len(g):>5}  {sum(g) / len(g) if g else 0:>8.2f}  {sum(g)}/{sum(d for _, d in cift)}")
