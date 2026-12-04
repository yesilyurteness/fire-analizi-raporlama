"""analiz.rapor modülünün testleri: PDF oluşuyor mu ve en fazla 2 sayfaya sığıyor mu."""

import pytest

from analiz.rapor import belge_olustur, pdf_olustur
from analiz.rapor_verisi import rapor_verisi_hazirla
from testler.ornek_veri import DUZENLI, SICRAMALI, ornek_veri

EN_FAZLA_SAYFA = 2

DURUMLAR = {
    "ilk vardiya (tek noktalı grafik)": (0, None),
    "geçmiş yetersiz": (5, None),
    "alarm yok": (20, None),
    "toplam + 1 sebep alarmı": (21, None),
    # En kalabalık durum: toplam oran + 4 sebep alarmı (3 grafik + tabloda 4 satır).
    "toplam + 4 sebep alarmı": (
        21, {1: SICRAMALI, 2: DUZENLI, 3: SICRAMALI, 4: SICRAMALI, 5: SICRAMALI}
    ),
}


@pytest.mark.parametrize("ad", DURUMLAR)
def test_pdf_olusur_ve_en_fazla_iki_sayfa(tmp_path, ad):
    sira, sebep_degerleri = DURUMLAR[ad]
    kodlar, *tablolar = ornek_veri(sebep_degerleri)
    veri = rapor_verisi_hazirla(kodlar[sira], *tablolar)

    assert len(belge_olustur(veri).pages) <= EN_FAZLA_SAYFA
    yol = pdf_olustur(veri, tmp_path / "rapor.pdf")
    assert yol.read_bytes()[:4] == b"%PDF"
