"""analiz.bicim modülünün testleri."""

from analiz.bicim import degisim, puan


def test_degisim_isaretsiz():
    # Yönü ok gösterir: azalışta eksi işareti yazılmaz ("▼ %4,9", "▼ %-4,9" değil).
    assert degisim(-0.049) == "%4,9"
    assert degisim(0.052) == "%5,2"
    assert degisim(-0.0123, 2) == "%1,23"
    assert degisim(None) == "–"


def test_puan_isaretsiz():
    assert puan(-0.004) == "0,4 puan"
