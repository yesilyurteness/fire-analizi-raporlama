"""Vardiya raporunda gösterilecek bütün değerlerin hesabı.

Veritabanına, dosyaya ve grafik kütüphanesine dokunmaz; yalnızca pandas
tabloları alır. Bu yüzden küçük örnek verilerle test edilebilir.
"""

import pandas as pd

from analiz.bicim import VARDIYA_ADLARI, tarih_metni, yuzde
from analiz.kontrol_grafigi import laney_p_hesapla, sebep_bazinda_laney_p, zaman_sirasina_diz
from analiz.oranlar import asamaya_giren_kg_hesapla, vardiya_oranlarini_hesapla
from analiz.yorumlar import (
    SON_VARDIYA_SAYISI, alarm_ozeti, pareto_yorumu, sebep_yorumu, sinirsiz_toplam_yorumu,
    toplam_yorumu,
)

EN_AZ_GECMIS = 20                 # sınır hesabı için en az vardiya (raporlanan dahil);
                                  # sebep grafiğinde: aşamanın çalıştığı en az vardiya
KARSILASTIRMA_VARDIYA_SAYISI = 30 # özet kutularındaki ortalama: önceki 30 vardiya
GRAFIK_VARDIYA_SAYISI = 30        # kontrol grafiklerinde gösterilen son vardiya sayısı
EN_FAZLA_SEBEP_GRAFIGI = 3        # 2 sayfaya sığması için gösterilen sebep grafiği sayısı
ESIT_ESIGI_ORAN = 0.0005          # 0,05 puandan küçük oran farkları "≈"
ESIT_ESIGI_KG = 0.005             # %0,5'ten küçük kg değişimleri "≈"


# --- Özet kutuları ---------------------------------------------------------------

def yon_belirle(fark: float | None, esik: float) -> str | None:
    """Farkın yönü: ▲ arttı, ▼ azaldı, ≈ eşik altında; fark yoksa None."""
    if fark is None:
        return None
    if abs(fark) < esik:
        return "≈"
    return "▲" if fark > 0 else "▼"


def ok_rengi(yon: str | None, iyi_yon: str | None) -> str:
    """Okun renk anahtarı ("iyi yön" mantığı).

    iyi_yon: "yukari" (artış iyi), "asagi" (azalış iyi) veya None (nötr gösterge).
    """
    if iyi_yon is None or yon not in ("▲", "▼"):
        return "yardimci"   # gri: nötr gösterge, "≈" ya da karşılaştırma yok
    iyi_mi = (yon == "▲") == (iyi_yon == "yukari")
    return "iyi" if iyi_mi else "kritik"


def ozet_kutularini_hazirla(
    oranlar: pd.DataFrame, vardiya_kodu: str, onceki_kodlar: list[str]
) -> list[dict]:
    """Dört özet kutusu: vardiyanın değeri, önceki vardiyaların ortalaması ve fark.

    Ortalama oranlar toplamlardan hesaplanır (örneğin Σ kusurlu / Σ pres çıkışı).
    """
    bu = oranlar.loc[vardiya_kodu]
    onceki = oranlar.loc[onceki_kodlar]

    if len(onceki) > 0:
        t = onceki[["kutuk_giris_kg", "pres_cikis_kg", "yapisal_fire_kg",
                    "kusurlu_kg", "saglam_urun_kg"]].sum()
        ortalama = {
            "kutuk_giris_kg": t["kutuk_giris_kg"] / len(onceki),
            "randiman": t["saglam_urun_kg"] / t["kutuk_giris_kg"],
            "yapisal_fire_orani": t["yapisal_fire_kg"] / t["kutuk_giris_kg"],
            "kusur_fire_orani": t["kusurlu_kg"] / t["pres_cikis_kg"],
        }
    else:
        ortalama = dict.fromkeys(
            ["kutuk_giris_kg", "randiman", "yapisal_fire_orani", "kusur_fire_orani"]
        )

    kutular = []
    # Kütük girişi: fark yüzde değişim olarak; iyi ya da kötü yönü yok.
    ort = ortalama["kutuk_giris_kg"]
    fark = None if ort is None else bu["kutuk_giris_kg"] / ort - 1
    yon = yon_belirle(fark, ESIT_ESIGI_KG)
    kutular.append({
        "etiket": "Kütük girişi", "tur": "kg", "deger": bu["kutuk_giris_kg"], "ortalama": ort,
        "fark": fark, "yon": yon, "ok_rengi": ok_rengi(yon, None), "basamak": 1,
    })
    # Oranlar: fark yüzde puanı olarak.
    for kolon, etiket, basamak, iyi_yon in [
        ("randiman", "Randıman", 1, "yukari"),
        ("yapisal_fire_orani", "Yapısal fire oranı", 1, "asagi"),
        ("kusur_fire_orani", "Kusur fire oranı", 2, "asagi"),
    ]:
        ort = ortalama[kolon]
        fark = None if ort is None else bu[kolon] - ort
        yon = yon_belirle(fark, ESIT_ESIGI_ORAN)
        kutular.append({
            "etiket": etiket, "tur": "oran", "deger": bu[kolon], "ortalama": ort,
            "fark": fark, "yon": yon, "ok_rengi": ok_rengi(yon, iyi_yon), "basamak": basamak,
        })
    return kutular


# --- Durum bandı -----------------------------------------------------------------

def _sebep_metni(alarmlar: list[dict]) -> str | None:
    """Alarm veren sebepleri tek cümlelik metne çevirir."""
    if not alarmlar:
        return None
    adlar = [f"{a['asama']} – {a['sebep_adi']}" for a in alarmlar]
    if len(alarmlar) == 1:
        kez = alarmlar[0]["son_alarm_sayisi"]
        tekrar = "ilk kez" if kez == 1 else f"{kez}. kez"
        return (f"{adlar[0]} kontrol dışı, bu aşamanın çalıştığı son {SON_VARDIYA_SAYISI} "
                f"vardiyada {tekrar}")
    if len(alarmlar) == 2:
        return f"{adlar[0]} ve {adlar[1]} kontrol dışı"
    return f"{adlar[0]}, {adlar[1]} ve {len(alarmlar) - 2} sebep daha kontrol dışı"


def _ad_listesi(adlar: list[str]) -> str:
    """["a"] → "a", ["a", "b"] → "a ve b", ["a", "b", "c"] → "a, b ve c"."""
    if len(adlar) == 1:
        return adlar[0]
    return ", ".join(adlar[:-1]) + " ve " + adlar[-1]


def durum_bandi_olustur(
    yeterli_gecmis: bool, toplam: dict | None, alarmlar: list[dict]
) -> dict:
    """Kurallara dayalı durum bandı: seviye (renk), simge ve tek cümlelik metin.

    Seviyeler, önem sırasıyla: kritik (toplam oran üst sınırın üstünde), dikkat (bir
    sebep üst sınırın üstünde), bilgi (toplam ya da bir sebep alt sınırın altında;
    ayrıca geçmiş yetersizken), iyi (sınır dışı gösterge yok).
    Alt sınırın altı sorun sayılmaz ama olağan dışıdır: iyileşme de olabilir, eksik
    kayıt da. Bant nedenini tahmin etmez, yalnızca incelenmesini önerir.
    toplam: raporlanan vardiyanın kusur_fire_orani, alt_sinir, ust_sinir, sinir_disi.
    alarmlar: her biri asama, sebep_adi, son_alarm_sayisi ve yon ("ust" / "alt").
    """
    if not yeterli_gecmis:
        return {"seviye": "bilgi", "simge": "–",
                "metin": "Kontrol sınırları için yeterli geçmiş yok."}

    oran = toplam["kusur_fire_orani"]
    toplam_yuksek = toplam["sinir_disi"] and oran > toplam["ust_sinir"]
    toplam_dusuk = toplam["sinir_disi"] and not toplam_yuksek
    yuksek_sebepler = [a for a in alarmlar if a["yon"] == "ust"]
    dusukler = [f"{a['asama']} – {a['sebep_adi']}" for a in alarmlar if a["yon"] == "alt"]
    if toplam_dusuk:
        dusukler.insert(0, f"toplam kusur fire oranı ({yuzde(oran, 2)}; "
                           f"alt sınır {yuzde(toplam['alt_sinir'], 2)})")

    if toplam_yuksek:
        seviye, simge = "kritik", "●"
    elif yuksek_sebepler:
        seviye, simge = "dikkat", "▲"
    elif dusukler:
        seviye, simge = "bilgi", "▼"
    else:
        return {"seviye": "iyi", "simge": "✓",
                "metin": "Toplam fire ve bütün sebepler kontrol sınırları içinde."}

    parcalar = []
    if toplam_yuksek:
        parcalar.append(f"Toplam kusur fire oranı kontrol dışı ({yuzde(oran, 2)}; "
                        f"üst sınır {yuzde(toplam['ust_sinir'], 2)})")
    elif not toplam_dusuk:
        parcalar.append("Toplam fire normal")
    sebep_metni = _sebep_metni(yuksek_sebepler)
    if sebep_metni:
        parcalar.append(sebep_metni)
    if dusukler:
        parcalar.append(f"{_ad_listesi(dusukler)} olağan dışı düşük, incelenmesi önerilir")
    metin = "; ".join(parcalar)
    return {"seviye": seviye, "simge": simge, "metin": metin[0].upper() + metin[1:] + "."}


# --- Pareto (aşama bazında) ----------------------------------------------------------

def pareto_hesapla(sebep_kg: pd.DataFrame, alarmlar: list[dict]) -> pd.DataFrame:
    """Kusurlu fireyi aşamaya göre toplar, büyükten küçüğe dizer; pay ve kümülatif payı ekler.

    sebep_kg: asama ve kusurlu_kg kolonları (sebep başına bir satır).
    alarm_notu: aşamada alarm veren sebep varsa "(alarm: kabarcık)", yoksa boş.
    Çubuk rengi değişmez: aşamanın toplamı değil, içindeki bir sebep kontrol dışıdır.
    """
    kolonlar = ["asama", "kusurlu_kg", "pay", "kumulatif_pay", "alarm_notu"]
    if sebep_kg.empty or sebep_kg["kusurlu_kg"].sum() == 0:
        return pd.DataFrame(columns=kolonlar)

    tablo = (sebep_kg.groupby("asama", as_index=False)["kusurlu_kg"].sum()
             # kind="stable": eşit değerlerde sıra her çalıştırmada aynı kalsın.
             .sort_values("kusurlu_kg", ascending=False, kind="stable")
             .reset_index(drop=True))
    tablo["pay"] = tablo["kusurlu_kg"] / tablo["kusurlu_kg"].sum()
    tablo["kumulatif_pay"] = tablo["pay"].cumsum()

    alarm_adlari = {}
    for a in alarmlar:
        alarm_adlari.setdefault(a["asama"], []).append(a["sebep_adi"])
    tablo["alarm_notu"] = [
        f"(alarm: {', '.join(alarm_adlari[asama])})" if asama in alarm_adlari else ""
        for asama in tablo["asama"]
    ]
    return tablo[kolonlar]


# --- Rapor verisinin tamamı --------------------------------------------------------

def rapor_verisi_hazirla(
    vardiya_kodu: str,
    vardiyalar: pd.DataFrame,
    pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame,
    kusur_sebepleri: pd.DataFrame,
    rota_asamalari: pd.DataFrame,
) -> dict:
    """Bir vardiyanın raporunda gösterilecek bütün değerleri hazırlar.

    Kontrol sınırları yalnızca raporlanan vardiya ve öncesindeki vardiyalarla
    hesaplanır; gelecekteki veri kullanılmaz.
    """
    # Raporlanan vardiya ve öncesi (zaman sırasıyla).
    sirali = zaman_sirasina_diz(vardiyalar)
    konum = sirali.index[sirali["vardiya_kodu"] == vardiya_kodu][0]
    gecmis = sirali.loc[:konum]
    vardiya = sirali.loc[konum]
    onceki_kodlar = list(gecmis["vardiya_kodu"].iloc[:-1].tail(KARSILASTIRMA_VARDIYA_SAYISI))

    oranlar = vardiya_oranlarini_hesapla(pres_calismalari, fire_kayitlari)

    # Bu vardiyanın sebep bazında kusurlu kg'ı.
    bu_fire = fire_kayitlari[fire_kayitlari["vardiya_kodu"] == vardiya_kodu]
    sebep_kg = (bu_fire.groupby("sebep_id")["kusurlu_kg"].sum().reset_index()
                .merge(kusur_sebepleri, on="sebep_id"))

    veri = {
        "vardiya_kodu": vardiya_kodu,
        "tarih_metni": tarih_metni(vardiya["tarih"]),
        "vardiya_adi": VARDIYA_ADLARI[vardiya["vardiya_tipi"]],
        "ekip": vardiya["ekip"],
        "kutular": ozet_kutularini_hazirla(oranlar, vardiya_kodu, onceki_kodlar),
        "yeterli_gecmis": len(gecmis) >= EN_AZ_GECMIS,
        "toplam_sinir_disi": False,
        "alarmlar": [],
        "kontrol_tablosu": None,
        "toplam_yorumu": None,
    }
    toplam = None

    if veri["yeterli_gecmis"]:
        # Toplam kusur fire oranı: payda vardiyanın toplam pres çıkışı (son satır raporlanan vardiya).
        uretim = oranlar.reset_index().rename(columns={"pres_cikis_kg": "payda_kg"})
        toplam_tablo = laney_p_hesapla(uretim, gecmis)
        toplam = toplam_tablo.iloc[-1].to_dict()
        veri["toplam_sinir_disi"] = bool(toplam["sinir_disi"])
        veri["kontrol_tablosu"] = toplam_tablo.tail(GRAFIK_VARDIYA_SAYISI)
        veri["toplam_yorumu"] = toplam_yorumu(veri["kontrol_tablosu"])

        # Sebep bazında: payda sebebin aşamasına giren kg; bu vardiyada sınır dışı olan sebepler.
        asamaya_giren = asamaya_giren_kg_hesapla(pres_calismalari, rota_asamalari)
        sebep_tablo = sebep_bazinda_laney_p(fire_kayitlari, asamaya_giren, kusur_sebepleri, gecmis)
        bu_kg = sebep_kg.set_index("sebep_id")["kusurlu_kg"]
        sebep_adlari = kusur_sebepleri.set_index("sebep_id")

        alarmlar = []
        for sebep_id, tablo in sebep_tablo.groupby("sebep_id"):
            son = tablo.iloc[-1]   # her sebebin tablosu zaman sırasında
            # Aşama bu vardiyada çalışmadıysa son satır önceki bir vardiyadır: o
            # vardiyanın alarmı bu raporda gösterilmez.
            if son["vardiya_kodu"] != vardiya_kodu:
                continue
            # Toplamdaki 20 vardiya kuralı her sebebe kendi nokta sayısıyla uygulanır
            # (polisaj gibi aşamalar vardiyaların ancak bir kısmında çalışır).
            if len(tablo) < EN_AZ_GECMIS:
                continue
            if not son["sinir_disi"]:
                continue
            asama = sebep_adlari.loc[sebep_id, "asama"]
            grafik_tablosu = tablo.tail(GRAFIK_VARDIYA_SAYISI)
            alarmlar.append({
                "sebep_id": sebep_id,
                "asama": asama,
                "sebep_adi": sebep_adlari.loc[sebep_id, "sebep_adi"],
                "kusur_fire_orani": son["kusur_fire_orani"],
                # Üst sınır aşımı alarmdır; alt sınırın altı olağan dışı düşüktür (bilgi).
                "yon": "ust" if son["kusur_fire_orani"] > son["ust_sinir"] else "alt",
                "alt_sinir": son["alt_sinir"],
                "ust_sinir": son["ust_sinir"],
                # Merkez çizgide beklenen fireye göre fazlası (alt sınır alarmında negatif).
                # son["payda_kg"]: bu vardiyada sebebin aşamasına giren kg.
                "fazla_fire_kg": bu_kg.get(sebep_id, 0.0) - son["merkez_cizgi"] * son["payda_kg"],
                # Bu raporun sınırlarıyla, raporlanan vardiya dahil son 10 vardiyada alarm sayısı.
                "son_alarm_sayisi": int(tablo["sinir_disi"].tail(SON_VARDIYA_SAYISI).sum()),
                "grafik_tablosu": grafik_tablosu,
                "yorum": sebep_yorumu(grafik_tablosu, asama),
            })
        alarmlar.sort(key=lambda a: a["fazla_fire_kg"], reverse=True)
        veri["alarmlar"] = alarmlar
    else:
        # Sınırlar güvenilir değil: yalnızca eldeki vardiyaların oranı (sınır kolonları yok).
        oran = oranlar["kusur_fire_orani"].rename_axis("vardiya_kodu").reset_index()
        veri["kontrol_tablosu"] = (
            gecmis[["vardiya_kodu", "tarih", "vardiya_tipi"]].merge(oran, on="vardiya_kodu")
            .tail(GRAFIK_VARDIYA_SAYISI)   # gecmis zaman sırasında; merge sırayı korur
        )
        veri["toplam_yorumu"] = sinirsiz_toplam_yorumu(len(gecmis), EN_AZ_GECMIS)

    veri["sebep_grafikleri"] = veri["alarmlar"][:EN_FAZLA_SEBEP_GRAFIGI]
    veri["grafiksiz_alarm_sayisi"] = len(veri["alarmlar"]) - len(veri["sebep_grafikleri"])
    veri["alarm_sayisi"] = len(veri["alarmlar"]) + int(veri["toplam_sinir_disi"])
    veri["alarm_ozeti"] = alarm_ozeti(
        veri["yeterli_gecmis"], veri["toplam_sinir_disi"], len(veri["alarmlar"])
    )
    veri["durum"] = durum_bandi_olustur(veri["yeterli_gecmis"], toplam, veri["alarmlar"])
    veri["pareto"] = pareto_hesapla(sebep_kg, veri["alarmlar"])
    veri["pareto_yorumu"] = pareto_yorumu(veri["pareto"]) if len(veri["pareto"]) else None
    return veri
