"""Veri üretecinin rota ve kusur üretimi testleri. Veritabanı gerekmez.

Referans veriler elle kopyalanmaz, migration/SQL dosyalarından okunur: dosya
değişirse testler de onunla birlikte değişir.
"""

import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from veri_uretici.uret import (
    ASAMA_ORANLARI, CARPAN, KABARCIK_KATSAYISI, ROTA_PAYLARI, ROTA_TOHUMU, TOHUM,
    asama_oranlarini_hesapla, fire_kayitlarini_uret, maruz_kalan_miktari_hesapla,
    pres_calismalarini_uret, rotalari_ata, vardiyalari_uret,
)

VERITABANI = Path(__file__).parent.parent / "veritabani"


def rota_asamalari_oku() -> pd.DataFrame:
    """004_rota_asamalari.sql'deki ('rota', sira, 'asama') satırlarını okur."""
    metin = (VERITABANI / "migrasyonlar" / "004_rota_asamalari.sql").read_text(encoding="utf-8")
    satirlar = re.findall(r"\('([^']+)', (\d+), '([^']+)'\)", metin)
    return pd.DataFrame([(r, int(s), a) for r, s, a in satirlar], columns=["rota", "sira", "asama"])


def kusur_sebeplerini_oku() -> pd.DataFrame:
    """02_referans_veriler.sql'deki sebepleri, veritabanının vereceği sebep_id'lerle okur."""
    metin = (VERITABANI / "02_referans_veriler.sql").read_text(encoding="utf-8")
    satirlar = re.findall(r"\('([^']+)', '([^']+)'\)", metin)
    return pd.DataFrame(
        [(i, asama, ad) for i, (asama, ad) in enumerate(satirlar, start=1)],
        columns=["sebep_id", "asama", "sebep_adi"],
    )


ROTA_ASAMALARI = rota_asamalari_oku()
KUSUR_SEBEPLERI = kusur_sebeplerini_oku()


def butun_donemi_uret():
    """Gerçek takvim ve referans verilerle bütün dönemi üretir (uret.py'nin __main__'i gibi)."""
    rng = np.random.default_rng(TOHUM)
    vardiyalar = vardiyalari_uret()
    pres = rotalari_ata(pres_calismalarini_uret(vardiyalar, rng), np.random.default_rng(ROTA_TOHUMU))
    fire = fire_kayitlarini_uret(vardiyalar, pres, KUSUR_SEBEPLERI, ROTA_ASAMALARI, rng)
    return vardiyalar, pres, fire


def test_referans_dosyalari_okundu():
    assert len(ROTA_ASAMALARI) == 25
    assert len(KUSUR_SEBEPLERI) == 23


# Rota ataması ------------------------------------------------------------------

def test_rota_paylari_hedefe_yakin():
    pres = pd.DataFrame({"pres_cikis_kg": np.ones(10_000)})
    paylar = rotalari_ata(pres, np.random.default_rng(0))["rota"].value_counts(normalize=True)
    assert set(paylar.index) == set(ROTA_PAYLARI)
    for rota, hedef in ROTA_PAYLARI.items():
        assert paylar[rota] == pytest.approx(hedef, abs=0.02)


def test_rota_atamasi_diger_kolonlara_dokunmaz():
    vardiyalar = vardiyalari_uret()
    pres = pres_calismalarini_uret(vardiyalar, np.random.default_rng(TOHUM))
    kopya = pres.copy()
    rotali = rotalari_ata(pres, np.random.default_rng(ROTA_TOHUMU))
    pd.testing.assert_frame_equal(pres, kopya)                        # girdi değişmedi
    pd.testing.assert_frame_equal(rotali.drop(columns="rota"), pres)  # diğer kolonlar aynı


# Ölçeklenmiş oranlar ------------------------------------------------------------

def test_olceklenmis_oranlar():
    oranlar = asama_oranlarini_hesapla(ROTA_ASAMALARI)
    assert oranlar["Toz boya"] == pytest.approx(0.020 / 0.7)
    assert oranlar["Kimyasal ön işlem"] == pytest.approx(0.002 / 0.7)
    assert oranlar["Kürleme"] == pytest.approx(0.002 / 0.7)
    assert oranlar["Eloksal"] == pytest.approx(0.006 / 0.2)
    assert oranlar["Ahşap desen"] == pytest.approx(0.001 / 0.1)
    assert oranlar["Polisaj"] == pytest.approx(0.001 / 0.1)
    for ortak in ["Pres", "Kesme", "Termik fırın", "Paketleme"]:
        assert oranlar[ortak] == pytest.approx(ASAMA_ORANLARI[ortak])


def test_olcekleme_toplam_katkiyi_korur():
    # Σ (aşama oranı × aşamadan geçen pay) = v1'deki toplam %5
    oranlar = asama_oranlarini_hesapla(ROTA_ASAMALARI)
    paylar = (ROTA_ASAMALARI.assign(pay=ROTA_ASAMALARI["rota"].map(ROTA_PAYLARI))
              .groupby("asama")["pay"].sum())
    toplam = sum(oranlar[asama] * paylar[asama] for asama in oranlar)
    assert toplam == pytest.approx(sum(ASAMA_ORANLARI.values()))
    assert toplam == pytest.approx(0.05)


def test_paylar_kayan_nokta_toleransiyla_kabul_edilir():
    # Toplam 1'den kayan nokta hatası kadar sapsa da kabul edilmeli. (Python 3.12+ sum()
    # telafili toplama yaptığı için ondalıklı payların toplamı çoğu zaman tam 1 çıkar;
    # bu yüzden sapma burada bilerek veriliyor.)
    paylar = {"Toz boya": 0.6 + 1e-12, "Ahşap desen": 0.1, "Eloksal": 0.2, "Polisaj": 0.1}
    assert sum(paylar.values()) != 1.0
    asama_oranlarini_hesapla(ROTA_ASAMALARI, paylar)


def test_paylarin_toplami_1_degilse_hata():
    paylar = {"Toz boya": 0.6, "Ahşap desen": 0.1, "Eloksal": 0.2, "Polisaj": 0.2}
    with pytest.raises(ValueError, match="toplamı 1"):
        asama_oranlarini_hesapla(ROTA_ASAMALARI, paylar)


def test_bilinmeyen_rota_hata():
    paylar = {"Toz boya": 0.7, "Eloksal": 0.2, "Fırça": 0.1}
    with pytest.raises(ValueError, match="aynı olmalı"):
        asama_oranlarini_hesapla(ROTA_ASAMALARI, paylar)


# Maruz kalan miktar ---------------------------------------------------------------

def test_maruz_kalan_miktar_elle_hesap():
    pres = pd.DataFrame({
        "vardiya_kodu": ["V1", "V1"],
        "rota": ["Toz boya", "Eloksal"],
        "pres_cikis_kg": [1000.0, 500.0],
    })
    maruz = maruz_kalan_miktari_hesapla(pres, ROTA_ASAMALARI)
    assert maruz[("V1", "Pres")] == 1500.0          # bütün rotalarda var
    assert maruz[("V1", "Paketleme")] == 1500.0
    assert maruz[("V1", "Toz boya")] == 1000.0
    assert maruz[("V1", "Eloksal")] == 500.0
    assert ("V1", "Polisaj") not in maruz.index     # bu vardiyada polisaj rotası yok


# Kusur üretimi --------------------------------------------------------------------

def iki_vardiyalik_veri():
    """V1'de toz boya ve eloksal, V2'de yalnızca toz boya rotası çalışır (Şubat)."""
    vardiyalar = pd.DataFrame({
        "vardiya_kodu": ["V1", "V2"],
        "tarih": pd.to_datetime(["2026-02-02", "2026-02-02"]).date,
    })
    pres = pd.DataFrame({
        "vardiya_kodu": ["V1", "V1", "V2", "V2"],
        "rota": ["Toz boya", "Eloksal", "Toz boya", "Toz boya"],
        "pres_cikis_kg": [8000.0, 6000.0, 8000.0, 6000.0],
    })
    return vardiyalar, pres


def test_eloksal_kusuru_yalnizca_eloksal_rotasi_olan_vardiyada():
    vardiyalar, pres = iki_vardiyalik_veri()
    fire = fire_kayitlarini_uret(vardiyalar, pres, KUSUR_SEBEPLERI, ROTA_ASAMALARI,
                                 np.random.default_rng(0))
    asamalar = fire.merge(KUSUR_SEBEPLERI, on="sebep_id")
    v1 = set(asamalar.loc[asamalar["vardiya_kodu"] == "V1", "asama"])
    v2 = set(asamalar.loc[asamalar["vardiya_kodu"] == "V2", "asama"])
    assert "Eloksal" in v1
    assert "Eloksal" not in v2
    assert "Polisaj" not in v1 | v2 and "Ahşap desen" not in v1 | v2
    assert "Pres" in v1 and "Pres" in v2


def test_carpan_kayit_yazilmasa_da_cekilir():
    # Aynı tohumla, rotası farklı iki veri: Pres sebepleri (bütün rotalarda, maruz
    # kalan miktar aynı) birebir aynı çıkmalı. Kayıt yazılmayan sebepler için çarpan
    # çekilmeseydi, sonraki çarpanlar kayar ve V2'nin Pres değerleri farklı olurdu.
    vardiyalar, pres = iki_vardiyalik_veri()
    hepsi_eloksal = pres.assign(rota="Eloksal")
    pres_id = KUSUR_SEBEPLERI.loc[KUSUR_SEBEPLERI["asama"] == "Pres", "sebep_id"]

    def pres_kayitlari(pres_tablosu):
        fire = fire_kayitlarini_uret(vardiyalar, pres_tablosu, KUSUR_SEBEPLERI, ROTA_ASAMALARI,
                                     np.random.default_rng(7))
        return fire[fire["sebep_id"].isin(pres_id)].reset_index(drop=True)

    pd.testing.assert_frame_equal(pres_kayitlari(pres), pres_kayitlari(hepsi_eloksal))


def test_kusurlu_kg_formul_sinirlari_ve_mart_kabarcik():
    vardiyalar, pres, fire = butun_donemi_uret()
    maruz = maruz_kalan_miktari_hesapla(pres, ROTA_ASAMALARI).rename("maruz_kg").reset_index()
    oranlar = asama_oranlarini_hesapla(ROTA_ASAMALARI)
    sebep_sayilari = KUSUR_SEBEPLERI.groupby("asama").size()

    tablo = (fire.merge(KUSUR_SEBEPLERI, on="sebep_id")
             .merge(vardiyalar[["vardiya_kodu", "tarih"]], on="vardiya_kodu")
             .merge(maruz, on=["vardiya_kodu", "asama"], how="left"))
    assert tablo["maruz_kg"].notna().all()   # maruz kalan miktarı olmayan kayıt yok

    sebep_orani = tablo["asama"].map(oranlar) / tablo["asama"].map(sebep_sayilari)
    mart_kabarcik = (pd.to_datetime(tablo["tarih"]).dt.month == 3) & (tablo["sebep_adi"] == "kabarcık")
    katsayi = np.where(mart_kabarcik, KABARCIK_KATSAYISI, 1.0)
    beklenen = tablo["maruz_kg"] * sebep_orani * katsayi
    # 0,05: kusurlu_kg 1 ondalığa yuvarlanıyor.
    assert (tablo["kusurlu_kg"] >= beklenen * CARPAN[0] - 0.05).all()
    assert (tablo["kusurlu_kg"] <= beklenen * CARPAN[1] + 0.05).all()
    assert mart_kabarcik.sum() > 0           # Mart kabarcık kayıtları gerçekten var


def test_butun_donemde_toplam_kusur_orani_yuzde_5_civarinda():
    _, pres, fire = butun_donemi_uret()
    oran = fire["kusurlu_kg"].sum() / pres["pres_cikis_kg"].sum()
    # Beklenen ~%5,05 (Mart kabarcık artışı ~0,05 puan ekler); rota payı dalgalanması
    # için ±0,3 puan tolerans.
    assert oran == pytest.approx(0.05, abs=0.003)
    assert not math.isnan(oran)
