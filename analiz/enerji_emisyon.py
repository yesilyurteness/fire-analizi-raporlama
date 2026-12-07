"""Firenin enerji ve CO2 bedeli; sağlam ürünün karbon göstergeleri.

Girdi bir vardiyanın kütle akışıdır (kutle_akisi.kutle_akisini_hesapla) ve o vardiyanın
tarihinde geçerli parametreler (parametreler.gecerli_parametreler).

Kurallar:
- Aşamaya giren her kg, aşamanın kendi tüketimini harcar (birimler aşamaya giren kg başına).
- Bir aşamada ayrılan fire, Pres'ten o aşamaya kadar (o aşama dahil) bütün enerjiyi
  boşa götürür. Elektrik ve doğalgaz ayrı tutulur.
- Yapısal fire Pres'te ayrılır, yalnızca Pres'in enerjisini taşır.
- Bir aşama için tüketim parametresi yoksa o tüketim 0'dır (örneğin Termik fırının elektriği).
- Malzeme (boya, kimyasal, ambalaj; TL/kg) enerjiyle aynı kuralla birikir: fire, oluştuğu
  aşama dahil, o aşamaya kadarki malzemeyi götürür. TL'ye çevirme maliyet.py'de.
- Tedarik zincirindeki emisyon (firenin geri ergitilmesi) tesis içi emisyonla toplanmaz.
"""

import pandas as pd

TESIS = "Tesis geneli"
GERI_ERGITME = "Geri ergitme"


def _deger(secili: pd.Series, ad: str, asama: str = TESIS) -> float:
    """Zorunlu bir parametre; yoksa açıklayıcı hata (sessizce 0 sayılmaz)."""
    if (ad, asama) not in secili.index:
        raise ValueError(f"Parametre yok: {ad} / {asama}")
    return float(secili[(ad, asama)])


def asama_tuketimleri(secili: pd.Series, asamalar) -> pd.DataFrame:
    """Her aşamanın aşamaya giren kg başına elektrik, doğalgaz (kWh) ve malzeme (TL) tüketimi (yoksa 0)."""
    return pd.DataFrame({
        "asama": list(asamalar),
        "elektrik_kwh_kg": [float(secili.get(("elektrik_tuketimi", a), 0.0)) for a in asamalar],
        "dogalgaz_kwh_kg": [float(secili.get(("dogalgaz_tuketimi", a), 0.0)) for a in asamalar],
        "malzeme_tl_kg": [float(secili.get(("malzeme_maliyeti", a), 0.0)) for a in asamalar],
    })


def kumulatif_tuketim(rota_asamalari: pd.DataFrame, tuketim: pd.DataFrame) -> pd.DataFrame:
    """Her rota ve aşama için Pres'ten o aşamaya kadarki (dahil) toplam tüketim, kWh/kg ve TL/kg."""
    tablo = (rota_asamalari[["rota", "sira", "asama"]].merge(tuketim, on="asama")
             .sort_values(["rota", "sira"], ignore_index=True))
    rotaya_gore = tablo.groupby("rota")
    tablo["elektrik_kum_kwh_kg"] = rotaya_gore["elektrik_kwh_kg"].cumsum()
    tablo["dogalgaz_kum_kwh_kg"] = rotaya_gore["dogalgaz_kwh_kg"].cumsum()
    tablo["malzeme_kum_tl_kg"] = rotaya_gore["malzeme_tl_kg"].cumsum()
    return tablo


def enerji_ve_emisyon_hesapla(
    kutle_akisi: pd.DataFrame, rota_asamalari: pd.DataFrame, secili: pd.Series
) -> dict:
    """Bir vardiyanın enerji ve emisyon değerleri.

    kutle_akisi: tek bir vardiyanın satırları (kutle_akisini_hesapla çıktısı).
    secili: o vardiyanın tarihinde geçerli parametreler, index (ad, asama).
    Dönen sözlükte toplamlar (kg, kWh, kg CO2) ve "kalemler" tablosu vardır: yapısal fire
    ve kusurun oluştuğu her aşama için kg, boşa giden elektrik/doğalgaz ve tesis içi CO2.
    """
    if kutle_akisi["vardiya_kodu"].nunique() != 1:
        raise ValueError("enerji_ve_emisyon_hesapla tek bir vardiyanın kütle akışını bekler.")

    tuketim = asama_tuketimleri(secili, rota_asamalari["asama"].unique())
    kum = kumulatif_tuketim(rota_asamalari, tuketim).drop(columns="sira")
    t = kutle_akisi.merge(kum, on=["rota", "asama"])

    # Tüketilen: aşamaya giren kg × aşamanın kendi tüketimi.
    tuketilen_e = (t["giren_kg"] * t["elektrik_kwh_kg"]).sum()
    tuketilen_g = (t["giren_kg"] * t["dogalgaz_kwh_kg"]).sum()

    # Boşa giden: aşamada ayrılan kg × o aşamaya kadarki (dahil) kümülatif tüketim.
    t["yapisal_e"] = t["yapisal_fire_kg"] * t["elektrik_kum_kwh_kg"]
    t["yapisal_g"] = t["yapisal_fire_kg"] * t["dogalgaz_kum_kwh_kg"]
    t["kusur_e"] = t["kusurlu_kg"] * t["elektrik_kum_kwh_kg"]
    t["kusur_g"] = t["kusurlu_kg"] * t["dogalgaz_kum_kwh_kg"]
    t["yapisal_m"] = t["yapisal_fire_kg"] * t["malzeme_kum_tl_kg"]
    t["kusur_m"] = t["kusurlu_kg"] * t["malzeme_kum_tl_kg"]

    # Sağlam ürün: her rotanın son aşamasının çıkanı; rotanın bütün enerjisini taşır.
    son = t["sira"] == t.groupby("rota")["sira"].transform("max")
    saglam = t.loc[son, "cikan_kg"].sum()
    kutuk = t.loc[t["asama"] == "Pres", "giren_kg"].sum()
    yapisal_kg, kusurlu_kg = t["yapisal_fire_kg"].sum(), t["kusurlu_kg"].sum()

    ef_e = _deger(secili, "elektrik_emisyon_faktoru")
    ef_g = _deger(secili, "dogalgaz_emisyon_faktoru")

    # Kalemler: yapısal fire tek satır; kusur aşama başına (oluştuğu aşama).
    kalemler = pd.concat([
        pd.DataFrame({"tur": ["yapisal"], "kalem": ["Yapısal fire"], "kg": [yapisal_kg],
                      "elektrik_kwh": [t["yapisal_e"].sum()], "dogalgaz_kwh": [t["yapisal_g"].sum()],
                      "malzeme_tl": [t["yapisal_m"].sum()]}),
        (t[t["kusurlu_kg"] > 0].groupby("asama", as_index=False)
         .agg(kg=("kusurlu_kg", "sum"), elektrik_kwh=("kusur_e", "sum"), dogalgaz_kwh=("kusur_g", "sum"),
              malzeme_tl=("kusur_m", "sum"))
         .rename(columns={"asama": "kalem"}).assign(tur="kusur")),
    ], ignore_index=True)
    kalemler["co2_kg"] = kalemler["elektrik_kwh"] * ef_e + kalemler["dogalgaz_kwh"] * ef_g
    # Yapısal fire önce; kusur aşamaları tesis içi CO2'ye göre büyükten küçüğe.
    kalemler = (kalemler.assign(_yapisal_once=kalemler["tur"] != "yapisal")
                .sort_values(["_yapisal_once", "co2_kg"], ascending=[True, False], kind="stable")
                .drop(columns="_yapisal_once").reset_index(drop=True)
                [["tur", "kalem", "kg", "elektrik_kwh", "dogalgaz_kwh", "malzeme_tl", "co2_kg"]])

    bosa_e = t["yapisal_e"].sum() + t["kusur_e"].sum()
    bosa_g = t["yapisal_g"].sum() + t["kusur_g"].sum()
    fire_kg = yapisal_kg + kusurlu_kg

    # Tedarik zincirinde: bütün fire geri ergitilir. Ergitme doğalgazı ve cürufa giden
    # metalin yerine gelecek birincil alüminyum (karbon ayak izi mantığıyla, 14,8).
    ergitme_g = fire_kg * _deger(secili, "dogalgaz_tuketimi", GERI_ERGITME)
    metal_kaybi = fire_kg * _deger(secili, "ergitme_kaybi_orani", GERI_ERGITME)
    kutuk_ayak_izi = _deger(secili, "kutuk_gomulu_emisyon")

    return {
        "kutuk_kg": kutuk,
        "saglam_kg": saglam,
        "yapisal_fire_kg": yapisal_kg,
        "kusurlu_kg": kusurlu_kg,
        "tuketilen_elektrik_kwh": tuketilen_e,
        "tuketilen_dogalgaz_kwh": tuketilen_g,
        "bosa_elektrik_kwh": bosa_e,
        "bosa_dogalgaz_kwh": bosa_g,
        "saglam_elektrik_kwh": (t.loc[son, "cikan_kg"] * t.loc[son, "elektrik_kum_kwh_kg"]).sum(),
        "saglam_dogalgaz_kwh": (t.loc[son, "cikan_kg"] * t.loc[son, "dogalgaz_kum_kwh_kg"]).sum(),
        # Fireyle boşa giden malzeme (boya, kimyasal, ambalaj), TL.
        "bosa_malzeme_tl": t["yapisal_m"].sum() + t["kusur_m"].sum(),
        # Tesis içi, boşa giden: elektrik (dolaylı) ve doğalgaz (doğrudan) ayrı.
        "bosa_co2_elektrik_kg": bosa_e * ef_e,
        "bosa_co2_dogalgaz_kg": bosa_g * ef_g,
        "bosa_co2_kg": bosa_e * ef_e + bosa_g * ef_g,
        # Tedarik zincirinde (geri ergitme); tesis içiyle toplanmaz.
        "tedarik_dogalgaz_kwh": ergitme_g,
        "tedarik_co2_ergitme_kg": ergitme_g * ef_g,
        "tedarik_co2_metal_kaybi_kg": metal_kaybi * kutuk_ayak_izi,
        "tedarik_co2_kg": ergitme_g * ef_g + metal_kaybi * kutuk_ayak_izi,
        # Sağlam ürünün kg başına göstergeleri (brüt: kütüğün tamamı, payda sağlam ürün).
        "karbon_ayak_izi_kg_kg": (kutuk * kutuk_ayak_izi + tuketilen_e * ef_e + tuketilen_g * ef_g) / saglam,
        "cbam_tahmini_kg_kg": (kutuk * _deger(secili, "kutuk_cbam_dogrudan_emisyon")
                               + tuketilen_g * ef_g) / saglam,
        "kalemler": kalemler,
    }
