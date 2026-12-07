"""Parametre tablosundan, bir tarihte geçerli değerlerin seçimi.

Veritabanına dokunmaz: tablo veri_okuma.parametreleri_oku ile okunur, burada
yalnızca pandas ile süzülür. Her vardiya kendi tarihindeki değerleri kullanır
(örneğin 4 Nisan 2026 zammından önceki ve sonraki enerji fiyatları).
"""

import pandas as pd


def gecerli_parametreler(parametreler: pd.DataFrame, tarih) -> pd.Series:
    """tarih'te geçerli parametre değerleri; index (ad, asama), değerler float.

    parametreler: ad, asama, deger, gecerlilik_baslangic, gecerlilik_bitis kolonları.
    Geçerlilik yarı açıktır: başlangıç ≤ tarih < bitiş; bitiş boşsa hâlâ geçerli.
    Aynı (ad, aşama) için birden fazla geçerli satır varsa hata verir. Veritabanındaki
    çakışma kısıtı bunu zaten engeller; bu kontrol, tablo başka yoldan gelirse diye.
    """
    tarih = pd.Timestamp(tarih)
    baslangic = pd.to_datetime(parametreler["gecerlilik_baslangic"])
    bitis = pd.to_datetime(parametreler["gecerlilik_bitis"])   # boş satırlar NaT olur
    gecerli = parametreler[(baslangic <= tarih) & (bitis.isna() | (tarih < bitis))]

    tekrar = gecerli[gecerli.duplicated(["ad", "asama"], keep=False)]
    if not tekrar.empty:
        ciftler = sorted(set(zip(tekrar["ad"], tekrar["asama"])))
        raise ValueError(f"{tarih:%Y-%m-%d} için birden fazla geçerli değer: {ciftler}")
    # Veritabanından numeric kolon Decimal olarak gelir; hesaplar float ile yapılır.
    return gecerli.set_index(["ad", "asama"])["deger"].astype(float)
