"""Grafiklerin altındaki yorumlar: veriden kurallarla üretilen kısa metinler.

Yorumlar yalnızca "ne oldu"yu söyler, nedenini tahmin etmez. Alarm varsa en fazla
genel bir eylem önerisi içerir. LLM kullanılmaz; her kural test edilir.
"""

import pandas as pd

from analiz.bicim import VARDIYA_ADLARI, gun_ay, isaretli_tl, isaretli_yuzde, puan, sayi, tl, yuzde

SON_VARDIYA_SAYISI = 10
ESIT_ESIGI_ORAN = 0.0005   # 0,05 puandan küçük farklar "aynı düzeyde"
ESIT_ESIGI_TL = 0.5        # 0,5 TL'den küçük sapmalar "yok" sayılır
BASKINLIK_ESIGI = 2 / 3    # "Sapmanın büyük kısmı ...": büyük olan, |fiyat| + |miktar|'ın 2/3'ünden fazla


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
        cumleler.append("Değişimin hangi aşamadan geldiği için sebep tablosu ve kaybın bedeli "
                        "tablosu birlikte değerlendirilmelidir.")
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


def enerji_sapmasi_yorumu(sapma: dict | None) -> str:
    """Boşa giden enerjinin TL'si: fiyat sapması ve miktar sapması (bedel_verisi.enerji_sapmasi).

    Fiyat sapması yıllık standart fiyata (1 Ocak), miktar sapması önceki vardiyalarda kütük kg
    başına boşa giden kWh'a göredir. Neden tahmini yapılmaz.
    """
    if sapma is None:
        return "Karşılaştırma için önceki vardiya yok."
    e, g = sapma["tasiyicilar"]["elektrik"], sapma["tasiyicilar"]["dogalgaz"]
    toplam = sapma["sapma"]
    if abs(toplam) < ESIT_ESIGI_TL:
        bas = f"Boşa giden enerji {tl(sapma['gercek_tl'])}; standartla aynı düzeyde."
    else:
        bas = f"Boşa giden enerji {tl(sapma['gercek_tl'])}; standarda göre {isaretli_tl(toplam)}."
    cumleler = [bas]

    fiyat = sapma["fiyat_sapmasi"]
    if abs(fiyat) < ESIT_ESIGI_TL:
        cumleler.append("Fiyat sapması yok: birim fiyatlar yıllık standart fiyatla (1 Ocak) aynı.")
    else:
        cumleler.append(
            f"Fiyat sapması {isaretli_tl(fiyat)} (elektrik {isaretli_tl(e['fiyat_sapmasi'])}, "
            f"doğalgaz {isaretli_tl(g['fiyat_sapmasi'])}; birim fiyat yıllık standart fiyata (1 Ocak) göre "
            f"elektrik {isaretli_yuzde(e['fiyat_degisimi'])}, doğalgaz {isaretli_yuzde(g['fiyat_degisimi'])}).")

    miktar = sapma["miktar_sapmasi"]
    n = sapma["onceki_vardiya_sayisi"]
    if abs(miktar) < ESIT_ESIGI_TL:
        cumleler.append(f"Miktar sapması yok: kütük kg başına boşa giden enerji önceki {n} vardiyayla "
                        "aynı düzeyde.")
    else:
        cumleler.append(
            f"Miktar sapması {isaretli_tl(miktar)}: kütük kg başına boşa giden enerji önceki {n} "
            f"vardiyaya göre elektrikte {isaretli_yuzde(e['miktar_degisimi'])}, "
            f"doğalgazda {isaretli_yuzde(g['miktar_degisimi'])}.")

    # Hangisi baskın: büyük olan, |fiyat| + |miktar| toplamının üçte ikisinden fazlaysa.
    # ("Toplam sapmanın yarısı" kuralı aynı yöndeki sapmalarda her zaman sağlanırdı.)
    if abs(toplam) >= ESIT_ESIGI_TL:
        buyuk, ad = (fiyat, "fiyattan") if abs(fiyat) > abs(miktar) else (miktar, "miktardan")
        if abs(buyuk) > BASKINLIK_ESIGI * (abs(fiyat) + abs(miktar)):
            cumleler.append(f"Sapmanın büyük kısmı {ad}.")
    return " ".join(cumleler)


def kayip_bedeli_yorumu(tablo: pd.DataFrame, ayrinti: bool = True) -> str:
    """"Kaybın bedeli" tablosunun yorumu (bedel_verisi.kalem_tablosu, TL'ye göre sıralı).

    1. sayfada (ayrinti=False): yapısal firenin payı ve en büyük kusur kalemi.
    Ayrıntıda ayrıca (v1'deki Pareto yorumunun TL karşılığı) kusurlu firenin değişken
    kaybında ilk 3 aşamanın payı ve kg başına en pahalı kusur kalemi.
    """
    yapisal = tablo[tablo["tur"] == "yapisal"].iloc[0]
    kusur = tablo[tablo["tur"] == "kusur"]
    cumleler = [f"Değişken kaybın yapısal fireden gelen payı {yuzde(yapisal['pay'], 1)} "
                f"({tl(yapisal['degisken_tl'])}); kontrol grafikleri yalnızca kusurlu fireyi izler."]
    if kusur.empty:
        return " ".join(cumleler)

    buyuk = kusur.iloc[0]   # tablo değişken kayba göre sıralı
    pahali = kusur.loc[kusur["tl_kg"].idxmax()]
    ayni = ayrinti and pahali["kalem"] == buyuk["kalem"]
    ek = "; bu aşamada kontrol dışı sebep var" if buyuk["alarm"] else ""
    tl_kg = (f"; {sayi(buyuk['tl_kg'], 2)} TL/kg; yapısal fire {sayi(yapisal['tl_kg'], 2)} TL/kg"
             if ayni else "")
    unvan = "en büyüğü ve kg başına en pahalısı" if ayni else "en büyüğü"
    cumleler.append(f"Kusur kalemleri içinde {unvan} {buyuk['kalem']} "
                    f"({tl(buyuk['degisken_tl'])}, {yuzde(buyuk['pay'], 1)}{tl_kg}){ek}.")
    # İlk 3 aşamanın payı; 3 ya da daha az kalemde hep %100 olacağı için yazılmaz.
    if ayrinti and len(kusur) > 3:
        kusur_tl = kusur["degisken_tl"].sum()
        adlar = ", ".join(kusur["kalem"].head(3))
        cumleler.append(f"Kusurlu firenin değişken kaybında ({tl(kusur_tl)}) ilk 3 aşamanın "
                        f"({adlar}) payı {yuzde(kusur['degisken_tl'].head(3).sum() / kusur_tl, 1)}.")
    if ayrinti and not ayni:
        cumleler.append(f"Kg başına en pahalı fire {pahali['kalem']} ({sayi(pahali['tl_kg'], 2)} TL/kg; "
                        f"yapısal fire {sayi(yapisal['tl_kg'], 2)} TL/kg).")
    return " ".join(cumleler)
