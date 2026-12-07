"""Raporun "Kaybın bedeli" bölümlerinin hesabı: kutular, kalem tabloları, enerji sapması.

rapor_verisi gibi yalnızca pandas tabloları alır; veritabanına dokunmaz.

Karşılaştırmalar (önceki vardiyalara göre):
- Değişken kayıp, boşa giden enerji ve tesis içi CO2 kütük kg başına karşılaştırılır: toplam
  TL hacimle büyür (Nisan'dan sonra P3), oran büyümez. Kutudaki büyük sayı yine toplamdır.
- Kapasite kaybı (sabit × (1 − randıman)) ve CBAM tahmini (kg/kg) doğrudan karşılaştırılır.

Enerji sapması esnek bütçe mantığıyla: standart miktar bu vardiyanın kütüğüyle hesaplanır,
böylece hacim etkisi sapmaya girmez.
    fiyat sapması  = (P₁ − P₀) × Q₁       P₀: yıllık standart fiyat (1 Ocak'ta geçerli fiyat)
    miktar sapması = (Q₁ − Qₛ) × P₀       Qₛ = q₀ × kütük, q₀: önceki vardiyalarda Σ kWh ÷ Σ kütük
"""

from datetime import date

import pandas as pd

from analiz.enerji_emisyon import _deger, enerji_ve_emisyon_hesapla
from analiz.karsilastirma import ok_rengi, yon_belirle
from analiz.kutle_akisi import kutle_akisini_hesapla
from analiz.maliyet import maliyet_hesapla
from analiz.parametreler import gecerli_parametreler

ESIT_ESIGI_GORELI = 0.005   # %0,5'ten küçük göreli değişimler "≈"
OZET_KUSUR_KALEMI = 4       # 1. sayfadaki özet tabloda gösterilen kusur kalemi sayısı
TASIYICILAR = {"elektrik": "elektrik", "dogalgaz": "doğalgaz"}


# --- Vardiya başına hesap -----------------------------------------------------------

def vardiya_bedelleri(
    kodlar, vardiyalar: pd.DataFrame, pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame, kusur_sebepleri: pd.DataFrame,
    rota_asamalari: pd.DataFrame, parametreler: pd.DataFrame,
) -> dict[str, dict]:
    """Verilen vardiyaların enerji, emisyon ve maliyet sonuçları, vardiya koduna göre.

    Her vardiya kendi tarihindeki parametrelerle hesaplanır. Standart fiyat, vardiyanın
    yılının 1 Ocak'ında geçerli fiyattır (yıllık standart fiyat).
    """
    kodlar = list(kodlar)
    akis = kutle_akisini_hesapla(
        pres_calismalari[pres_calismalari["vardiya_kodu"].isin(kodlar)],
        fire_kayitlari[fire_kayitlari["vardiya_kodu"].isin(kodlar)],
        kusur_sebepleri, rota_asamalari,
    )
    tarihler = vardiyalar.set_index("vardiya_kodu")["tarih"]

    sonuc = {}
    for kod, vardiya in akis.groupby("vardiya_kodu"):
        tarih = tarihler[kod]
        secili = gecerli_parametreler(parametreler, tarih)
        standart = gecerli_parametreler(parametreler, date(tarih.year, 1, 1))
        enerji = enerji_ve_emisyon_hesapla(vardiya, rota_asamalari, secili)
        sonuc[kod] = {
            "enerji": enerji,
            "maliyet": maliyet_hesapla(enerji, secili),
            "fiyat": {t: _deger(secili, f"{t}_fiyati") for t in TASIYICILAR},
            "standart_fiyat": {t: _deger(standart, f"{t}_fiyati") for t in TASIYICILAR},
        }
    return sonuc


def _degisken_tl(b: dict) -> float:
    return b["maliyet"]["degisken_kayip_tl"]


def _enerji_tl(b: dict) -> float:
    return b["maliyet"]["elektrik_tl"] + b["maliyet"]["dogalgaz_tl"]


def _co2_kg(b: dict) -> float:
    return b["enerji"]["bosa_co2_kg"]


# --- Kutular --------------------------------------------------------------------------

def _kutu(etiket, tur, deger, olcu, ortalama, iyi_yon, karsilastirma=None, not_=None, basamak=0):
    """Bir bedel kutusu. olcu: karşılaştırılan değer (kütük kg başına ya da değerin kendisi)."""
    fark = None if ortalama is None or ortalama == 0 else olcu / ortalama - 1
    yon = yon_belirle(fark, ESIT_ESIGI_GORELI)
    return {
        "etiket": etiket, "tur": tur, "deger": deger, "basamak": basamak,
        "karsilastirma": karsilastirma, "not": not_,
        "olcu": olcu, "ortalama": ortalama, "fark": fark,
        "yon": yon, "ok_rengi": ok_rengi(yon, iyi_yon),
    }


def bedel_kutularini_hazirla(bu: dict, onceki: list[dict]) -> list[dict]:
    """Beş bedel kutusu: değişken kayıp, boşa giden enerji, kapasite kaybı, tesis içi CO2, CBAM.

    bu, onceki: vardiya_bedelleri'nin değerleri. Ortalamalar toplamlardan hesaplanır
    (örneğin Σ TL ÷ Σ kütük kg); önceki vardiya yoksa ortalama None.
    """
    def kg_basina(deger_al, b):
        return deger_al(b) / b["enerji"]["kutuk_kg"]

    def ort_kg_basina(deger_al):
        if not onceki:
            return None
        return sum(deger_al(b) for b in onceki) / sum(b["enerji"]["kutuk_kg"] for b in onceki)

    kapasite = bu["maliyet"]["kapasite_kaybi_tl"]
    cbam = bu["enerji"]["cbam_tahmini_kg_kg"]
    kutuk_basina = "ok: kütük kg başına"

    kutular = [
        _kutu("Değişken kayıp", "tl", _degisken_tl(bu), kg_basina(_degisken_tl, bu),
              ort_kg_basina(_degisken_tl), "asagi", karsilastirma=kutuk_basina),
        _kutu("Boşa giden enerji", "tl", _enerji_tl(bu), kg_basina(_enerji_tl, bu),
              ort_kg_basina(_enerji_tl), "asagi", karsilastirma=kutuk_basina),
        _kutu("Kapasite kaybı", "tl", kapasite, kapasite,
              (sum(b["maliyet"]["kapasite_kaybi_tl"] for b in onceki) / len(onceki)) if onceki else None,
              "asagi", not_="fırsat maliyeti · teorik üst sınır"),
        _kutu("Tesis içi CO2 (boşa giden)", "co2", _co2_kg(bu), kg_basina(_co2_kg, bu),
              ort_kg_basina(_co2_kg), "asagi", karsilastirma=kutuk_basina),
        # CBAM ortalaması sağlam ürünle ağırlıklı: Σ (gösterge × sağlam) ÷ Σ sağlam.
        _kutu("CBAM gömülü emisyon tahmini", "kg_kg", cbam, cbam,
              (sum(b["enerji"]["cbam_tahmini_kg_kg"] * b["enerji"]["saglam_kg"] for b in onceki)
               / sum(b["enerji"]["saglam_kg"] for b in onceki)) if onceki else None,
              "asagi", not_="kg CO2-eşd./kg sağlam ürün", basamak=2),
    ]
    return kutular


# --- Kalem tabloları ------------------------------------------------------------------

def kalem_tablosu(bu: dict, alarmli_asamalar=()) -> pd.DataFrame:
    """Bütün kalemler (yapısal fire + kusurun oluştuğu her aşama): kg, kWh, CO2, TL, pay, TL/kg.

    Yapısal fire önce, kusur kalemleri değişken kayba göre büyükten küçüğe.
    alarm: kalemin aşamasında bu vardiyada kontrol dışı sebep var.
    """
    m = bu["maliyet"]["kalemler"]
    e = bu["enerji"]["kalemler"][["kalem", "elektrik_kwh", "dogalgaz_kwh", "co2_kg"]]
    tablo = m[["tur", "kalem", "kg", "degisken_tl"]].merge(e, on="kalem", how="left")
    tablo["pay"] = tablo["degisken_tl"] / tablo["degisken_tl"].sum()
    tablo["tl_kg"] = tablo["degisken_tl"] / tablo["kg"]
    tablo["alarm"] = (tablo["tur"] == "kusur") & tablo["kalem"].isin(list(alarmli_asamalar))
    return tablo[["tur", "kalem", "kg", "elektrik_kwh", "dogalgaz_kwh", "co2_kg",
                  "degisken_tl", "pay", "tl_kg", "alarm"]]


def ozet_tablosu(tablo: pd.DataFrame, kusur_sayisi: int = OZET_KUSUR_KALEMI) -> pd.DataFrame:
    """1. sayfa: yapısal fire + en büyük kusur kalemleri + "Diğer (n kalem)".

    Geriye tek kalem kalırsa "Diğer" yerine kalemin kendisi gösterilir.
    """
    yapisal = tablo[tablo["tur"] == "yapisal"]
    kusur = tablo[tablo["tur"] == "kusur"]
    if len(kusur) <= kusur_sayisi + 1:
        return tablo[["tur", "kalem", "kg", "degisken_tl", "pay", "alarm"]].reset_index(drop=True)
    kalan = kusur.iloc[kusur_sayisi:]
    diger = pd.DataFrame([{
        "tur": "diger", "kalem": f"Diğer ({len(kalan)} kalem)", "kg": kalan["kg"].sum(),
        "degisken_tl": kalan["degisken_tl"].sum(), "pay": kalan["pay"].sum(),
        "alarm": bool(kalan["alarm"].any()),
    }])
    return pd.concat([yapisal, kusur.iloc[:kusur_sayisi], diger], ignore_index=True)[
        ["tur", "kalem", "kg", "degisken_tl", "pay", "alarm"]]


def fazla_fire_bedeli(fazla_fire_kg: float, asama: str, tablo: pd.DataFrame) -> float | None:
    """Alarm tablosundaki fazla firenin değişken kayıp TL'si: fazla kg × aşamanın TL/kg'ı.

    Kapasite kaybı girmez. Aşamada bu vardiyada kusur kaydı yoksa (TL/kg bilinmiyor) None.
    """
    satir = tablo[(tablo["tur"] == "kusur") & (tablo["kalem"] == asama)]
    if satir.empty or satir["kg"].iloc[0] == 0:
        return None
    return fazla_fire_kg * satir["tl_kg"].iloc[0]


# --- Enerji maliyeti: fiyat ve miktar sapması ------------------------------------------

def enerji_sapmasi(bu: dict, onceki: list[dict]) -> dict | None:
    """Boşa giden enerjinin TL'si, yıllık standart fiyat ve önceki vardiyalara göre sapma.

    Önceki vardiya yoksa (standart miktar hesaplanamaz) None.
    """
    if not onceki:
        return None
    kutuk = bu["enerji"]["kutuk_kg"]
    onceki_kutuk = sum(b["enerji"]["kutuk_kg"] for b in onceki)

    tasiyicilar = {}
    for t in TASIYICILAR:
        q1 = bu["enerji"][f"bosa_{t}_kwh"]
        p1, p0 = bu["fiyat"][t], bu["standart_fiyat"][t]
        q0 = sum(b["enerji"][f"bosa_{t}_kwh"] for b in onceki) / onceki_kutuk
        qs = q0 * kutuk
        tasiyicilar[t] = {
            "gercek_tl": q1 * p1,
            "standart_tl": qs * p0,
            "fiyat_sapmasi": (p1 - p0) * q1,
            "miktar_sapmasi": (q1 - qs) * p0,
            "fiyat_degisimi": p1 / p0 - 1,                       # standart fiyata göre
            "miktar_degisimi": q1 / qs - 1 if qs > 0 else None,  # kütük kg başına kWh, öncekilere göre
        }
    toplam = {k: sum(v[k] for v in tasiyicilar.values())
              for k in ["gercek_tl", "standart_tl", "fiyat_sapmasi", "miktar_sapmasi"]}
    return {
        **toplam,
        "sapma": toplam["gercek_tl"] - toplam["standart_tl"],
        "onceki_vardiya_sayisi": len(onceki),
        "tasiyicilar": tasiyicilar,
    }
