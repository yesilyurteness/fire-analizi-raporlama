"""analiz.parametreler modülünün testleri. Veritabanı gerektirmez."""

import re
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from analiz.parametreler import gecerli_parametreler
from testler.test_veri_uretici import KUSUR_SEBEPLERI, VERITABANI


def migrasyon_parametreleri() -> pd.DataFrame:
    """Bütün migration'lardaki parametre satırlarını (ad, aşama, değer, birim, kaynak, geçerlilik)
    okur.

    Değerler elle kopyalanmaz: testler 002, 006 ... dosyalarındaki gerçek sayıları kullanır.
    """
    sql_metni = r"'((?:[^']|'')*)'"    # SQL metni; içindeki tek tırnak '' olarak yazılır
    satir = re.compile(rf"^\('([a-z_]+)', '([^']+)', ([\d.]+), {sql_metni},\s*{sql_metni},\s*{sql_metni},\s*"
                       r"'(\d{4}-\d\d-\d\d)', (null|'\d{4}-\d\d-\d\d')\)", re.M)
    kayitlar = []
    for dosya in sorted((VERITABANI / "migrasyonlar").glob("*.sql")):
        metin = dosya.read_text(encoding="utf-8")
        if "insert into parametreler" not in metin:
            continue
        for ad, asama, deger, birim, _aciklama, kaynak, bas, bit in satir.findall(metin):
            kayitlar.append((ad, asama, Decimal(deger), date.fromisoformat(bas),
                             None if bit == "null" else date.fromisoformat(bit.strip("'")),
                             birim.replace("''", "'"), kaynak.replace("''", "'")))
    return pd.DataFrame(kayitlar, columns=["ad", "asama", "deger", "gecerlilik_baslangic",
                                           "gecerlilik_bitis", "birim", "kaynak"])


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


def test_migrasyon_parametreleri_okundu():
    parametreler = migrasyon_parametreleri()
    assert len(parametreler) == 31                       # 002: 30, 006: 1
    secili = gecerli_parametreler(parametreler, date(2026, 6, 30))
    assert secili[("kutuk_cbam_dogrudan_emisyon", "Tesis geneli")] == 1.7


def test_asama_adlari_bilinen_asamalar():
    # Yazım hatası olan bir aşama adı, hesapta sessizce "parametre yok" (0) olurdu.
    asamalar = set(migrasyon_parametreleri()["asama"])
    bilinen = set(KUSUR_SEBEPLERI["asama"]) | {"Tesis geneli", "Geri ergitme"}

    assert asamalar <= bilinen, asamalar - bilinen
