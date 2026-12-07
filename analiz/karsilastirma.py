"""Özet kutularındaki karşılaştırmanın yönü ve ok rengi ("iyi yön" mantığı).

Hem üretim kutuları (rapor_verisi) hem bedel kutuları (bedel_verisi) kullanır.
"""


def yon_belirle(fark: float | None, esik: float) -> str | None:
    """Farkın yönü: ▲ arttı, ▼ azaldı, ≈ eşik altında; fark yoksa None."""
    if fark is None:
        return None
    if abs(fark) < esik:
        return "≈"
    return "▲" if fark > 0 else "▼"


def ok_rengi(yon: str | None, iyi_yon: str | None) -> str:
    """Okun renk anahtarı ("iyi yön" mantığı).

    iyi_yon: "yukari" (artış iyi), "asagi" (azalış iyi) veya None (nötr gösterge).
    """
    if iyi_yon is None or yon not in ("▲", "▼"):
        return "yardimci"   # gri: nötr gösterge, "≈" ya da karşılaştırma yok
    iyi_mi = (yon == "▲") == (iyi_yon == "yukari")
    return "iyi" if iyi_mi else "kritik"
