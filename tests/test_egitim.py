import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "egitim"))
from ortak import ETIKETLER, KOK, VERI, coz, hedef, olc, oku  # noqa: E402


def test_hedef_ve_coz_birbirinin_tersi():
    assert hedef([]) == "temiz" and coz("temiz") == (set(), True)
    assert coz(hedef(["K1", "m5-1-m"])) == ({"K1", "m5-1-m"}, True)


@pytest.mark.parametrize("cikti", ["", "bilmiyorum", "K1, uydurma", "temiz, K1"])
def test_bozuk_cikti_bicim_hatasi_sayilir(cikti):
    assert coz(cikti)[1] is False


def test_olc():
    o = [{"etiketler": ["K1"]}, {"etiketler": []}]
    r = olc(o, [({"K1", "K2"}, True), (set(), True)])
    assert r["kesinlik"] == 0.5 and r["duyarlilik"] == 1 and r["yakalama"] == "1/1" and r["yanlis_alarm"] == "0/1"


def test_bozuk_cikti_temiz_metinde_dogru_sayilmaz():
    assert olc([{"etiketler": []}], [coz("bilmiyorum")])["tam_eslesme"] == 0


def test_veri_bolumleri_ayrik_ve_el_yapimi_set_egitimde_yok():
    bolum = {a: {o["metin"] for o in oku(VERI / f"{a}.jsonl")} for a in ("egitim", "dogrulama", "test")}
    el = {o["metin"] for o in oku(KOK / "data/eval/denetim.jsonl")}
    assert not bolum["egitim"] & (bolum["dogrulama"] | bolum["test"] | el) and not bolum["dogrulama"] & bolum["test"]
    assert all(e in ETIKETLER for a in bolum for o in oku(VERI / f"{a}.jsonl") for e in o["etiketler"])
