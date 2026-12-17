"""Web sitesi ve HTTP API. Çalıştır: uvicorn auratefy.api:app"""

import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, onay
from .denetim import EN_COK_KARAKTER, denetle
from .modeller import Mod, Rapor
from .sinir import Sinirlayici

app = FastAPI(title="Auratefy", version=__version__)
_kisi = Sinirlayici(int(os.environ.get("AURATEFY_DAKIKA_SINIR", "10")), 60)
_gunluk = Sinirlayici(int(os.environ.get("AURATEFY_GUNLUK_SINIR", "500")), 86_400)


class Istek(BaseModel):
    metin: str = Field(min_length=1, max_length=EN_COK_KARAKTER)
    mod: Mod = "paylasim"


def _kisi_siniri(http: Request) -> None:
    if not _kisi.izin(http.client.host if http.client else "?"):
        raise HTTPException(429, "Çok hızlı istek gönderdiniz. Bir dakika sonra tekrar deneyin.")


# Uzman şifresi denemeleri de aynı sınıra takılsın diye bütün onay uçları sınırlanır.
_onay_siniri = Sinirlayici(60, 60)


def _onay_sinirla(http: Request) -> None:
    if not _onay_siniri.izin(http.client.host if http.client else "?"):
        raise HTTPException(429, "Çok hızlı istek gönderdiniz. Bir dakika sonra tekrar deneyin.")


app.include_router(onay.yol, dependencies=[Depends(_onay_sinirla)])


@app.get("/", include_in_schema=False)
def ana_sayfa():
    return FileResponse(Path(__file__).parent / "web" / "index.html")


@app.get("/saglik")
def saglik():
    return {"durum": "calisiyor", "surum": __version__}


@app.get("/api/bilgi")
def bilgi():
    return {"yapay_zeka": os.environ.get("AURATEFY_MOTOR") == "claude", "uzman_kontrolu": onay.acik()}


@app.post("/api/denetle")
def denetle_ucu(istek: Istek, http: Request) -> Rapor:
    _kisi_siniri(http)
    if not _gunluk.izin("toplam"):
        raise HTTPException(429, "Bugünkü toplam kullanım sınırı doldu.")
    try:
        return denetle(istek.metin, istek.mod)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
