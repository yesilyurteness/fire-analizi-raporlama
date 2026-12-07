"""Raporun "Kaybın bedeli" bölümlerinin hesabı: kutular, kalem tabloları, enerji sapması.

rapor_verisi gibi yalnızca pandas tabloları alır; veritabanına dokunmaz.

Karşılaştırmalar (önceki vardiyalara göre):
- Değişken kayıp, boşa giden enerji ve tesis içi CO2 kütük kg başına karşılaştırılır: toplam
  TL hacimle büyür (Nisan'dan sonra P3), oran büyümez. Kutudaki büyük sayı yine toplamdır.
- Kapasite kaybı (sabit × (1 − randıman)) ve CBAM tahmini (kg/kg) doğrudan karşılaştırılır.

Enerji sapması esnek bütçe mantığıyla: standart miktar bu vardiyanın kütüğüyle hesaplanır,
böylece hacim etkisi sapmaya girmez.
    fiyat sapması  = (P₁ − P₀) × Q₁       P₀: yıllık standart fiyat (1 Ocak'ta geçerli fiyat)
    miktar sapması = (Q₁ − Qₛ) × P₀       Qₛ = q₀ × kütük, q₀: önceki vardiyalarda Σ kWh ÷ Σ kütük
"""

from datetime import date

import pandas as pd

from analiz.enerji_emisyon import _deger, enerji_ve_emisyon_hesapla
from analiz.karsilastirma import ok_rengi, yon_belirle
from analiz.kutle_akisi import kutle_akisini_hesapla
from analiz.maliyet import maliyet_hesapla
from analiz.parametreler import gecerli_parametreler

ESIT_ESIGI_GORELI = 0.005   # %0,5'ten küçük göreli değişimler "≈"
OZET_KUSUR_KALEMI = 4       # 1. sayfadaki özet tabloda gösterilen kusur kalemi sayısı
TASIYICILAR = {"elektrik": "elektrik", "dogalgaz": "doğalgaz"}


# --- Vardiya başına hesap -----------------------------------------------------------

def vardiya_bedelleri(
    kodlar, vardiyalar: pd.DataFrame, pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame, kusur_sebepleri: pd.DataFrame,
    rota_asamalari: pd.DataFrame, parametreler: pd.DataFrame, parametre_tarihi: date | None = None,
) -> dict[str, dict]:
    """Verilen vardiyaların enerji, emisyon ve maliyet sonuçları, vardiya koduna göre.

    Her vardiya kendi tarihindeki parametrelerle hesaplanır (rapor). parametre_tarihi
    verilirse bütün vardiyalar o tarihin parametreleriyle hesaplanır (senaryo: geçmiş kg,
    güncel fiyat). Standart fiyat, kullanılan tarihin yılının 1 Ocak'ında geçerli fiyattır
    (yıllık standart fiyat).
    """
    kodlar = list(kodlar)
    akis = kutle_akisini_hesapla(
        pres_calismalari[pres_calismalari["vardiya_kodu"].isin(kodlar)],
        fire_kayitlari[fire_kayitlari["vardiya_kodu"].isin(kodlar)],
        kusur_sebepleri, rota_asamalari,
    )
    tarihler = vardiyalar.set_index("vardiya_kodu")["tarih"]

    sonuc = {}
    for kod, vardiya in akis.groupby("vardiya_kodu"):
        tarih = parametre_tarihi or tarihler[kod]
        secili = gecerli_parametreler(parametreler, tarih)
        standart = gecerli_parametreler(parametreler, date(tarih.year, 1, 1))
        enerji = enerji_ve_emisyon_hesapla(vardiya, rota_asamalari, secili)
        sonuc[kod] = {
            "secili": secili,
            "enerji": enerji,
            "maliyet": maliyet_hesapla(enerji, secili),
            "fiyat": {t: _deger(secili, f"{t}_fiyati") for t in TASIYICILAR},
            "standart_fiyat": {t: _deger(standart, f"{t}_fiyati") for t in TASIYICILAR},
        }
    return sonuc


def _degisken_tl(b: dict) -> float:
    return b["maliyet"]["degisken_kayip_tl"]


def _enerji_tl(b: dict) -> float:
    return b["maliyet"]["elektrik_tl"] + b["maliyet"]["dogalgaz_tl"]


def _co2_kg(b: dict) -> float:
    return b["enerji"]["bosa_co2_kg"]


# --- Kutular --------------------------------------------------------------------------

def _kutu(etiket, tur, deger, olcu, ortalama, iyi_yon, birim, olcu_basamak,
          karsilastirma=False, not_=None, basamak=0):
    """Bir bedel kutusu: etiket, büyük sayı ve tek satırlık alt satır ("▲ %8,7 · ort. 5,54 TL/kg").

    deger: kutudaki büyük sayı (tur: "tl", "co2" ya da "kg_kg"; basamak ondalık).
    olcu: karşılaştırılan değer (kütük kg başına ya da değerin kendisi), birimi `birim`;
    alt satırdaki ortalama bu birimle yazılır (TL/kg, kg/kg ifadesi kg başına olduğunu söyler).
    karsilastirma: ok kütük kg başına değeri karşılaştırıyorsa True.
    not_: alt satırın altındaki kısa not (kapasite: "teorik üst sınır", CBAM: birim).
    """
    fark = None if ortalama is None or ortalama == 0 else olcu / ortalama - 1
    yon = yon_belirle(fark, ESIT_ESIGI_GORELI)
    return {
        "etiket": etiket, "tur": tur, "deger": deger, "basamak": basamak,
        "karsilastirma": karsilastirma, "not": not_,
        "olcu": olcu, "ortalama": ortalama, "fark": fark, "birim": birim, "olcu_basamak": olcu_basamak,
        "yon": yon, "ok_rengi": ok_rengi(yon, iyi_yon),
    }


def bedel_kutularini_hazirla(bu: dict, onceki: list[dict]) -> list[dict]:
    """Beş bedel kutusu: değişken kayıp, boşa giden enerji, kapasite kaybı, tesis içi CO2, CBAM.

    bu, onceki: vardiya_bedelleri'nin değerleri. Ortalamalar toplamlardan hesaplanır
    (örneğin Σ TL ÷ Σ kütük kg); önceki vardiya yoksa ortalama None.
    """
    def kg_basina(deger_al, b):
        return deger_al(b) / b["enerji"]["kutuk_kg"]

    def ort_kg_basina(deger_al):
        if not onceki:
            return None
        return sum(deger_al(b) for b in onceki) / sum(b["enerji"]["kutuk_kg"] for b in onceki)

    kapasite = bu["maliyet"]["kapasite_kaybi_tl"]
    cbam = bu["enerji"]["cbam_tahmini_kg_kg"]

    # Kutular dar (≈ 31 mm): alt satır ve not tek satıra sığacak kadar kısa.
    # "Değişken kayıp ve kapasite kaybı toplanmaz", "CO2: tesis içi" kutuların altındaki satırda.
    kutular = [
        _kutu("Değişken kayıp", "tl", _degisken_tl(bu), kg_basina(_degisken_tl, bu),
              ort_kg_basina(_degisken_tl), "asagi", "TL/kg", 2, karsilastirma=True),
        _kutu("Boşa giden enerji", "tl", _enerji_tl(bu), kg_basina(_enerji_tl, bu),
              ort_kg_basina(_enerji_tl), "asagi", "TL/kg", 3, karsilastirma=True),
        _kutu("Kapasite kaybı", "tl", kapasite, kapasite,
              (sum(b["maliyet"]["kapasite_kaybi_tl"] for b in onceki) / len(onceki)) if onceki else None,
              "asagi", "TL", 0, not_="teorik üst sınır"),
        _kutu("Boşa giden CO2", "co2", _co2_kg(bu), kg_basina(_co2_kg, bu),
              ort_kg_basina(_co2_kg), "asagi", "kg/kg", 3, karsilastirma=True),
        # CBAM ortalaması sağlam ürünle ağırlıklı: Σ (gösterge × sağlam) ÷ Σ sağlam.
        _kutu("CBAM gömülü emisyon", "kg_kg", cbam, cbam,
              (sum(b["enerji"]["cbam_tahmini_kg_kg"] * b["enerji"]["saglam_kg"] for b in onceki)
               / sum(b["enerji"]["saglam_kg"] for b in onceki)) if onceki else None,
              "asagi", "", 2, not_="tahmini · kg CO2-eşd./kg", basamak=2),
    ]
    return kutular


# --- Kalem tabloları ------------------------------------------------------------------

def kalem_tablosu(bu: dict, alarmli_asamalar=()) -> pd.DataFrame:
    """Bütün kalemler (yapısal fire + kusurun oluştuğu her aşama): kg, kWh, CO2, TL, pay,
    kümülatif pay, TL/kg.

    TL'ye göre sıralı bir Pareto tablosu: değişken kayba göre büyükten küçüğe (v2'de kg Pareto
    grafiğinin yerini alır). alarm: kalemin aşamasında bu vardiyada kontrol dışı sebep var.
    """
    m = bu["maliyet"]["kalemler"]
    e = bu["enerji"]["kalemler"][["kalem", "elektrik_kwh", "dogalgaz_kwh", "co2_kg"]]
    tablo = (m[["tur", "kalem", "kg", "degisken_tl"]].merge(e, on="kalem", how="left")
             # kind="stable": eşit değerlerde sıra her çalıştırmada aynı kalsın.
             .sort_values("degisken_tl", ascending=False, kind="stable").reset_index(drop=True))
    tablo["pay"] = tablo["degisken_tl"] / tablo["degisken_tl"].sum()
    tablo["kumulatif_pay"] = tablo["pay"].cumsum()
    tablo["tl_kg"] = tablo["degisken_tl"] / tablo["kg"]
    tablo["alarm"] = (tablo["tur"] == "kusur") & tablo["kalem"].isin(list(alarmli_asamalar))
    return tablo[["tur", "kalem", "kg", "elektrik_kwh", "dogalgaz_kwh", "co2_kg",
                  "degisken_tl", "pay", "kumulatif_pay", "tl_kg", "alarm"]]


def ozet_tablosu(tablo: pd.DataFrame, kusur_sayisi: int = OZET_KUSUR_KALEMI) -> pd.DataFrame:
    """1. sayfa: yapısal fire + en büyük kusur kalemleri + "Diğer (n kalem)".

    Geriye tek kalem kalırsa "Diğer" yerine kalemin kendisi gösterilir.
    """
    yapisal = tablo[tablo["tur"] == "yapisal"]
    kusur = tablo[tablo["tur"] == "kusur"]
    if len(kusur) <= kusur_sayisi + 1:
        return tablo[["tur", "kalem", "kg", "degisken_tl", "pay", "alarm"]].reset_index(drop=True)
    kalan = kusur.iloc[kusur_sayisi:]
    diger = pd.DataFrame([{
        "tur": "diger", "kalem": f"Diğer ({len(kalan)} kalem)", "kg": kalan["kg"].sum(),
        "degisken_tl": kalan["degisken_tl"].sum(), "pay": kalan["pay"].sum(),
        "alarm": bool(kalan["alarm"].any()),
    }])
    return pd.concat([yapisal, kusur.iloc[:kusur_sayisi], diger], ignore_index=True)[
        ["tur", "kalem", "kg", "degisken_tl", "pay", "alarm"]]


def fazla_fire_bedeli(fazla_fire_kg: float, asama: str, tablo: pd.DataFrame) -> float | None:
    """Alarm tablosundaki fazla firenin değişken kayıp TL'si: fazla kg × aşamanın TL/kg'ı.

    Kapasite kaybı girmez. Aşamada bu vardiyada kusur kaydı yoksa (TL/kg bilinmiyor) None.
    """
    satir = tablo[(tablo["tur"] == "kusur") & (tablo["kalem"] == asama)]
    if satir.empty or satir["kg"].iloc[0] == 0:
        return None
    return fazla_fire_kg * satir["tl_kg"].iloc[0]


# --- Yöntem ve varsayımlar ------------------------------------------------------------

HURDA_DUYARLILIK_ORANI = 0.80   # duyarlılık: hurda değeri kütük fiyatının %80'i olsaydı


def yontem_degerleri(bu: dict) -> dict:
    """"Yöntem ve varsayımlar" bölümünün bu vardiyaya ait sayıları.

    Hurda duyarlılığı: net malzeme = fire kg × (kütük − hurda); fark değişince değişken kayıp
    yalnızca bu kalem üzerinden, doğrusal değişir.
    """
    secili, e, m = bu["secili"], bu["enerji"], bu["maliyet"]
    kutuk_fiyati, hurda = _deger(secili, "kutuk_fiyati"), _deger(secili, "hurda_degeri")
    fire_kg = e["yapisal_fire_kg"] + e["kusurlu_kg"]
    fark_duyarlilik = kutuk_fiyati * (1 - HURDA_DUYARLILIK_ORANI)
    artis = fire_kg * (fark_duyarlilik - (kutuk_fiyati - hurda))
    return {
        "kutuk_fiyati": kutuk_fiyati,
        "hurda_degeri": hurda,
        "net_tl_kg": kutuk_fiyati - hurda,
        "net_pay": m["net_malzeme_tl"] / m["degisken_kayip_tl"],
        "fire_kg": fire_kg,                                   # fark 1 TL/kg değişirse kayıp bu kadar TL
        "hurda_duyarlilik_orani": HURDA_DUYARLILIK_ORANI,
        "hurda_duyarlilik_degeri": kutuk_fiyati * HURDA_DUYARLILIK_ORANI,
        "hurda_duyarlilik_artis": artis / m["degisken_kayip_tl"],
        "ergitme_kaybi_orani": _deger(secili, "ergitme_kaybi_orani", "Geri ergitme"),
        "tedarik_dogalgaz_kwh": e["tedarik_dogalgaz_kwh"],
        "tedarik_co2_ergitme_kg": e["tedarik_co2_ergitme_kg"],
        "tedarik_co2_metal_kaybi_kg": e["tedarik_co2_metal_kaybi_kg"],
        "karbon_ayak_izi_kg_kg": e["karbon_ayak_izi_kg_kg"],
        "cbam_tahmini_kg_kg": e["cbam_tahmini_kg_kg"],
        "kapasite_kaybi_tl": m["kapasite_kaybi_tl"],
        "kapasite_yapisal_tl": m["kapasite_yapisal_tl"],
        "kapasite_kusurlu_tl": m["kapasite_kusurlu_tl"],
        "elektrik_fiyati": bu["fiyat"]["elektrik"],
        "dogalgaz_fiyati": bu["fiyat"]["dogalgaz"],
        "elektrik_emisyon_faktoru": _deger(secili, "elektrik_emisyon_faktoru"),
        "dogalgaz_emisyon_faktoru": _deger(secili, "dogalgaz_emisyon_faktoru"),
        "kutuk_gomulu_emisyon": _deger(secili, "kutuk_gomulu_emisyon"),
        "kutuk_cbam_dogrudan_emisyon": _deger(secili, "kutuk_cbam_dogrudan_emisyon"),
    }


def ek_gostergeler(y: dict) -> list[dict]:
    """3. sayfadaki "Ek göstergeler" tablosu: değişken kayba girmeyen göstergeler (yontem_degerleri)."""
    return [
        {"gosterge": "Kapasite kaybı – yapısal fire", "deger": y["kapasite_yapisal_tl"], "basamak": 0, "birim": "TL"},
        {"gosterge": "Kapasite kaybı – kusurlu fire", "deger": y["kapasite_kusurlu_tl"], "basamak": 0, "birim": "TL"},
        {"gosterge": "Tedarik zinciri – geri ergitme doğalgazı", "deger": y["tedarik_dogalgaz_kwh"],
         "basamak": 0, "birim": "kWh"},
        {"gosterge": "Tedarik zinciri – geri ergitme CO2'si", "deger": y["tedarik_co2_ergitme_kg"],
         "basamak": 0, "birim": "kg CO2"},
        {"gosterge": "Tedarik zinciri – metal kaybı CO2'si", "deger": y["tedarik_co2_metal_kaybi_kg"],
         "basamak": 0, "birim": "kg CO2-eşd."},
        {"gosterge": "Ürün karbon ayak izi (beşikten kapıya)", "deger": y["karbon_ayak_izi_kg_kg"],
         "basamak": 2, "birim": "kg CO2-eşd./kg sağlam ürün"},
        {"gosterge": "CBAM gömülü emisyon tahmini", "deger": y["cbam_tahmini_kg_kg"],
         "basamak": 2, "birim": "kg CO2-eşd./kg sağlam ürün"},
    ]


# --- Raporda gösterilen parametreler ----------------------------------------------------

# (ad, aşama, rapordaki ad, ondalık basamak, kısa kaynak). Değer, birim ve geçerlilik
# başlangıcı parametre tablosundan okunur; burada yalnızca gösterim bilgisi durur. Kısa kaynak,
# tablodaki kaynak metninin özeti (tam metin ve bağlantılar parametre tablosunda).
RAPOR_PARAMETRELERI = [
    ("elektrik_fiyati", "Tesis geneli", "Elektrik fiyatı", 3, "Varsayım (tarife doğrulanamadı)"),
    ("dogalgaz_fiyati", "Tesis geneli", "Doğalgaz fiyatı", 3, "Varsayım (tarife doğrulanamadı)"),
    ("kutuk_fiyati", "Tesis geneli", "Kütük fiyatı", 0, "Varsayım (LME + kütük primi)"),
    ("hurda_degeri", "Tesis geneli", "Hurda değeri", 0, "Varsayım (kütük fiyatının ~%85'i)"),
    ("elektrik_emisyon_faktoru", "Tesis geneli", "Elektrik emisyon faktörü", 3,
     "ETKB 2022, tüketim noktası"),
    ("dogalgaz_emisyon_faktoru", "Tesis geneli", "Doğalgaz emisyon faktörü", 3,
     "IPCC 2006, Cilt 2, Tablo 2.3"),
    ("kutuk_gomulu_emisyon", "Tesis geneli", "Kütük karbon ayak izi", 1,
     "IAI, birincil alüminyum 2023"),
    ("kutuk_cbam_dogrudan_emisyon", "Tesis geneli", "CBAM kütük doğrudan emisyonu", 3,
     "(AB) 2025/2621 Ek I; Türkiye, KN 7601"),
    ("ergitme_kaybi_orani", "Geri ergitme", "Ergitme kaybı oranı", 1,
     "Varsayım (boyalı hurdada temkinli)"),
]
FIYATLAR = ("elektrik_fiyati", "dogalgaz_fiyati")
# Oran (0–1) olarak tutulan, raporda yüzde gösterilen parametreler: 0,02 → "%2,0", birim "–".
YUZDE_GOSTERILENLER = ("ergitme_kaybi_orani",)
# Yıllık standart fiyattan sonra başlayan fiyat dönemi: taban fiyat × resmi zam oranı (002).
ZAM_KAYNAGI = "Önceki fiyat × EPDK zam oranı"


def rapor_parametreleri(parametreler: pd.DataFrame, tarih) -> list[dict]:
    """"Kaynaklar" tablosu: bu vardiyanın tarihinde geçerli parametreler.

    Enerji fiyatları yıllık standart fiyattan (1 Ocak'ta geçerli) farklıysa ikisi ayrı satırda;
    aynıysa tek satır ("= yıllık standart").
    """
    secili = gecerli_parametreler(parametreler, tarih, satirlar=True)
    standart = gecerli_parametreler(parametreler, date(tarih.year, 1, 1), satirlar=True)

    def satir(p, ad, kaynak, basamak, yuzde=False):
        return {"ad": ad, "deger": p["deger"], "basamak": basamak, "yuzde": yuzde,
                "birim": "–" if yuzde else p["birim"],
                "baslangic": p["gecerlilik_baslangic"], "kaynak": kaynak}

    satirlar = []
    for anahtar, asama, ad, basamak, kaynak in RAPOR_PARAMETRELERI:
        p = secili.loc[(anahtar, asama)]
        if anahtar not in FIYATLAR:
            satirlar.append(satir(p, ad, kaynak, basamak, anahtar in YUZDE_GOSTERILENLER))
            continue
        s = standart.loc[(anahtar, asama)]
        if p["gecerlilik_baslangic"] == s["gecerlilik_baslangic"]:
            satirlar.append(satir(p, f"{ad} (= yıllık standart)", kaynak, basamak))
        else:
            satirlar.append(satir(p, ad, ZAM_KAYNAGI, basamak))
            satirlar.append(satir(s, f"{ad} – yıllık standart", kaynak, basamak))
    return satirlar


# --- Enerji maliyeti: fiyat ve miktar sapması ------------------------------------------

def enerji_sapmasi(bu: dict, onceki: list[dict]) -> dict | None:
    """Boşa giden enerjinin TL'si, yıllık standart fiyat ve önceki vardiyalara göre sapma.

    Önceki vardiya yoksa (standart miktar hesaplanamaz) None.
    """
    if not onceki:
        return None
    kutuk = bu["enerji"]["kutuk_kg"]
    onceki_kutuk = sum(b["enerji"]["kutuk_kg"] for b in onceki)

    tasiyicilar = {}
    for t in TASIYICILAR:
        q1 = bu["enerji"][f"bosa_{t}_kwh"]
        p1, p0 = bu["fiyat"][t], bu["standart_fiyat"][t]
        q0 = sum(b["enerji"][f"bosa_{t}_kwh"] for b in onceki) / onceki_kutuk
        qs = q0 * kutuk
        tasiyicilar[t] = {
            "ad": TASIYICILAR[t],
            "bosa_kwh": q1, "fiyat": p1, "standart_fiyat": p0,
            "gercek_tl": q1 * p1,
            "standart_tl": qs * p0,
            "fiyat_sapmasi": (p1 - p0) * q1,
            "miktar_sapmasi": (q1 - qs) * p0,
            "fiyat_degisimi": p1 / p0 - 1,                       # standart fiyata göre
            "miktar_degisimi": q1 / qs - 1 if qs > 0 else None,  # kütük kg başına kWh, öncekilere göre
        }
    toplam = {k: sum(v[k] for v in tasiyicilar.values())   # ad, kWh ve fiyat toplanmaz
              for k in ["gercek_tl", "standart_tl", "fiyat_sapmasi", "miktar_sapmasi"]}
    return {
        **toplam,
        "sapma": toplam["gercek_tl"] - toplam["standart_tl"],
        "onceki_vardiya_sayisi": len(onceki),
        "tasiyicilar": tasiyicilar,
    }
