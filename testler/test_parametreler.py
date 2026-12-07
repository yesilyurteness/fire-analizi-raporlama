"""analiz.parametreler modülünün testleri. Veritabanı gerektirmez."""

import re
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from analiz.parametreler import gecerli_parametreler
from testler.test_veri_uretici import KUSUR_SEBEPLERI, VERITABANI


def tablo(satirlar):
    return pd.DataFrame(satirlar, columns=["ad", "asama", "deger", "gecerlilik_baslangic",
                                           "gecerlilik_bitis"])


# 002'deki elektrik fiyatının iki dönemi gibi: zam 4 Nisan'da.
FIYAT = tablo([
    ("elektrik_fiyati", "Tesis geneli", Decimal("4.00"), date(2026, 1, 1), date(2026, 4, 4)),
    ("elektrik_fiyati", "Tesis geneli", Decimal("4.232"), date(2026, 4, 4), None),
    ("elektrik_tuketimi", "Pres", Decimal("0.30"), date(2026, 1, 1), None),
])


def test_donem_secimi_yari_acik():
    assert gecerli_parametreler(FIYAT, date(2026, 4, 3))[("elektrik_fiyati", "Tesis geneli")] == 4.00
    # Bitiş günü eski dönemin içinde değildir: 4 Nisan yeni fiyat.
    assert gecerli_parametreler(FIYAT, date(2026, 4, 4))[("elektrik_fiyati", "Tesis geneli")] == 4.232
    # Bitişi boş olan satır hâlâ geçerli.
    assert gecerli_parametreler(FIYAT, date(2026, 6, 30))[("elektrik_tuketimi", "Pres")] == 0.30


def test_degerler_float():
    secili = gecerli_parametreler(FIYAT, date(2026, 1, 5))
    assert secili.dtype == float
    assert len(secili) == 2


def test_baslangictan_once_deger_yok():
    assert gecerli_parametreler(FIYAT, date(2025, 12, 31)).empty


def test_cakisan_donem_hata_verir():
    cakisan = pd.concat([FIYAT, tablo([("elektrik_tuketimi", "Pres", Decimal("0.5"),
                                        date(2026, 3, 1), None)])], ignore_index=True)
    with pytest.raises(ValueError, match="birden fazla geçerli değer"):
        gecerli_parametreler(cakisan, date(2026, 3, 10))


def test_002_asama_adlari_bilinen_asamalar():
    # Yazım hatası olan bir aşama adı, hesapta sessizce "parametre yok" (0) olurdu.
    metin = (VERITABANI / "migrasyonlar" / "002_parametre_degerleri.sql").read_text(encoding="utf-8")
    asamalar = set(re.findall(r"^\('[a-z_]+', '([^']+)',", metin, re.M))
    bilinen = set(KUSUR_SEBEPLERI["asama"]) | {"Tesis geneli", "Geri ergitme"}

    assert len(asamalar) > 0
    assert asamalar <= bilinen, asamalar - bilinen
