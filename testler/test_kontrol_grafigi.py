"""analiz.kontrol_grafigi modülünün testleri. Veritabanı gerektirmez.

Testlerde n = 100 seçildi; p̄ = 0,5 olduğunda σ = √(0,25 / 100) = 0,05 olur
ve hesaplar elle kolayca doğrulanır.
"""

from datetime import date

import pandas as pd
import pytest

from analiz.kontrol_grafigi import laney_p_hesapla, sebep_bazinda_laney_p


def ardisik_vardiyalar(gun_sayisi):
    """1 Ocak'tan başlayarak her gün için gündüz ve gece vardiyası oluşturur."""
    satirlar = []
    for gun in range(1, gun_sayisi + 1):
        for tip in ["gunduz", "gece"]:
            satirlar.append((f"202601{gun:02d}-{tip}", date(2026, 1, gun), tip))
    return pd.DataFrame(satirlar, columns=["vardiya_kodu", "tarih", "vardiya_tipi"])


def veri_tablosu(vardiyalar, kusurlu_listesi, n=100):
    """Zaman sırasındaki vardiyalara sırayla kusurlu kg değerlerini atar."""
    return pd.DataFrame({
        "vardiya_kodu": vardiyalar["vardiya_kodu"][: len(kusurlu_listesi)],
        "kusurlu_kg": kusurlu_listesi,
        "payda_kg": n,
    })


def test_zaman_sirasi_ve_sinirlar():
    vardiyalar = ardisik_vardiyalar(2)
    # Zaman sırası: 50, 55, 45, 50 → p = 0,50 0,55 0,45 0,50 → z = 0, +1, −1, 0
    veri = veri_tablosu(vardiyalar, [50, 55, 45, 50])
    # Girdiyi bilerek alfabetik sıraya diz (gece, gündüzden önce gelir).
    veri = veri.sort_values("vardiya_kodu")

    sonuc = laney_p_hesapla(veri, vardiyalar)

    assert list(sonuc["vardiya_kodu"]) == [
        "20260101-gunduz", "20260101-gece", "20260102-gunduz", "20260102-gece",
    ]
    # MR = 1, 2, 1 → ortalama 4/3 → σ_z = (4/3) / 1,128 = 1,18203
    sigma_z = (4 / 3) / 1.128
    assert sonuc["merkez_cizgi"].iloc[0] == pytest.approx(0.5)
    assert sonuc["ust_sinir"].iloc[0] == pytest.approx(0.5 + 3 * 0.05 * sigma_z)   # 0,677305
    assert sonuc["alt_sinir"].iloc[0] == pytest.approx(0.5 - 3 * 0.05 * sigma_z)   # 0,322695
    assert not sonuc["sinir_disi"].any()


def test_sinir_disi_tespiti():
    vardiyalar = ardisik_vardiyalar(4)
    # p̄ = 350 / 700 = 0,5 → z = −4, 0, 0, 0, 0, 0, +4 → MR ortalaması 8/6 = 4/3
    veri = veri_tablosu(vardiyalar, [30, 50, 50, 50, 50, 50, 70])

    sonuc = laney_p_hesapla(veri, vardiyalar)

    # Sınırlar yine 0,322695 ve 0,677305: yalnızca 0,30 ve 0,70 dışarıda.
    assert list(sonuc["sinir_disi"]) == [True, False, False, False, False, False, True]


def test_alt_sinir_sifirin_altina_inmez():
    vardiyalar = ardisik_vardiyalar(2)
    # p = 0,01 0,03 0,01 0,03 → p̄ = 0,02 → σ = √(0,02 · 0,98 / 100) = 0,014
    # z = ∓0,714 → MR = 1,4286 → σ_z = 1,2665
    veri = veri_tablosu(vardiyalar, [1, 3, 1, 3])

    sonuc = laney_p_hesapla(veri, vardiyalar)

    sigma_z = (0.02 / 0.014) / 1.128
    # Hesaplanan alt sınır 0,02 − 3 · 0,014 · 1,2665 ≈ −0,033 → 0'a çekilir.
    assert (sonuc["alt_sinir"] == 0).all()
    assert sonuc["ust_sinir"].iloc[0] == pytest.approx(0.02 + 3 * 0.014 * sigma_z)


def sebep_testi_verisi():
    """7 vardiya, iki sebep içeren küçük bir veri seti hazırlar.

    Sebep 1 "A" aşamasında, sebep 2 "B" aşamasında; iki aşamaya da her vardiyada 100 kg girer.
    """
    vardiyalar = ardisik_vardiyalar(4)
    kodlar = list(vardiyalar["vardiya_kodu"][:7])
    asamaya_giren = pd.DataFrame({
        "vardiya_kodu": kodlar * 2,
        "asama": ["A"] * 7 + ["B"] * 7,
        "asamaya_giren_kg": 100.0,
    })
    sebepler = pd.DataFrame({"sebep_id": [1, 2], "asama": ["A", "B"]})
    fire = pd.DataFrame({
        "vardiya_kodu": kodlar * 2,
        "sebep_id": [1] * 7 + [2] * 7,
        "kusurlu_kg": [30, 50, 50, 50, 50, 50, 70]     # sebep 1
                    + [50, 55, 45, 50, 50, 55, 45],    # sebep 2
    })
    return fire, asamaya_giren, sebepler, vardiyalar


def test_sebep_bazinda_her_sebep_ayri_hesaplanir():
    fire, asamaya_giren, sebepler, vardiyalar = sebep_testi_verisi()

    sonuc = sebep_bazinda_laney_p(fire, asamaya_giren, sebepler, vardiyalar)

    assert len(sonuc) == 7 * 2
    sebep1 = sonuc[sonuc["sebep_id"] == 1]
    sebep2 = sonuc[sonuc["sebep_id"] == 2]
    # Sebep 1: test_sinir_disi_tespiti ile aynı sayılar → ilk ve son vardiya dışarıda.
    assert list(sebep1["sinir_disi"]) == [True, False, False, False, False, False, True]
    # Sebep 2: z = 0, 1, −1, 0, 0, 1, −1 → MR ortalaması 7/6 → sınırlar 0,5 ± 0,155
    sigma_z = (7 / 6) / 1.128
    assert sebep2["ust_sinir"].iloc[0] == pytest.approx(0.5 + 3 * 0.05 * sigma_z)
    assert not sebep2["sinir_disi"].any()


def test_kaydi_olmayan_vardiya_sifir_sayilir():
    fire, asamaya_giren, sebepler, vardiyalar = sebep_testi_verisi()
    # Sebep 2'nin 20260102-gece vardiyasındaki kaydını sil (aşama B o vardiyada çalıştı).
    eksik = fire[~((fire["sebep_id"] == 2) & (fire["vardiya_kodu"] == "20260102-gece"))]

    sonuc = sebep_bazinda_laney_p(eksik, asamaya_giren, sebepler, vardiyalar)

    sebep2 = sonuc[sonuc["sebep_id"] == 2].set_index("vardiya_kodu")
    assert len(sebep2) == 7   # vardiya sonuçtan düşmedi
    assert sebep2.loc["20260102-gece", "kusur_fire_orani"] == 0


def test_asamanin_calismadigi_vardiya_grafige_girmez():
    fire, asamaya_giren, sebepler, vardiyalar = sebep_testi_verisi()
    # 20260102-gece vardiyasında B aşamasından profil geçmedi. Fire kaydı yine de
    # dursa bile (tutarsız veri) o vardiya sebep 2'nin grafiğine girmemeli.
    calismadi = (asamaya_giren["asama"] == "B") & (asamaya_giren["vardiya_kodu"] == "20260102-gece")

    sonuc = sebep_bazinda_laney_p(fire, asamaya_giren[~calismadi], sebepler, vardiyalar)

    sebep1 = sonuc[sonuc["sebep_id"] == 1]
    sebep2 = sonuc[sonuc["sebep_id"] == 2]
    assert len(sebep1) == 7                                  # A her vardiyada çalıştı
    assert len(sebep2) == 6                                  # 0 sayılmadı, hiç girmedi
    assert "20260102-gece" not in set(sebep2["vardiya_kodu"])
    # Kalan 6 vardiya: 50, 55, 45, 50, 55, 45 → p̄ = 300 / 600 = 0,5 (0 sayılsaydı 0,43 olurdu)
    assert sebep2["merkez_cizgi"].iloc[0] == pytest.approx(0.5)


def test_her_sebebin_paydasi_kendi_asamasina_giren_kg():
    fire, asamaya_giren, sebepler, vardiyalar = sebep_testi_verisi()
    # B aşamasına her vardiyada 200 kg girsin; A 100 kg'da kalsın.
    asamaya_giren.loc[asamaya_giren["asama"] == "B", "asamaya_giren_kg"] = 200.0

    sonuc = sebep_bazinda_laney_p(fire, asamaya_giren, sebepler, vardiyalar)

    sebep1 = sonuc[sonuc["sebep_id"] == 1]
    sebep2 = sonuc[sonuc["sebep_id"] == 2]
    assert sebep1["kusur_fire_orani"].iloc[0] == pytest.approx(30 / 100)
    assert sebep2["kusur_fire_orani"].iloc[0] == pytest.approx(50 / 200)
    assert (sebep2["payda_kg"] == 200).all()
