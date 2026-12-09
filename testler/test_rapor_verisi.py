"""analiz.rapor_verisi modülünün testleri. Veritabanı gerektirmez."""

import pandas as pd
import pytest

from datetime import date

from analiz.rapor_verisi import (
    BAGLANTI_METNI_GENEL, BAGLANTI_METNI_SEBEP, durum_bandi_olustur, ok_rengi, rapor_verisi_hazirla,
    senaryo_baglantisi, servis_adresi, yon_belirle,
)
from testler.ornek_veri import DUZENLI, SICRAMALI, ornek_veri


def rapor(sira, sebep_degerleri=None, gun_sayisi=11):
    """Örnek veride sıradaki (0'dan başlayan) vardiyanın rapor verisini hazırlar."""
    kodlar, *tablolar = ornek_veri(sebep_degerleri, gun_sayisi)
    return rapor_verisi_hazirla(kodlar[sira], *tablolar)


def kutu(veri, etiket):
    return next(k for k in veri["kutular"] if k["etiket"] == etiket)


# --- Özet kutuları -----------------------------------------------------------------

def test_ozet_degerler_ve_ilk_vardiyada_ortalama_yok():
    veri = rapor(0)   # kusurlu = 30 + 20 = 50

    assert veri["tarih_metni"] == "1 Ocak 2026"
    assert kutu(veri, "Randıman")["deger"] == pytest.approx(0.80)            # (850 − 50) / 1000
    assert kutu(veri, "Yapısal fire oranı")["deger"] == pytest.approx(0.15)
    assert kutu(veri, "Kusur fire oranı")["deger"] == pytest.approx(50 / 850)
    assert kutu(veri, "Randıman")["ortalama"] is None
    assert kutu(veri, "Randıman")["yon"] is None


def test_onceki_ortalama_vardiyanin_kendisini_icermez():
    veri = rapor(21)   # bu vardiya: 80 + 24 = 104 kg; önceki 21 vardiya: 670 + 460 = 1130 kg

    kusur = kutu(veri, "Kusur fire oranı")
    assert kusur["deger"] == pytest.approx(104 / 850)
    assert kusur["ortalama"] == pytest.approx(1130 / (21 * 850))
    assert kusur["yon"] == "▲"

    randiman = kutu(veri, "Randıman")
    assert randiman["ortalama"] == pytest.approx((21 * 850 - 1130) / (21 * 1000))
    assert randiman["yon"] == "▼"

    assert kutu(veri, "Kütük girişi")["yon"] == "≈"   # her vardiyada 1000 kg


def test_onceki_ortalama_en_fazla_30_vardiya():
    # 40 vardiya: ilk 9'unda sebep 1 = 100 kg, sonra 30 kg. Son vardiyanın önceki
    # 30 vardiyası (9-38) yalnızca 30 kg'lık vardiyalardır.
    degerler = {1: [100] * 9 + [30] * 31, 2: [20] * 40}
    veri = rapor(39, degerler, gun_sayisi=20)

    assert kutu(veri, "Kusur fire oranı")["ortalama"] == pytest.approx(50 / 850)


def test_yon_belirle():
    assert yon_belirle(None, 0.0005) is None
    assert yon_belirle(0.0004, 0.0005) == "≈"
    assert yon_belirle(0.001, 0.0005) == "▲"
    assert yon_belirle(-0.001, 0.0005) == "▼"


def test_ok_rengi_iyi_yon():
    # Randıman: artış iyi.
    assert ok_rengi("▲", "yukari") == "iyi"
    assert ok_rengi("▼", "yukari") == "kritik"
    # Fire oranları: azalış iyi.
    assert ok_rengi("▲", "asagi") == "kritik"
    assert ok_rengi("▼", "asagi") == "iyi"
    # Nötr gösterge, "≈" ve karşılaştırma yok: gri.
    assert ok_rengi("▲", None) == "yardimci"
    assert ok_rengi("≈", "asagi") == "yardimci"
    assert ok_rengi(None, "yukari") == "yardimci"


def test_kutularda_ok_renkleri():
    veri = rapor(21)   # kusur fire arttı, randıman düştü, kütük girişi aynı

    assert kutu(veri, "Kusur fire oranı")["ok_rengi"] == "kritik"
    assert kutu(veri, "Randıman")["ok_rengi"] == "kritik"
    assert kutu(veri, "Kütük girişi")["ok_rengi"] == "yardimci"


# --- Alarmlar ----------------------------------------------------------------------

def test_yetersiz_gecmiste_alarm_hesaplanmaz():
    veri = rapor(18)   # 19 vardiyalık geçmiş < 20

    assert veri["yeterli_gecmis"] is False
    assert veri["alarmlar"] == []
    assert veri["sebep_grafikleri"] == []
    assert veri["durum"]["seviye"] == "bilgi"
    assert veri["alarm_ozeti"] == "yeterli geçmiş yok"


def test_yetersiz_gecmiste_sinirsiz_toplam_tablosu():
    kodlar = ornek_veri()[0]
    veri = rapor(18)   # 19 vardiyalık geçmiş

    tablo = veri["kontrol_tablosu"]
    # Eldeki 19 vardiya, zaman sırasında; son satır raporlanan vardiya.
    assert tablo["vardiya_kodu"].tolist() == kodlar[:19]
    assert tablo["kusur_fire_orani"].iloc[0] == pytest.approx(50 / 850)
    # Sınır kolonları yok: grafikte bant, merkez ve alarm noktası çizilmez.
    assert not {"alt_sinir", "ust_sinir", "merkez_cizgi", "sinir_disi"} & set(tablo.columns)
    assert veri["toplam_yorumu"] == (
        "Kontrol sınırları 20 vardiyalık geçmiş oluştuktan sonra hesaplanacak (şu an: 19 vardiya)."
    )


def test_ilk_vardiyada_tek_satirlik_tablo():
    veri = rapor(0)

    assert len(veri["kontrol_tablosu"]) == 1
    assert veri["toplam_yorumu"].endswith("(şu an: 1 vardiya).")


def test_gelecek_veri_kullanilmaz():
    kodlar = ornek_veri()[0]
    veri = rapor(20)   # 21 vardiyalık geçmiş; sıçrama bir sonraki vardiyada

    tablo = veri["kontrol_tablosu"]
    assert len(tablo) == 21
    assert tablo["vardiya_kodu"].iloc[-1] == kodlar[20]
    assert veri["alarm_sayisi"] == 0
    assert veri["durum"]["seviye"] == "iyi"
    assert veri["alarm_ozeti"] == "kontrol dışı sebep yok"
    assert veri["yonetici_degerlendirmesi"][0] == "Kontrol dışı sebep yok."


def test_sicrama_alarm_ve_fazla_fire():
    veri = rapor(21)   # sebep 1 = 80 kg

    assert [a["sebep_adi"] for a in veri["alarmlar"]] == ["kabarcık"]
    assert veri["toplam_sinir_disi"] is True        # 80 + 24 = 104 kg toplamda da dışarıda
    assert veri["alarm_sayisi"] == 2
    assert veri["durum"]["seviye"] == "kritik"
    assert veri["alarm_ozeti"] == "toplam + 1 sebep kontrol dışı"
    # Merkez çizgi = Σ kusurlu / Σ n = 750 / (22 · 850) → beklenen = 850 · merkez = 750 / 22
    assert veri["alarmlar"][0]["fazla_fire_kg"] == pytest.approx(80 - 750 / 22)   # ≈ 45,9 kg
    # Yorumlar rapora bağlı: toplam grafiğin ve sebep grafiğinin altında.
    assert veri["toplam_yorumu"].startswith("Bu vardiyanın kusur fire oranı (%12,24) üst sınırın")
    assert veri["alarmlar"][0]["yorum"].startswith(
        "Bu vardiyada sınır dışı, aşamanın çalıştığı son 10 vardiyadaki ilk alarm")
    # Yönetici değerlendirmesi: (a) alarm ve eylem, (b) yapısal fire payı, (c) en büyük kusur kalemi;
    # var olan cümlelerden seçilir.
    degerlendirme = veri["yonetici_degerlendirmesi"]
    assert len(degerlendirme) == 3
    assert degerlendirme[0] == ("Toz boya – kabarcık: Bu vardiyada sınır dışı, aşamanın çalıştığı "
                                "son 10 vardiyadaki ilk alarm; tekrar edip etmediği izlenmeli.")
    assert degerlendirme[1].startswith("Değişken kaybın yapısal fireden gelen payı")
    assert degerlendirme[2].startswith("Kusur kalemleri içinde en büyüğü")
    assert "Değişken kaybın yapısal fireden" not in veri["kayip_yorumu"]


def test_son_10_vardiyadaki_alarm_sayisi():
    iki_sicrama = [30, 34] * 9 + [30, 80, 30, 80]   # 19. ve 21. sıradaki vardiyalarda sıçrama
    veri = rapor(21, {1: iki_sicrama, 2: DUZENLI})

    assert veri["alarmlar"][0]["son_alarm_sayisi"] == 2
    assert veri["durum"]["metin"].endswith(
        "kabarcık kontrol dışı, bu aşamanın çalıştığı son 10 vardiyada 2. kez.")


def test_en_fazla_bir_sebep_grafigi_degerlendirmedeki_sebep():
    veri = rapor(21, {1: SICRAMALI, 2: DUZENLI, 3: SICRAMALI, 4: SICRAMALI, 5: SICRAMALI})

    assert len(veri["alarmlar"]) == 4
    assert len(veri["sebep_grafikleri"]) == 1
    assert veri["grafiksiz_alarm_sayisi"] == 3
    # Grafiği çizilen sebep, yönetici değerlendirmesinin (a) cümlesindeki sebep.
    a = veri["sebep_grafikleri"][0]
    eylem = veri["yonetici_degerlendirmesi"][0]
    assert eylem.startswith(f"{a['asama']} – {a['sebep_adi']}:") or eylem in a["yorum_cumleleri"]
    assert veri["alarm_ozeti"] == "toplam + 4 sebep kontrol dışı"


# --- Rotalar: aşamanın çalışmadığı vardiyalar ---------------------------------------

def asamasiz_rota_ekle(pres, fire, sebepler, rota_asamalari, asama, vardiya_kodlari):
    """Verilen vardiyaların pres çalışmalarını, `asama`dan geçmeyen bir rotaya alır.

    O aşamanın sebeplerinin bu vardiyalardaki kayıtları da silinir (aşama çalışmadı).
    """
    yeni_rota = f"{asama}siz"
    rota_asamalari = pd.concat(
        [rota_asamalari, rota_asamalari[rota_asamalari["asama"] != asama].assign(rota=yeni_rota)],
        ignore_index=True,
    )
    pres = pres.copy()
    pres.loc[pres["vardiya_kodu"].isin(vardiya_kodlari), "rota"] = yeni_rota
    asama_sebepleri = sebepler.loc[sebepler["asama"] == asama, "sebep_id"]
    fire = fire[~(fire["sebep_id"].isin(asama_sebepleri) & fire["vardiya_kodu"].isin(vardiya_kodlari))]
    return pres, fire, rota_asamalari


def test_asama_calismadiysa_onceki_vardiyanin_alarmi_gosterilmez():
    # Eloksal – askı izi (sebep 4): 20. sıradaki vardiyada sıçrama.
    kodlar, vardiyalar, pres, fire, sebepler, rota, param = ornek_veri(
        {1: DUZENLI, 4: [30, 34] * 10 + [80, 30]})
    # Kontrol: sıçrama kendi vardiyasının raporunda alarm veriyor.
    onceki = rapor_verisi_hazirla(kodlar[20], vardiyalar, pres, fire, sebepler, rota, param)
    assert "askı izi" in [a["sebep_adi"] for a in onceki["alarmlar"]]

    # 21. vardiyada eloksal çalışmadı: askı izi tablosunun son satırı 20. vardiyadır.
    pres, fire, rota = asamasiz_rota_ekle(pres, fire, sebepler, rota, "Eloksal", [kodlar[21]])
    veri = rapor_verisi_hazirla(kodlar[21], vardiyalar, pres, fire, sebepler, rota, param)

    assert "askı izi" not in [a["sebep_adi"] for a in veri["alarmlar"]]


def test_fazla_fire_asamaya_giren_kg_ile_hesaplanir():
    kodlar, vardiyalar, pres, fire, sebepler, rota, param = ornek_veri()   # kabarcık 21. vardiyada 80 kg
    # 21. vardiyaya toz boyadan geçmeyen ikinci bir pres çalışması (850 kg) eklenir:
    # vardiyanın pres çıkışı 1700 kg, toz boyaya giren yine 850 kg.
    boyasiz = rota[rota["asama"] != "Toz boya"].assign(rota="Boyasız")
    ek = pd.DataFrame({"vardiya_kodu": [kodlar[21]], "rota": ["Boyasız"], "kutuk_giris_kg": [1000.0],
                       "pres_cikis_kg": [850.0], "yapisal_fire_kg": [150.0]})
    veri = rapor_verisi_hazirla(kodlar[21], vardiyalar, pd.concat([pres, ek], ignore_index=True),
                                fire, sebepler, pd.concat([rota, boyasiz], ignore_index=True), param)

    kabarcik = next(a for a in veri["alarmlar"] if a["sebep_adi"] == "kabarcık")
    # Merkez = 750 / (22 · 850); beklenen = merkez × 850 = 750 / 22.
    # (Pres çıkışıyla hesaplansaydı 80 − 750 / 11 ≈ 11,8 kg olurdu.)
    assert kabarcik["fazla_fire_kg"] == pytest.approx(80 - 750 / 22)


def test_sebep_basina_en_az_20_nokta():
    # Kabarcık ve askı izi aynı sıçramalı veriye sahip; ama eloksal ilk 5 vardiyada
    # çalışmadı: askı izinin 17 noktası var (< 20), alarm vermez. Kabarcığın 22 noktası var.
    kodlar, vardiyalar, pres, fire, sebepler, rota, param = ornek_veri(
        {1: SICRAMALI, 2: DUZENLI, 4: SICRAMALI})
    pres, fire, rota = asamasiz_rota_ekle(pres, fire, sebepler, rota, "Eloksal", kodlar[:5])

    veri = rapor_verisi_hazirla(kodlar[21], vardiyalar, pres, fire, sebepler, rota, param)

    adlar = [a["sebep_adi"] for a in veri["alarmlar"]]
    assert "kabarcık" in adlar
    assert "askı izi" not in adlar


# --- Durum bandı (kurallar) --------------------------------------------------------

NORMAL_TOPLAM = {"kusur_fire_orani": 0.05, "alt_sinir": 0.04, "ust_sinir": 0.06, "sinir_disi": False}


DUSUK_TOPLAM = {"kusur_fire_orani": 0.035, "alt_sinir": 0.04, "ust_sinir": 0.06, "sinir_disi": True}


def alarm(asama, sebep_adi, son_alarm_sayisi=1, yon="ust"):
    return {"asama": asama, "sebep_adi": sebep_adi, "son_alarm_sayisi": son_alarm_sayisi,
            "yon": yon}


def test_durum_iyi():
    durum = durum_bandi_olustur(True, NORMAL_TOPLAM, [])
    assert durum["seviye"] == "iyi"
    assert durum["simge"] == "✓"
    assert durum["metin"] == "Toplam fire ve bütün sebepler kontrol sınırları içinde."


def test_durum_dikkat_tek_sebep():
    durum = durum_bandi_olustur(True, NORMAL_TOPLAM, [alarm("Toz boya", "kabarcık", 4)])
    assert durum["seviye"] == "dikkat"
    assert durum["simge"] == "▲"
    assert durum["metin"] == ("Toplam fire normal; Toz boya – kabarcık kontrol dışı, "
                              "bu aşamanın çalıştığı son 10 vardiyada 4. kez.")


def test_durum_dikkat_ilk_kez():
    durum = durum_bandi_olustur(True, NORMAL_TOPLAM, [alarm("Toz boya", "kabarcık", 1)])
    assert durum["metin"].endswith("bu aşamanın çalıştığı son 10 vardiyada ilk kez.")


def test_durum_dikkat_uc_sebep():
    alarmlar = [alarm("Toz boya", "kabarcık"), alarm("Pres", "kalıp izi"), alarm("Kesme", "boy hatası")]
    durum = durum_bandi_olustur(True, NORMAL_TOPLAM, alarmlar)
    assert durum["metin"] == ("Toplam fire normal; Toz boya – kabarcık, Pres – kalıp izi "
                              "ve 1 sebep daha kontrol dışı.")


def test_durum_kritik():
    toplam = {"kusur_fire_orani": 0.062, "alt_sinir": 0.04, "ust_sinir": 0.06, "sinir_disi": True}
    durum = durum_bandi_olustur(True, toplam, [])
    assert durum["seviye"] == "kritik"
    assert durum["simge"] == "●"
    assert durum["metin"] == "Toplam kusur fire oranı kontrol dışı (%6,20; üst sınır %6,00)."


def test_durum_toplam_alt_sinirin_altinda_bilgi():
    durum = durum_bandi_olustur(True, DUSUK_TOPLAM, [])
    assert durum["seviye"] == "bilgi"
    assert durum["simge"] == "▼"
    assert durum["metin"] == ("Toplam kusur fire oranı (%3,50; alt sınır %4,00) olağan dışı düşük, "
                              "incelenmesi önerilir.")


def test_durum_sebep_alt_sinirin_altinda_bilgi():
    durum = durum_bandi_olustur(True, NORMAL_TOPLAM, [alarm("Eloksal", "askı izi", yon="alt")])
    assert durum["seviye"] == "bilgi"
    assert durum["metin"] == ("Toplam fire normal; Eloksal – askı izi olağan dışı düşük, "
                              "incelenmesi önerilir.")


def test_durum_toplam_dusuk_ama_sebep_yuksek_dikkat():
    # Üst sınır aşımı daha önemli: seviye dikkat; düşük toplam yine metinde.
    durum = durum_bandi_olustur(True, DUSUK_TOPLAM, [alarm("Toz boya", "kabarcık", 2)])
    assert durum["seviye"] == "dikkat"
    assert durum["metin"] == (
        "Toz boya – kabarcık kontrol dışı, bu aşamanın çalıştığı son 10 vardiyada 2. kez; "
        "toplam kusur fire oranı (%3,50; alt sınır %4,00) olağan dışı düşük, incelenmesi önerilir.")


def test_durum_kritik_ve_dusuk_sebep():
    toplam = {"kusur_fire_orani": 0.062, "alt_sinir": 0.04, "ust_sinir": 0.06, "sinir_disi": True}
    alarmlar = [alarm("Toz boya", "kabarcık"), alarm("Eloksal", "askı izi", yon="alt"),
                alarm("Polisaj", "çizik", yon="alt")]
    durum = durum_bandi_olustur(True, toplam, alarmlar)
    assert durum["seviye"] == "kritik"
    assert durum["metin"] == (
        "Toplam kusur fire oranı kontrol dışı (%6,20; üst sınır %6,00); "
        "Toz boya – kabarcık kontrol dışı, bu aşamanın çalıştığı son 10 vardiyada ilk kez; "
        "Eloksal – askı izi ve Polisaj – çizik olağan dışı düşük, incelenmesi önerilir.")


def test_alt_sinir_alarmi_uctan_uca():
    # Sebep 1: 21 vardiya 30/34 kg, sonra 2 kg → hem sebep hem toplam alt sınırın altında.
    veri = rapor(21, {1: [30, 34] * 10 + [30, 2], 2: DUZENLI})

    assert [(a["sebep_adi"], a["yon"]) for a in veri["alarmlar"]] == [("kabarcık", "alt")]
    assert veri["toplam_sinir_disi"] is True
    assert veri["durum"]["seviye"] == "bilgi"
    # Toplam: (2 + 24) / 850 = %3,06.
    assert veri["durum"]["metin"] == ("Toplam kusur fire oranı (%3,06; alt sınır %3,44) ve "
                                      "Toz boya – kabarcık olağan dışı düşük, incelenmesi önerilir.")
    assert veri["alarmlar"][0]["fazla_fire_kg"] < 0
    assert veri["alarmlar"][0]["yorum"].endswith("Oran olağan dışı düşük; incelenmesi önerilir.")


# --- Senaryo bağlantısı --------------------------------------------------------------

ADRES = "http://localhost:8000/senaryo-analizi"
TARIH = date(2026, 3, 11)


@pytest.fixture
def varsayilan_adres(monkeypatch):
    monkeypatch.delenv("SERVIS_ADRESI", raising=False)


@pytest.mark.parametrize("deger, beklenen", [
    (None, "http://localhost:8000"),
    ("", "http://localhost:8000"),
    ("http://10.0.0.5:8000/", "http://10.0.0.5:8000"),   # sondaki "/" çift "//" yapmasın
    (" http://fire-sunucu:8000 ", "http://fire-sunucu:8000"),
])
def test_servis_adresi_ortam_degiskeninden(monkeypatch, deger, beklenen):
    if deger is None:
        monkeypatch.delenv("SERVIS_ADRESI", raising=False)
    else:
        monkeypatch.setenv("SERVIS_ADRESI", deger)
    assert servis_adresi() == beklenen


def test_ust_sinir_alarminda_oncelikli_sebep_secili(varsayilan_adres):
    # Öncelikli alarm: önce üst sınır aşımı (sıra fazla fireye göre; alt sınır altı önde olsa da).
    alarmlar = [{"sebep_id": 4, "yon": "alt"}, {"sebep_id": 7, "yon": "ust"}, {"sebep_id": 2, "yon": "ust"}]
    assert senaryo_baglantisi(alarmlar, TARIH) == {
        "url": f"{ADRES}?tur=sebep&sebep_id=7&oran=0.5&bitis=2026-03-11", "metin": BAGLANTI_METNI_SEBEP}


@pytest.mark.parametrize("alarmlar", [
    [],                                   # alarm yok ya da yalnızca toplam oran alarmı
    [{"sebep_id": 4, "yon": "alt"}],      # yalnızca alt sınır altı: "azaltma" anlamsız
])
def test_ust_sinir_alarmi_yoksa_varsayilan_sayfa(varsayilan_adres, alarmlar):
    assert senaryo_baglantisi(alarmlar, TARIH) == {
        "url": f"{ADRES}?bitis=2026-03-11", "metin": BAGLANTI_METNI_GENEL}


def test_bitis_vardiya_tarihi_timestamp_de_olabilir(varsayilan_adres):
    assert senaryo_baglantisi([], pd.Timestamp("2026-03-11"))["url"].endswith("?bitis=2026-03-11")


def test_rapor_verisinde_baglanti(varsayilan_adres):
    # Örnek veride son vardiyada sebep 1 (Toz boya – kabarcık) sıçrar; 11 Ocak.
    alarmli = rapor(21)["senaryo_baglantisi"]
    assert alarmli["url"] == f"{ADRES}?tur=sebep&sebep_id=1&oran=0.5&bitis=2026-01-11"
    alarmsiz = rapor(21, {1: DUZENLI, 2: DUZENLI})["senaryo_baglantisi"]
    assert alarmsiz["url"] == f"{ADRES}?bitis=2026-01-11"
    # Geçmiş yetersizken de bağlantı var (varsayılan sayfa).
    assert rapor(0)["senaryo_baglantisi"]["url"] == f"{ADRES}?bitis=2026-01-01"
