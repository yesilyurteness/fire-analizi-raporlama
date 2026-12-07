"""analiz.enerji_emisyon modülünün testleri. Veritabanı gerektirmez.

Parametreler migration dosyalarından okunur (002, 006): örnek, plandaki elle
hesaplanan sayılarla birebir karşılaştırılır.
"""

from datetime import date

import pandas as pd
import pytest

from analiz.enerji_emisyon import asama_tuketimleri, enerji_ve_emisyon_hesapla, kumulatif_tuketim
from analiz.kutle_akisi import kutle_akisini_hesapla
from analiz.parametreler import gecerli_parametreler
from testler.test_kutle_akisi import ORNEK_ROTALAR, ORNEK_SEBEPLER, ornek
from testler.test_parametreler import migrasyon_parametreleri
from testler.test_veri_uretici import KUSUR_SEBEPLERI, ROTA_ASAMALARI, butun_donemi_uret

SECILI = gecerli_parametreler(migrasyon_parametreleri(), date(2026, 3, 10))


def ornek_sonuc():
    pres, fire = ornek()
    akis = kutle_akisini_hesapla(pres, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR)
    return enerji_ve_emisyon_hesapla(akis, ORNEK_ROTALAR, SECILI)


def test_kumulatif_tuketim_asama_dahil():
    tuketim = asama_tuketimleri(SECILI, ORNEK_ROTALAR["asama"].unique())
    kum = kumulatif_tuketim(ORNEK_ROTALAR, tuketim).set_index(["rota", "asama"])

    toz = kum.loc["Toz boya"]
    assert toz["elektrik_kum_kwh_kg"].tolist() == pytest.approx([0.30, 0.31, 0.31, 0.34, 0.39, 0.39, 0.395])
    assert toz["dogalgaz_kum_kwh_kg"].tolist() == pytest.approx([0.195, 0.195, 0.275, 0.375, 0.375, 0.625, 0.625])
    assert toz["malzeme_kum_tl_kg"].tolist() == pytest.approx([0, 0, 0, 1.5, 13.5, 13.5, 15.5])
    elo = kum.loc["Eloksal"]
    assert elo["elektrik_kum_kwh_kg"].tolist() == pytest.approx([0.30, 0.31, 0.31, 1.31, 1.315])
    assert elo["dogalgaz_kum_kwh_kg"].tolist() == pytest.approx([0.195, 0.195, 0.275, 0.275, 0.275])
    assert elo["malzeme_kum_tl_kg"].tolist() == pytest.approx([0, 0, 0, 3, 5])


def test_parametresi_olmayan_tuketim_sifir():
    tuketim = asama_tuketimleri(SECILI, ["Termik fırın", "Kesme"]).set_index("asama")
    assert tuketim.loc["Termik fırın", "elektrik_kwh_kg"] == 0
    assert tuketim.loc["Kesme", "dogalgaz_kwh_kg"] == 0


def test_elle_hesaplanan_ornek_enerji():
    s = ornek_sonuc()

    assert s["kutuk_kg"] == pytest.approx(1500)
    assert s["saglam_kg"] == pytest.approx(1241)
    assert s["tuketilen_elektrik_kwh"] == pytest.approx(958.43)
    assert s["tuketilen_dogalgaz_kwh"] == pytest.approx(684.93)
    assert s["bosa_elektrik_kwh"] == pytest.approx(85.515)
    assert s["bosa_dogalgaz_kwh"] == pytest.approx(54.905)
    assert s["saglam_elektrik_kwh"] == pytest.approx(872.915)
    assert s["saglam_dogalgaz_kwh"] == pytest.approx(630.025)


def test_elle_hesaplanan_ornek_kalemler():
    k = ornek_sonuc()["kalemler"].set_index("kalem")

    # Yapısal fire önce, sonra kusur aşamaları tesis içi CO2'ye göre.
    assert k.index.tolist() == ["Yapısal fire", "Toz boya", "Eloksal", "Paketleme", "Pres", "Kesme"]
    assert k.loc["Yapısal fire", ["kg", "elektrik_kwh", "dogalgaz_kwh"]].tolist() == pytest.approx([225, 67.5, 43.875])
    assert k.loc["Toz boya", ["kg", "elektrik_kwh", "dogalgaz_kwh"]].tolist() == pytest.approx([17, 6.63, 6.375])
    assert k.loc["Eloksal", ["kg", "elektrik_kwh", "dogalgaz_kwh"]].tolist() == pytest.approx([5, 6.55, 1.375])
    # Paketleme: Toz boya rotasından 2 kg (0,395; 0,625) + Eloksal rotasından 1 kg (1,315; 0,275)
    assert k.loc["Paketleme", ["kg", "elektrik_kwh", "dogalgaz_kwh"]].tolist() == pytest.approx([3, 2.105, 1.525])
    assert k.loc["Yapısal fire", "co2_kg"] == pytest.approx(67.5 * 0.478 + 43.875 * 0.202)   # 41,128
    assert k.loc[k["tur"] == "kusur", "co2_kg"].sum() == pytest.approx(18.015 * 0.478 + 11.03 * 0.202)  # 10,839


def test_elle_hesaplanan_ornek_emisyon():
    s = ornek_sonuc()

    assert s["bosa_co2_elektrik_kg"] == pytest.approx(85.515 * 0.478)           # 40,876
    assert s["bosa_co2_dogalgaz_kg"] == pytest.approx(54.905 * 0.202)           # 11,091
    assert s["bosa_co2_kg"] == pytest.approx(51.967, abs=1e-3)
    # Tedarik zincirinde: 259 kg fire × (0,92 × 0,202 + 0,02 × 14,8)
    assert s["tedarik_dogalgaz_kwh"] == pytest.approx(238.28)
    assert s["tedarik_co2_metal_kaybi_kg"] == pytest.approx(259 * 0.02 * 14.8)  # 76,664
    assert s["tedarik_co2_kg"] == pytest.approx(124.797, abs=1e-3)
    # Göstergeler, kg CO2-eşd. / kg sağlam ürün
    assert s["karbon_ayak_izi_kg_kg"] == pytest.approx((1500 * 14.8 + 958.43 * 0.478 + 684.93 * 0.202) / 1241)  # 18,369
    assert s["cbam_tahmini_kg_kg"] == pytest.approx((1500 * 1.7 + 684.93 * 0.202) / 1241)                     # 2,166


def test_zorunlu_parametre_yoksa_hata():
    pres, fire = ornek()
    akis = kutle_akisini_hesapla(pres, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR)
    eksik = SECILI.drop(("kutuk_cbam_dogrudan_emisyon", "Tesis geneli"))

    with pytest.raises(ValueError, match="Parametre yok: kutuk_cbam_dogrudan_emisyon"):
        enerji_ve_emisyon_hesapla(akis, ORNEK_ROTALAR, eksik)


def test_tek_vardiya_beklenir():
    pres, fire = ornek()
    iki = pd.concat([pres, pres.assign(vardiya_kodu="V2")], ignore_index=True)
    akis = kutle_akisini_hesapla(iki, pd.concat([fire, fire.assign(vardiya_kodu="V2")]),
                                 ORNEK_SEBEPLER, ORNEK_ROTALAR)

    with pytest.raises(ValueError, match="tek bir vardiya"):
        enerji_ve_emisyon_hesapla(akis, ORNEK_ROTALAR, SECILI)


def test_butun_donemde_enerji_dengesi():
    # Her vardiyada: tüketilen = boşa giden + sağlam üründe kalan (elektrik ve doğalgaz).
    _, pres, fire = butun_donemi_uret()
    akis = kutle_akisini_hesapla(pres, fire, KUSUR_SEBEPLERI, ROTA_ASAMALARI)

    for _, vardiya in akis.groupby("vardiya_kodu"):
        s = enerji_ve_emisyon_hesapla(vardiya, ROTA_ASAMALARI, SECILI)
        assert s["tuketilen_elektrik_kwh"] == pytest.approx(s["bosa_elektrik_kwh"] + s["saglam_elektrik_kwh"])
        assert s["tuketilen_dogalgaz_kwh"] == pytest.approx(s["bosa_dogalgaz_kwh"] + s["saglam_dogalgaz_kwh"])
        # Kalemler toplamı = boşa giden toplam
        assert s["kalemler"]["elektrik_kwh"].sum() == pytest.approx(s["bosa_elektrik_kwh"])
        assert s["kalemler"]["kg"].sum() == pytest.approx(s["kutuk_kg"] - s["saglam_kg"])
