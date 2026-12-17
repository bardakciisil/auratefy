"""Web sitesi ve HTTP API. Çalıştır: uvicorn auratefy.api:app"""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__
from .denetim import EN_COK_KARAKTER, denetle
from .modeller import Mod, Rapor
from .sinir import Sinirlayici

app = FastAPI(title="Auratefy", version=__version__)
_kisi = Sinirlayici(10, 60)
_gunluk = Sinirlayici(int(os.environ.get("AURATEFY_GUNLUK_SINIR", "500")), 86_400)


class Istek(BaseModel):
    metin: str = Field(min_length=1, max_length=EN_COK_KARAKTER)
    mod: Mod = "paylasim"


@app.get("/", include_in_schema=False)
def ana_sayfa():
    return FileResponse(Path(__file__).parent / "web" / "index.html")


@app.get("/saglik")
def saglik():
    return {"durum": "calisiyor", "surum": __version__}


@app.post("/api/denetle")
def denetle_ucu(istek: Istek, http: Request) -> Rapor:
    if not _kisi.izin(http.client.host if http.client else "?"):
        raise HTTPException(429, "Çok hızlı istek gönderdiniz. Bir dakika sonra tekrar deneyin.")
    if not _gunluk.izin("toplam"):
        raise HTTPException(429, "Bugünkü toplam kullanım sınırı doldu.")
    try:
        return denetle(istek.metin, istek.mod)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
