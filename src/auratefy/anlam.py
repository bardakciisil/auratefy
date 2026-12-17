"""Anlamsal arama: çok dilli E5 embedding + Qdrant. `pip install .[anlam]` gerektirir."""

import os

from .modeller import Kaynak

MODEL = "intfloat/multilingual-e5-small"


class AnlamArama:
    def __init__(self, kaynaklar: list[Kaynak]):
        from qdrant_client import QdrantClient, models
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(os.environ.get("AURATEFY_EMBEDDING_MODEL") or MODEL, device="cpu")
        adres = os.environ.get("QDRANT_URL")
        self._db = QdrantClient(url=adres) if adres else QdrantClient(":memory:")
        self._ad = "auratefy"
        v = self._model.encode([f"passage: {k.baslik} {k.metin}" for k in kaynaklar], normalize_embeddings=True)
        if self._db.collection_exists(self._ad):
            self._db.delete_collection(self._ad)
        self._db.create_collection(self._ad, vectors_config=models.VectorParams(size=v.shape[1], distance=models.Distance.COSINE))
        self._db.upsert(self._ad, [models.PointStruct(id=i, vector=x.tolist(), payload={"kaynak": k.id})
                                   for i, (x, k) in enumerate(zip(v, kaynaklar))])

    def sirala(self, sorgu: str, k: int = 30) -> list[int]:
        """Kaynak sıra numaralarını benzerden uzağa döndürür."""
        v = self._model.encode(f"query: {sorgu}", normalize_embeddings=True)
        return [n.id for n in self._db.query_points(self._ad, query=v.tolist(), limit=k).points]
