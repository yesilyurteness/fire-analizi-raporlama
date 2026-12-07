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

    veri: vardiya başına bir satır; vardiya_kodu, kusurlu_kg ve payda_kg kolonları.
          payda_kg, oranın paydasıdır (n): toplam grafikte vardiyanın pres çıkışı,
          sebep grafiğinde sebebin aşamasına giren kg.
    vardiyalar: vardiya_kodu, tarih ve vardiya_tipi kolonları.

    Dönen tablo zaman sırasındadır.
    """
    # 1. Vardiyaları zaman sırasına diz: önce tarih, aynı gün içinde önce gündüz.
    tablo = veri[["vardiya_kodu", "kusurlu_kg", "payda_kg"]].merge(
        vardiyalar[["vardiya_kodu", "tarih", "vardiya_tipi"]], on="vardiya_kodu"
    )
    tablo = zaman_sirasina_diz(tablo)

    n = tablo["payda_kg"]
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
    # kusurlu_kg ve payda_kg de döner: yorumlar ortalamaları toplamlardan hesaplar.
    sonuc = tablo[["vardiya_kodu", "tarih", "vardiya_tipi", "kusurlu_kg", "payda_kg"]].copy()
    sonuc["kusur_fire_orani"] = p
    sonuc["merkez_cizgi"] = p_ortalama
    sonuc["alt_sinir"] = (p_ortalama - 3 * sigma * sigma_z).clip(lower=0)
    sonuc["ust_sinir"] = p_ortalama + 3 * sigma * sigma_z
    sonuc["sinir_disi"] = (p > sonuc["ust_sinir"]) | (p < sonuc["alt_sinir"])
    return sonuc


def sebep_bazinda_laney_p(
    fire_kayitlari: pd.DataFrame,
    asamaya_giren: pd.DataFrame,
    kusur_sebepleri: pd.DataFrame,
    vardiyalar: pd.DataFrame,
) -> pd.DataFrame:
    """Laney p′ hesabını her kusur sebebi için ayrı ayrı çalıştırır.

    Bir sebebin paydası, o sebebin aşamasına giren kg'dır: eloksal kusuru yalnızca
    eloksal rotasındaki profilden çıkabilir.

    fire_kayitlari: vardiya_kodu, sebep_id ve kusurlu_kg kolonları.
    asamaya_giren: vardiya_kodu, asama ve asamaya_giren_kg kolonları
                   (oranlar.asamaya_giren_kg_hesapla).
    kusur_sebepleri: sebep_id ve asama kolonları.
    vardiyalar: vardiya_kodu, tarih ve vardiya_tipi kolonları.

    Dönen tabloda, sebebin aşamasının çalıştığı her vardiya için bir satır vardır.
    """
    sebep_asamalari = kusur_sebepleri.set_index("sebep_id")["asama"]
    sonuclar = []
    for sebep_id, sebep_kayitlari in fire_kayitlari.groupby("sebep_id"):
        payda = (asamaya_giren.loc[asamaya_giren["asama"] == sebep_asamalari[sebep_id],
                                   ["vardiya_kodu", "asamaya_giren_kg"]]
                 .rename(columns={"asamaya_giren_kg": "payda_kg"}))
        kusur = sebep_kayitlari.groupby("vardiya_kodu")["kusurlu_kg"].sum().reset_index()
        # Yalnızca aşamanın çalıştığı vardiyalar: aşamadan profil geçmeyen vardiya
        # grafiğe hiç girmez (0 sayılmaz). Aşama çalışıp kaydı olmayan vardiyada kusurlu kg = 0.
        veri = payda.merge(kusur, on="vardiya_kodu", how="left")
        veri["kusurlu_kg"] = veri["kusurlu_kg"].fillna(0)

        sonuc = laney_p_hesapla(veri, vardiyalar)
        if sonuc.empty:   # verilen vardiyalarda aşama hiç çalışmamış
            continue
        sonuc.insert(1, "sebep_id", sebep_id)   # vardiya_kodu'dan sonraki kolona koy
        sonuclar.append(sonuc)
    if not sonuclar:
        return pd.DataFrame(columns=["vardiya_kodu", "sebep_id"])
    return pd.concat(sonuclar, ignore_index=True)
