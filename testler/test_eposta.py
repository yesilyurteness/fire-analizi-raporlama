"""analiz.eposta modülünün testleri: konu, gövde (düz metin ve HTML), tesis adı.

Veritabanı gerektirmez: test_rapor'daki örnek veri durumları kullanılır (alarmlı, alarmsız,
geçmişsiz). Gerçek vardiyalar (11 Mart, 18 Şubat, 1 Ocak) aynı fonksiyonla elle denendi.
"""

import html
import re

import pytest

from analiz.eposta import (
    IMZA, VARSAYILAN_TESIS_ADI, eposta_olustur, giris_cumlesi, konu, tesis_adi,
)
from testler.ornek_veri import DUZENLI, SICRAMALI
from testler.test_rapor import DURUMLAR, rapor_verisi

ALARMLI = "toplam + 1 sebep alarmı"         # 11 Ocak gece: toplam oran + kabarcık
ALARMSIZ = "alarm yok"                       # 11 Ocak gündüz
GECMISSIZ = "ilk vardiya (tek noktalı grafik)"   # 1 Ocak gündüz


@pytest.fixture(autouse=True)
def varsayilan_tesis(monkeypatch):
    monkeypatch.delenv("TESIS_ADI", raising=False)
    monkeypatch.delenv("SERVIS_ADRESI", raising=False)


def eposta(ad):
    return eposta_olustur(rapor_verisi(*DURUMLAR[ad]))


def duz(metin_html: str) -> str:
    """HTML'in görünen metni: etiketler çıkarılır, varlıklar çözülür, boşluklar teklenir."""
    govde = metin_html.split("<body", 1)[1]
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", govde.split(">", 1)[1])).split())


# --- Konu --------------------------------------------------------------------------------

@pytest.mark.parametrize("ad, beklenen", [
    (ALARMLI, "Vardiya Fire Raporu – 11 Ocak 2026 Gece (Ekip A) · 2 alarm"),
    (ALARMSIZ, "Vardiya Fire Raporu – 11 Ocak 2026 Gündüz (Ekip A)"),
    (GECMISSIZ, "Vardiya Fire Raporu – 1 Ocak 2026 Gündüz (Ekip A)"),
])
def test_konu(ad, beklenen):
    assert eposta(ad)["konu"] == beklenen


def test_gecmis_yetersizse_alarm_eki_yok():
    veri = rapor_verisi(*DURUMLAR[GECMISSIZ])
    veri["ust_alarm_sayisi"] = 3   # geçmiş yetersizken sayı ne olursa olsun yazılmaz
    assert "alarm" not in konu(veri)


# Son vardiyada kabarcık 30–34 kg'dan 2 kg'a düşer: sebep ve toplam oran alt sınırın altında.
DUSUK = [30, 34] * 10 + [30, 2]


def test_yalnizca_alt_sinir_alti_alarm_sayilmaz():
    veri = rapor_verisi(21, {1: DUSUK, 2: DUZENLI})
    e = eposta_olustur(veri)

    assert veri["toplam_yon"] == "alt" and [a["yon"] for a in veri["alarmlar"]] == ["alt"]
    assert e["konu"] == "Vardiya Fire Raporu – 11 Ocak 2026 Gece (Ekip A)"
    # (a): önce sebep, sonra toplam; neden tahmin edilmez (iyileşme ya da eksik kayıt).
    assert veri["yonetici_degerlendirmesi"][0] == (
        "Toz boya – kabarcık olağan dışı düşük; nedeni incelenmeli (gerçek iyileşme ya da eksik kayıt olabilir).")
    assert "1. Toz boya – kabarcık olağan dışı düşük" in e["metin"]
    # Rapordaki alarm sayısı kutusu ve durum bandı değişmez: iki yön de sayılır.
    assert veri["alarm_sayisi"] == 2
    assert veri["durum"]["seviye"] == "bilgi"


def test_karisik_durumda_yalnizca_ust_sinir_sayilir():
    # Kabarcık üst sınırın üstünde, boy hatası alt sınırın altında; toplam sınır içinde.
    veri = rapor_verisi(21, {1: SICRAMALI, 2: DUZENLI, 3: DUSUK})

    assert {a["sebep_adi"]: a["yon"] for a in veri["alarmlar"]} == {"kabarcık": "ust", "boy hatası": "alt"}
    assert veri["toplam_yon"] is None
    assert veri["alarm_sayisi"] == 2 and veri["ust_alarm_sayisi"] == 1
    assert eposta_olustur(veri)["konu"].endswith(" · 1 alarm")
    assert veri["yonetici_degerlendirmesi"][0].startswith("Toz boya – kabarcık: Bu vardiyada sınır dışı")


# --- Gövde -------------------------------------------------------------------------------

def test_alarmli_govde_sirasi_ve_icerigi():
    veri = rapor_verisi(*DURUMLAR[ALARMLI])
    metin = eposta_olustur(veri)["metin"]

    assert metin == (
        "Merhaba,\n\n"
        "Alüminyum Ekstrüzyon Tesisi'nin 11 Ocak 2026 tarihli gece vardiyasına (Ekip A) ait "
        "fire analizi raporu ektedir.\n\n"
        "Vardiya özeti\n"
        f"- {veri['durum']['simge']} {veri['durum']['metin']}\n"
        "- Randıman: %74,6 (ort. %79,6)\n"
        "- Kusur fire oranı: %12,24 (ort. %6,33)\n"
        "- Değişken kayıp: 7.718 TL\n"
        "- Kontrol dışı sebep sayısı: 1\n\n"
        "Yönetici değerlendirmesi\n"
        + "".join(f"{i}. {c}\n" for i, c in enumerate(veri["yonetici_degerlendirmesi"], 1))
        + "\nBu sebebi azaltmanın yıllık etkisini görmek için: senaryo analizi →\n"
        "http://localhost:8000/senaryo-analizi?tur=sebep&sebep_id=1&oran=0.5&bitis=2026-01-11\n"
        "\nRapor 4 sayfadır: 1. Vardiya özeti, 2. Sapma analizi, "
        "3. Maliyet ayrıntısı ve yöntem, 4. Kaynaklar.\n\n"
        f"--\n{IMZA}\n"
    )


def test_alarmsiz_govde():
    metin = eposta(ALARMSIZ)["metin"]

    assert "- ✓ Toplam fire ve bütün sebepler kontrol sınırları içinde." in metin
    assert "- Kontrol dışı sebep sayısı: 0" in metin
    assert "1. Kontrol dışı sebep yok." in metin
    assert "(ort. " in metin


def test_gecmissiz_govde_ortalama_yok():
    metin = eposta(GECMISSIZ)["metin"]

    assert "- Randıman: %80,0\n" in metin
    assert "- Kusur fire oranı: %5,88\n" in metin
    assert "- Kontrol dışı sebep sayısı: –\n" in metin
    assert "ort." not in metin
    # Durum simgesi "–" madde işaretinin yanında yazılmaz.
    assert "- Kontrol sınırları için yeterli geçmiş yok." in metin
    assert "- – " not in metin


@pytest.mark.parametrize("ad", [ALARMLI, ALARMSIZ, GECMISSIZ])
def test_yasak_ifadeler_yok(ad):
    e = eposta(ad)
    for alan in ("konu", "metin", "html"):
        assert "önceki vardiya yok" not in e[alan]
    # Tesis adı yalnızca TESIS_ADI'dan: başka bir ad (firma adı) şablonlarda sabit yazılı değil.
    assert duz(e["html"]).count("Tesisi") == e["metin"].count("Tesisi") == 1


@pytest.mark.parametrize("ad", [ALARMLI, ALARMSIZ, GECMISSIZ])
def test_html_ve_duz_metin_ayni_bilgi(ad):
    e = eposta(ad)
    gorunen = duz(e["html"])
    # Bağlantı adresi düz metinde ayrı satırda, HTML'de görünen metin değil href (ayrı testte).
    satirlar = [s.strip() for s in e["metin"].splitlines()
                if s.strip() and s.strip() != "--" and not s.startswith("http")]

    # Düz metnin her satırı (madde ve numara işaretleri hariç) HTML'de, aynı sırayla.
    konum = 0
    for satir in satirlar:
        icerik = re.sub(r"^(- |\d+\. )", "", satir)
        konum = gorunen.index(" ".join(icerik.split()), konum)
    # HTML'de düz metinde olmayan bir şey yok: uzunlukları (işaretler hariç) eşit.
    duz_metin = " ".join(re.sub(r"^(- |\d+\. )", "", s) for s in satirlar)
    assert len(gorunen) == len(" ".join(duz_metin.split()))


@pytest.mark.parametrize("ad, adres, metin", [
    (ALARMLI, "?tur=sebep&sebep_id=1&oran=0.5&bitis=2026-01-11",
     "Bu sebebi azaltmanın yıllık etkisini görmek için: senaryo analizi →"),
    (ALARMSIZ, "?bitis=2026-01-11", "Fire azaltma senaryolarını denemek için: senaryo analizi →"),
    (GECMISSIZ, "?bitis=2026-01-01", "Fire azaltma senaryolarını denemek için: senaryo analizi →"),
])
def test_senaryo_baglantisi(monkeypatch, ad, adres, metin):
    monkeypatch.setenv("SERVIS_ADRESI", "http://fire-sunucu:8000/")
    e = eposta(ad)
    url = "http://fire-sunucu:8000/senaryo-analizi" + adres

    # Düz metin: değerlendirmenin altında metin, altındaki satırda adres; sayfa rehberinden önce.
    assert f"\n{metin}\n{url}\n\nRapor 4 sayfadır" in e["metin"]
    # HTML: aynı metin, aynı adrese bağlantı ("&" HTML'de "&amp;" olarak kaçışlanır).
    assert f'<a href="{html.escape(url)}" style="color: #0E7490;">{metin}</a>' in e["html"]
    assert e["html"].index(metin) > e["html"].index("Yönetici değerlendirmesi")


def test_html_sade():
    h = eposta(ALARMLI)["html"]

    assert "<table" not in h and "<style" not in h and "Inter" not in h
    assert "Segoe UI" in h
    assert "<ol" in h and "<ul" in h


# --- Tesis adı ---------------------------------------------------------------------------

def test_tesis_adi_ortam_degiskeninden(monkeypatch):
    assert tesis_adi() == VARSAYILAN_TESIS_ADI
    monkeypatch.setenv("TESIS_ADI", "  ")
    assert tesis_adi() == VARSAYILAN_TESIS_ADI      # boş değer: varsayılan
    monkeypatch.setenv("TESIS_ADI", "Örnek Profil Tesisi")
    assert "Örnek Profil Tesisi'nin" in eposta(ALARMSIZ)["metin"]
    assert VARSAYILAN_TESIS_ADI not in eposta(ALARMSIZ)["metin"]


def test_giris_cumlesi_ek_kurali():
    assert giris_cumlesi("Alüminyum Ekstrüzyon Tesisi", "11 Mart 2026", "gündüz", "A") == (
        "Alüminyum Ekstrüzyon Tesisi'nin 11 Mart 2026 tarihli gündüz vardiyasına (Ekip A) ait "
        "fire analizi raporu ektedir.")
    # "i" ile bitmeyen ad: ek gerektirmeyen cümle (yanlış ek yazılmaz).
    assert giris_cumlesi("Profil Fabrikası", "11 Mart 2026", "gece", "B") == (
        "Tesis: Profil Fabrikası · 11 Mart 2026 gece vardiyası (Ekip B) fire analizi raporu ektedir.")
