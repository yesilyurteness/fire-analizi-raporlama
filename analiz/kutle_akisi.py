"""Kütle akışı: her vardiya, rota ve aşama için giren, ayrılan ve çıkan kg.

Rota başına izlenir: aynı vardiyada aynı rotada çalışan presler toplanır.
- Pres aşamasına kütük girer; yapısal fire ve Pres kusuru orada ayrılır.
- Sonraki her aşamaya, önceki aşamanın çıkanı girer; aşamanın kusuru ayrılır.
- Son aşamanın (Paketleme) çıkanı sağlam üründür.
Böylece her vardiyada kütük = sağlam + yapısal fire + kusurlu fire olur.

Kusur kayıtlarında rota yoktur (vardiya ve sebep düzeyinde). Bir aşamanın kusuru,
o aşamadan geçen rotalara pres çıkışları oranında dağıtılır: veri üreteci kusuru
aynı tabanla üretir, kontrol grafiğinin paydası da (aşamaya giren kg) budur.
"""

import pandas as pd

KOLONLAR = ["vardiya_kodu", "rota", "sira", "asama",
            "giren_kg", "yapisal_fire_kg", "kusurlu_kg", "cikan_kg"]


def kutle_akisini_hesapla(
    pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame,
    kusur_sebepleri: pd.DataFrame,
    rota_asamalari: pd.DataFrame,
) -> pd.DataFrame:
    """Her (vardiya, rota, aşama) için bir satır: KOLONLAR.

    pres_calismalari: vardiya_kodu, rota, kutuk_giris_kg, pres_cikis_kg, yapisal_fire_kg.
    fire_kayitlari: vardiya_kodu, sebep_id, kusurlu_kg.
    kusur_sebepleri: sebep_id, asama.
    rota_asamalari: rota, sira, asama (her rota Pres ile başlar).
    """
    ilk_asamalar = rota_asamalari.sort_values("sira").groupby("rota")["asama"].first()
    if (ilk_asamalar != "Pres").any():
        raise ValueError(f"Pres ile başlamayan rota var: {list(ilk_asamalar[ilk_asamalar != 'Pres'].index)}")

    # 1. Rota başına toplam ve rotanın aşamaları (sira sırasıyla).
    rotalar = (pres_calismalari
               .groupby(["vardiya_kodu", "rota"], as_index=False)
               [["kutuk_giris_kg", "pres_cikis_kg", "yapisal_fire_kg"]].sum())
    tablo = (rotalar.merge(rota_asamalari[["rota", "sira", "asama"]], on="rota")
             .sort_values(["vardiya_kodu", "rota", "sira"], ignore_index=True))

    # 2. Aşamanın vardiyadaki kusuru ve rotaya düşen payı (pres çıkışları oranında).
    asama_kusuru = (fire_kayitlari.merge(kusur_sebepleri[["sebep_id", "asama"]], on="sebep_id")
                    .groupby(["vardiya_kodu", "asama"], as_index=False)["kusurlu_kg"].sum())
    tablo = tablo.merge(asama_kusuru, on=["vardiya_kodu", "asama"], how="left")
    tablo["kusurlu_kg"] = tablo["kusurlu_kg"].fillna(0.0)
    asamadan_gecen = tablo.groupby(["vardiya_kodu", "asama"])["pres_cikis_kg"].transform("sum")
    tablo["kusurlu_kg"] *= tablo["pres_cikis_kg"] / asamadan_gecen

    # Bir kusur, o vardiyada hiçbir rotanın geçmediği bir aşamaya yazılmışsa dağıtılamaz.
    dagitilan = tablo["kusurlu_kg"].sum()
    if abs(dagitilan - asama_kusuru["kusurlu_kg"].sum()) > 1e-6:
        raise ValueError("Aşaması o vardiyada çalışmayan fire kaydı var; kütle akışına dağıtılamaz.")

    # 3. Aşamalar boyunca akış. Yapısal fire yalnızca Pres'te (rotanın ilk aşaması) ayrılır.
    pres_mi = tablo["asama"] == "Pres"
    tablo["yapisal_fire_kg"] = tablo["yapisal_fire_kg"].where(pres_mi, 0.0)
    # Çıkan = pres çıkışı − bu aşamaya kadar (dahil) ayrılan kusur.
    onceki_kusur = tablo.groupby(["vardiya_kodu", "rota"])["kusurlu_kg"].cumsum()
    tablo["cikan_kg"] = tablo["pres_cikis_kg"] - onceki_kusur
    # Giren = çıkan + bu aşamada ayrılan. Pres'te: kütük; diğerlerinde: önceki aşamanın çıkanı.
    tablo["giren_kg"] = tablo["cikan_kg"] + tablo["kusurlu_kg"] + tablo["yapisal_fire_kg"]

    if (tablo["cikan_kg"] < -1e-9).any():
        raise ValueError("Bir rotaya düşen fire, rotanın akışından büyük: kütle akışı eksiye düşüyor.")
    return tablo[KOLONLAR]
