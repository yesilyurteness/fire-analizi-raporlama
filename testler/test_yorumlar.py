"""analiz.yorumlar modülünün testleri: her kural tam metinle kontrol edilir."""

from datetime import date

import pandas as pd

from analiz.yorumlar import (
    alarm_ozeti, pareto_yorumu, sebep_yorumu, sinirsiz_toplam_yorumu, toplam_yorumu,
)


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
    assert alarm_ozeti(True, False, 0) == "kontrol dışı gösterge yok"
    assert alarm_ozeti(True, False, 1) == "1 fire sebebi kontrol dışı"
    assert alarm_ozeti(True, True, 0) == "toplam fire kontrol dışı"
    assert alarm_ozeti(True, True, 2) == "toplam fire + 2 sebep kontrol dışı"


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
        "Değişimin hangi aşamadan geldiği için sebep tablosu ve Pareto birlikte değerlendirilmelidir."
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


# --- Pareto ---------------------------------------------------------------------------------

def test_pareto_yorumu():
    pareto = pd.DataFrame({
        "asama": ["Toz boya", "Pres", "Eloksal", "Kesme"],
        "pay": [0.40, 0.16, 0.12, 0.10],
    })
    pareto["kumulatif_pay"] = pareto["pay"].cumsum()

    assert pareto_yorumu(pareto) == (
        "En büyük pay Toz boya aşamasında (%40,0). "
        "İlk 3 aşamanın (Toz boya, Pres, Eloksal) toplam payı %68,0."
    )
