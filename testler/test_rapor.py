"""analiz.rapor modülünün testleri: PDF oluşuyor mu, en fazla 3 sayfaya sığıyor mu ve
1. sayfa yönetici özetini (ayrıntı olmadan) içeriyor mu."""

from datetime import timedelta

import pytest

from analiz.rapor import belge_olustur, pdf_olustur
from analiz.rapor_verisi import rapor_verisi_hazirla
from testler.ornek_veri import DUZENLI, SICRAMALI, ornek_veri

EN_FAZLA_SAYFA = 3

# En kalabalık durum: toplam oran + 4 sebep alarmı (2 grafik + tabloda 4 satır).
KALABALIK = {1: SICRAMALI, 2: DUZENLI, 3: SICRAMALI, 4: SICRAMALI, 5: SICRAMALI}

DURUMLAR = {
    "ilk vardiya (tek noktalı grafik)": (0, None, 0),
    "geçmiş yetersiz": (5, None, 0),
    "alarm yok": (20, None, 0),
    "toplam + 1 sebep alarmı": (21, None, 0),
    "toplam + 4 sebep alarmı": (21, KALABALIK, 0),
    # Örnek verinin tarihleri Nisan'a kaydırılır: zamdan sonra, fiyat sapmalı.
    "toplam + 4 sebep alarmı, zamdan sonra": (21, KALABALIK, 100),
}


def rapor_verisi(sira, sebep_degerleri=None, gun_kaydir=0):
    kodlar, vardiyalar, *tablolar = ornek_veri(sebep_degerleri)
    vardiyalar = vardiyalar.assign(tarih=vardiyalar["tarih"] + timedelta(days=gun_kaydir))
    return rapor_verisi_hazirla(kodlar[sira], vardiyalar, *tablolar)


def sayfa_metni(sayfa) -> str:
    """Bir sayfadaki bütün metin, boşluklarla birleştirilmiş (satır sonları tek boşluk)."""
    parcalar = [kutu.text for kutu in sayfa._page_box.descendants() if hasattr(kutu, "text")]
    return " ".join(" ".join(parcalar).split())


@pytest.mark.parametrize("ad", DURUMLAR)
def test_pdf_olusur_ve_en_fazla_uc_sayfa(tmp_path, ad):
    veri = rapor_verisi(*DURUMLAR[ad])

    assert len(belge_olustur(veri).pages) <= EN_FAZLA_SAYFA
    yol = pdf_olustur(veri, tmp_path / "rapor.pdf")
    assert yol.read_bytes()[:4] == b"%PDF"


@pytest.mark.parametrize("ad", ["alarm yok", "toplam + 4 sebep alarmı, zamdan sonra"])
def test_ilk_sayfa_yonetici_ozeti(ad):
    sayfalar = belge_olustur(rapor_verisi(*DURUMLAR[ad])).pages
    ilk, son = sayfa_metni(sayfalar[0]), sayfa_metni(sayfalar[-1])

    # Ne oldu, bedeli ne, nereye bakmalı: hepsi 1. sayfada.
    for ifade in ["Üretim ve fire", "Alarm sayısı", "Kaybın bedeli", "Değişken kayıp",
                  "Boşa giden enerji", "Kapasite kaybı", "fırsat maliyeti", "ok: kütük kg başına",
                  "Boşa giden CO2", "CO2: tesis içi", "CBAM gömülü emisyon tahmini", "Alarm veren sebepler",
                  "Kaybın bedeli – özet", "Yapısal fire"]:
        assert ifade in ilk, ifade
    # Ayrıntı 1. sayfada değil. Altbilgide "Laney p′ kontrol grafiği", kutu notunda "Yöntem ve
    # varsayımlar" (atıf) geçer: bölüm başlıkları ve yöntem bölümünün içeriği aranır.
    for ifade in ["Kusur fire oranı – Laney", "Fire aşamaları – Pareto", "Kaybın bedeli – ayrıntı",
                  "Enerji maliyeti –", "Hurda değeri duyarlılığı", "Kaynaklar:"]:
        assert ifade not in ilk, ifade
    # Yöntem ve varsayımlar son sayfada.
    assert "Yöntem ve varsayımlar" in son
    assert "Teorik üst sınır" in son
    assert "yıllık standart fiyat" in son.lower()


def test_zamdan_sonra_fiyat_sapmasi_raporda():
    veri = rapor_verisi(*DURUMLAR["toplam + 4 sebep alarmı, zamdan sonra"])

    assert veri["enerji_sapmasi"]["fiyat_sapmasi"] > 0
    assert "Fiyat sapması +" in veri["sapma_yorumu"]
    # Alarm tablosunda fazla firenin bedeli değişken kayıp TL/kg ile.
    kalemler = {s["kalem"]: s for s in veri["kalemler"]}
    for a in veri["alarmlar"]:
        assert a["fazla_fire_tl"] == pytest.approx(a["fazla_fire_kg"] * kalemler[a["asama"]]["tl_kg"])
