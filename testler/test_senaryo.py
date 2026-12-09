"""analiz.senaryo modülünün testleri. Veritabanı gerektirmez.

El örneği: 7b/8a'daki V1 vardiyası (3 Nisan parametreleri: elektrik 4,00, doğalgaz 1,70 TL/kWh).
Kütük 1500 kg, yapısal fire 225 kg, kusur 34 kg (Toz boya 17), sağlam 1241 kg. Değişken kayıp
7190,8985 TL (yapısal 5969,5875, Toz boya 691,8575); kapasite kaybı 300000 × 259/1500 = 51800 TL.
Taban tek vardiya, yıllık vardiya sayısı 500: yıllık = vardiya değeri × 500.
"""

from datetime import date

import pandas as pd
import pytest

from analiz.bedel_verisi import vardiya_bedelleri
from analiz.senaryo import (
    KAPASITE_ACIKLAMASI, GecersizIstek, degisiklikleri_dogrula, senaryo_hesapla, senaryo_secenekleri,
    taban_vardiyalarini_sec,
)
from testler.test_kutle_akisi import ORNEK_ROTALAR, ORNEK_SEBEPLER, ornek
from testler.test_parametreler import migrasyon_parametreleri
from testler.test_veri_uretici import KUSUR_SEBEPLERI, ROTA_ASAMALARI, butun_donemi_uret

PARAMETRELER = migrasyon_parametreleri()
SEBEPLER = ORNEK_SEBEPLER.assign(
    sebep_adi=["kalıp izi", "boy hatası", "kabarcık", "renk farkı", "ezik"])
VARDIYA = pd.DataFrame({"vardiya_kodu": ["V1"], "tarih": [date(2026, 4, 3)], "vardiya_tipi": ["gunduz"]})

DEGISKEN, YAPISAL_TL, TOZ_BOYA_TL = 7190.8985, 5969.5875, 691.8575
TEDARIK_KG_BASINA = 0.92 * 0.202 + 0.02 * 14.8      # geri ergitme doğalgazı + metal kaybı, kg CO2/kg
YAPISAL = {"tur": "yapisal", "azalma_orani": 0.10}
TOZ_BOYA = {"tur": "asama", "ad": "Toz boya", "azalma_orani": 0.20}


def senaryo(degisiklikler, sebepler=SEBEPLER, fire=None, **kwargs):
    pres, ornek_fire = ornek()
    return senaryo_hesapla(degisiklikler, VARDIYA, pres, ornek_fire if fire is None else fire,
                           sebepler, ORNEK_ROTALAR, PARAMETRELER, **kwargs)


# --- El örneği ----------------------------------------------------------------------

def test_yapisal_fire_yuzde_10():
    s = senaryo([YAPISAL], yatirim_tl=500_000)
    y = s["toplam"]["yillik"]

    assert s["taban"]["yillik_degisken_kayip_tl"] == pytest.approx(DEGISKEN * 500)
    assert s["taban"]["yillik_kapasite_kaybi_tl"] == pytest.approx(51800 * 500)
    assert y["fire_kg"] == pytest.approx(22.5 * 500)                          # 11.250 kg
    assert y["elektrik_kwh"] == pytest.approx(0.1 * 67.5 * 500)              # 3.375 kWh
    assert y["dogalgaz_kwh"] == pytest.approx(0.1 * 43.875 * 500)            # 2.193,75 kWh
    assert y["co2_tesis_ici_kg"] == pytest.approx(0.1 * (67.5 * 0.478 + 43.875 * 0.202) * 500)
    assert y["co2_tedarik_zinciri_kg"] == pytest.approx(11250 * TEDARIK_KG_BASINA)   # 5.420,7 kg
    assert y["net_malzeme_tl"] == pytest.approx(11250 * 25)                  # 281.250 TL
    assert y["elektrik_tl"] == pytest.approx(3375 * 4.00)
    assert y["dogalgaz_tl"] == pytest.approx(2193.75 * 1.70)
    assert y["malzeme_tl"] == pytest.approx(0)                               # Pres'te malzeme yok
    assert y["degisken_tasarruf_tl"] == pytest.approx(0.1 * YAPISAL_TL * 500)   # 298.479 TL
    assert y["degisken_kaybin_payi"] == pytest.approx(0.1 * YAPISAL_TL / DEGISKEN)   # %8,3

    assert s["toplam"]["randiman"] == pytest.approx({"once": 1241 / 1500, "sonra": 1241 / 1477.5})
    assert s["toplam"]["cbam_tahmini_kg_kg"]["degisim"] == pytest.approx(
        -(22.5 * 1.700 + 4.3875 * 0.202) / 1241)                             # −0,0315 kg/kg
    assert s["kapasite"]["yillik_kazanc_tl"] == pytest.approx(
        (51800 - 300000 * 236.5 / 1477.5) * 500)                             # ≈ 1,89 milyon TL
    assert s["yatirim"]["geri_odeme_suresi_ay"] == pytest.approx(500_000 / 298479.375 * 12)   # 20,1 ay
    assert s["yatirim"]["yillik_getiri_orani"] == pytest.approx(298479.375 / 500_000)       # %59,7


def test_toz_boya_kusuru_yuzde_20():
    s = senaryo([TOZ_BOYA], yatirim_tl=500_000)
    y = s["toplam"]["yillik"]

    assert y["fire_kg"] == pytest.approx(3.4 * 500)                          # 1.700 kg
    assert y["elektrik_kwh"] == pytest.approx(0.2 * 6.63 * 500)              # 663 kWh
    assert y["dogalgaz_kwh"] == pytest.approx(0.2 * 6.375 * 500)             # 637,5 kWh
    assert y["co2_tesis_ici_kg"] == pytest.approx(0.2 * (6.63 * 0.478 + 6.375 * 0.202) * 500)
    assert y["co2_tedarik_zinciri_kg"] == pytest.approx(1700 * TEDARIK_KG_BASINA)
    assert y["net_malzeme_tl"] == pytest.approx(1700 * 25)
    assert y["degisken_tasarruf_tl"] == pytest.approx(0.2 * TOZ_BOYA_TL * 500)    # 69.186 TL
    assert y["degisken_tasarruf_tl"] == pytest.approx(
        y["net_malzeme_tl"] + y["elektrik_tl"] + y["dogalgaz_tl"] + y["malzeme_tl"])
    assert y["degisken_kaybin_payi"] == pytest.approx(0.2 * TOZ_BOYA_TL / DEGISKEN)   # %1,9

    assert s["toplam"]["cbam_tahmini_kg_kg"]["degisim"] == pytest.approx(
        -(3.4 * 1.700 + 1.275 * 0.202) / 1241)                               # −0,0049 kg/kg
    assert s["kapasite"]["yillik_kazanc_tl"] == pytest.approx(
        (51800 - 300000 * 255.6 / 1496.6) * 500)                             # ≈ 282 bin TL
    assert s["yatirim"]["geri_odeme_suresi_ay"] == pytest.approx(500_000 / 69185.75 * 12)   # 86,7 ay


def test_birlesik_istek_degisken_toplanir_kapasite_birlikte():
    s = senaryo([YAPISAL, TOZ_BOYA])
    tekil = [senaryo([d])["toplam"]["yillik"] for d in (YAPISAL, TOZ_BOYA)]

    for k, v in s["toplam"]["yillik"].items():
        assert v == pytest.approx(tekil[0][k] + tekil[1][k]), k
    assert s["toplam"]["yillik"]["degisken_kaybin_payi"] == pytest.approx(
        (0.1 * YAPISAL_TL + 0.2 * TOZ_BOYA_TL) / DEGISKEN)                    # %10,2
    # Her değişikliğin kendi etkisi de cevapta.
    assert [d["etiket"] for d in s["degisiklikler"]] == ["Yapısal fire", "Toz boya"]
    assert s["degisiklikler"][1]["yillik"] == pytest.approx(tekil[1])
    # Kapasite oranı doğrusal değil: fire ve kütük birlikte 25,9 kg azalır.
    assert s["kapasite"]["yillik_kazanc_tl"] == pytest.approx((51800 - 300000 * 233.1 / 1474.1) * 500)
    assert s["kapasite"]["aciklama"] == KAPASITE_ACIKLAMASI


def test_cevap_varsayimlari_ve_taban():
    s = senaryo([YAPISAL])

    assert s["taban"] == pytest.approx({
        "baslangic": date(2026, 4, 3), "bitis": date(2026, 4, 3), "vardiya_sayisi": 1,
        "fiyat_tarihi": date(2026, 4, 3), "yillik_vardiya_sayisi": 500,
        "yillik_degisken_kayip_tl": DEGISKEN * 500, "yillik_kapasite_kaybi_tl": 51800 * 500,
    })
    assert "iskontosuz basit geri ödeme; paranın zaman değeri ve yatırımın işletme maliyeti " \
           "dahil değil" in s["varsayim"]
    assert "teorik üst sınır" in s["kapasite"]["aciklama"]
    assert "toplanmaz" in s["kapasite"]["aciklama"]
    assert s["yatirim"] is None                       # yatırım verilmedi


# --- Sebep düzeyi -----------------------------------------------------------------------

def iki_sebepli():
    """Toz boyada iki sebep: kabarcık 12 kg, toz akması 5 kg (aşama toplamı yine 17 kg)."""
    sebepler = pd.concat([SEBEPLER, pd.DataFrame(
        {"sebep_id": [6], "asama": ["Toz boya"], "sebep_adi": ["toz akması"]})], ignore_index=True)
    _, fire = ornek()
    fire = pd.concat([fire.assign(kusurlu_kg=fire["kusurlu_kg"].where(fire["sebep_id"] != 3, 12.0)),
                      pd.DataFrame({"vardiya_kodu": ["V1"], "sebep_id": [6], "kusurlu_kg": [5.0]})],
                     ignore_index=True)
    return sebepler, fire


def test_tek_sebepli_asamada_sebep_asamaya_esit():
    sebep = senaryo([{"tur": "sebep", "sebep_id": 3, "azalma_orani": 0.2}])
    assert sebep["toplam"]["yillik"] == pytest.approx(senaryo([TOZ_BOYA])["toplam"]["yillik"])
    assert sebep["degisiklikler"][0]["etiket"] == "Toz boya – kabarcık"


def test_iki_sebepli_asamada_sebep_payi():
    sebepler, fire = iki_sebepli()
    s = senaryo([{"tur": "sebep", "sebep_id": 6, "azalma_orani": 1.0}], sebepler=sebepler, fire=fire)
    assert s["toplam"]["yillik"]["fire_kg"] == pytest.approx(5 * 500)
    assert s["toplam"]["yillik"]["degisken_tasarruf_tl"] == pytest.approx(TOZ_BOYA_TL * 5 / 17 * 500)

    # Aşamanın bütün sebepleri = aşama.
    iki = senaryo([{"tur": "sebep", "sebep_id": 3, "azalma_orani": 1.0},
                   {"tur": "sebep", "sebep_id": 6, "azalma_orani": 1.0}], sebepler=sebepler, fire=fire)
    asama = senaryo([{"tur": "asama", "ad": "Toz boya", "azalma_orani": 1.0}], sebepler=sebepler, fire=fire)
    assert iki["toplam"]["yillik"] == pytest.approx(asama["toplam"]["yillik"])


# --- Sınırlar, fiyat tarihi, yatırım --------------------------------------------------

def test_yuzde_100_kalemin_butun_kaybi():
    s = senaryo([{"tur": "asama", "ad": "Toz boya", "azalma_orani": 1.0}])
    assert s["toplam"]["yillik"]["degisken_tasarruf_tl"] == pytest.approx(TOZ_BOYA_TL * 500)


def test_fiyat_tarihi_enerjiyi_degistirir_net_malzemeyi_degil():
    once = senaryo([YAPISAL])["toplam"]["yillik"]
    sonra = senaryo([YAPISAL], fiyat_tarihi=date(2026, 4, 4))["toplam"]["yillik"]

    assert sonra["elektrik_tl"] == pytest.approx(3375 * 4.232)
    assert sonra["dogalgaz_tl"] == pytest.approx(2193.75 * 2.016)
    assert sonra["net_malzeme_tl"] == pytest.approx(once["net_malzeme_tl"])
    assert sonra["elektrik_kwh"] == pytest.approx(once["elektrik_kwh"])


def test_fiyat_tarihi_verilmezse_bitis():
    # Taban vardiyası 3 Nisan; bitis 4 Nisan (cumartesi, vardiya yok, zam günü). Fiyat tarihi
    # tabanın son vardiyası değil bitis olur: zamlı fiyat.
    s = senaryo([YAPISAL], bitis=date(2026, 4, 4))
    assert s["taban"]["bitis"] == date(2026, 4, 3)
    assert s["taban"]["fiyat_tarihi"] == date(2026, 4, 4)
    assert s["toplam"]["yillik"]["elektrik_tl"] == pytest.approx(3375 * 4.232)


def test_tasarruf_yoksa_geri_odeme_yok():
    # Kürleme: geçerli aşama ama örnek vardiyada firesi yok.
    sebepler = pd.concat([SEBEPLER, pd.DataFrame(
        {"sebep_id": [7], "asama": ["Kürleme"], "sebep_adi": ["kürlenmeme"]})], ignore_index=True)
    s = senaryo([{"tur": "asama", "ad": "Kürleme", "azalma_orani": 0.5}], sebepler=sebepler,
                yatirim_tl=100_000)

    assert s["toplam"]["yillik"]["degisken_tasarruf_tl"] == 0
    assert s["kapasite"]["yillik_kazanc_tl"] == pytest.approx(0)
    assert s["yatirim"] == {"tutar_tl": 100_000, "geri_odeme_suresi_ay": None, "yillik_getiri_orani": None}


@pytest.mark.parametrize("degisiklikler, mesaj", [
    ([], "En az bir"),
    ([{"tur": "pres", "azalma_orani": 0.1}], "Bilinmeyen değişiklik türü"),
    ([{"tur": "yapisal", "azalma_orani": 0}], "azalma_orani"),
    ([{"tur": "yapisal", "azalma_orani": 1.2}], "azalma_orani"),
    ([{"tur": "asama", "ad": "Boyahane", "azalma_orani": 0.1}], "Bilinmeyen aşama"),
    ([{"tur": "sebep", "sebep_id": 99, "azalma_orani": 0.1}], "Bilinmeyen sebep"),
    ([YAPISAL, {"tur": "yapisal", "azalma_orani": 0.3}], "iki kez"),
    ([TOZ_BOYA, {"tur": "sebep", "sebep_id": 3, "azalma_orani": 0.1}], "birlikte"),
])
def test_hatali_degisiklikler(degisiklikler, mesaj):
    with pytest.raises(GecersizIstek, match=mesaj):
        degisiklikleri_dogrula(degisiklikler, SEBEPLER)


def test_yatirim_pozitif_olmali():
    with pytest.raises(GecersizIstek, match="yatirim_tl"):
        senaryo([YAPISAL], yatirim_tl=0)


# --- Taban dönem -------------------------------------------------------------------------

VARDIYALAR = pd.DataFrame({
    "vardiya_kodu": ["20260102-gece", "20260102-gunduz", "20260101-gece", "20260101-gunduz"],
    "tarih": [date(2026, 1, 2), date(2026, 1, 2), date(2026, 1, 1), date(2026, 1, 1)],
    "vardiya_tipi": ["gece", "gunduz", "gece", "gunduz"],
})


def test_taban_zaman_sirasi_ve_son_n():
    # Gündüz geceden önce (alfabetik değil).
    assert taban_vardiyalarini_sec(VARDIYALAR, son_vardiya_sayisi=3) == [
        "20260101-gece", "20260102-gunduz", "20260102-gece"]


def test_taban_tarih_araligi():
    assert taban_vardiyalarini_sec(VARDIYALAR, baslangic=date(2026, 1, 2)) == [
        "20260102-gunduz", "20260102-gece"]
    assert taban_vardiyalarini_sec(VARDIYALAR, baslangic=date(2026, 1, 1), bitis=date(2026, 1, 1)) == [
        "20260101-gunduz", "20260101-gece"]
    with pytest.raises(GecersizIstek, match="vardiya yok"):
        taban_vardiyalarini_sec(VARDIYALAR, baslangic=date(2026, 2, 1))


def test_yalnizca_bitis_bitise_kadarki_son_n_vardiya():
    # v2.1: yalnızca bitis verilirse "bitis'e kadarki son N", baştan bitis'e kadar değil.
    assert taban_vardiyalarini_sec(VARDIYALAR, bitis=date(2026, 1, 2), son_vardiya_sayisi=2) == [
        "20260102-gunduz", "20260102-gece"]
    assert taban_vardiyalarini_sec(VARDIYALAR, bitis=date(2026, 1, 1), son_vardiya_sayisi=1) == [
        "20260101-gece"]


def test_bitisten_once_az_vardiya_varsa_hepsi_alinir():
    # Verinin başına yakın bir bitiş: N'den az vardiya var, hata yok, eldekilerin hepsi.
    assert taban_vardiyalarini_sec(VARDIYALAR, bitis=date(2026, 1, 1), son_vardiya_sayisi=120) == [
        "20260101-gunduz", "20260101-gece"]
    with pytest.raises(GecersizIstek, match="vardiya yok"):
        taban_vardiyalarini_sec(VARDIYALAR, bitis=date(2025, 12, 31))


# --- Seçenekler (senaryo sayfası) ------------------------------------------------------------

def test_secenekler_listeleri_proses_sirasiyla():
    # Sebepler sebep_id sırasıyla (girdi karışık), aşamalar ilk göründükleri sırayla ve tekil.
    sebepler = pd.DataFrame({"sebep_id": [3, 1, 2], "asama": ["Toz boya", "Pres", "Pres"],
                             "sebep_adi": ["kabarcık", "kalıp izi", "boyut dışı"]})
    s = senaryo_secenekleri(VARDIYALAR, sebepler)

    assert s["asamalar"] == ["Pres", "Toz boya"]
    assert s["sebepler"] == [
        {"sebep_id": 1, "asama": "Pres", "sebep_adi": "kalıp izi", "etiket": "Pres – kalıp izi"},
        {"sebep_id": 2, "asama": "Pres", "sebep_adi": "boyut dışı", "etiket": "Pres – boyut dışı"},
        {"sebep_id": 3, "asama": "Toz boya", "sebep_adi": "kabarcık", "etiket": "Toz boya – kabarcık"},
    ]
    assert s["veri_araligi"] == {"baslangic": date(2026, 1, 1), "bitis": date(2026, 1, 2)}
    assert (s["tam_taban_vardiya_sayisi"], s["kisa_taban_esigi"]) == (120, 20)


def test_secenekler_varsayilan_taban():
    # Tarihsiz: son 120 (burada eldeki 4 vardiyanın hepsi), fiyat tarihi son vardiya.
    assert senaryo_secenekleri(VARDIYALAR, SEBEPLER)["varsayilan_taban"] == {
        "baslangic": date(2026, 1, 1), "bitis": date(2026, 1, 2), "vardiya_sayisi": 4,
        "fiyat_tarihi": date(2026, 1, 2)}
    # Yalnızca bitis: o tarihe kadarki vardiyalar, fiyat tarihi bitis.
    assert senaryo_secenekleri(VARDIYALAR, SEBEPLER, bitis=date(2026, 1, 1))["varsayilan_taban"] == {
        "baslangic": date(2026, 1, 1), "bitis": date(2026, 1, 1), "vardiya_sayisi": 2,
        "fiyat_tarihi": date(2026, 1, 1)}


def test_secenekler_tabani_senaryo_tabaniyla_ayni():
    # Sayfa kutularını bu değerlerle doldurur; aynı bitis'le /senaryo aynı tabanı kullanmalı.
    bitis = date(2026, 4, 4)
    taban = senaryo_secenekleri(VARDIYA, SEBEPLER, bitis=bitis)["varsayilan_taban"]
    s = senaryo([YAPISAL], bitis=bitis)["taban"]
    assert {k: s[k] for k in taban} == taban


# --- Bütün dönem (sentetik veri) -------------------------------------------------------------

@pytest.fixture(scope="module")
def donem():
    return butun_donemi_uret()


def test_butun_firesi_giderse_kayiplarin_tamami(donem):
    vardiyalar, pres, fire = donem
    hepsi = [{"tur": "yapisal", "azalma_orani": 1.0}] + [
        {"tur": "asama", "ad": a, "azalma_orani": 1.0} for a in KUSUR_SEBEPLERI["asama"].unique()]

    s = senaryo_hesapla(hepsi, vardiyalar, pres, fire, KUSUR_SEBEPLERI, ROTA_ASAMALARI, PARAMETRELER)

    # Varsayılan taban: son 120 vardiya, fiyatlar son vardiyanın tarihinde (30 Haziran).
    assert s["taban"]["vardiya_sayisi"] == 120
    assert s["taban"]["fiyat_tarihi"] == date(2026, 6, 30)
    assert s["toplam"]["yillik"]["degisken_tasarruf_tl"] == pytest.approx(s["taban"]["yillik_degisken_kayip_tl"])
    assert s["toplam"]["yillik"]["degisken_kaybin_payi"] == pytest.approx(1)
    assert s["kapasite"]["yillik_kazanc_tl"] == pytest.approx(s["taban"]["yillik_kapasite_kaybi_tl"])
    assert s["toplam"]["randiman"]["sonra"] == pytest.approx(1)


def test_parametre_tarihi_butun_vardiyalara_ayni_fiyat(donem):
    vardiyalar, pres, fire = donem
    kodlar = ["20260302-gunduz", "20260601-gunduz"]
    b = vardiya_bedelleri(kodlar, vardiyalar, pres, fire, KUSUR_SEBEPLERI, ROTA_ASAMALARI,
                          PARAMETRELER, parametre_tarihi=date(2026, 6, 30))
    assert b[kodlar[0]]["fiyat"] == pytest.approx({"elektrik": 4.232, "dogalgaz": 2.016})
    assert b[kodlar[0]]["standart_fiyat"] == pytest.approx({"elektrik": 4.00, "dogalgaz": 1.70})
