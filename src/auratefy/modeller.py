"""Sistemde dolaşan veri yapıları."""

from typing import Literal

from pydantic import BaseModel, Field

Mod = Literal["paylasim", "gorusme"]
Siddet = Literal["dusuk", "orta", "yuksek"]


class Kaynak(BaseModel):
    id: str
    baslik: str
    metin: str
    tur: Literal["mevzuat", "kalite"]


class Bulgu(BaseModel):
    ajan: str
    kaynak_id: str
    alinti: str = Field(description="Metinden birebir alıntı. Eksik bir davranış bildiriliyorsa boş.")
    sorun: str
    oneri: str
    siddet: Siddet
    guven: float


class Itiraz(BaseModel):
    bulgu_no: int
    guc: float = Field(description="0: itiraz yok, 1: bulgu kesinlikle yanlış")
    gerekce: str


class Karar(BaseModel):
    """Hakemin bir bulgu için verdiği son karar."""

    bulgu: Bulgu
    kaynak_baslik: str
    kaynak_metin: str
    kaynak_turu: str
    destekleyen: list[str]
    guven: float
    durum: Literal["kabul", "insan"]
    itiraz: str = ""


class Rapor(BaseModel):
    mod: Mod
    puan: int | None  # None: sistem emin değil, puanı insan verecek
    insan_kontrolu: bool
    neden: str
    kararlar: list[Karar]
    maskelenen: int
    motor: str
    uyarilar: list[str] = []
