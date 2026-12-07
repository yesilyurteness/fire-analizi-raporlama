"""analiz.yorumlar modülünün testleri: her kural tam metinle kontrol edilir."""

from datetime import date

import pandas as pd

from analiz.bedel_verisi import enerji_sapmasi, kalem_tablosu
from analiz.yorumlar import (
    ALARM_YOK_CUMLESI, GECMIS_YOK_CUMLESI, TOPLAM_EYLEM_CUMLESI, alarm_ozeti,
    enerji_sapmasi_yorumu, eylem_cumlesi, kayip_bedeli_cumleleri, kayip_bedeli_yorumu,
    oncelikli_alarmlar,
    sebep_yorumu, sebep_yorumu_cumleleri, sinirsiz_toplam_yorumu, toplam_yorumu,
)
from testler.test_bedel_verisi import ONCE, ONCEKI, SONRA, ornek_bedel, sapma_bedeli


def kontrol_tablosu(kusurlu, sinir_disi=None, alt=0.0, ust=1.0):
    """n = 100 olan, zaman sırasında küçük bir kontrol tablosu.

    i. satır: 1 Ocak'tan itibaren (i // 2 + 1). gün; çift satırlar gündüz, tekler gece.
    """
    adet = len(kusurlu)
    return pd.DataFrame({
        "tarih": [date(2026, 1, i // 2 + 1) for i in range(adet)],
        "vardiya_tipi": ["gunduz" if i % 2 == 0 else "gece" for i in range(adet)],
        "kusurlu_kg": kusurlu,
        "payda_kg": 100.0,
        "kusur_fire_orani": [k / 100 for k in kusurlu],
        "alt_sinir": alt,
        "ust_sinir": ust,
        "sinir_disi": sinir_disi if sinir_disi is not None else [False] * adet,
    })


# --- Alarm kutusu -------------------------------------------------------------------

def test_alarm_ozeti():
    assert alarm_ozeti(False, False, 0) == "yeterli geçmiş yok"
    assert alarm_ozeti(True, False, 0) == "kontrol dışı sebep yok"
    assert alarm_ozeti(True, False, 1) == "1 sebep kontrol dışı"
    assert alarm_ozeti(True, True, 0) == "toplam oran kontrol dışı"
    assert alarm_ozeti(True, True, 2) == "toplam + 2 sebep kontrol dışı"


# --- Toplam grafik -------------------------------------------------------------------

def test_sinirsiz_toplam_yorumu():
    assert sinirsiz_toplam_yorumu(3, 20) == (
        "Kontrol sınırları 20 vardiyalık geçmiş oluştuktan sonra hesaplanacak (şu an: 3 vardiya)."
    )


def test_toplam_sinir_icinde_ve_yukselen():
    # Önceki 20 vardiya %5, son 10 vardiya %6.
    tablo = kontrol_tablosu([5] * 20 + [6] * 10, alt=0.03, ust=0.08)

    assert toplam_yorumu(tablo) == (
        "Bu vardiyanın kusur fire oranı (%6,00) kontrol sınırları içinde. "
        "Son 10 vardiyanın ortalaması (%6,00), önceki 20 vardiyaya (%5,00) göre 1,00 puan yüksek."
    )


def test_toplam_ayni_duzeyde():
    tablo = kontrol_tablosu([5] * 30, alt=0.03, ust=0.08)

    assert toplam_yorumu(tablo).endswith(
        "Son 10 vardiyanın ortalaması (%5,00), önceki 20 vardiyayla (%5,00) aynı düzeyde."
    )


def test_toplam_ust_sinirin_ustunde_eylem_onerir():
    # Son vardiya %10 ve sınır dışı; son 10 ortalaması (9·6 + 10) / 1000 = %6,4.
    tablo = kontrol_tablosu([5] * 20 + [6] * 9 + [10], [False] * 29 + [True], alt=0.03, ust=0.08)

    assert toplam_yorumu(tablo) == (
        "Bu vardiyanın kusur fire oranı (%10,00) üst sınırın (%8,00) üstünde. "
        "Son 10 vardiyanın ortalaması (%6,40), önceki 20 vardiyaya (%5,00) göre 1,40 puan yüksek. "
        "Değişimin hangi aşamadan geldiği için sebep tablosu ve kaybın bedeli tablosu birlikte "
        "değerlendirilmelidir."
    )


# --- Sebep grafiği ---------------------------------------------------------------------

def test_sebep_ilk_alarm():
    tablo = kontrol_tablosu([2] * 11 + [6], [False] * 11 + [True])

    assert sebep_yorumu(tablo, "Toz boya") == (
        "Bu vardiyada sınır dışı, aşamanın çalıştığı son 10 vardiyadaki ilk alarm; "
        "tekrar edip etmediği izlenmeli. "
        "Bu vardiyada oran %6,00; aşamanın çalıştığı önceki 11 vardiyanın ortalamasının "
        "(%2,00) 3,0 katı."
    )


def test_sebep_ikinci_alarm():
    # 9. satır (5 Ocak gece) ve son satır sınır dışı.
    tablo = kontrol_tablosu([2] * 9 + [6, 2, 6], [False] * 9 + [True, False, True])

    assert sebep_yorumu(tablo, "Toz boya") == (
        "Bu vardiyada sınır dışı, aşamanın çalıştığı son 10 vardiyadaki 2. alarm; "
        "tekrar edip etmediği izlenmeli. "
        # sonrası: 14 / 300 = %4,67 · öncesi: 18 / 900 = %2,00 · 2,33 kat
        "5 Ocak gece vardiyasından bu yana ortalama oran %4,67; "
        "aşamanın çalıştığı önceki 9 vardiyanın ortalamasının (%2,00) 2,3 katı. "
        "Toz boya aşamasında kök neden analizi önerilir."
    )


def test_sebep_tekrarlayan_ve_ardisik():
    # 8. satır (5 Ocak gündüz), 10. ve 11. satır sınır dışı → üst üste 2, son 10'da 3 alarm.
    tablo = kontrol_tablosu([2] * 8 + [5, 2, 5, 5], [False] * 8 + [True, False, True, True])

    assert sebep_yorumu(tablo, "Toz boya") == (
        "Üst üste 2 kez sınır dışı, aşamanın çalıştığı son 10 vardiyada 3 alarm: "
        "sapma tekrarlıyor, tek seferlik değil. "
        # sonrası: 17 / 400 = %4,25 · öncesi: 16 / 800 = %2,00 · 2,125 kat
        "5 Ocak gündüz vardiyasından bu yana ortalama oran %4,25; "
        "aşamanın çalıştığı önceki 8 vardiyanın ortalamasının (%2,00) 2,1 katı. "
        "Toz boya aşamasında kök neden analizi önerilir."
    )
    # Cümle listesi, birleştirilmiş yorumla aynı metin.
    assert " ".join(sebep_yorumu_cumleleri(tablo, "Toz boya")) == sebep_yorumu(tablo, "Toz boya")


def test_sebep_baslangic_grafikteki_ilk_alarm():
    # 14 vardiya; 3. satır (2 Ocak gece) ve son satır sınır dışı. 3. satır son 10 vardiyanın
    # dışında ama grafikte görünür: alarm sayısı 1, başlangıç yine 2 Ocak gece.
    tablo = kontrol_tablosu([2] * 3 + [6] + [2] * 9 + [6], [False] * 3 + [True] + [False] * 9 + [True])

    assert sebep_yorumu(tablo, "Toz boya") == (
        "Bu vardiyada sınır dışı, aşamanın çalıştığı son 10 vardiyadaki ilk alarm; "
        "tekrar edip etmediği izlenmeli. "
        # sonrası: 30 / 1100 = %2,73 · öncesi: 6 / 300 = %2,00 · 1,36 kat
        "2 Ocak gece vardiyasından bu yana ortalama oran %2,73; "
        "aşamanın çalıştığı önceki 3 vardiyanın ortalamasının (%2,00) 1,4 katı."
    )


def test_sebep_alt_sinirin_altinda_kok_neden_onermez():
    # Son 10 vardiyada 2 alarm, ama son vardiya alt sınırın altında: kök neden önerisi yerine
    # yalnızca inceleme önerilir.
    tablo = kontrol_tablosu([4] * 9 + [1, 4, 1], [False] * 9 + [True, False, True], alt=0.02)

    assert sebep_yorumu(tablo, "Toz boya") == (
        "Bu vardiyada sınır dışı, aşamanın çalıştığı son 10 vardiyadaki 2. alarm; "
        "tekrar edip etmediği izlenmeli. "
        # sonrası: 6 / 300 = %2,00 · öncesi: 36 / 900 = %4,00 · 0,5 kat
        "5 Ocak gece vardiyasından bu yana ortalama oran %2,00; "
        "aşamanın çalıştığı önceki 9 vardiyanın ortalamasının (%4,00) 0,5 katı. "
        "Oran olağan dışı düşük; incelenmesi önerilir."
    )


# --- Enerji maliyeti: fiyat ve miktar sapması (plandaki el örneği) ---------------------

def test_sapma_yorumu_zamdan_once():
    s = enerji_sapmasi(sapma_bedeli(1500, 85.515, 54.905, ONCE), ONCEKI)
    assert enerji_sapmasi_yorumu(s) == (
        "Boşa giden enerji 435 TL; standarda göre +16 TL. "
        "Fiyat sapması yok: birim fiyatlar yıllık standart fiyatla (1 Ocak) aynı. "
        "Miktar sapması +16 TL: kütük kg başına boşa giden enerji önceki 1 vardiyaya göre "
        "elektrikte %+3,7, doğalgazda %+4,6. "
        "Sapmanın büyük kısmı miktardan."
    )


def test_sapma_yorumu_zamdan_sonra():
    s = enerji_sapmasi(sapma_bedeli(1500, 85.515, 54.905, SONRA), ONCEKI)
    assert enerji_sapmasi_yorumu(s) == (
        "Boşa giden enerji 473 TL; standarda göre +53 TL. "
        "Fiyat sapması +37 TL (elektrik +20 TL, doğalgaz +17 TL; birim fiyat yıllık standart "
        "fiyata (1 Ocak) göre elektrik %+5,8, doğalgaz %+18,6). "
        "Miktar sapması +16 TL: kütük kg başına boşa giden enerji önceki 1 vardiyaya göre "
        "elektrikte %+3,7, doğalgazda %+4,6. "
        "Sapmanın büyük kısmı fiyattan."
    )


def test_sapma_yorumu_baskinlik_esigi():
    # Zamdan sonra: fiyat 37,19, miktar 16,15 → fiyat, toplamın (53,34) %69,7'si > 2/3: yazılır
    # (test_sapma_yorumu_zamdan_sonra). Burada önceki vardiyanın kWh'ı daha düşük:
    # miktar (85,515 − 78) × 4 + (54,905 − 50) × 1,7 = 38,40; fiyat 37,19 → büyük olan
    # toplamın (75,59) %50,8'i < 2/3: "büyük kısmı" cümlesi yazılmaz.
    s = enerji_sapmasi(sapma_bedeli(1500, 85.515, 54.905, SONRA), [sapma_bedeli(1500, 78, 50, ONCE)])
    assert enerji_sapmasi_yorumu(s) == (
        "Boşa giden enerji 473 TL; standarda göre +76 TL. "
        "Fiyat sapması +37 TL (elektrik +20 TL, doğalgaz +17 TL; birim fiyat yıllık standart "
        "fiyata (1 Ocak) göre elektrik %+5,8, doğalgaz %+18,6). "
        "Miktar sapması +38 TL: kütük kg başına boşa giden enerji önceki 1 vardiyaya göre "
        "elektrikte %+9,6, doğalgazda %+9,8."
    )


def test_sapma_yorumu_standartla_ayni():
    s = enerji_sapmasi(sapma_bedeli(3000, 165, 105, ONCE), ONCEKI)
    assert enerji_sapmasi_yorumu(s) == (
        "Boşa giden enerji 838 TL; standartla aynı düzeyde. "
        "Fiyat sapması yok: birim fiyatlar yıllık standart fiyatla (1 Ocak) aynı. "
        "Miktar sapması yok: kütük kg başına boşa giden enerji önceki 1 vardiyayla aynı düzeyde."
    )


def test_sapma_yorumu_onceki_vardiya_yok():
    assert enerji_sapmasi_yorumu(None) == "Karşılaştırma için önceki vardiya yok."


# --- Kaybın bedeli (7b/8a el örneği, 3 Nisan parametreleri) ---------------------------

def test_kayip_bedeli_yorumu_ozet_ve_ayrinti():
    t = kalem_tablosu(ornek_bedel())

    assert kayip_bedeli_yorumu(t, ayrinti=False) == (
        "Değişken kaybın yapısal fireden gelen payı %83,0 (5.970 TL); kontrol grafikleri yalnızca "
        "kusurlu fireyi izler. Kusur kalemleri içinde en büyüğü Toz boya (692 TL, %9,6)."
    )
    # Ayrıntıda (3. sayfa) yalnızca 1. sayfada olmayan bilgi: yapısal fire ve en büyük kalem
    # cümleleri yok. Pareto cümlesi (TL): kusur kalemleri 691,86 + 168,54 + 159,19 + 122,01 +
    # 79,71 = 1.221,31 TL; ilk 3 = 1.019,58 → %83,5. Ardından kg başına en pahalı kalem.
    assert kayip_bedeli_yorumu(t) == (
        "Kusurlu firenin değişken kaybında (1.221 TL) ilk 3 aşamanın (Toz boya, Eloksal, Pres) "
        "payı %83,5. Kg başına en pahalı fire Toz boya (40,70 TL/kg; yapısal fire 26,53 TL/kg)."
    )


def test_kayip_bedeli_yorumu_en_pahali_farkli_ve_alarm():
    t = pd.DataFrame({
        "tur": ["yapisal", "kusur", "kusur"],
        "kalem": ["Yapısal fire", "Toz boya", "Ahşap desen"],
        "degisken_tl": [7000.0, 2000.0, 1000.0],
        "pay": [0.7, 0.2, 0.1],
        "tl_kg": [26.6, 40.8, 61.5],
        "alarm": [False, True, False],
    })
    assert kayip_bedeli_yorumu(t) == (
        "Kg başına en pahalı fire Ahşap desen (61,50 TL/kg; yapısal fire 26,60 TL/kg)."
    )
    # 1. sayfada en büyük kalem cümlesi eksiz: alarmı (a) cümlesi söyler.
    assert kayip_bedeli_cumleleri(t, ayrinti=False)[1] == (
        "Kusur kalemleri içinde en büyüğü Toz boya (2.000 TL, %20,0).")
    # 1. sayfada en pahalı kalem cümlesi yok; 2 kusur kaleminde "ilk 3" cümlesi de yok.
    assert "Kg başına" not in kayip_bedeli_yorumu(t, ayrinti=False)
    assert "ilk 3" not in kayip_bedeli_yorumu(t)


def test_kayip_bedeli_cumleleri_ozet():
    t = kalem_tablosu(ornek_bedel())

    # Özet: (b) yapısal fire payı, (c) en büyük kusur kalemi; yönetici değerlendirmesine girer.
    assert kayip_bedeli_cumleleri(t, ayrinti=False) == [
        "Değişken kaybın yapısal fireden gelen payı %83,0 (5.970 TL); kontrol grafikleri yalnızca "
        "kusurlu fireyi izler.",
        "Kusur kalemleri içinde en büyüğü Toz boya (692 TL, %9,6).",
    ]


def test_kayip_bedeli_cumleleri_kusur_yoksa_yalnizca_yapisal():
    t = pd.DataFrame({"tur": ["yapisal"], "kalem": ["Yapısal fire"], "degisken_tl": [7000.0],
                      "pay": [1.0], "tl_kg": [26.6], "alarm": [False]})

    cumleler = kayip_bedeli_cumleleri(t, ayrinti=False)
    assert len(cumleler) == 1 and cumleler[0].startswith("Değişken kaybın yapısal fireden")
    # Ayrıntıda yeni bilgi yok: yorum boş, şablon yorum kutusunu çizmez.
    assert kayip_bedeli_cumleleri(t, ayrinti=True) == []


# --- Yönetici değerlendirmesi: eylem cümlesi (var olan cümlelerden seçilir) -------------------

def _alarm(tablo, yon="ust", sebep="kabarcık"):
    return {"asama": "Toz boya", "sebep_adi": sebep, "yon": yon,
            "yorum_cumleleri": sebep_yorumu_cumleleri(tablo, "Toz boya")}


def test_eylem_oneri_cumlesi_secilir_asama_adi_tekrarlanmaz():
    tablo = kontrol_tablosu([2] * 8 + [5, 2, 5, 5], [False] * 8 + [True, False, True, True])

    # Öneri aşamanın adını içeriyor: "Toz boya – kabarcık:" etiketi eklenmez.
    assert eylem_cumlesi(True, "ust", [_alarm(tablo)]) == (
        "Toz boya aşamasında kök neden analizi önerilir."
    )


def test_eylem_oneri_yoksa_ilk_cumle():
    tablo = kontrol_tablosu([2] * 11 + [6], [False] * 11 + [True])

    assert eylem_cumlesi(True, None, [_alarm(tablo)]) == (
        "Toz boya – kabarcık: Bu vardiyada sınır dışı, aşamanın çalıştığı son 10 vardiyadaki ilk "
        "alarm; tekrar edip etmediği izlenmeli."
    )


def test_eylem_ust_sinir_asimi_once():
    dusuk = kontrol_tablosu([4] * 9 + [1, 4, 1], [False] * 9 + [True, False, True], alt=0.02)
    yuksek = kontrol_tablosu([2] * 11 + [6], [False] * 11 + [True])
    alarmlar = [_alarm(dusuk, yon="alt", sebep="çizik"), _alarm(yuksek)]

    assert eylem_cumlesi(True, None, alarmlar).startswith("Toz boya – kabarcık: Bu vardiyada")
    # Üst sınır aşımı yok, alt sınır altı var: nedeni incelenmeli (iyileşme ya da eksik kayıt).
    assert eylem_cumlesi(True, None, alarmlar[:1]) == (
        "Toz boya – çizik olağan dışı düşük; nedeni incelenmeli (gerçek iyileşme ya da eksik kayıt olabilir)."
    )
    # Toplam üst sınırın üstündeyse alt sınır altındaki sebebe göre önceliklidir.
    assert eylem_cumlesi(True, "ust", alarmlar[:1]) == TOPLAM_EYLEM_CUMLESI


def test_eylem_yalnizca_toplam_alarm_yok_ve_gecmis_yok():
    assert eylem_cumlesi(True, "ust", []) == TOPLAM_EYLEM_CUMLESI
    assert eylem_cumlesi(True, "alt", []) == (
        "Kusur fire oranı olağan dışı düşük; nedeni incelenmeli (gerçek iyileşme ya da eksik kayıt olabilir).")
    assert eylem_cumlesi(True, None, []) == ALARM_YOK_CUMLESI == "Kontrol dışı sebep yok."
    assert eylem_cumlesi(False, None, []) == GECMIS_YOK_CUMLESI


def test_oncelikli_alarmlar_once_ust_sinir_sonra_gelen_sira():
    # Gelen sıra fazla fireye göre: alt sınır alarmı (fazla fire negatif değil de olsa) üst
    # sınır aşımlarının arkasına geçer; üst sınır aşımları kendi aralarında sırasını korur.
    alarmlar = [{"ad": "a", "yon": "alt"}, {"ad": "b", "yon": "ust"}, {"ad": "c", "yon": "ust"}]
    assert [a["ad"] for a in oncelikli_alarmlar(alarmlar)] == ["b", "c", "a"]
