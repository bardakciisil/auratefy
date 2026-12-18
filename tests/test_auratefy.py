from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from auratefy import api, bot, denetim, onay
from auratefy.bilgi import bilgi_tabani
from auratefy.claude_ajan import ClaudeAjan, _AjanBulgusu, _Bulgular, _Itirazlar
from auratefy.denetim import denetle, kur
from auratefy.metin import cumlelere_bol, maskele, sade
from auratefy.modeller import Itiraz
from auratefy.sinir import Sinirlayici


@pytest.fixture(scope="module")
def graf():
    return kur()


def idler(r):
    return {k.bulgu.kaynak_id for k in r.kararlar}


def test_sade_uzunlugu_korur():
    s = "İSTANBUL Iğdır çÖŞ ₺%"
    assert len(sade(s)) == len(s) and sade(s).startswith("istanbul igdir cos")


@pytest.mark.parametrize("ham,etiket", [
    ("0532 123 45 67 arayın", "[TELEFON]"), ("+905321234567", "[TELEFON]"), ("TC 12345678901", "[TC-NO]"),
    ("a.b@ornek.com.tr", "[E-POSTA]"), ("TR12 0001 2345 6789 0123 4567 89", "[IBAN]"),
])
def test_maskeleme(ham, etiket):
    metin, adet = maskele(ham)
    assert etiket in metin and adet == 1


def test_maskeleme_fiyata_dokunmaz():
    assert maskele("Fiyat 20.000 TL")[1] == 0


def test_konusanlar():
    assert [c.konusan for c in cumlelere_bol("Hasta: Merhaba. Nasılsınız?\nDanışman: İyiyim.")] == ["hasta", "hasta", "danisman"]


def test_mevzuat_hiyerarsisi():
    kb = bilgi_tabani().kaynaklar
    assert "ücret, indirim, kampanya" in kb["m5-1-m"].metin
    assert kb["m5-1-m"].baslik == "Madde 5/1-m – Tanıtım ve bilgilendirmede temel ilkeler"
    assert "rekabetçi fiyat" in kb["m8-3"].metin
    # Sonraki maddenin başlığı önceki metne karışmamalı
    assert not kb["m6-2"].metin.endswith("kullanımı")


def test_paylasim_bulgulari_ve_puan(graf):
    r = denetle("Saç ekiminde %100 garantili sonuç. Bu hafta 20.000 TL.", "paylasim", graf)
    assert idler(r) == {"K1", "m5-1-m"} and r.puan == 50 and not r.insan_kontrolu


def test_fiyat_kurali_gorusmeye_uygulanmaz(graf):
    r = denetle("Hasta: Fiyat nedir?\nDanışman: 20.000 TL. Randevu verelim mi?", "gorusme", graf)
    assert idler(r) == set() and r.puan == 100


def test_hastanin_sozu_ihlal_sayilmaz(graf):
    assert idler(denetle("Hasta: Garanti mi bu?\nDanışman: Randevu verelim, hekim anlatsın.", "gorusme", graf)) == set()


def test_olumsuz_cumle_reddedilir(graf):
    assert idler(denetle("Hiçbir ameliyatın sonucu garanti edilemez.", "paylasim", graf)) == set()


def test_celiski_insana_gider(graf):
    r = denetle("Sağlık turizmi hastalarımıza özel 2000 euro paket.", "paylasim", graf)
    assert r.insan_kontrolu and r.puan is None and r.kararlar[0].itiraz


def test_kisa_metin_puanlanmaz(graf):
    assert denetle("Merhaba", "paylasim", graf).puan is None


@pytest.mark.parametrize("metin", ["", "   ", "a" * (denetim.EN_COK_KARAKTER + 1)])
def test_gecersiz_metin(metin, graf):
    with pytest.raises(ValueError):
        denetle(metin, "paylasim", graf)


class SahteIstemci:
    """Claude yerine geçer; gerçek API çağrısı yapmaz."""

    def __init__(self, bulgular=(), itirazlar=(), hata=None):
        self.cagrilar = []

        def parse(**kw):
            self.cagrilar.append(kw)
            if hata:
                raise hata
            sema = kw["output_format"]
            cikti = _Itirazlar(itirazlar=list(itirazlar)) if sema is _Itirazlar else _Bulgular(
                bulgular=list(bulgular) if "yönetmeliğine" in str(kw["system"]) else [])
            return SimpleNamespace(stop_reason="end_turn", parsed_output=cikti)

        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=parse))


def ab(kaynak, alinti, guven=0.9):
    return _AjanBulgusu(kaynak_id=kaynak, alinti=alinti, sorun="s", oneri="o", siddet="orta", guven=guven)


METIN = "Diğer kliniklerde bulamayacağınız kalite burada. Arayın: 0532 123 45 67"


def test_claude_bulgusu_eklenir_uydurma_atilir_ve_kisisel_veri_gitmez():
    s = SahteIstemci([ab("m5-1-h", "Diğer kliniklerde bulamayacağınız kalite"), ab("m99-1", "kalite"), ab("m5-1-l", "metinde olmayan söz")])
    r = denetle(METIN, "paylasim", kur(ClaudeAjan(s)))
    assert idler(r) == {"m5-1-h"}
    assert "[m5-1-m]" in str(s.cagrilar[0]["system"])  # aramadan bağımsız verilir
    assert "0532" not in str(s.cagrilar) and "[TELEFON]" in str(s.cagrilar)


def test_supheci_itirazi_insana_gonderir():
    s = SahteIstemci([ab("m5-1-h", "kalite burada")], [Itiraz(bulgu_no=0, guc=0.4, gerekce="belirsiz")])
    r = denetle(METIN, "paylasim", kur(ClaudeAjan(s)))
    assert r.insan_kontrolu and r.kararlar[0].itiraz == "belirsiz"


def test_ayni_ifade_bir_kez_cezalanir_belirsiz_tekrar_elenir():
    s = SahteIstemci([ab("m5-1-h", "kalite burada"), ab("m5-1-c", "bulamayacağınız kalite burada"), ab("m5-1-f", "kalite burada", 0.5)])
    r = denetle(METIN, "paylasim", kur(ClaudeAjan(s)))
    assert idler(r) == {"m5-1-h", "m5-1-c"} and r.puan == 88


def test_claude_cokerse_kurallar_calisir():
    s = SahteIstemci(hata=anthropic.APIConnectionError(request=httpx2.Request("POST", "https://ornek.test")))
    r = denetle("Saç ekiminde yüzde yüz garanti veriyoruz.", "paylasim", kur(ClaudeAjan(s)))
    assert idler(r) == {"K1"} and r.uyarilar


def test_tek_cagri_yapisi_ve_yedegi():
    s = SahteIstemci([ab("m5-1-h", "kalite burada")])
    r = denetle(METIN, "paylasim", kur(ClaudeAjan(s), tek=True))
    assert idler(r) == {"m5-1-h"} and len(s.cagrilar) == 1
    s = SahteIstemci(hata=anthropic.APIConnectionError(request=httpx2.Request("POST", "https://ornek.test")))
    r = denetle("Saç ekiminde yüzde yüz garanti veriyoruz.", "paylasim", kur(ClaudeAjan(s), tek=True))
    assert idler(r) == {"K1"} and r.uyarilar


@pytest.fixture
def onayli(monkeypatch, tmp_path):
    monkeypatch.setenv("AURATEFY_ONAY_SIFRE", "deneme-sifre")
    monkeypatch.setenv("AURATEFY_ONAY_DB", str(tmp_path / "o.sqlite3"))
    monkeypatch.setattr(api, "_onay_siniri", Sinirlayici(60, 60))
    return TestClient(api.app)


def test_uzman_onayi_bastan_sona(onayli):
    g = {"metin": "Arayın 0532 123 45 67, harika fırsat", "mod": "paylasim", "riza": True, "adaylar": [{"kaynak_id": "m5-1-m", "guven": 0.6}]}
    assert onayli.post("/api/onay", json={**g, "riza": False}).status_code == 422
    assert onayli.post("/api/onay", json={**g, "adaylar": [{"kaynak_id": "yok"}]}).status_code == 422
    assert onayli.post("/api/onay", json=g).status_code == 201
    giris = ("uzman", "deneme-sifre")
    kayit = onayli.get("/api/onay", auth=giris).json()["kayitlar"][0]
    assert "[TELEFON]" in kayit["metin"] and "0532" not in kayit["metin"]
    adres = f"/api/onay/{kayit['id']}"
    assert onayli.post(adres, json={"dogru": ["m5-1-l"], "not": ""}, auth=giris).status_code == 200
    assert onayli.post(adres, json={"dogru": []}, auth=giris).status_code == 409
    assert '"beklenen": ["m5-1-l"]' in onayli.get("/api/onay/disa-aktar", auth=giris).text


def test_uzman_emin_degil_ve_geri_al(onayli):
    giris = ("uzman", "deneme-sifre")
    assert onayli.post("/api/onay/geri-al", auth=giris).status_code == 409
    for metin in ("birinci metin", "ikinci metin"):
        onay.ekle(metin, "paylasim", [], "degerlendirme")
    ilk = onayli.get("/api/onay", auth=giris).json()["kayitlar"][0]
    karar = {"dogru": ["m5-1-l", "m5-1-m"], "ilk": ["m5-1-m"], "emin": False}
    assert onayli.post(f"/api/onay/{ilk['id']}", json=karar, auth=giris).status_code == 200
    aktarim = onayli.get("/api/onay/disa-aktar", auth=giris).text
    assert '"emin": false' in aktarim and '"ilk": ["m5-1-m"]' in aktarim
    assert onayli.post("/api/onay/geri-al", auth=giris).json()["id"] == ilk["id"]
    r = onayli.get("/api/onay", auth=giris).json()
    assert r["biten"] == 0 and r["kayitlar"][0]["id"] == ilk["id"]


def test_eski_onay_veritabani_guncellenir(monkeypatch, tmp_path):
    import sqlite3
    yol = tmp_path / "eski.sqlite3"
    with sqlite3.connect(yol) as db:
        db.execute("CREATE TABLE kayit (id INTEGER PRIMARY KEY, zaman REAL NOT NULL, kaynak TEXT NOT NULL, metin TEXT NOT NULL, "
                   "mod TEXT NOT NULL, adaylar TEXT NOT NULL, karar TEXT, aciklama TEXT)")
    monkeypatch.setenv("AURATEFY_ONAY_DB", str(yol))
    from contextlib import closing
    with closing(onay.baglan()) as db:
        assert {"emin", "karar_zaman", "ilk_karar"} <= {r[1] for r in db.execute("PRAGMA table_info(kayit)")}


@pytest.mark.parametrize("adres", ["/onay", "/api/onay", "/api/onay/disa-aktar"])
def test_uzman_sayfalari_sifresiz_acilmaz(onayli, adres):
    assert onayli.get(adres).status_code == 401
    assert onayli.get(adres, auth=("uzman", "yanlış")).status_code == 401


def test_onay_varsayilan_olarak_kapali(monkeypatch):
    monkeypatch.delenv("AURATEFY_ONAY_SIFRE", raising=False)
    c = TestClient(api.app)
    assert c.get("/onay", auth=("uzman", "")).status_code == 401
    assert c.post("/api/onay", json={"metin": "a", "mod": "paylasim", "riza": True}).status_code == 404


def test_sinirlayici():
    s = Sinirlayici(2, 60)
    assert [s.izin("a"), s.izin("a"), s.izin("a"), s.izin("b")] == [True, True, False, True]


def test_api(monkeypatch):
    monkeypatch.setattr(api, "_kisi", Sinirlayici(2, 60))
    c = TestClient(api.app)
    assert "Auratefy" in c.get("/").text
    assert c.post("/api/denetle", json={"metin": "Bu hafta dolgu 5000 TL"}).json()["puan"] == 75
    assert c.post("/api/denetle", json={"metin": "   "}).status_code == 422
    assert c.post("/api/denetle", json={"metin": "Bu hafta dolgu 5000 TL"}).status_code == 429


def test_bot_raporu(graf):
    t = bot.rapor_metni(denetle("Saç ekiminde %100 garanti veriyoruz.", "paylasim", graf))
    assert "75/100" in t and "kanun maddesi değil" in t


def test_temiz_metinde_100_puan_gosterilmez(graf):
    t = bot.rapor_metni(denetle("Kliniğimiz hafta içi açıktır, bekleriz.", "paylasim", graf))
    assert "100" not in t and "gözden kaçabilir" in t


def test_uzun_mesaj_bolunur():
    metin = ("a" * 99 + "\n") * 100
    parcalar = bot.parcala(metin)
    assert all(0 < len(p) <= 4000 for p in parcalar) and "".join(parcalar).count("a") == 9900


def test_bot_kurulur():
    assert bot.uygulama("123:test").handlers


def test_telegram_webhook_gizli_anahtar_ister(monkeypatch):
    c = TestClient(api.app)
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
    assert c.post("/telegram/webhook", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": ""}).status_code == 404
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "dogru")
    assert c.post("/telegram/webhook", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "yanlis"}).status_code == 404


def test_bot_turu_bellekte_olmasa_da_yanitlanan_metni_inceler(monkeypatch):
    import asyncio

    gonderilen = []

    class Mesaj:
        def __init__(self, text=None, reply_to_message=None):
            self.text, self.reply_to_message, self.message_id = text, reply_to_message, 1
            self.chat = SimpleNamespace(send_action=self._bos)

        async def _bos(self, *a):
            pass

        async def reply_text(self, t, **k):
            gonderilen.append(t)

    async def bos(*a, **k):
        pass

    monkeypatch.setattr(bot, "denetle", lambda metin, mod: denetle(metin, mod, kur()))
    hedef = Mesaj("Saç ekiminde %100 garanti veriyoruz.")
    sorgu = SimpleNamespace(data="paylasim", message=Mesaj("Bu metin ne tür?", hedef), answer=bos, edit_message_text=bos)
    u = SimpleNamespace(callback_query=sorgu, effective_user=SimpleNamespace(id=42))
    asyncio.run(bot.mod_sec(u, SimpleNamespace(user_data={})))
    assert any("garanti" in t.lower() or "Puan" in t for t in gonderilen)


def test_bot_anahtari_gunluge_yazilmaz():
    import logging
    assert all(logging.getLogger(ad).getEffectiveLevel() >= logging.WARNING for ad in ("httpx", "httpcore"))
