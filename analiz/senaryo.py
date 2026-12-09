"""Senaryo (what-if): bir kalemin firesi azalırsa yıllık tasarruf, enerji, CO2 ve ROI.

Model: sağlam ürün sabit (talep aynı), o ürün daha az kütükle yapılır. Bir kalemde Δ kg
daha az fire, o kaleme kadarki aşamalarda Δ kg daha az işlenmesi demektir: Δ kg daha az
kütük alınır, Δ kg daha az hurda satılır, o aşamaya kadarki (dahil) enerji ve malzeme
harcanmaz. Diğer kalemlerin fire kg'ı değişmez (azalan kütükle onlar da çok az azalırdı;
ikinci dereceden etki, yok sayılır).

Bu yüzden bir kalemin tasarrufu = Δ kg × kalemin kg başına değerleri: raporun "Kaybın
bedeli – ayrıntı" tablosundaki TL/kg, kWh/kg ve CO2/kg. Kütle akışı yeniden hesaplanmaz.

Sebep düzeyinde azalma: sebebin vardiyadaki payı = sebep kg ÷ aşamanın kusur kg'ı. Aynı
aşamanın sebepleri rotalara aynı oranda dağıtıldığı için aşamanın kg başına değerleri
sebep için de geçerlidir.

Kapasite kazancı (fırsat, teorik üst sınır) ayrı hesaplanır; değişken tasarrufla
toplanmaz, ROI'ye girmez. Taban dönemdeki bütün vardiyalar tek bir tarihin (fiyat tarihi)
parametreleriyle hesaplanır; yıllık değer = vardiya başına ortalama × yıllık vardiya sayısı.
"""

from datetime import date

import pandas as pd

from analiz.bedel_verisi import vardiya_bedelleri
from analiz.enerji_emisyon import _deger

VARSAYILAN_TABAN_VARDIYA_SAYISI = 120   # ≈ 3 ay (günde 2 vardiya, hafta içi)
# Bundan kısa tabanda sayfa uyarı notu gösterir (hesap yapılır; kontrol grafiğindeki eşikle aynı).
KISA_TABAN_ESIGI = 20
GERI_ERGITME = "Geri ergitme"
YAPISAL_KALEM = "Yapısal fire"
TURLER = ("yapisal", "asama", "sebep")

# Kalem kalem toplanan (vardiya başına, sonra yıllık) azalmalar. Hepsi pozitif = azalma.
TOPLANANLAR = ["fire_kg", "elektrik_kwh", "dogalgaz_kwh", "co2_tesis_ici_kg",
               "co2_tedarik_zinciri_kg", "net_malzeme_tl", "elektrik_tl", "dogalgaz_tl",
               "malzeme_tl", "degisken_tasarruf_tl"]

VARSAYIM = (
    "Sağlam ürün sabit: aynı ürün daha az kütükle yapılır; azalan fire kadar daha az kütük "
    "alınır ve daha az hurda satılır. Diğer kalemlerin fire kg'ı değişmez. Tasarruf, kalemin "
    "kg başına değişken kaybıyla (net malzeme, enerji, malzeme) hesaplanır. ROI: iskontosuz "
    "basit geri ödeme; paranın zaman değeri ve yatırımın işletme maliyeti dahil değil."
)


class GecersizIstek(ValueError):
    """Senaryo isteğindeki hata (servis 422 döner). Veri hataları düz ValueError kalır (500)."""


KAPASITE_ACIKLAMASI = (
    "Fırsat maliyeti; teorik üst sınır: yapısal firenin prosesin doğası gereği kaçınılmaz "
    "kısmı da dahil. Yalnızca boşalan pres kapasitesi satılabilir ürüne dönüşürse (talep varsa) "
    "gerçekleşir. Değişken tasarrufla toplanmaz, ROI'ye ve geri ödemeye girmez."
)


# --- Taban dönem ve doğrulama --------------------------------------------------------

def taban_vardiyalarini_sec(
    vardiyalar: pd.DataFrame, baslangic: date | None = None, bitis: date | None = None,
    son_vardiya_sayisi: int = VARSAYILAN_TABAN_VARDIYA_SAYISI,
) -> list[str]:
    """Taban dönemin vardiya kodları, zaman sırasıyla (tarih, sonra gündüz/gece).

    - İkisi de verilmezse: son `son_vardiya_sayisi` vardiya.
    - Yalnızca bitis verilirse: bitis'e kadarki (dahil) son `son_vardiya_sayisi` vardiya.
      Öncesinde daha az vardiya varsa eldekilerin hepsi (hata yok). Vardiya raporundaki
      bağlantı tabanı vardiya tarihine sabitler: aynı rapor her üretildiğinde aynı taban.
    - baslangic verilirse: aralık (iki uç dahil; bitis verilmediyse sona kadar).
    """
    tarih = pd.to_datetime(vardiyalar["tarih"])
    sirali = (vardiyalar.assign(_tarih=tarih, _tip=(vardiyalar["vardiya_tipi"] != "gunduz").astype(int))
              .sort_values(["_tarih", "_tip"], kind="stable"))
    if bitis is not None:
        sirali = sirali[sirali["_tarih"] <= pd.Timestamp(bitis)]
    if baslangic is None:
        secilen = sirali.tail(son_vardiya_sayisi)   # eldeki satır azsa hepsi
    else:
        secilen = sirali[sirali["_tarih"] >= pd.Timestamp(baslangic)]
    if secilen.empty:
        raise GecersizIstek("Taban dönemde vardiya yok.")
    return secilen["vardiya_kodu"].tolist()


def varsayilan_fiyat_tarihi(taban_tarihleri: pd.Series, bitis: date | None) -> date:
    """fiyat_tarihi verilmediyse: bitis, o da yoksa taban dönemin son vardiyasının tarihi."""
    return bitis if bitis is not None else taban_tarihleri.iloc[-1].date()


def senaryo_secenekleri(vardiyalar: pd.DataFrame, kusur_sebepleri: pd.DataFrame,
                        bitis: date | None = None) -> dict:
    """Senaryo sayfasının açılır listeleri ve tarih kutularının varsayılanları.

    Aşamalar ve sebepler proses sırasıyla (sebep_id sırası). Varsayılan taban, istekte
    yalnızca bitis verildiğinde /senaryo'nun kullanacağı tabanın aynısı.
    """
    sebepler = kusur_sebepleri.sort_values("sebep_id")
    kodlar = taban_vardiyalarini_sec(vardiyalar, bitis=bitis)
    tarihler = pd.to_datetime(vardiyalar.set_index("vardiya_kodu")["tarih"])
    taban = tarihler.loc[kodlar]
    return {
        "asamalar": list(dict.fromkeys(sebepler["asama"])),
        "sebepler": [
            {"sebep_id": int(s.sebep_id), "asama": s.asama, "sebep_adi": s.sebep_adi,
             "etiket": f"{s.asama} – {s.sebep_adi}"}
            for s in sebepler.itertuples()
        ],
        "veri_araligi": {"baslangic": tarihler.min().date(), "bitis": tarihler.max().date()},
        "varsayilan_taban": {
            "baslangic": taban.iloc[0].date(),
            "bitis": taban.iloc[-1].date(),
            "vardiya_sayisi": len(kodlar),
            "fiyat_tarihi": varsayilan_fiyat_tarihi(taban, bitis),
        },
        "tam_taban_vardiya_sayisi": VARSAYILAN_TABAN_VARDIYA_SAYISI,
        "kisa_taban_esigi": KISA_TABAN_ESIGI,
    }


def degisiklikleri_dogrula(degisiklikler: list[dict], kusur_sebepleri: pd.DataFrame) -> list[dict]:
    """İstekteki değişiklikleri denetler, her birine kalem ve etiket ekler.

    Her değişiklik: tur ("yapisal", "asama", "sebep"), azalma_orani (0 < x ≤ 1); asama için
    ad, sebep için sebep_id. Aynı fire iki kez azaltılamaz: aynı kalem iki kez ya da bir
    aşama ile o aşamanın bir sebebi birlikte istenirse GecersizIstek.
    """
    if not degisiklikler:
        raise GecersizIstek("En az bir değişiklik gerekli.")
    sebepler = kusur_sebepleri.set_index("sebep_id")
    asamalar = set(kusur_sebepleri["asama"])

    sonuc, gorulen = [], set()
    for d in degisiklikler:
        tur, oran = d.get("tur"), d.get("azalma_orani")
        if tur not in TURLER:
            raise GecersizIstek(f"Bilinmeyen değişiklik türü: {tur!r}")
        if oran is None or not 0 < oran <= 1:
            raise GecersizIstek(f"azalma_orani 0'dan büyük ve en fazla 1 olmalı: {oran!r}")
        if tur == "yapisal":
            kalem, etiket, anahtar = YAPISAL_KALEM, YAPISAL_KALEM, ("yapisal",)
        elif tur == "asama":
            if d.get("ad") not in asamalar:
                raise GecersizIstek(f"Bilinmeyen aşama: {d.get('ad')!r}")
            kalem = etiket = d["ad"]
            anahtar = ("asama", kalem)
        else:
            if d.get("sebep_id") not in sebepler.index:
                raise GecersizIstek(f"Bilinmeyen sebep: {d.get('sebep_id')!r}")
            sebep = sebepler.loc[d["sebep_id"]]
            kalem, etiket = sebep["asama"], f"{sebep['asama']} – {sebep['sebep_adi']}"
            anahtar = ("sebep", d["sebep_id"])
        if anahtar in gorulen:
            raise GecersizIstek(f"Aynı kalem iki kez azaltılamaz: {etiket}")
        gorulen.add(anahtar)
        sonuc.append({**d, "kalem": kalem, "etiket": etiket})

    asama_degisenler = {d["kalem"] for d in sonuc if d["tur"] == "asama"}
    for d in sonuc:
        if d["tur"] == "sebep" and d["kalem"] in asama_degisenler:
            raise GecersizIstek(f"Aşama ve aynı aşamanın sebebi birlikte azaltılamaz: {d['etiket']}")
    return sonuc


# --- Hesap ------------------------------------------------------------------------------

def _sebep_paylari(fire_kayitlari: pd.DataFrame, kusur_sebepleri: pd.DataFrame) -> pd.Series:
    """Her (vardiya, sebep) için sebebin, aşamasının o vardiyadaki kusur kg'ı içindeki payı."""
    f = fire_kayitlari.merge(kusur_sebepleri[["sebep_id", "asama"]], on="sebep_id")
    asama_kg = f.groupby(["vardiya_kodu", "asama"])["kusurlu_kg"].transform("sum")
    pay = (f["kusurlu_kg"] / asama_kg).where(asama_kg > 0, 0.0)
    return pd.Series(pay.to_numpy(), index=pd.MultiIndex.from_frame(f[["vardiya_kodu", "sebep_id"]]))


def _vardiya_azalmasi(kod: str, b: dict, d: dict, sebep_paylari: pd.Series) -> dict:
    """Bir değişikliğin bir vardiyadaki azalmaları (TOPLANANLAR) ve CBAM/karbon paylarındaki azalma."""
    sifir = dict.fromkeys(TOPLANANLAR + ["cbam_pay", "karbon_pay"], 0.0)
    m = b["maliyet"]["kalemler"].set_index("kalem")
    e = b["enerji"]["kalemler"].set_index("kalem")
    if d["kalem"] not in m.index:            # kalemin bu vardiyada firesi yok
        return sifir
    pay = d["azalma_orani"]
    if d["tur"] == "sebep":
        pay *= sebep_paylari.get((kod, d["sebep_id"]), 0.0)

    secili = b["secili"]
    ef_e, ef_g = _deger(secili, "elektrik_emisyon_faktoru"), _deger(secili, "dogalgaz_emisyon_faktoru")
    kg = pay * m.loc[d["kalem"], "kg"]
    elektrik_kwh = pay * e.loc[d["kalem"], "elektrik_kwh"]
    dogalgaz_kwh = pay * e.loc[d["kalem"], "dogalgaz_kwh"]
    kutuk_ayak_izi = _deger(secili, "kutuk_gomulu_emisyon")
    return {
        "fire_kg": kg,
        "elektrik_kwh": elektrik_kwh,
        "dogalgaz_kwh": dogalgaz_kwh,
        "co2_tesis_ici_kg": elektrik_kwh * ef_e + dogalgaz_kwh * ef_g,
        # Daha az hurda geri ergitilir (enerji_emisyon'daki tedarik zinciri hesabıyla aynı).
        "co2_tedarik_zinciri_kg": kg * (_deger(secili, "dogalgaz_tuketimi", GERI_ERGITME) * ef_g
                                        + _deger(secili, "ergitme_kaybi_orani", GERI_ERGITME) * kutuk_ayak_izi),
        "net_malzeme_tl": pay * m.loc[d["kalem"], "net_malzeme_tl"],
        "elektrik_tl": pay * m.loc[d["kalem"], "elektrik_tl"],
        "dogalgaz_tl": pay * m.loc[d["kalem"], "dogalgaz_tl"],
        "malzeme_tl": pay * m.loc[d["kalem"], "malzeme_tl"],
        "degisken_tasarruf_tl": pay * m.loc[d["kalem"], "degisken_tl"],
        # Sağlam ürün başına göstergelerin paylarındaki azalma (payda sabit).
        "cbam_pay": kg * _deger(secili, "kutuk_cbam_dogrudan_emisyon") + dogalgaz_kwh * ef_g,
        "karbon_pay": kg * kutuk_ayak_izi + elektrik_kwh * ef_e + dogalgaz_kwh * ef_g,
    }


def _etki(azalmalar: dict[str, dict], bedeller: dict[str, dict], carpan: float, taban_degisken: float):
    """Vardiya başına azalmalardan yıllık etki ve kapasite kazancı.

    azalmalar: vardiya kodu → _vardiya_azalmasi (birden fazla değişiklik toplanmış).
    carpan: yıllık vardiya sayısı ÷ taban vardiya sayısı.
    """
    toplam = {k: sum(a[k] for a in azalmalar.values()) for k in TOPLANANLAR + ["cbam_pay", "karbon_pay"]}
    yillik = {k: toplam[k] * carpan for k in TOPLANANLAR}
    yillik["degisken_kaybin_payi"] = toplam["degisken_tasarruf_tl"] / taban_degisken

    enerjiler = [b["enerji"] for b in bedeller.values()]
    kutuk = sum(e["kutuk_kg"] for e in enerjiler)
    saglam = sum(e["saglam_kg"] for e in enerjiler)
    cbam = sum(e["cbam_tahmini_kg_kg"] * e["saglam_kg"] for e in enerjiler)
    karbon = sum(e["karbon_ayak_izi_kg_kg"] * e["saglam_kg"] for e in enerjiler)

    # Kapasite: her vardiyada sabit × fire ÷ kütük; fire ve kütük aynı Δ kadar azalır.
    kapasite_kazanci = 0.0
    for kod, b in bedeller.items():
        e, delta = b["enerji"], azalmalar[kod]["fire_kg"]
        fire = e["yapisal_fire_kg"] + e["kusurlu_kg"]
        sonra = _deger(b["secili"], "sabit_maliyet") * (fire - delta) / (e["kutuk_kg"] - delta)
        kapasite_kazanci += b["maliyet"]["kapasite_kaybi_tl"] - sonra

    def once_sonra(pay, azalma):
        return {"once": pay / saglam, "sonra": (pay - azalma) / saglam, "degisim": -azalma / saglam}

    genel = {
        "yillik": yillik,
        "randiman": {"once": saglam / kutuk, "sonra": saglam / (kutuk - toplam["fire_kg"])},
        "cbam_tahmini_kg_kg": once_sonra(cbam, toplam["cbam_pay"]),
        "karbon_ayak_izi_kg_kg": once_sonra(karbon, toplam["karbon_pay"]),
    }
    return genel, kapasite_kazanci * carpan


def _yatirim(tutar_tl: float | None, yillik_tasarruf: float) -> dict | None:
    """İskontosuz basit geri ödeme (ay) ve yıllık getiri oranı; tasarruf yoksa ikisi de None."""
    if tutar_tl is None:
        return None
    if yillik_tasarruf <= 0:
        return {"tutar_tl": tutar_tl, "geri_odeme_suresi_ay": None, "yillik_getiri_orani": None}
    return {
        "tutar_tl": tutar_tl,
        "geri_odeme_suresi_ay": tutar_tl / yillik_tasarruf * 12,
        "yillik_getiri_orani": yillik_tasarruf / tutar_tl,
    }


def senaryo_hesapla(
    degisiklikler: list[dict], vardiyalar: pd.DataFrame, pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame, kusur_sebepleri: pd.DataFrame, rota_asamalari: pd.DataFrame,
    parametreler: pd.DataFrame, baslangic: date | None = None, bitis: date | None = None,
    fiyat_tarihi: date | None = None, yatirim_tl: float | None = None,
) -> dict:
    """Senaryo sonucu: taban, her değişikliğin etkisi, toplam, kapasite ve yatırım.

    fiyat_tarihi verilmezse bitis, o da verilmediyse taban dönemin son vardiyasının tarihi.
    Hatalı istek GecersizIstek.
    """
    if yatirim_tl is not None and yatirim_tl <= 0:
        raise GecersizIstek("yatirim_tl 0'dan büyük olmalı.")
    degisiklikler = degisiklikleri_dogrula(degisiklikler, kusur_sebepleri)
    kodlar = taban_vardiyalarini_sec(vardiyalar, baslangic, bitis)
    tarihler = pd.to_datetime(vardiyalar.set_index("vardiya_kodu")["tarih"]).loc[kodlar]
    if fiyat_tarihi is None:
        fiyat_tarihi = varsayilan_fiyat_tarihi(tarihler, bitis)

    bedeller = vardiya_bedelleri(kodlar, vardiyalar, pres_calismalari, fire_kayitlari,
                                 kusur_sebepleri, rota_asamalari, parametreler,
                                 parametre_tarihi=fiyat_tarihi)
    yillik_vardiya = _deger(next(iter(bedeller.values()))["secili"], "yillik_vardiya_sayisi")
    carpan = yillik_vardiya / len(bedeller)
    taban_degisken = sum(b["maliyet"]["degisken_kayip_tl"] for b in bedeller.values())
    taban_kapasite = sum(b["maliyet"]["kapasite_kaybi_tl"] for b in bedeller.values())

    paylar = _sebep_paylari(fire_kayitlari[fire_kayitlari["vardiya_kodu"].isin(kodlar)], kusur_sebepleri)
    tekil = [{kod: _vardiya_azalmasi(kod, b, d, paylar) for kod, b in bedeller.items()}
             for d in degisiklikler]

    sonuc_degisiklikler = []
    for d, azalma in zip(degisiklikler, tekil):
        genel, kapasite = _etki(azalma, bedeller, carpan, taban_degisken)
        sonuc_degisiklikler.append({
            "tur": d["tur"], "ad": d.get("ad"), "sebep_id": d.get("sebep_id"),
            "etiket": d["etiket"], "azalma_orani": d["azalma_orani"],
            **genel, "kapasite": {"yillik_kazanc_tl": kapasite},
        })

    # Toplam: aynı vardiyadaki azalmalar toplanır (kalemler ayrık); kapasite birlikte hesaplanır.
    birlesik = {kod: {k: sum(a[kod][k] for a in tekil) for k in tekil[0][kod]} for kod in bedeller}
    toplam, kapasite = _etki(birlesik, bedeller, carpan, taban_degisken)

    return {
        "taban": {
            "baslangic": tarihler.iloc[0].date(),
            "bitis": tarihler.iloc[-1].date(),
            "vardiya_sayisi": len(bedeller),
            "fiyat_tarihi": fiyat_tarihi,
            "yillik_vardiya_sayisi": yillik_vardiya,
            "yillik_degisken_kayip_tl": taban_degisken * carpan,
            "yillik_kapasite_kaybi_tl": taban_kapasite * carpan,
        },
        "varsayim": VARSAYIM,
        "degisiklikler": sonuc_degisiklikler,
        "toplam": toplam,
        "kapasite": {"yillik_kazanc_tl": kapasite, "aciklama": KAPASITE_ACIKLAMASI},
        "yatirim": _yatirim(yatirim_tl, toplam["yillik"]["degisken_tasarruf_tl"]),
    }
