"""analiz.oranlar modülünün testleri. Veritabanı gerektirmez."""

import pandas as pd
import pytest

from analiz.oranlar import asamaya_giren_kg_hesapla, vardiya_oranlarini_hesapla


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


# --- Aşamaya giren kg ------------------------------------------------------------------

# Testlik iki kısa rota: ikisi de Pres ve Paketleme'den geçer, son işlemleri farklı.
ROTA_ASAMALARI = pd.DataFrame(
    [("Boya", 1, "Pres"), ("Boya", 2, "Toz boya"), ("Boya", 3, "Paketleme"),
     ("Parlatma", 1, "Pres"), ("Parlatma", 2, "Polisaj"), ("Parlatma", 3, "Paketleme")],
    columns=["rota", "sira", "asama"],
)


def test_asamaya_giren_kg():
    # V1: iki boya çalışması (600 + 400) ve bir parlatma (300). V2: yalnızca parlatma (700).
    pres = pd.DataFrame({
        "vardiya_kodu": ["V1", "V1", "V1", "V2"],
        "rota": ["Boya", "Boya", "Parlatma", "Parlatma"],
        "pres_cikis_kg": [600.0, 400.0, 300.0, 700.0],
    })

    sonuc = asamaya_giren_kg_hesapla(pres, ROTA_ASAMALARI).set_index(["vardiya_kodu", "asama"])

    giren = sonuc["asamaya_giren_kg"]
    assert giren[("V1", "Pres")] == 1300          # her rotanın çıkışı
    assert giren[("V1", "Paketleme")] == 1300
    assert giren[("V1", "Toz boya")] == 1000      # yalnızca boya rotası
    assert giren[("V1", "Polisaj")] == 300
    assert giren[("V2", "Polisaj")] == 700
    # V2'de boya rotası yok: Toz boya satırı hiç yok (0 değil).
    assert ("V2", "Toz boya") not in giren.index
    assert len(sonuc) == 7


def test_rotasi_bos_pres_calismasi_hata_verir():
    pres = pd.DataFrame({
        "vardiya_kodu": ["V1", "V1"],
        "rota": ["Boya", None],
        "pres_cikis_kg": [600.0, 400.0],
    })
    with pytest.raises(ValueError, match="Rotası boş"):
        asamaya_giren_kg_hesapla(pres, ROTA_ASAMALARI)
