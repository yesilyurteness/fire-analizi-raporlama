"""Laney p′ kontrol grafiği hesabı.

Vardiya başına alt grup binlerce kg olduğu için düz p-grafiğinin sınırları
çok daralır. Laney p′, sınırları vardiyalar arası gerçek dalgalanmaya (σ_z)
göre genişletir.
"""

import numpy as np
import pandas as pd

D2 = 1.128   # iki noktalı hareketli aralığı standart sapmaya çeviren sabit
VARDIYA_SIRASI = {"gunduz": 0, "gece": 1}   # aynı gün içinde önce gündüz, sonra gece


def zaman_sirasina_diz(tablo: pd.DataFrame) -> pd.DataFrame:
    """tarih ve vardiya_tipi kolonları olan bir tabloyu zaman sırasına dizer.

    Önce tarihe, aynı gün içinde önce gündüz sonra gece olacak şekilde sıralar.
    """
    tablo = tablo.assign(vardiya_sirasi=tablo["vardiya_tipi"].map(VARDIYA_SIRASI))
    tablo = tablo.sort_values(["tarih", "vardiya_sirasi"]).drop(columns="vardiya_sirasi")
    return tablo.reset_index(drop=True)


def laney_p_hesapla(veri: pd.DataFrame, vardiyalar: pd.DataFrame) -> pd.DataFrame:
    """Her vardiya için merkez çizgiyi, kontrol sınırlarını ve sınır dışı bilgisini hesaplar.

    veri: vardiya başına bir satır; vardiya_kodu, kusurlu_kg ve pres_cikis_kg
          kolonları olan herhangi bir tablo (toplam kusur ya da tek bir sebep).
    vardiyalar: vardiya_kodu, tarih ve vardiya_tipi kolonları.

    Dönen tablo zaman sırasındadır.
    """
    # 1. Vardiyaları zaman sırasına diz: önce tarih, aynı gün içinde önce gündüz.
    tablo = veri[["vardiya_kodu", "kusurlu_kg", "pres_cikis_kg"]].merge(
        vardiyalar[["vardiya_kodu", "tarih", "vardiya_tipi"]], on="vardiya_kodu"
    )
    tablo = zaman_sirasina_diz(tablo)

    n = tablo["pres_cikis_kg"]
    p = tablo["kusurlu_kg"] / n

    # 2. Merkez çizgi: toplamlardan hesaplanan ortalama oran.
    p_ortalama = tablo["kusurlu_kg"].sum() / n.sum()

    # 3. Düz p-grafiğinin standart sapması (her vardiya için ayrı, n'ye bağlı).
    sigma = np.sqrt(p_ortalama * (1 - p_ortalama) / n)

    # 4-6. Vardiyalar arası dalgalanma: z değerlerinin hareketli aralığından σ_z.
    z = (p - p_ortalama) / sigma
    hareketli_aralik = z.diff().abs()   # ilk satır boş (NaN) kalır
    sigma_z = hareketli_aralik.mean() / D2   # mean() boş değeri atlar

    # 7-9. Sınırlar ve sınır dışı bilgisi.
    # kusurlu_kg ve pres_cikis_kg de döner: yorumlar ortalamaları toplamlardan hesaplar.
    sonuc = tablo[["vardiya_kodu", "tarih", "vardiya_tipi", "kusurlu_kg", "pres_cikis_kg"]].copy()
    sonuc["kusur_fire_orani"] = p
    sonuc["merkez_cizgi"] = p_ortalama
    sonuc["alt_sinir"] = (p_ortalama - 3 * sigma * sigma_z).clip(lower=0)
    sonuc["ust_sinir"] = p_ortalama + 3 * sigma * sigma_z
    sonuc["sinir_disi"] = (p > sonuc["ust_sinir"]) | (p < sonuc["alt_sinir"])
    return sonuc


def sebep_bazinda_laney_p(
    fire_kayitlari: pd.DataFrame,
    uretim: pd.DataFrame,
    vardiyalar: pd.DataFrame,
) -> pd.DataFrame:
    """Laney p′ hesabını her kusur sebebi için ayrı ayrı çalıştırır.

    fire_kayitlari: vardiya_kodu, sebep_id ve kusurlu_kg kolonları.
    uretim: vardiya başına bir satır; vardiya_kodu ve pres_cikis_kg kolonları (n).
    vardiyalar: vardiya_kodu, tarih ve vardiya_tipi kolonları.

    Dönen tabloda her vardiya-sebep çifti için bir satır vardır.
    """
    sonuclar = []
    for sebep_id, sebep_kayitlari in fire_kayitlari.groupby("sebep_id"):
        kusur = sebep_kayitlari.groupby("vardiya_kodu")["kusurlu_kg"].sum().reset_index()
        # Bütün vardiyalar kalsın; o sebep için kaydı olmayan vardiyada kusurlu kg = 0.
        veri = uretim[["vardiya_kodu", "pres_cikis_kg"]].merge(kusur, on="vardiya_kodu", how="left")
        veri["kusurlu_kg"] = veri["kusurlu_kg"].fillna(0)

        sonuc = laney_p_hesapla(veri, vardiyalar)
        sonuc.insert(1, "sebep_id", sebep_id)   # vardiya_kodu'dan sonraki kolona koy
        sonuclar.append(sonuc)
    return pd.concat(sonuclar, ignore_index=True)
