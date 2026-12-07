"""Firenin TL bedeli: değişken kayıp ve kapasite kaybı (iki ayrı gösterge).

Girdi, bir vardiyanın enerji_emisyon.enerji_ve_emisyon_hesapla sonucu ve o vardiyanın
tarihinde geçerli parametrelerdir; fiyatlar vardiya tarihine göre seçildiği için aynı
fire kg'ı zamdan önce ve sonra farklı TL'ye mal olur.

Değişken kayıp, fire kg başına üç kalem:
- Net malzeme: kg × (kütük fiyatı − hurda değeri). Geri ergitme enerjisi ve ergitme kaybı
  TL'ye girmez: ikisi de hurda fiyatının içinde (tedarik zincirinde).
- Boşa giden enerji: boşa giden kWh × fiyat; elektrik ve doğalgaz ayrı.
- Malzeme: fireyle boşa giden boya, kimyasal ve ambalaj (kümülatif, aşama dahil).

Kapasite kaybı (fırsat maliyeti): sabit maliyet × fire kg ÷ kütük kg = sabit × (1 − randıman).
Vardiyanın sabit giderleri işlenen bütün kütüğe yayılır; sağlam ürüne dönüşmeyen kütüğün payı
boşa harcanan kapasitedir. Teorik üst sınırdır: yapısal firenin prosesin doğası gereği
kaçınılmaz kısmı da dahildir, tamamı kurtarılabilir değildir. Değişken kayıpla toplanmaz.
"""

import pandas as pd

from analiz.enerji_emisyon import _deger


def maliyet_hesapla(enerji: dict, secili: pd.Series) -> dict:
    """Bir vardiyanın değişken kaybı (kalem kalem) ve kapasite kaybı, TL.

    enerji: enerji_ve_emisyon_hesapla sonucu (tek vardiya).
    secili: o vardiyanın tarihinde geçerli parametreler, index (ad, asama).
    """
    net_tl_kg = _deger(secili, "kutuk_fiyati") - _deger(secili, "hurda_degeri")
    elektrik_fiyati = _deger(secili, "elektrik_fiyati")
    dogalgaz_fiyati = _deger(secili, "dogalgaz_fiyati")
    sabit = _deger(secili, "sabit_maliyet")

    k = enerji["kalemler"]
    kalemler = pd.DataFrame({
        "tur": k["tur"],
        "kalem": k["kalem"],
        "kg": k["kg"],
        "net_malzeme_tl": k["kg"] * net_tl_kg,
        "elektrik_tl": k["elektrik_kwh"] * elektrik_fiyati,
        "dogalgaz_tl": k["dogalgaz_kwh"] * dogalgaz_fiyati,
        "malzeme_tl": k["malzeme_tl"],
    })
    kalemler["degisken_tl"] = kalemler[["net_malzeme_tl", "elektrik_tl", "dogalgaz_tl", "malzeme_tl"]].sum(axis=1)
    # Yapısal fire önce; kusur aşamaları değişken kayba göre büyükten küçüğe.
    kalemler = (kalemler.assign(_yapisal_once=kalemler["tur"] != "yapisal")
                .sort_values(["_yapisal_once", "degisken_tl"], ascending=[True, False], kind="stable")
                .drop(columns="_yapisal_once").reset_index(drop=True))

    kutuk = enerji["kutuk_kg"]
    fire_kg = enerji["yapisal_fire_kg"] + enerji["kusurlu_kg"]

    return {
        "net_malzeme_tl": fire_kg * net_tl_kg,
        "elektrik_tl": enerji["bosa_elektrik_kwh"] * elektrik_fiyati,
        "dogalgaz_tl": enerji["bosa_dogalgaz_kwh"] * dogalgaz_fiyati,
        "malzeme_tl": enerji["bosa_malzeme_tl"],
        "degisken_kayip_tl": kalemler["degisken_tl"].sum(),
        # Fırsat maliyeti; değişken kayıpla toplanmaz.
        "kapasite_kaybi_tl": sabit * fire_kg / kutuk,
        "kapasite_yapisal_tl": sabit * enerji["yapisal_fire_kg"] / kutuk,
        "kapasite_kusurlu_tl": sabit * enerji["kusurlu_kg"] / kutuk,
        "kalemler": kalemler,
    }
