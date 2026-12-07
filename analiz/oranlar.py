"""Vardiya bazında temel fire ve randıman oranları.

Fonksiyonlar veritabanına bağlı değildir; pandas DataFrame alır ve döndürür.
"""

import pandas as pd


def vardiya_oranlarini_hesapla(
    pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame,
) -> pd.DataFrame:
    """Her vardiya için kg toplamlarını ve temel oranları hesaplar.

    Bir vardiyada birden fazla pres varsa kg değerleri önce toplanır,
    oranlar bu toplamlardan hesaplanır. Dönen tabloda her satır bir
    vardiyadır; indeks vardiya_kodu'dur.
    """
    pres_toplamlari = pres_calismalari.groupby("vardiya_kodu")[
        ["kutuk_giris_kg", "pres_cikis_kg", "yapisal_fire_kg"]
    ].sum()
    kusur_toplamlari = fire_kayitlari.groupby("vardiya_kodu")["kusurlu_kg"].sum()

    sonuc = pres_toplamlari.join(kusur_toplamlari)
    sonuc["kusurlu_kg"] = sonuc["kusurlu_kg"].fillna(0)  # fire kaydı olmayan vardiya

    sonuc["saglam_urun_kg"] = sonuc["pres_cikis_kg"] - sonuc["kusurlu_kg"]
    sonuc["yapisal_fire_orani"] = sonuc["yapisal_fire_kg"] / sonuc["kutuk_giris_kg"]
    sonuc["kusur_fire_orani"] = sonuc["kusurlu_kg"] / sonuc["pres_cikis_kg"]
    sonuc["randiman"] = sonuc["saglam_urun_kg"] / sonuc["kutuk_giris_kg"]
    return sonuc


def asamaya_giren_kg_hesapla(
    pres_calismalari: pd.DataFrame,
    rota_asamalari: pd.DataFrame,
) -> pd.DataFrame:
    """Her vardiya ve aşama için o aşamaya giren profil miktarını (kg) hesaplar.

    Bir pres çalışmasının çıkışı, rotasındaki bütün aşamalardan geçer. Dönen
    tabloda vardiya_kodu, asama ve asamaya_giren_kg kolonları vardır; aşamadan
    profil geçmeyen vardiyanın o aşama için satırı yoktur.
    Basitleştirme: önceki aşamalarda ayrılan fire (%1-2) düşülmez.
    """
    if pres_calismalari["rota"].isna().any():
        # Rotası bilinmeyen çıkış hiçbir aşamaya bağlanamaz; sessizce düşürülürse
        # sebep oranları yanlış hesaplanır.
        raise ValueError("Rotası boş pres çalışması var; aşamaya giren kg hesaplanamaz.")

    gecisler = pres_calismalari[["vardiya_kodu", "rota", "pres_cikis_kg"]].merge(
        rota_asamalari[["rota", "asama"]], on="rota"
    )
    return (gecisler.groupby(["vardiya_kodu", "asama"], as_index=False)["pres_cikis_kg"].sum()
            .rename(columns={"pres_cikis_kg": "asamaya_giren_kg"}))
