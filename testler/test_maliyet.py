"""analiz.maliyet modülünün testleri. Veritabanı gerektirmez.

Örnek, 7b'deki vardiya (1500 kg kütük, 259 kg fire); sayılar planda elle hesaplandı.
Parametreler migration dosyalarından: 3 Nisan zamdan önceki, 4 Nisan sonraki fiyatlar.
"""

from datetime import date

import pytest

from analiz.enerji_emisyon import enerji_ve_emisyon_hesapla
from analiz.kutle_akisi import kutle_akisini_hesapla
from analiz.maliyet import maliyet_hesapla
from analiz.parametreler import gecerli_parametreler
from testler.test_kutle_akisi import ORNEK_ROTALAR, ORNEK_SEBEPLER, ornek
from testler.test_parametreler import migrasyon_parametreleri
from testler.test_veri_uretici import KUSUR_SEBEPLERI, ROTA_ASAMALARI, butun_donemi_uret

PARAMETRELER = migrasyon_parametreleri()
ONCE = gecerli_parametreler(PARAMETRELER, date(2026, 4, 3))
SONRA = gecerli_parametreler(PARAMETRELER, date(2026, 4, 4))


def ornek_maliyet(secili):
    pres, fire = ornek()
    akis = kutle_akisini_hesapla(pres, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR)
    return maliyet_hesapla(enerji_ve_emisyon_hesapla(akis, ORNEK_ROTALAR, secili), secili)


def test_elle_hesaplanan_ornek_zamdan_once():
    m = ornek_maliyet(ONCE)

    assert m["net_malzeme_tl"] == pytest.approx(259 * 25)              # 6.475
    assert m["elektrik_tl"] == pytest.approx(85.515 * 4.00)            # 342,06
    assert m["dogalgaz_tl"] == pytest.approx(54.905 * 1.70)            # 93,3385
    # Toz boya 17 kg × 13,5; Paketleme 2 kg × 15,5 (Toz boya) + 1 kg × 5 (Eloksal);
    # Eloksal 5 kg × 3; Pres, Kesme ve yapısal fire 0.
    assert m["malzeme_tl"] == pytest.approx(17 * 13.5 + 2 * 15.5 + 1 * 5 + 5 * 3)  # 280,5
    assert m["degisken_kayip_tl"] == pytest.approx(7190.8985)


def test_elle_hesaplanan_ornek_zamdan_sonra():
    # Aynı fire kg; yalnızca enerji fiyatları değişir (elektrik +%5,8, doğalgaz +%18,61).
    m = ornek_maliyet(SONRA)

    assert m["net_malzeme_tl"] == pytest.approx(6475)
    assert m["elektrik_tl"] == pytest.approx(85.515 * 4.232)           # 361,8995
    assert m["dogalgaz_tl"] == pytest.approx(54.905 * 2.016)           # 110,6885
    assert m["malzeme_tl"] == pytest.approx(280.5)
    assert m["degisken_kayip_tl"] == pytest.approx(7228.0880, abs=1e-3)
    assert m["degisken_kayip_tl"] - ornek_maliyet(ONCE)["degisken_kayip_tl"] == pytest.approx(37.1895, abs=1e-3)


def test_elle_hesaplanan_ornek_kalemler():
    k = ornek_maliyet(ONCE)["kalemler"].set_index("kalem")

    # Yapısal fire önce, sonra kusur aşamaları değişken kayba göre.
    assert k.index.tolist() == ["Yapısal fire", "Toz boya", "Eloksal", "Pres", "Paketleme", "Kesme"]
    # Yapısal: 225 × 25 + 67,5 × 4 + 43,875 × 1,7 (malzeme yok)
    assert k.loc["Yapısal fire", "degisken_tl"] == pytest.approx(5969.5875)
    # Toz boya: 17 × 25 + 6,63 × 4 + 6,375 × 1,7 + 17 × 13,5
    assert k.loc["Toz boya", "degisken_tl"] == pytest.approx(691.8575)
    assert k.loc["Eloksal", "degisken_tl"] == pytest.approx(168.5375)
    assert k.loc["Pres", "degisken_tl"] == pytest.approx(159.189)
    assert k.loc["Paketleme", "degisken_tl"] == pytest.approx(122.0125)
    assert k.loc["Kesme", "degisken_tl"] == pytest.approx(79.7145)


def test_kapasite_kaybi_ayri_gosterge():
    m = ornek_maliyet(ONCE)

    assert m["kapasite_kaybi_tl"] == pytest.approx(300000 * 259 / 1500)     # 51.800
    assert m["kapasite_yapisal_tl"] == pytest.approx(300000 * 225 / 1500)   # 45.000
    assert m["kapasite_kusurlu_tl"] == pytest.approx(300000 * 34 / 1500)    # 6.800
    # Fiyat zammından etkilenmez; değişken kayba eklenmez.
    assert ornek_maliyet(SONRA)["kapasite_kaybi_tl"] == pytest.approx(51800)
    assert m["degisken_kayip_tl"] == pytest.approx(7190.8985)


def test_zorunlu_fiyat_yoksa_hata():
    eksik = ONCE.drop(("hurda_degeri", "Tesis geneli"))

    with pytest.raises(ValueError, match="Parametre yok: hurda_degeri"):
        ornek_maliyet(eksik)


def test_butun_donemde_toplamlar_tutarli():
    _, pres, fire = butun_donemi_uret()
    akis = kutle_akisini_hesapla(pres, fire, KUSUR_SEBEPLERI, ROTA_ASAMALARI)

    for kod, vardiya in akis.groupby("vardiya_kodu"):
        secili = ONCE if kod < "20260404" else SONRA
        e = enerji_ve_emisyon_hesapla(vardiya, ROTA_ASAMALARI, secili)
        m = maliyet_hesapla(e, secili)
        # Kalemler toplamı = bileşenler toplamı = değişken kayıp
        bilesenler = m["net_malzeme_tl"] + m["elektrik_tl"] + m["dogalgaz_tl"] + m["malzeme_tl"]
        assert m["kalemler"]["degisken_tl"].sum() == pytest.approx(bilesenler)
        assert m["degisken_kayip_tl"] == pytest.approx(bilesenler)
        # Kapasite kaybı = sabit × (1 − randıman)
        randiman = e["saglam_kg"] / e["kutuk_kg"]
        assert m["kapasite_kaybi_tl"] == pytest.approx(300000 * (1 - randiman))
        assert m["kapasite_yapisal_tl"] + m["kapasite_kusurlu_tl"] == pytest.approx(m["kapasite_kaybi_tl"])
