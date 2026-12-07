"""Sayıların raporda gösterilecek Türkçe biçimi.

Ondalık kuralı: kontrol grafiğine giren oranlar (kusur fire oranı, sebep oranları)
2 ondalık; diğer oranlar (randıman, yapısal fire) 1 ondalık.
"""

BOS = "–"   # değer yoksa gösterilen işaret

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
         "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
VARDIYA_ADLARI = {"gunduz": "Gündüz", "gece": "Gece"}


def sayi(deger: float, basamak: int = 1) -> str:
    """2.534 → "2,5" (Türkçe ondalık virgül)."""
    return f"{deger:.{basamak}f}".replace(".", ",")


def tarih_metni(tarih) -> str:
    """date(2026, 3, 10) → "10 Mart 2026"."""
    return f"{tarih.day} {AYLAR[tarih.month - 1]} {tarih.year}"


def kisa_tarih(tarih) -> str:
    """date(2026, 4, 4) → "04.04.2026" (tablolarda)."""
    return f"{tarih.day:02d}.{tarih.month:02d}.{tarih.year}"


def gun_ay(tarih) -> str:
    """date(2026, 3, 10) → "10 Mart"."""
    return f"{tarih.day} {AYLAR[tarih.month - 1]}"


def _virgullu(deger: float, basamak: int) -> str:
    return sayi(deger, basamak)


def yuzde(deger: float | None, basamak: int = 1) -> str:
    """0,0546 → "%5,5" (basamak=1) veya "%5,46" (basamak=2)."""
    if deger is None:
        return BOS
    return "%" + _virgullu(deger * 100, basamak)


def degisim(oran: float | None, basamak: int = 1) -> str:
    """Yüzde değişim, işaretsiz (yönü yanındaki ok gösterir): −0,049 → "%4,9"."""
    if oran is None:
        return BOS
    return yuzde(abs(oran), basamak)


def puan(fark: float | None, basamak: int = 1) -> str:
    """İki oran arasındaki fark, yüzde puanı olarak ve işaretsiz: 0,004 → "0,4 puan"."""
    if fark is None:
        return BOS
    return _virgullu(abs(fark) * 100, basamak) + " puan"


def kg(deger: float | None) -> str:
    """17836,7 → "17.837 kg" (binlik ayırıcı nokta)."""
    if deger is None:
        return BOS
    return f"{deger:,.0f}".replace(",", ".") + " kg"


def binlik(deger: float | None, basamak: int = 0) -> str:
    """1234567,891 → "1.234.568" (basamak=0) veya "1.234.567,89" (basamak=2)."""
    if deger is None:
        return BOS
    metin = f"{deger:,.{basamak}f}"
    return metin.replace(",", "_").replace(".", ",").replace("_", ".")


def tl(deger: float | None, basamak: int = 0) -> str:
    """145693,6 → "145.694 TL"."""
    if deger is None:
        return BOS
    return binlik(deger, basamak) + " TL"


def isaretli_binlik(deger: float, basamak: int = 0) -> str:
    """Birimsiz, işaretli (birim kolon başlığında): 1250 → "+1.250", −37,19 → "−37" (U+2212);
    sıfıra yuvarlanan "0"."""
    if round(deger, basamak) == 0:
        return binlik(0, basamak)
    isaret = "+" if deger > 0 else "−"
    return isaret + binlik(abs(deger), basamak)


def isaretli_tl(deger: float, basamak: int = 0) -> str:
    """37,19 → "+37 TL", −1250 → "−1.250 TL" (eksi işareti U+2212); sıfıra yuvarlanan "0 TL"."""
    return isaretli_binlik(deger, basamak) + " TL"


def isaretli_yuzde(oran: float, basamak: int = 1) -> str:
    """Göreli değişim, işaretli: 0,058 → "%+5,8", −0,037 → "%−3,7"."""
    isaret = "+" if oran >= 0 else "−"
    return "%" + isaret + _virgullu(abs(oran) * 100, basamak)


def isaretli_kg(deger: float) -> str:
    """45,93 → "+45,9 kg", −12,04 → "−12,0 kg"."""
    isaret = "+" if deger >= 0 else "−"
    return isaret + _virgullu(abs(deger), 1) + " kg"
