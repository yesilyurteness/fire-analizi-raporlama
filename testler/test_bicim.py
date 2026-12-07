"""analiz.bicim modülünün testleri."""

from datetime import date

from analiz.bicim import (
    binlik, degisim, isaretli_binlik, isaretli_tl, isaretli_yuzde, kisa_tarih, puan, tl,
)


def test_degisim_isaretsiz():
    # Yönü ok gösterir: azalışta eksi işareti yazılmaz ("▼ %4,9", "▼ %-4,9" değil).
    assert degisim(-0.049) == "%4,9"
    assert degisim(0.052) == "%5,2"
    assert degisim(-0.0123, 2) == "%1,23"
    assert degisim(None) == "–"


def test_puan_isaretsiz():
    assert puan(-0.004) == "0,4 puan"


def test_tl_ve_binlik():
    assert tl(145693.6) == "145.694 TL"
    assert tl(7190.8985, 2) == "7.190,90 TL"
    assert binlik(1234567.891, 2) == "1.234.567,89"
    assert tl(None) == "–"
    assert isaretli_tl(37.19) == "+37 TL"
    assert isaretli_tl(-1250) == "−1.250 TL"
    # Sıfıra yuvarlanan sapma işaretsiz ("+0 TL" değil).
    assert isaretli_tl(0.0) == "0 TL"
    assert isaretli_tl(-0.3) == "0 TL"


def test_isaretli_binlik_birimsiz():
    # Birim kolon başlığında: hücrede yalnızca işaretli sayı.
    assert isaretli_binlik(2895.4) == "+2.895"
    assert isaretli_binlik(-12.04, 1) == "−12,0"
    assert isaretli_binlik(71.06, 1) == "+71,1"
    assert isaretli_binlik(0.04, 1) == "0,0"


def test_isaretli_yuzde():
    assert isaretli_yuzde(0.058) == "%+5,8"
    assert isaretli_yuzde(2.016 / 1.70 - 1) == "%+18,6"
    assert isaretli_yuzde(-0.037) == "%−3,7"


def test_kisa_tarih():
    assert kisa_tarih(date(2026, 4, 4)) == "04.04.2026"
