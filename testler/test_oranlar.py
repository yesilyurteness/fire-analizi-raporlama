"""analiz.oranlar modülünün testleri. Veritabanı gerektirmez."""

import pandas as pd
import pytest

from analiz.oranlar import vardiya_oranlarini_hesapla


def pres_tablosu(satirlar):
    """Test için küçük bir pres_calismalari tablosu oluşturur."""
    return pd.DataFrame(
        satirlar,
        columns=["vardiya_kodu", "kutuk_giris_kg", "pres_cikis_kg", "yapisal_fire_kg"],
    )


def fire_tablosu(satirlar):
    """Test için küçük bir fire_kayitlari tablosu oluşturur."""
    return pd.DataFrame(satirlar, columns=["vardiya_kodu", "kusurlu_kg"])


def test_tek_pres():
    pres = pres_tablosu([("V1", 1000, 850, 150)])
    fire = fire_tablosu([("V1", 50)])

    sonuc = vardiya_oranlarini_hesapla(pres, fire).loc["V1"]

    assert sonuc["saglam_urun_kg"] == pytest.approx(800)
    assert sonuc["yapisal_fire_orani"] == pytest.approx(0.15)
    assert sonuc["kusur_fire_orani"] == pytest.approx(50 / 850)
    assert sonuc["randiman"] == pytest.approx(0.80)


def test_iki_pres_once_toplanir():
    pres = pres_tablosu([
        ("V1", 1000, 850, 150),   # yapısal fire oranı 0,15
        ("V1", 500, 400, 100),    # yapısal fire oranı 0,20
    ])
    fire = fire_tablosu([("V1", 30), ("V1", 20)])

    sonuc = vardiya_oranlarini_hesapla(pres, fire).loc["V1"]

    assert sonuc["kutuk_giris_kg"] == pytest.approx(1500)
    assert sonuc["pres_cikis_kg"] == pytest.approx(1250)
    assert sonuc["kusurlu_kg"] == pytest.approx(50)
    # Toplamlardan: 250 / 1500. İki oranın ortalaması (0,175) olmamalı.
    assert sonuc["yapisal_fire_orani"] == pytest.approx(250 / 1500)
    assert sonuc["kusur_fire_orani"] == pytest.approx(0.04)
    assert sonuc["saglam_urun_kg"] == pytest.approx(1200)
    assert sonuc["randiman"] == pytest.approx(0.80)


def test_fire_kaydi_olmayan_vardiya():
    pres = pres_tablosu([("V1", 1000, 850, 150), ("V2", 1000, 850, 150)])
    fire = fire_tablosu([("V1", 50)])   # V2 için fire kaydı yok

    sonuc = vardiya_oranlarini_hesapla(pres, fire).loc["V2"]

    assert sonuc["kusurlu_kg"] == 0
    assert sonuc["kusur_fire_orani"] == 0
    assert sonuc["randiman"] == pytest.approx(0.85)


def test_vardiyalar_karismaz():
    pres = pres_tablosu([("V1", 1000, 850, 150), ("V2", 2000, 1600, 400)])
    fire = fire_tablosu([("V1", 50), ("V2", 100)])

    sonuc = vardiya_oranlarini_hesapla(pres, fire)

    assert len(sonuc) == 2
    assert sonuc.loc["V1", "randiman"] == pytest.approx(0.80)
    assert sonuc.loc["V2", "saglam_urun_kg"] == pytest.approx(1500)
    assert sonuc.loc["V2", "yapisal_fire_orani"] == pytest.approx(0.20)
    assert sonuc.loc["V2", "kusur_fire_orani"] == pytest.approx(0.0625)
    assert sonuc.loc["V2", "randiman"] == pytest.approx(0.75)
