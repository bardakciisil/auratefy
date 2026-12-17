"""Kötüye kullanımı önleyen basit, bellek içi istek sınırı."""

import threading
import time
from collections import OrderedDict, deque


class Sinirlayici:
    def __init__(self, adet: int, saniye: float, en_cok_anahtar: int = 10_000):
        self.adet, self.saniye, self.en_cok = adet, saniye, en_cok_anahtar
        self._kayit: OrderedDict[object, deque[float]] = OrderedDict()
        self._kilit = threading.Lock()

    def izin(self, anahtar: object) -> bool:
        simdi = time.monotonic()
        with self._kilit:
            q = self._kayit.setdefault(anahtar, deque())
            self._kayit.move_to_end(anahtar)
            while len(self._kayit) > self.en_cok:
                self._kayit.popitem(last=False)
            while q and simdi - q[0] >= self.saniye:
                q.popleft()
            if len(q) >= self.adet:
                return False
            q.append(simdi)
            return True
