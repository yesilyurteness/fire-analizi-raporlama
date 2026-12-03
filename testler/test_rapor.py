"""analiz.rapor modülünün testleri. Veritabanı gerektirmez.

Test verisi: 22 vardiya, her vardiyada tek pres (kütük 1000, çıkış 850,
yapısal 150) ve iki sebep. Sebep 1 son vardiyada sıçrama yapar (80 kg).
"""

from datetime import date

import pandas as pd
import pytest

from analiz.rapor import pdf_olustur, rapor_verisi_hazirla

SEBEP_1 = [30, 34] * 10 + [30, 80]   # son vardiyada sıçrama
SEBEP_2 = [20, 24] * 11              # düzenli


def ornek_veri():
    """22 vardiyalık küçük bir veri seti hazırlar; vardiya kodlarını da döndürür."""
    satirlar = []
    for gun in range(1, 12):
        for tip in ["gunduz", "gece"]:
            satirlar.append((f"202601{gun:02d}-{tip}", date(2026, 1, gun), tip, "A"))
    vardiyalar = pd.DataFrame(satirlar, columns=["vardiya_kodu", "tarih", "vardiya_tipi", "ekip"])
    kodlar = list(vardiyalar["vardiya_kodu"])

    pres = pd.DataFrame({
        "vardiya_kodu": kodlar, "kutuk_giris_kg": 1000.0,
        "pres_cikis_kg": 850.0, "yapisal_fire_kg": 150.0,
    })
    fire = pd.DataFrame(
        [(kod, 1, SEBEP_1[i]) for i, kod in enumerate(kodlar)]
        + [(kod, 2, SEBEP_2[i]) for i, kod in enumerate(kodlar)],
        columns=["vardiya_kodu", "sebep_id", "kusurlu_kg"],
    )
    sebepler = pd.DataFrame(
        [(1, "Toz boya", "kabarcık"), (2, "Pres", "kalıp izi")],
        columns=["sebep_id", "asama", "sebep_adi"],
    )
    return kodlar, vardiyalar, pres, fire, sebepler


def rapor(sira):
    """Test verisinde sıradaki (0'dan başlayan) vardiyanın rapor verisini hazırlar."""
    kodlar, vardiyalar, pres, fire, sebepler = ornek_veri()
    return rapor_verisi_hazirla(kodlar[sira], vardiyalar, pres, fire, sebepler)


def test_ozet_oranlar():
    veri = rapor(0)   # kusurlu = 30 + 20 = 50

    assert veri["tarih_metni"] == "1 Ocak 2026"
    assert veri["vardiya_adi"] == "Gündüz"
    assert veri["saglam_urun_kg"] == pytest.approx(800)          # 850 − 50
    assert veri["randiman"] == pytest.approx(0.80)               # 800 / 1000
    assert veri["yapisal_fire_orani"] == pytest.approx(0.15)     # 150 / 1000
    assert veri["kusur_fire_orani"] == pytest.approx(50 / 850)


def test_en_cok_fire_buyukten_kucuge():
    veri = rapor(0)   # sebep 1: 30 kg, sebep 2: 20 kg

    assert [s["sebep_adi"] for s in veri["en_cok_fire"]] == ["kabarcık", "kalıp izi"]


def test_yetersiz_gecmiste_alarm_hesaplanmaz():
    veri = rapor(18)   # 19 vardiyalık geçmiş < 20

    assert veri["yeterli_gecmis"] is False
    assert veri["alarmlar"] == []
    assert veri["alarm_sayisi"] == 0
    assert veri["kontrol_tablosu"] is None


def test_gelecek_veri_kullanilmaz():
    kodlar = ornek_veri()[0]
    veri = rapor(20)   # 21 vardiyalık geçmiş; sıçrama bir sonraki vardiyada

    assert veri["yeterli_gecmis"] is True
    tablo = veri["kontrol_tablosu"]
    assert len(tablo) == 21                               # 22. vardiya dahil edilmedi
    assert tablo["vardiya_kodu"].iloc[-1] == kodlar[20]   # son satır raporlanan vardiya
    assert veri["alarm_sayisi"] == 0


def test_sicrama_alarm_verir():
    veri = rapor(21)   # sebep 1 = 80 kg

    assert [a["sebep_adi"] for a in veri["alarmlar"]] == ["kabarcık"]   # sebep 2 alarm vermez
    assert veri["toplam_sinir_disi"] is True    # 80 + 24 = 104 kg toplamda da dışarıda
    assert veri["alarm_sayisi"] == 2


@pytest.mark.parametrize("sira", [21, 5])   # alarmlı ve geçmişi yetersiz iki durum
def test_pdf_olusur(tmp_path, sira):
    yol = pdf_olustur(rapor(sira), tmp_path / "rapor.pdf")

    assert yol.read_bytes()[:4] == b"%PDF"
