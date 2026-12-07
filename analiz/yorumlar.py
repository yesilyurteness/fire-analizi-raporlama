"""Grafiklerin altındaki yorumlar: veriden kurallarla üretilen kısa metinler.

Yorumlar yalnızca "ne oldu"yu söyler, nedenini tahmin etmez. Alarm varsa en fazla
genel bir eylem önerisi içerir. LLM kullanılmaz; her kural test edilir.
"""

import pandas as pd

from analiz.bicim import VARDIYA_ADLARI, gun_ay, puan, sayi, yuzde

SON_VARDIYA_SAYISI = 10
ESIT_ESIGI_ORAN = 0.0005   # 0,05 puandan küçük farklar "aynı düzeyde"


def _ortalama(tablo: pd.DataFrame) -> float:
    """Oran ortalaması toplamlardan: Σ kusurlu / Σ payda."""
    return tablo["kusurlu_kg"].sum() / tablo["payda_kg"].sum()


def alarm_ozeti(yeterli_gecmis: bool, toplam_sinir_disi: bool, sebep_alarm_sayisi: int) -> str:
    """Alarm sayısı kutusunun altındaki açıklama."""
    if not yeterli_gecmis:
        return "yeterli geçmiş yok"
    if toplam_sinir_disi and sebep_alarm_sayisi:
        return f"toplam fire + {sebep_alarm_sayisi} sebep kontrol dışı"
    if toplam_sinir_disi:
        return "toplam fire kontrol dışı"
    if sebep_alarm_sayisi:
        return f"{sebep_alarm_sayisi} fire sebebi kontrol dışı"
    return "kontrol dışı gösterge yok"


def sinirsiz_toplam_yorumu(vardiya_sayisi: int, en_az_gecmis: int) -> str:
    """Geçmiş kısayken (sınırsız) toplam grafiğin yorumu. vardiya_sayisi raporlanan dahil."""
    return (f"Kontrol sınırları {en_az_gecmis} vardiyalık geçmiş oluştuktan sonra hesaplanacak "
            f"(şu an: {vardiya_sayisi} vardiya).")


def toplam_yorumu(tablo: pd.DataFrame) -> str:
    """Toplam kusur fire oranı grafiğinin yorumu.

    tablo: zaman sırasındaki son vardiyalar (son satır raporlanan vardiya);
    kusur_fire_orani, alt_sinir, ust_sinir, sinir_disi, kusurlu_kg, payda_kg.
    """
    son = tablo.iloc[-1]
    oran = yuzde(son["kusur_fire_orani"], 2)
    if son["kusur_fire_orani"] > son["ust_sinir"]:
        cumleler = [f"Bu vardiyanın kusur fire oranı ({oran}) üst sınırın "
                    f"({yuzde(son['ust_sinir'], 2)}) üstünde."]
    elif son["kusur_fire_orani"] < son["alt_sinir"]:
        cumleler = [f"Bu vardiyanın kusur fire oranı ({oran}) alt sınırın "
                    f"({yuzde(son['alt_sinir'], 2)}) altında."]
    else:
        cumleler = [f"Bu vardiyanın kusur fire oranı ({oran}) kontrol sınırları içinde."]

    son10 = tablo.tail(SON_VARDIYA_SAYISI)
    onceki = tablo.iloc[:-SON_VARDIYA_SAYISI]
    if len(onceki) > 0:
        a, b = _ortalama(son10), _ortalama(onceki)
        if abs(a - b) < ESIT_ESIGI_ORAN:
            cumleler.append(f"Son {SON_VARDIYA_SAYISI} vardiyanın ortalaması ({yuzde(a, 2)}), "
                            f"önceki {len(onceki)} vardiyayla ({yuzde(b, 2)}) aynı düzeyde.")
        else:
            yon = "yüksek" if a > b else "düşük"
            cumleler.append(f"Son {SON_VARDIYA_SAYISI} vardiyanın ortalaması ({yuzde(a, 2)}), "
                            f"önceki {len(onceki)} vardiyaya ({yuzde(b, 2)}) göre "
                            f"{puan(a - b, 2)} {yon}.")

    if son["sinir_disi"]:
        cumleler.append("Değişimin hangi aşamadan geldiği için sebep tablosu ve Pareto "
                        "birlikte değerlendirilmelidir.")
    return " ".join(cumleler)


def sebep_yorumu(tablo: pd.DataFrame, asama: str) -> str:
    """Alarm veren bir sebebin grafiğinin yorumu.

    tablo: o sebebin grafikte gösterilen, zaman sırasındaki son vardiyaları (son satır
    raporlanan vardiya); tarih, vardiya_tipi, sinir_disi, kusurlu_kg, payda_kg,
    kusur_fire_orani, alt_sinir.
    Alarm sayısı son 10 vardiyadan, "ne zamandan beri" ise bütün tablodan hesaplanır.

    Tablonun satırları aşamanın çalıştığı vardiyalardır (rotaya özgü aşamalar her
    vardiyada çalışmaz). Metinler bu yüzden "aşamanın çalıştığı ... vardiya" der; bu
    ifade her vardiyada çalışan ortak aşamalar için de doğrudur.
    """
    tablo = tablo.reset_index(drop=True)
    disarida = tablo["sinir_disi"].tolist()

    # 1. Kaç kez üst üste sınır dışı (sondan geriye kesintisiz) ve son 10'daki alarm sayısı.
    ardisik = 0
    for deger in reversed(disarida):
        if not deger:
            break
        ardisik += 1
    son10 = tablo.tail(SON_VARDIYA_SAYISI)
    alarm_sayisi = int(son10["sinir_disi"].sum())

    bas = (f"Üst üste {ardisik} kez sınır dışı" if ardisik >= 2
           else "Bu vardiyada sınır dışı")
    pencere = f"aşamanın çalıştığı son {SON_VARDIYA_SAYISI} vardiya"
    if alarm_sayisi == 1:
        devam = f"{pencere}daki ilk alarm; tekrar edip etmediği izlenmeli"
    elif alarm_sayisi == 2:
        devam = f"{pencere}daki 2. alarm; tekrar edip etmediği izlenmeli"
    else:
        devam = f"{pencere}da {alarm_sayisi} alarm: sapma tekrarlıyor, tek seferlik değil"
    cumleler = [f"{bas}, {devam}."]

    # 2. Ne zamandan beri, kaç kat: başlangıç = tablodaki (grafikte görünen pencere) ilk alarm.
    # Böylece yorum, grafikteki ilk kırmızı noktadan söz eder.
    baslangic = tablo.index[tablo["sinir_disi"]][0]
    sonrasi = tablo.loc[baslangic:]
    oncesi = tablo.loc[:baslangic - 1]
    if len(oncesi) > 0 and _ortalama(oncesi) > 0:
        a, b = _ortalama(sonrasi), _ortalama(oncesi)
        if baslangic == len(tablo) - 1:
            zaman = "Bu vardiyada oran"
        else:
            ilk = tablo.loc[baslangic]
            tip = VARDIYA_ADLARI[ilk["vardiya_tipi"]].lower()
            zaman = f"{gun_ay(ilk['tarih'])} {tip} vardiyasından bu yana ortalama oran"
        cumleler.append(f"{zaman} {yuzde(a, 2)}; aşamanın çalıştığı önceki {len(oncesi)} vardiyanın "
                        f"ortalamasının ({yuzde(b, 2)}) {sayi(a / b, 1)} katı.")

    # 3. Genel eylem önerisi. Oran alt sınırın altındaysa sorun varsayılmaz (iyileşme de
    # olabilir, eksik kayıt da): yalnızca incelenmesi önerilir.
    son = tablo.iloc[-1]
    if son["kusur_fire_orani"] < son["alt_sinir"]:
        cumleler.append("Oran olağan dışı düşük; incelenmesi önerilir.")
    elif alarm_sayisi >= 2:
        cumleler.append(f"{asama} aşamasında kök neden analizi önerilir.")
    return " ".join(cumleler)


def pareto_yorumu(pareto: pd.DataFrame) -> str:
    """Aşama bazında Pareto grafiğinin yorumu (pareto büyükten küçüğe sıralı)."""
    ilk = pareto.iloc[0]
    cumleler = [f"En büyük pay {ilk['asama']} aşamasında ({yuzde(ilk['pay'], 1)})."]
    adet = min(3, len(pareto))
    if adet >= 2:
        adlar = ", ".join(pareto["asama"].head(adet))
        cumleler.append(f"İlk {adet} aşamanın ({adlar}) toplam payı "
                        f"{yuzde(pareto['kumulatif_pay'].iloc[adet - 1], 1)}.")
    return " ".join(cumleler)
