"""İnsan onay kuyruğu. Yalnızca AURATEFY_ONAY_SIFRE tanımlıysa açılır.

Metin ancak kullanıcı açıkça onay verirse ve maskelenmiş hâliyle saklanır.
Uzman kararları etiketli veriye dönüşür: kalibrasyon ve model eğitimi bunu kullanır.
"""

import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

from .bilgi import bilgi_tabani
from .metin import maskele
from .modeller import Mod, Siddet

SAKLAMA_GUN = 30  # bekleyen kullanıcı metinleri bu süre sonunda silinir


class Aday(BaseModel):
    kaynak_id: str = Field(max_length=20)
    sorun: str = Field(default="", max_length=500)
    guven: float = Field(default=0, ge=0, le=1)
    siddet: Siddet = "orta"


class Gonderi(BaseModel):
    metin: str = Field(min_length=1, max_length=12_000)
    mod: Mod
    riza: bool
    adaylar: list[Aday] = Field(default=[], max_length=40)


class UzmanKarari(BaseModel):
    dogru: list[str] = Field(max_length=100, description="Uzmanın geçerli bulduğu bütün kaynaklar")
    ilk: list[str] | None = Field(default=None, max_length=100, description="Önerileri görmeden verdiği karar")
    not_: str = Field(default="", max_length=1000, alias="not")
    emin: bool = True


def acik() -> bool:
    return bool(os.environ.get("AURATEFY_ONAY_SIFRE"))


def baglan() -> sqlite3.Connection:
    yol = Path(os.environ.get("AURATEFY_ONAY_DB", "onay.sqlite3"))
    yol.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(yol, timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS kayit (
        id INTEGER PRIMARY KEY, zaman REAL NOT NULL, kaynak TEXT NOT NULL, metin TEXT NOT NULL, mod TEXT NOT NULL,
        adaylar TEXT NOT NULL, karar TEXT, aciklama TEXT)""")
    sutunlar = {r[1] for r in db.execute("PRAGMA table_info(kayit)")}
    for ad, tur in (("emin", "INTEGER"), ("karar_zaman", "REAL"), ("ilk_karar", "TEXT")):
        if ad not in sutunlar:
            db.execute(f"ALTER TABLE kayit ADD COLUMN {ad} {tur}")
    return db


def ekle(metin: str, mod: str, adaylar: list[dict], kaynak: str) -> int:
    with closing(baglan()) as db, db:
        db.execute("DELETE FROM kayit WHERE kaynak = 'kullanici' AND karar IS NULL AND zaman < ?", (time.time() - SAKLAMA_GUN * 86_400,))
        return db.execute("INSERT INTO kayit (zaman, kaynak, metin, mod, adaylar) VALUES (?,?,?,?,?)",
                          (time.time(), kaynak, maskele(metin)[0], mod, json.dumps(adaylar, ensure_ascii=False))).lastrowid


_basic = HTTPBasic()


def uzman(k: Annotated[HTTPBasicCredentials, Depends(_basic)]) -> None:
    sifre = os.environ.get("AURATEFY_ONAY_SIFRE", "")
    if not sifre or not secrets.compare_digest(k.password.encode(), sifre.encode()):
        raise HTTPException(401, "Şifre yanlış.", headers={"WWW-Authenticate": "Basic"})


yol = APIRouter()


@yol.post("/api/onay", status_code=201)
def gonder(g: Gonderi):
    if not acik():
        raise HTTPException(404, "Uzman kontrolü bu kurulumda kapalı.")
    if not g.riza:
        raise HTTPException(422, "Metnin saklanması için onay vermeniz gerekir.")
    if any(a.kaynak_id not in bilgi_tabani().kaynaklar for a in g.adaylar):
        raise HTTPException(422, "Bilinmeyen kaynak.")
    ekle(g.metin, g.mod, [a.model_dump() for a in g.adaylar], "kullanici")
    return {"durum": "alindi"}


@yol.get("/onay", include_in_schema=False, dependencies=[Depends(uzman)])
def sayfa():
    return FileResponse(Path(__file__).parent / "web" / "onay.html")


@yol.get("/api/onay", dependencies=[Depends(uzman)])
def bekleyenler():
    with closing(baglan()) as db:
        satirlar = db.execute("SELECT id, metin, mod, adaylar FROM kayit WHERE karar IS NULL ORDER BY id LIMIT 50").fetchall()
        biten, toplam = db.execute("SELECT COUNT(karar), COUNT(*) FROM kayit").fetchone()
    return {"biten": biten, "toplam": toplam,
            "kaynaklar": {k.id: {"baslik": k.baslik, "metin": k.metin} for k in bilgi_tabani().kaynaklar.values()},
            "kayitlar": [{"id": i, "metin": m, "mod": mod, "adaylar": json.loads(a)} for i, m, mod, a in satirlar]}


@yol.post("/api/onay/{no:int}", dependencies=[Depends(uzman)])
def karar_ver(no: int, k: UzmanKarari):
    if any(x not in bilgi_tabani().kaynaklar for x in k.dogru + (k.ilk or [])):
        raise HTTPException(422, "Bilinmeyen kaynak.")
    with closing(baglan()) as db, db:
        liste = lambda x: json.dumps(sorted(set(x)), ensure_ascii=False)
        n = db.execute("UPDATE kayit SET karar = ?, ilk_karar = ?, aciklama = ?, emin = ?, karar_zaman = ? WHERE id = ? AND karar IS NULL",
                       (liste(k.dogru), liste(k.dogru if k.ilk is None else k.ilk), k.not_, int(k.emin), time.time(), no)).rowcount
    if not n:
        raise HTTPException(409, "Kayıt bulunamadı veya zaten karara bağlandı.")
    return {"durum": "kaydedildi"}


@yol.post("/api/onay/geri-al", dependencies=[Depends(uzman)])
def geri_al():
    """En son verilen kararı siler; metin yeniden kuyruğun başına gelir."""
    with closing(baglan()) as db, db:
        son = db.execute("SELECT id FROM kayit WHERE karar IS NOT NULL ORDER BY karar_zaman DESC, id DESC LIMIT 1").fetchone()
        if not son:
            raise HTTPException(409, "Geri alınacak karar yok.")
        db.execute("UPDATE kayit SET karar = NULL, ilk_karar = NULL, aciklama = NULL, emin = NULL, karar_zaman = NULL WHERE id = ?", son)
    return {"durum": "geri_alindi", "id": son[0]}


@yol.get("/api/onay/disa-aktar", response_class=PlainTextResponse, dependencies=[Depends(uzman)])
def disa_aktar():
    """kalibrasyon.py ve eğitim için JSONL."""
    with closing(baglan()) as db:
        satirlar = db.execute("SELECT metin, mod, adaylar, karar, emin, aciklama, ilk_karar FROM kayit WHERE karar IS NOT NULL ORDER BY id").fetchall()
    return "".join(json.dumps({"metin": m, "mod": mod, "beklenen": json.loads(k), "ilk": json.loads(i or k), "emin": e != 0, "not": n or "",
                               "bulgular": [{"kaynak": a["kaynak_id"], "guven": a["guven"]} for a in json.loads(ad)]},
                              ensure_ascii=False) + "\n" for m, mod, ad, k, e, n, i in satirlar)
