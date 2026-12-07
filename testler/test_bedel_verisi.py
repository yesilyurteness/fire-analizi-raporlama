"""analiz.bedel_verisi modülünün testleri. Veritabanı gerektirmez.

Kalem tabloları 7b/8a el örneğiyle (3 Nisan parametreleri); sapma, plandaki el örneğiyle:
boşa giden 85,515 kWh elektrik ve 54,905 kWh doğalgaz, 1500 kg kütük; önceki vardiyada
kütük kg başına 0,055 ve 0,035 kWh (standart miktar 82,5 ve 52,5 kWh).
"""

from datetime import date

import pandas as pd
import pytest

from analiz.bedel_verisi import (
    bedel_kutularini_hazirla, enerji_sapmasi, fazla_fire_bedeli, kalem_tablosu, ozet_tablosu,
    rapor_parametreleri, vardiya_bedelleri,
)
from testler.test_kutle_akisi import ORNEK_ROTALAR, ORNEK_SEBEPLER, ornek
from testler.test_parametreler import migrasyon_parametreleri
from testler.test_veri_uretici import KUSUR_SEBEPLERI, ROTA_ASAMALARI, butun_donemi_uret

PARAMETRELER = migrasyon_parametreleri()
ONCE = {"elektrik": 4.00, "dogalgaz": 1.70}       # 4 Nisan'dan önce = yıllık standart fiyat
SONRA = {"elektrik": 4.232, "dogalgaz": 2.016}


def ornek_bedel(tarih=date(2026, 4, 3)):
    pres, fire = ornek()
    vardiyalar = pd.DataFrame({"vardiya_kodu": ["V1"], "tarih": [tarih]})
    return vardiya_bedelleri(["V1"], vardiyalar, pres, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR,
                             PARAMETRELER)["V1"]


def sapma_bedeli(kutuk, elektrik_kwh, dogalgaz_kwh, fiyat):
    """enerji_sapmasi'nın kullandığı alanlarla küçük bir vardiya sonucu."""
    return {"enerji": {"kutuk_kg": kutuk, "bosa_elektrik_kwh": elektrik_kwh,
                       "bosa_dogalgaz_kwh": dogalgaz_kwh},
            "fiyat": fiyat, "standart_fiyat": ONCE}


ONCEKI = [sapma_bedeli(1500, 82.5, 52.5, ONCE)]


# --- vardiya_bedelleri -------------------------------------------------------------

def test_vardiya_kendi_tarihinin_fiyatiyla_standart_1_ocak():
    once, sonra = ornek_bedel(date(2026, 4, 3)), ornek_bedel(date(2026, 4, 4))

    assert once["maliyet"]["degisken_kayip_tl"] == pytest.approx(7190.8985)
    assert sonra["maliyet"]["degisken_kayip_tl"] == pytest.approx(7228.0880, abs=1e-3)
    assert sonra["fiyat"] == pytest.approx(SONRA)
    # Standart fiyat zamdan sonra da 1 Ocak'taki fiyattır.
    assert sonra["standart_fiyat"] == pytest.approx(ONCE)


# --- Kalem tabloları --------------------------------------------------------------

def test_kalem_tablosu():
    t = kalem_tablosu(ornek_bedel(), alarmli_asamalar=["Toz boya"]).set_index("kalem")

    assert t.index.tolist() == ["Yapısal fire", "Toz boya", "Eloksal", "Pres", "Paketleme", "Kesme"]
    assert t["pay"].sum() == pytest.approx(1)
    # TL'ye göre sıralı Pareto: değişken kayıp azalan, kümülatif pay 1'e çıkar.
    assert t["degisken_tl"].is_monotonic_decreasing
    assert t["kumulatif_pay"].tolist() == pytest.approx(t["pay"].cumsum().tolist())
    assert t["kumulatif_pay"].iloc[-1] == pytest.approx(1)
    assert t.loc["Toz boya", "kumulatif_pay"] == pytest.approx((5969.5875 + 691.8575) / 7190.8985)
    assert t.loc["Toz boya", "tl_kg"] == pytest.approx(691.8575 / 17)          # 40,70
    assert t.loc["Toz boya", ["elektrik_kwh", "dogalgaz_kwh"]].tolist() == pytest.approx([6.63, 6.375])
    assert t.loc["Yapısal fire", "co2_kg"] == pytest.approx(67.5 * 0.478 + 43.875 * 0.202)
    assert t["alarm"].tolist() == [False, True, False, False, False, False]


def test_ozet_tablosu_diger_satiri():
    t = kalem_tablosu(ornek_bedel())

    # 5 kusur kalemi: ilk 4 + "Diğer (1 kalem)" yerine kalemin kendisi.
    assert len(ozet_tablosu(t)) == 6
    ozet = ozet_tablosu(t, kusur_sayisi=2)
    assert ozet["kalem"].tolist() == ["Yapısal fire", "Toz boya", "Eloksal", "Diğer (3 kalem)"]
    assert ozet["degisken_tl"].iloc[-1] == pytest.approx(159.189 + 122.0125 + 79.7145)
    assert ozet["degisken_tl"].sum() == pytest.approx(7190.8985)
    assert ozet["pay"].sum() == pytest.approx(1)


def test_fazla_firenin_bedeli_degisken_tl_kg_ile():
    t = kalem_tablosu(ornek_bedel())

    assert fazla_fire_bedeli(10, "Toz boya", t) == pytest.approx(10 * 691.8575 / 17)
    assert fazla_fire_bedeli(-2, "Toz boya", t) == pytest.approx(-2 * 691.8575 / 17)
    # Bu vardiyada kusur kaydı olmayan aşama: TL/kg bilinmiyor.
    assert fazla_fire_bedeli(10, "Kürleme", t) is None


# --- Kutular ----------------------------------------------------------------------

def kutu_bedeli(kutuk, degisken, enerji_tl, kapasite, co2, cbam, saglam):
    return {"maliyet": {"degisken_kayip_tl": degisken, "elektrik_tl": enerji_tl, "dogalgaz_tl": 0,
                        "kapasite_kaybi_tl": kapasite},
            "enerji": {"kutuk_kg": kutuk, "bosa_co2_kg": co2, "cbam_tahmini_kg_kg": cbam,
                       "saglam_kg": saglam}}


def test_kutular_hacimden_bagimsiz_karsilastirir():
    onceki = [kutu_bedeli(1000, 5000, 500, 50000, 200, 2.0, 800),
              kutu_bedeli(3000, 15000, 1500, 70000, 600, 3.0, 2400)]
    # Hacim iki katı (kütük 4000 / ort. 2000), kütük kg başına değerler aynı.
    bu = kutu_bedeli(4000, 20000, 2200, 66000, 800, 2.75, 3200)

    k = {x["etiket"]: x for x in bedel_kutularini_hazirla(bu, onceki)}

    degisken = k["Değişken kayıp"]
    assert degisken["deger"] == 20000                          # büyük sayı: toplam TL
    assert degisken["ortalama"] == pytest.approx(5)            # 20000 TL ÷ 4000 kg
    assert degisken["yon"] == "≈" and degisken["ok_rengi"] == "yardimci"
    assert degisken["karsilastirma"] and degisken["birim"] == "TL/kg"
    enerji = k["Boşa giden enerji"]                            # 0,55 / 0,50 → %+10
    assert enerji["fark"] == pytest.approx(0.10)
    assert (enerji["yon"], enerji["ok_rengi"]) == ("▲", "kritik")
    # Kapasite kaybı doğrudan TL: ort. 60000 → %+10
    kapasite = k["Kapasite kaybı"]
    assert kapasite["fark"] == pytest.approx(0.10) and not kapasite["karsilastirma"]
    assert kapasite["not"] == "teorik üst sınır"
    assert k["Boşa giden CO2"]["yon"] == "≈"
    # CBAM sağlam ürünle ağırlıklı: (2 × 800 + 3 × 2400) / 3200 = 2,75
    assert k["CBAM gömülü emisyon"]["ortalama"] == pytest.approx(2.75)
    assert k["CBAM gömülü emisyon"]["yon"] == "≈"


def test_kutular_onceki_vardiya_yoksa_karsilastirma_yok():
    bu = kutu_bedeli(4000, 20000, 2200, 66000, 800, 2.75, 3200)
    for kutu in bedel_kutularini_hazirla(bu, []):
        assert kutu["ortalama"] is None and kutu["yon"] is None


# --- Enerji sapması -----------------------------------------------------------------

def test_sapma_zamdan_once_yalnizca_miktar():
    s = enerji_sapmasi(sapma_bedeli(1500, 85.515, 54.905, ONCE), ONCEKI)

    assert s["gercek_tl"] == pytest.approx(435.3985)
    assert s["standart_tl"] == pytest.approx(82.5 * 4 + 52.5 * 1.7)       # 419,25
    assert s["fiyat_sapmasi"] == pytest.approx(0)
    assert s["miktar_sapmasi"] == pytest.approx(3.015 * 4 + 2.405 * 1.7)  # 16,1485
    assert s["tasiyicilar"]["elektrik"]["miktar_degisimi"] == pytest.approx(85.515 / 82.5 - 1)


def test_sapma_zamdan_sonra_fiyat_ve_miktar():
    s = enerji_sapmasi(sapma_bedeli(1500, 85.515, 54.905, SONRA), ONCEKI)

    assert s["tasiyicilar"]["elektrik"]["fiyat_sapmasi"] == pytest.approx(85.515 * 0.232)   # 19,84
    assert s["tasiyicilar"]["dogalgaz"]["fiyat_sapmasi"] == pytest.approx(54.905 * 0.316)   # 17,35
    assert s["fiyat_sapmasi"] == pytest.approx(37.1895, abs=1e-4)
    assert s["miktar_sapmasi"] == pytest.approx(16.1485)
    assert s["sapma"] == pytest.approx(s["fiyat_sapmasi"] + s["miktar_sapmasi"])
    assert s["tasiyicilar"]["dogalgaz"]["fiyat_degisimi"] == pytest.approx(2.016 / 1.70 - 1)


def test_sapma_hacimden_bagimsiz():
    # Kütük iki katı, kWh iki katı: miktar sapması yok (esnek bütçe).
    s = enerji_sapmasi(sapma_bedeli(3000, 165, 105, ONCE), ONCEKI)
    assert s["sapma"] == pytest.approx(0)
    assert s["miktar_sapmasi"] == pytest.approx(0)


def test_sapma_onceki_vardiya_yoksa_none():
    assert enerji_sapmasi(sapma_bedeli(1500, 85.515, 54.905, ONCE), []) is None


def test_butun_donemde_sapma_ayrismasi_tutarli():
    vardiyalar, pres, fire = butun_donemi_uret()
    kodlar = vardiyalar.sort_values(["tarih", "vardiya_tipi"])["vardiya_kodu"].tolist()
    bedeller = vardiya_bedelleri(kodlar, vardiyalar, pres, fire, KUSUR_SEBEPLERI, ROTA_ASAMALARI,
                                 PARAMETRELER)

    for i in range(1, len(kodlar)):
        bu = bedeller[kodlar[i]]
        onceki = [bedeller[k] for k in kodlar[max(0, i - 30):i]]
        s = enerji_sapmasi(bu, onceki)
        assert s["fiyat_sapmasi"] + s["miktar_sapmasi"] == pytest.approx(s["sapma"])
        assert s["gercek_tl"] == pytest.approx(bu["maliyet"]["elektrik_tl"] + bu["maliyet"]["dogalgaz_tl"])
        # Zamdan önce fiyat sapması yok, sonra pozitif.
        if str(vardiyalar.set_index("vardiya_kodu").loc[kodlar[i], "tarih"]) < "2026-04-04":
            assert s["fiyat_sapmasi"] == pytest.approx(0)
        else:
            assert s["fiyat_sapmasi"] > 0


# --- Raporda gösterilen parametreler (4. sayfa) --------------------------------------------

def test_rapor_parametreleri_vardiya_tarihine_gore():
    once = {s["ad"]: s for s in rapor_parametreleri(PARAMETRELER, date(2026, 3, 11))}
    sonra = {s["ad"]: s for s in rapor_parametreleri(PARAMETRELER, date(2026, 4, 7))}

    # 11 Mart: fiyat yıllık standart fiyatla aynı, tek satır.
    assert once["Elektrik fiyatı (= yıllık standart)"]["deger"] == 4.0
    assert once["Doğalgaz fiyatı (= yıllık standart)"]["deger"] == 1.7
    assert "Elektrik fiyatı" not in once
    # 7 Nisan (4 Nisan zammından sonra): güncel fiyat ve yıllık standart ayrı satırlarda.
    assert sonra["Elektrik fiyatı"]["deger"] == 4.232
    assert sonra["Elektrik fiyatı"]["baslangic"] == date(2026, 4, 4)
    assert sonra["Elektrik fiyatı – yıllık standart"]["deger"] == 4.0
    assert sonra["Elektrik fiyatı – yıllık standart"]["baslangic"] == date(2026, 1, 1)
    assert sonra["Doğalgaz fiyatı"]["deger"] == 2.016
    # Değer ve birim parametre tablosundan (migration'lardan okunur, elle yazılmaz).
    assert sonra["Elektrik emisyon faktörü"]["deger"] == 0.478
    assert sonra["Elektrik emisyon faktörü"]["birim"] == "kg CO2-eşd./kWh"
    assert sonra["CBAM kütük doğrudan emisyonu"]["deger"] == 1.7
    # Oran yüzde olarak gösterilir (şablonda "%2,0"), birim sütunu "–".
    assert sonra["Ergitme kaybı oranı"]["deger"] == 0.02
    assert sonra["Ergitme kaybı oranı"]["yuzde"] is True
    assert sonra["Ergitme kaybı oranı"]["birim"] == "–"
    assert sonra["Kütük fiyatı"]["yuzde"] is False
    assert len(once) == 9 and len(sonra) == 11
