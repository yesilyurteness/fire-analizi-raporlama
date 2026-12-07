"""analiz.kutle_akisi modülünün testleri. Veritabanı gerektirmez."""

import pandas as pd
import pytest

from analiz.kutle_akisi import kutle_akisini_hesapla
from analiz.oranlar import vardiya_oranlarini_hesapla
from testler.test_veri_uretici import KUSUR_SEBEPLERI, ROTA_ASAMALARI, butun_donemi_uret

# Planda elle hesaplanan örnek: iki rota (004'teki sırayla), beş kusur kaydı.
ORNEK_ROTALAR = pd.DataFrame(
    [("Toz boya", 1, "Pres"), ("Toz boya", 2, "Kesme"), ("Toz boya", 3, "Termik fırın"),
     ("Toz boya", 4, "Kimyasal ön işlem"), ("Toz boya", 5, "Toz boya"), ("Toz boya", 6, "Kürleme"),
     ("Toz boya", 7, "Paketleme"),
     ("Eloksal", 1, "Pres"), ("Eloksal", 2, "Kesme"), ("Eloksal", 3, "Termik fırın"),
     ("Eloksal", 4, "Eloksal"), ("Eloksal", 5, "Paketleme")],
    columns=["rota", "sira", "asama"],
)
ORNEK_SEBEPLER = pd.DataFrame({
    "sebep_id": [1, 2, 3, 4, 5],
    "asama": ["Pres", "Kesme", "Toz boya", "Eloksal", "Paketleme"],
})


def ornek():
    pres = pd.DataFrame({
        "vardiya_kodu": ["V1", "V1"],
        "rota": ["Toz boya", "Eloksal"],
        "kutuk_giris_kg": [1000.0, 500.0],
        "pres_cikis_kg": [850.0, 425.0],
        "yapisal_fire_kg": [150.0, 75.0],
    })
    fire = pd.DataFrame({"vardiya_kodu": "V1", "sebep_id": [1, 2, 3, 4, 5],
                         "kusurlu_kg": [6.0, 3.0, 17.0, 5.0, 3.0]})
    return pres, fire


def test_elle_hesaplanan_ornek():
    pres, fire = ornek()

    akis = kutle_akisini_hesapla(pres, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR).set_index(["rota", "asama"])

    # Ortak aşamalardaki kusur pres çıkışları oranında (850 : 425 = ⅔ : ⅓) dağıtılır.
    toz = akis.loc["Toz boya"]
    assert toz["giren_kg"].tolist() == pytest.approx([1000, 846, 844, 844, 844, 827, 827])
    assert toz["yapisal_fire_kg"].tolist() == pytest.approx([150, 0, 0, 0, 0, 0, 0])
    assert toz["kusurlu_kg"].tolist() == pytest.approx([4, 2, 0, 0, 17, 0, 2])
    assert toz["cikan_kg"].tolist() == pytest.approx([846, 844, 844, 844, 827, 827, 825])

    elo = akis.loc["Eloksal"]
    assert elo["giren_kg"].tolist() == pytest.approx([500, 423, 422, 422, 417])
    assert elo["kusurlu_kg"].tolist() == pytest.approx([2, 1, 0, 5, 1])
    assert elo["cikan_kg"].tolist() == pytest.approx([423, 422, 422, 417, 416])


def test_ayni_rotadaki_presler_toplanir():
    pres, fire = ornek()
    # Toz boya çalışmasını iki prese böl: sonuç değişmemeli.
    bolunmus = pd.concat([pres.iloc[[0]] .assign(kutuk_giris_kg=600.0, pres_cikis_kg=510.0, yapisal_fire_kg=90.0),
                          pres.iloc[[0]] .assign(kutuk_giris_kg=400.0, pres_cikis_kg=340.0, yapisal_fire_kg=60.0),
                          pres.iloc[[1]]], ignore_index=True)

    tek = kutle_akisini_hesapla(pres, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR)
    iki = kutle_akisini_hesapla(bolunmus, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR)

    pd.testing.assert_frame_equal(tek, iki)


def test_calismayan_asamaya_yazilmis_kusur_hata_verir():
    pres, fire = ornek()
    pres = pres.iloc[[0]]   # yalnızca Toz boya rotası: Eloksal kaydı (sebep 4) dağıtılamaz

    with pytest.raises(ValueError, match="Aşaması o vardiyada çalışmayan"):
        kutle_akisini_hesapla(pres, fire, ORNEK_SEBEPLER, ORNEK_ROTALAR)


def test_pres_ile_baslamayan_rota_hata_verir():
    pres, fire = ornek()
    rotalar = ORNEK_ROTALAR[ORNEK_ROTALAR["asama"] != "Pres"]

    with pytest.raises(ValueError, match="Pres ile başlamayan"):
        kutle_akisini_hesapla(pres, fire, ORNEK_SEBEPLER, rotalar)


def test_butun_donemde_kutle_dengesi():
    # Üreticinin bütün dönemi (258 vardiya), gerçek rotalar ve sebeplerle.
    _, pres, fire = butun_donemi_uret()

    akis = kutle_akisini_hesapla(pres, fire, KUSUR_SEBEPLERI, ROTA_ASAMALARI)

    son_asama = akis.groupby(["vardiya_kodu", "rota"])["sira"].transform("max") == akis["sira"]
    vardiya = pd.DataFrame({
        "saglam": akis[son_asama].groupby("vardiya_kodu")["cikan_kg"].sum(),
        "yapisal": akis.groupby("vardiya_kodu")["yapisal_fire_kg"].sum(),
        "kusurlu": akis.groupby("vardiya_kodu")["kusurlu_kg"].sum(),
    })
    oranlar = vardiya_oranlarini_hesapla(pres, fire)

    assert len(vardiya) == 258
    # kütük = sağlam + yapısal + kusurlu, her vardiyada
    toplam = vardiya["saglam"] + vardiya["yapisal"] + vardiya["kusurlu"]
    assert toplam.to_numpy() == pytest.approx(oranlar.loc[vardiya.index, "kutuk_giris_kg"].to_numpy())
    # Sağlam ürün, v1'den beri kullanılan hesapla (pres çıkışı − kusurlu) aynı.
    assert vardiya["saglam"].to_numpy() == pytest.approx(oranlar.loc[vardiya.index, "saglam_urun_kg"].to_numpy())
    assert (akis["cikan_kg"] >= 0).all()
