"""README görsellerini, sayılarını ve üretilen bloklarını yazar (tekrar çalıştırılabilir).

Veritabanından yalnızca okur; analiz modülünün fonksiyonlarını kullanır, hesap tekrar yazılmaz.
Çıktılar:
- docs/gorseller/p_ve_laney_p.png ve rapor_sayfa_1..4.png (renk paleti ve Inter fontu).
  docs/gorseller/ekran/ altındaki elle alınmış ekran görüntülerine dokunulmaz.
- docs/uretilen/sayilar.json: README'deki sayılar; her biri değeri, metni ve kaynağıyla.
- README.md'deki "rotalar" bloğu (rota_asamalari'ndan mermaid şeması) ve
  docs/parametreler.md'deki "parametreler" bloğu (parametreler tablosunun bütün satırları).

Kullanım (proje klasöründe): python docs/gorselleri_uret.py
Gerekenler: requirements-docs.txt (pypdfium2: PDF sayfalarını PNG'ye çevirir), çalışan veritabanı.
"""

import json
import logging
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

PROJE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJE))
logging.disable(logging.WARNING)   # WeasyPrint'in adım logları

import matplotlib.pyplot as plt   # noqa: E402
import numpy as np   # noqa: E402
import pandas as pd   # noqa: E402
import pypdfium2 as pdfium   # noqa: E402
from matplotlib.ticker import FuncFormatter   # noqa: E402
from PIL import Image   # noqa: E402

from analiz import bicim   # noqa: E402
from analiz.bedel_verisi import enerji_sapmasi, vardiya_bedelleri   # noqa: E402
from analiz.grafikler import _eksenleri_sadelestir   # noqa: E402  (Inter fontunu da kaydeder)
from analiz.kontrol_grafigi import laney_p_hesapla, zaman_sirasina_diz   # noqa: E402
from analiz.kutle_akisi import kutle_akisini_hesapla   # noqa: E402
from analiz.oranlar import asamaya_giren_kg_hesapla, vardiya_oranlarini_hesapla   # noqa: E402
from analiz.rapor import pdf_olustur   # noqa: E402
from analiz.rapor_verisi import (   # noqa: E402
    EN_AZ_GECMIS, KARSILASTIRMA_VARDIYA_SAYISI, rapor_verisi_hazirla,
)
from analiz.renkler import RENKLER   # noqa: E402
from analiz.senaryo import senaryo_hesapla   # noqa: E402
from analiz.veri_okuma import (   # noqa: E402
    kusur_sebeplerini_oku, motor_olustur, parametreleri_oku, rota_asamalari_oku,
    uretim_verilerini_oku, vardiyalari_oku,
)

GORSELLER = PROJE / "docs" / "gorseller"
URETILEN = PROJE / "docs" / "uretilen"
ORNEK_VARDIYA = "20260311-gunduz"          # README'deki örnek rapor
ZAM_TARIHI = date(2026, 4, 4)
KABARCIK = ("Toz boya", "kabarcık")
DPI = 200


# --- Veri ---------------------------------------------------------------------------------

def veriyi_oku() -> dict:
    motor = motor_olustur()
    pres, fire = uretim_verilerini_oku(motor)
    vardiyalar = zaman_sirasina_diz(vardiyalari_oku(motor))
    return {
        "vardiyalar": vardiyalar, "pres": pres, "fire": fire,
        "sebepler": kusur_sebeplerini_oku(motor), "rotalar": rota_asamalari_oku(motor),
        "parametreler": parametreleri_oku(motor),
    }


def tablolar(v: dict) -> tuple:
    """rapor_verisi_hazirla ve vardiya_bedelleri'nin beklediği sırayla tablolar."""
    return v["vardiyalar"], v["pres"], v["fire"], v["sebepler"], v["rotalar"], v["parametreler"]


# --- Kontrol grafikleri: her vardiyada yalnızca geçmişle (raporla aynı kural) ------------------

def gecmise_dayali_sinirlar(veri: pd.DataFrame, vardiyalar: pd.DataFrame) -> pd.DataFrame:
    """Her vardiya için, yalnızca o vardiya ve öncesiyle hesaplanan Laney p′ ve düz p sınırları.

    veri: vardiya_kodu, kusurlu_kg, payda_kg. En az EN_AZ_GECMIS noktadan önce satır yok.
    Düz p: aynı merkez çizgi, σ_i = √(p̄(1−p̄)/n_i), σ_z çarpanı olmadan.
    """
    sirali = zaman_sirasina_diz(veri.merge(vardiyalar[["vardiya_kodu", "tarih", "vardiya_tipi"]],
                                           on="vardiya_kodu"))
    satirlar = []
    for i in range(EN_AZ_GECMIS - 1, len(sirali)):
        son = laney_p_hesapla(sirali.iloc[: i + 1], vardiyalar).iloc[-1]
        p_bar, n = son["merkez_cizgi"], son["payda_kg"]
        sigma = np.sqrt(p_bar * (1 - p_bar) / n)
        p_alt, p_ust = max(p_bar - 3 * sigma, 0), p_bar + 3 * sigma
        oran = son["kusur_fire_orani"]
        satirlar.append({
            "vardiya_kodu": son["vardiya_kodu"], "tarih": son["tarih"], "oran": oran,
            "merkez": p_bar, "laney_alt": son["alt_sinir"], "laney_ust": son["ust_sinir"],
            "p_alt": p_alt, "p_ust": p_ust,
            "laney_yon": "ust" if oran > son["ust_sinir"] else ("alt" if oran < son["alt_sinir"] else None),
            "p_yon": "ust" if oran > p_ust else ("alt" if oran < p_alt else None),
        })
    return pd.DataFrame(satirlar)


def toplam_kontrol(v: dict) -> pd.DataFrame:
    oranlar = vardiya_oranlarini_hesapla(v["pres"], v["fire"]).reset_index()
    veri = oranlar.rename(columns={"pres_cikis_kg": "payda_kg"})[["vardiya_kodu", "kusurlu_kg", "payda_kg"]]
    return gecmise_dayali_sinirlar(veri, v["vardiyalar"])


def kabarcik_kontrol(v: dict) -> pd.DataFrame:
    s = v["sebepler"]
    sebep_id = s.loc[(s["asama"] == KABARCIK[0]) & (s["sebep_adi"] == KABARCIK[1]), "sebep_id"].item()
    giren = asamaya_giren_kg_hesapla(v["pres"], v["rotalar"])
    payda = giren.loc[giren["asama"] == KABARCIK[0], ["vardiya_kodu", "asamaya_giren_kg"]]
    kusur = v["fire"][v["fire"]["sebep_id"] == sebep_id].groupby("vardiya_kodu")["kusurlu_kg"].sum()
    veri = payda.rename(columns={"asamaya_giren_kg": "payda_kg"}).merge(
        kusur.reset_index(), on="vardiya_kodu", how="left").fillna({"kusurlu_kg": 0})
    return gecmise_dayali_sinirlar(veri, v["vardiyalar"])


# --- Sayılar ------------------------------------------------------------------------------

class Sayilar:
    """README sayıları: ad → değer, metin (README'de görünen biçim) ve kaynak."""

    def __init__(self):
        self.kayitlar = {}

    def ekle(self, ad, deger, metin, kaynak):
        if isinstance(deger, (np.floating, np.integer)):
            deger = deger.item()
        self.kayitlar[ad] = {"deger": deger, "metin": metin, "kaynak": kaynak}

    def yaz(self, yol: Path):
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(json.dumps(self.kayitlar, ensure_ascii=False, indent=2, default=str) + "\n",
                       encoding="utf-8")

    def tablo(self) -> str:
        satirlar = ["| Ad | Değer | Kaynak |", "|---|---|---|"]
        satirlar += [f"| {ad} | {k['metin']} | {k['kaynak']} |" for ad, k in self.kayitlar.items()]
        return "\n".join(satirlar)


def veri_sayilari(v: dict, S: Sayilar):
    S.ekle("vardiya_sayisi", len(v["vardiyalar"]), str(len(v["vardiyalar"])), "SQL: count(*) from vardiyalar")
    S.ekle("pres_calismasi_sayisi", len(v["pres"]), bicim.binlik(len(v["pres"])),
           "SQL: count(*) from pres_calismalari")
    S.ekle("fire_kaydi_sayisi", len(v["fire"]), bicim.binlik(len(v["fire"])), "SQL: count(*) from fire_kayitlari")
    S.ekle("donem", f"{v['vardiyalar']['tarih'].min()} – {v['vardiyalar']['tarih'].max()}",
           f"{bicim.tarih_metni(v['vardiyalar']['tarih'].min())} – {bicim.tarih_metni(v['vardiyalar']['tarih'].max())}",
           "SQL: min/max(tarih) from vardiyalar")

    rota = v["pres"].groupby("rota").agg(adet=("rota", "size"), kg=("pres_cikis_kg", "sum"))
    for ad, r in rota.iterrows():
        pay = r["adet"] / rota["adet"].sum()
        S.ekle(f"rota_payi.{ad}", pay, bicim.yuzde(pay, 1),
               "SQL: count(*) from pres_calismalari group by rota (pres çalışması sayısına göre)")

    o = vardiya_oranlarini_hesapla(v["pres"], v["fire"]).sum()
    for ad, deger, basamak in [("randiman", o["saglam_urun_kg"] / o["kutuk_giris_kg"], 1),
                               ("yapisal_fire_orani", o["yapisal_fire_kg"] / o["kutuk_giris_kg"], 1),
                               ("kusur_fire_orani", o["kusurlu_kg"] / o["pres_cikis_kg"], 2)]:
        S.ekle(f"donem.{ad}", deger, bicim.yuzde(deger, basamak),
               "oranlar.vardiya_oranlarini_hesapla, bütün dönemin kg toplamlarından")


def kontrol_sayilari(v: dict, toplam: pd.DataFrame, kabarcik: pd.DataFrame, S: Sayilar):
    kaynak = ("kontrol_grafigi.laney_p_hesapla, her vardiyada yalnızca o vardiya ve öncesiyle "
              f"(en az {EN_AZ_GECMIS} nokta); düz p: σ_z çarpanı olmadan")
    n = len(toplam)
    for tur in ["p", "laney"]:
        ust, alt = (toplam[f"{tur}_yon"] == "ust").sum(), (toplam[f"{tur}_yon"] == "alt").sum()
        S.ekle(f"toplam_alarm.{tur}", int(ust + alt), f"{ust + alt}/{n} (üst {ust}, alt {alt})", kaynak)

    # Laney alarmlarının rota karması: alarm veren vardiyada kaç farklı rota çalıştı.
    rota_sayisi = v["pres"].groupby("vardiya_kodu")["rota"].nunique()
    alarmli = toplam[toplam["laney_yon"].notna()]
    tek = int((rota_sayisi.loc[alarmli["vardiya_kodu"]] == 1).sum())
    S.ekle("toplam_alarm.laney_tek_rotali", tek, f"{tek}/{len(alarmli)}",
           "laney alarmlı vardiyalar × pres_calismalari'nda farklı rota sayısı")
    rota = v["pres"].groupby("rota")["pres_cikis_kg"].sum()
    akis = kutle_akisini_hesapla(v["pres"], v["fire"], v["sebepler"], v["rotalar"])
    kusur = akis.groupby("rota")["kusurlu_kg"].sum()
    for ad in rota.index:
        S.ekle(f"rota_kusur_orani.{ad}", kusur[ad] / rota[ad], bicim.yuzde(kusur[ad] / rota[ad], 1),
               "kutle_akisi.kutle_akisini_hesapla: rotanın kusurlu kg'ı ÷ pres çıkışı (dönem)")

    # Kabarcık: Mart artışı yakalandı mı.
    k = kabarcik.assign(ay=pd.to_datetime(kabarcik["tarih"]).dt.month)
    alarm = k[k["laney_yon"] == "ust"]
    for ay, ad in [(1, "ocak"), (2, "subat"), (3, "mart"), (4, "nisan"), (5, "mayis"), (6, "haziran")]:
        S.ekle(f"kabarcik_ust_alarm.{ad}", int((alarm["ay"] == ay).sum()),
               f"{(alarm['ay'] == ay).sum()}/{(k['ay'] == ay).sum()}",
               "laney_p_hesapla, Toz boya – kabarcık, payda aşamaya giren kg, yalnızca geçmişle")
    mart = alarm[alarm["ay"] == 3]
    if not mart.empty:
        ilk = mart.iloc[0]
        S.ekle("kabarcik_mart_ilk_alarm", ilk["vardiya_kodu"],
               f"{bicim.tarih_metni(ilk['tarih'])} {bicim.VARDIYA_ADLARI[ilk['vardiya_kodu'].split('-')[1]].lower()}",
               "laney_p_hesapla, kabarcık, Mart'taki ilk üst sınır aşımı")


def bedel_sayilari(v: dict, bedeller: dict, S: Sayilar) -> pd.DataFrame:
    kaynak = "bedel_verisi.vardiya_bedelleri (her vardiya kendi tarihinin parametreleriyle), dönem toplamı"
    m = pd.DataFrame([b["maliyet"] | {"kod": k} for k, b in bedeller.items()]).drop(columns="kalemler")
    e = pd.DataFrame([{k2: x for k2, x in b["enerji"].items() if not isinstance(x, pd.DataFrame)}
                      for b in bedeller.values()])
    degisken = m["degisken_kayip_tl"].sum()
    S.ekle("donem.degisken_kayip_tl", degisken, bicim.tl(degisken), kaynak)
    S.ekle("donem.net_malzeme_payi", m["net_malzeme_tl"].sum() / degisken,
           bicim.yuzde(m["net_malzeme_tl"].sum() / degisken, 1), kaynak)
    S.ekle("donem.kapasite_kaybi_tl", m["kapasite_kaybi_tl"].sum(), bicim.tl(m["kapasite_kaybi_tl"].sum()), kaynak)
    S.ekle("donem.kapasite_yapisal_payi", m["kapasite_yapisal_tl"].sum() / m["kapasite_kaybi_tl"].sum(),
           bicim.yuzde(m["kapasite_yapisal_tl"].sum() / m["kapasite_kaybi_tl"].sum(), 1), kaynak)

    # Kalemler: yapısal fire ve kusurun oluştuğu aşamalar, dönem toplamı.
    kalem = pd.concat([b["maliyet"]["kalemler"].merge(b["enerji"]["kalemler"][["kalem", "co2_kg"]], on="kalem")
                       for b in bedeller.values()])
    kalem = (kalem.groupby(["tur", "kalem"], as_index=False)[["kg", "degisken_tl", "co2_kg"]].sum()
             .sort_values("degisken_tl", ascending=False, ignore_index=True))
    kalem["pay"] = kalem["degisken_tl"] / degisken
    kalem["tl_kg"] = kalem["degisken_tl"] / kalem["kg"]
    for _, r in kalem.iterrows():
        S.ekle(f"kalem_payi.{r['kalem']}", r["pay"], bicim.yuzde(r["pay"], 1), kaynak + "; kalem_tablosu mantığı")
    kusur = kalem[kalem["tur"] == "kusur"]
    pahali = kusur.loc[kusur["tl_kg"].idxmax()]
    yapisal = kalem[kalem["tur"] == "yapisal"].iloc[0]
    S.ekle("kg_basina_en_pahali", pahali["kalem"],
           f"{pahali['kalem']} {bicim.sayi(pahali['tl_kg'], 2)} TL/kg (yapısal fire {bicim.sayi(yapisal['tl_kg'], 2)})",
           kaynak + "; değişken kayıp ÷ kg")

    # Hurda duyarlılığı (yontem_degerleri ile aynı mantık, dönem toplamı).
    fire_kg = e["yapisal_fire_kg"].sum() + e["kusurlu_kg"].sum()
    secili = next(iter(bedeller.values()))["secili"]
    kutuk_fiyati, hurda = secili[("kutuk_fiyati", "Tesis geneli")], secili[("hurda_degeri", "Tesis geneli")]
    artis = fire_kg * (kutuk_fiyati * 0.2 - (kutuk_fiyati - hurda)) / degisken
    S.ekle("hurda.1_tl_kg", fire_kg, bicim.tl(fire_kg), "dönem fire kg (yapısal + kusurlu): fark 1 TL/kg → kayıp bu kadar TL")
    S.ekle("hurda.yuzde_80", artis, bicim.isaretli_yuzde(artis), "bedel_verisi.yontem_degerleri mantığı, dönem toplamı")

    # CO2: tesis içi boşa giden; yapısal payı; tedarik zinciri.
    co2_yapisal = kalem.loc[kalem["tur"] == "yapisal", "co2_kg"].sum()
    co2_toplam = kalem["co2_kg"].sum()
    S.ekle("co2.tesis_ici_t", co2_toplam / 1000, f"{bicim.sayi(co2_toplam / 1000, 1)} t",
           "enerji_emisyon.enerji_ve_emisyon_hesapla: kalemlerin co2_kg toplamı")
    S.ekle("co2.yapisal_payi", co2_yapisal / co2_toplam, bicim.yuzde(co2_yapisal / co2_toplam, 1),
           "enerji_ve_emisyon_hesapla: yapısal fire kaleminin tesis içi CO2 payı")
    for anahtar, ad in [("tedarik_co2_ergitme_kg", "ergitme"), ("tedarik_co2_metal_kaybi_kg", "metal_kaybi")]:
        S.ekle(f"co2.tedarik_{ad}_t", e[anahtar].sum() / 1000, f"{bicim.sayi(e[anahtar].sum() / 1000, 1)} t",
               f"enerji_ve_emisyon_hesapla: {anahtar} toplamı")
    for anahtar, ad in [("karbon_ayak_izi_kg_kg", "karbon_ayak_izi"), ("cbam_tahmini_kg_kg", "cbam")]:
        agirlikli = (e[anahtar] * e["saglam_kg"]).sum() / e["saglam_kg"].sum()
        S.ekle(f"donem.{ad}", agirlikli, f"{bicim.sayi(agirlikli, 2)} kg CO2-eşd./kg",
               f"enerji_ve_emisyon_hesapla: {anahtar}, sağlam ürünle ağırlıklı ortalama")
    return kalem


def zam_sayilari(v: dict, bedeller: dict, S: Sayilar) -> pd.DataFrame:
    """Her vardiyanın enerji sapması (raporla aynı: önceki 30 vardiya, yıllık standart fiyat)."""
    kodlar = list(v["vardiyalar"]["vardiya_kodu"])
    satirlar = []
    for i, kod in enumerate(kodlar[1:], 1):
        onceki = [bedeller[k] for k in kodlar[max(0, i - KARSILASTIRMA_VARDIYA_SAYISI):i]]
        s = enerji_sapmasi(bedeller[kod], onceki)
        b = bedeller[kod]
        satirlar.append({
            "vardiya_kodu": kod, "tarih": v["vardiyalar"]["tarih"].iloc[i],
            "kutuk_kg": b["enerji"]["kutuk_kg"],
            "gercek_tl": b["maliyet"]["elektrik_tl"] + b["maliyet"]["dogalgaz_tl"],
            "standart_fiyatla_tl": sum(b["enerji"][f"bosa_{t}_kwh"] * b["standart_fiyat"][t]
                                       for t in ("elektrik", "dogalgaz")),
            "fiyat_sapmasi": s["fiyat_sapmasi"], "miktar_sapmasi": s["miktar_sapmasi"],
        })
    z = pd.DataFrame(satirlar)
    sonra = z[pd.to_datetime(z["tarih"]) >= pd.Timestamp(ZAM_TARIHI)]
    once = z[pd.to_datetime(z["tarih"]) < pd.Timestamp(ZAM_TARIHI)]
    kaynak = "bedel_verisi.enerji_sapmasi, her vardiya (önceki 30 vardiya, yıllık standart fiyat)"
    for ad, parca in [("once", once), ("sonra", sonra)]:
        for kolon in ["fiyat_sapmasi", "miktar_sapmasi"]:
            S.ekle(f"zam.{ad}.{kolon}", parca[kolon].sum(), bicim.isaretli_tl(parca[kolon].sum()), kaynak)
        tl_kg = parca["gercek_tl"].sum() / parca["kutuk_kg"].sum()
        S.ekle(f"zam.{ad}.enerji_tl_kutuk_kg", tl_kg, f"{bicim.sayi(tl_kg, 3)} TL/kg",
               "boşa giden enerji TL ÷ kütük kg, dönem toplamlarından")
    return z


def senaryo_sayilari(v: dict, S: Sayilar) -> dict:
    t = tablolar(v)
    sebepler = v["sebepler"]
    kabarcik_id = int(sebepler.loc[(sebepler["asama"] == KABARCIK[0]) & (sebepler["sebep_adi"] == KABARCIK[1]),
                                   "sebep_id"].item())
    istekler = {
        "yapisal": [{"tur": "yapisal", "azalma_orani": 0.10}],
        "kabarcik": [{"tur": "sebep", "sebep_id": kabarcik_id, "azalma_orani": 0.50}],
    }
    sonuclar = {}
    for ad, degisiklik in istekler.items():
        r = senaryo_hesapla(degisiklik, t[0], t[1], t[2], t[3], t[4], t[5], yatirim_tl=500000)
        sonuclar[ad] = r
        y = r["toplam"]["yillik"]
        kaynak = "senaryo.senaryo_hesapla (POST /senaryo), varsayılan taban, yatırım 500.000 TL"
        S.ekle(f"senaryo.{ad}.yillik_tasarruf_tl", y["degisken_tasarruf_tl"], bicim.tl(y["degisken_tasarruf_tl"]), kaynak)
        S.ekle(f"senaryo.{ad}.tasarruf_orani", y["degisken_kaybin_payi"],
               bicim.yuzde(y["degisken_kaybin_payi"], 1), kaynak)
        S.ekle(f"senaryo.{ad}.geri_odeme_ay", r["yatirim"]["geri_odeme_suresi_ay"],
               f"{bicim.sayi(r['yatirim']['geri_odeme_suresi_ay'], 1)} ay", kaynak)
        S.ekle(f"senaryo.{ad}.cbam_degisim", r["toplam"]["cbam_tahmini_kg_kg"]["degisim"],
               f"{bicim.sayi(r['toplam']['cbam_tahmini_kg_kg']['degisim'], 3)} kg/kg", kaynak)
        S.ekle(f"senaryo.{ad}.yillik_kutuk_t", y["fire_kg"] / 1000, f"{bicim.binlik(y['fire_kg'] / 1000)} t", kaynak)
    taban = sonuclar["yapisal"]["taban"]
    S.ekle("senaryo.taban", f"{taban['baslangic']} – {taban['bitis']}",
           f"{bicim.tarih_metni(taban['baslangic'])} – {bicim.tarih_metni(taban['bitis'])}, {taban['vardiya_sayisi']} vardiya",
           "senaryo.senaryo_hesapla: taban (son 120 vardiya)")
    S.ekle("senaryo.yillik_degisken_kayip_tl", taban["yillik_degisken_kayip_tl"],
           bicim.tl(taban["yillik_degisken_kayip_tl"]), "senaryo.senaryo_hesapla: taban")
    return sonuclar


def test_sayisi(S: Sayilar):
    cikti = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=PROJE,
                           capture_output=True, text=True).stdout.strip().splitlines()
    sayi = int(next(s for s in reversed(cikti) if "collected" in s).split()[0])
    S.ekle("test_sayisi", sayi, str(sayi), "python -m pytest --collect-only -q")


def varsayim_parametreleri(v: dict) -> pd.DataFrame:
    """Kaynak metni "varsayım" içeren parametre satırları (README'de işaretlenecek)."""
    p = v["parametreler"]
    return p[p["kaynak"].str.lower().str.contains("varsayım")][["ad", "asama", "gecerlilik_baslangic", "kaynak"]]


# --- Grafikler ----------------------------------------------------------------------------

def _kaydet(sekil, ad: str) -> Path:
    yol = GORSELLER / f"{ad}.png"
    sekil.savefig(yol, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(sekil)
    return yol


def _yuzde_ekseni(eksen, basamak=1):
    eksen.yaxis.set_major_formatter(FuncFormatter(lambda x, _: bicim.yuzde(x / 100, basamak)))


def _kontrol_paneli(eksen, t: pd.DataFrame, tur: str, baslik: str, basamak=1):
    """Basamaklı bant (raporla aynı görünüm), oran çizgisi, üst/alt sınır dışı noktalar."""
    x = np.arange(len(t))
    # Kenar çizgisi dolguyla aynı renk: basamaklar arasındaki beyaz kılcal çizgiler görünmez.
    eksen.fill_between(x, t[f"{tur}_alt"] * 100, t[f"{tur}_ust"] * 100, step="mid",
                       facecolor=RENKLER["bant"], edgecolor=RENKLER["bant"], linewidth=0.6)
    eksen.plot(x, t["merkez"] * 100, color=RENKLER["yardimci"], linewidth=1)
    eksen.plot(x, t["oran"] * 100, color=RENKLER["ana_veri"], linewidth=1.1)
    ust, alt = t[f"{tur}_yon"] == "ust", t[f"{tur}_yon"] == "alt"
    eksen.scatter(x[ust], t.loc[ust, "oran"] * 100, color=RENKLER["kritik"], s=22, zorder=3)
    eksen.scatter(x[alt], t.loc[alt, "oran"] * 100, color=RENKLER["yardimci"],
                  edgecolors=RENKLER["ana_veri"], linewidths=0.7, s=22, zorder=3)
    eksen.set_title(baslik, loc="left", fontsize=10, color=RENKLER["metin"], fontweight="semibold")
    _yuzde_ekseni(eksen, basamak)
    _eksenleri_sadelestir(eksen)
    # Ay başları x ekseninde.
    aylar = pd.to_datetime(t["tarih"]).dt.month
    baslar = [i for i in range(len(t)) if i == 0 or aylar.iloc[i] != aylar.iloc[i - 1]]
    eksen.set_xticks(baslar, [bicim.AYLAR[aylar.iloc[i] - 1] for i in baslar])
    eksen.set_xlim(-1, len(t))


def grafik_p_ve_laney(toplam: pd.DataFrame) -> Path:
    sekil, (sol, sag) = plt.subplots(1, 2, figsize=(11, 3.2), sharey=True)
    for eksen, tur, ad in [(sol, "p", "Düz p grafiği"), (sag, "laney", "Laney p′ grafiği")]:
        n = (toplam[f"{tur}_yon"].notna()).sum()
        _kontrol_paneli(eksen, toplam, tur, f"{ad}: {n} alarm / {len(toplam)} vardiya")
    return _kaydet(sekil, "p_ve_laney_p")


# --- Rapor sayfaları -----------------------------------------------------------------------

def _pdf_sayfalari(pdf: Path, olcek=1.6) -> list[Image.Image]:
    belge = pdfium.PdfDocument(str(pdf))
    return [belge[i].render(scale=olcek).to_pil().convert("RGB") for i in range(len(belge))]


def _cerceve(resim: Image.Image, kenar=2) -> Image.Image:
    """Beyaz sayfanın README'de zeminden ayrılması için ince gri kenar."""
    yeni = Image.new("RGB", (resim.width + 2 * kenar, resim.height + 2 * kenar), RENKLER["cerceve"])
    yeni.paste(resim, (kenar, kenar))
    return yeni


def rapor_gorselleri(v: dict) -> list[Path]:
    """Örnek vardiyanın raporu: her sayfa ayrı PNG (rapor_sayfa_1..4.png)."""
    yollar = []
    with tempfile.TemporaryDirectory() as klasor:
        pdf = pdf_olustur(rapor_verisi_hazirla(ORNEK_VARDIYA, *tablolar(v)), Path(klasor) / "rapor.pdf")
        for i, sayfa in enumerate(_pdf_sayfalari(pdf), 1):
            yol = GORSELLER / f"rapor_sayfa_{i}.png"
            _cerceve(sayfa).save(yol)
            yollar.append(yol)
    return yollar


# --- Belgelere yazılan bloklar (<!-- uret:ad --> … <!-- /uret:ad -->) ---------------------------

def blok_yaz(dosya: Path, ad: str, icerik: str):
    """İşaretli bloğun içini değiştirir; blok dışındaki elle yazılmış metne dokunmaz."""
    metin = dosya.read_text(encoding="utf-8")
    ac, kapa = f"<!-- uret:{ad} -->", f"<!-- /uret:{ad} -->"
    if metin.count(ac) != 1 or metin.count(kapa) != 1:
        raise ValueError(f"{dosya.name}: '{ad}' bloğu bulunamadı ya da birden fazla.")
    once, geri = metin.split(ac)
    sonra = geri.split(kapa)[1]
    dosya.write_text(f"{once}{ac}\n{icerik.strip()}\n{kapa}{sonra}", encoding="utf-8")


def rota_semasi(v: dict) -> str:
    """rota_asamalari'ndan tek mermaid şeması: ortak aşamalar bir kez, okların üstünde rotalar."""
    r = v["rotalar"].sort_values(["rota", "sira"])
    kimlik = {a: f"A{i}" for i, a in enumerate(r.groupby("asama")["sira"].min().sort_values().index)}
    oklar = {}
    for rota, grup in r.groupby("rota"):
        asamalar = list(grup["asama"])
        for a, b in zip(asamalar, asamalar[1:]):
            oklar.setdefault((a, b), []).append(rota)
    tum_rotalar = set(r["rota"])
    satirlar = ["```mermaid", "flowchart LR"]
    satirlar += [f'    {k}["{a}"]' for a, k in kimlik.items()]
    for (a, b), rotalar in oklar.items():
        etiket = "" if set(rotalar) == tum_rotalar else f'|"{", ".join(sorted(rotalar))}"|'
        satirlar.append(f"    {kimlik[a]} -->{etiket} {kimlik[b]}")
    satirlar.append("```")
    return "\n".join(satirlar)


def _deger_metni(deger: float) -> str:
    """0,195 · 4,232 · 300.000: gereksiz sıfırlar yazılmaz."""
    basamak = next(b for b in range(4) if abs(round(deger, b) - deger) < 1e-9) if deger % 1 else 0
    return bicim.binlik(deger, basamak)


def _baglantili(metin: str) -> str:
    """Ham URL'leri "[kaynak](url)" bağlantısına çevirir; URL'nin hemen ardındaki noktalama dışarıda kalır."""
    return re.sub(r"https?://\S+?(?=[.,;)]?(?:\s|$))", lambda m: f"[kaynak]({m.group(0)})", metin)


def parametre_tablosu(v: dict) -> str:
    """parametreler tablosunun bütün satırları; kaynağında "varsayım" geçenler işaretli."""
    p = v["parametreler"].sort_values(["ad", "asama", "gecerlilik_baslangic"])
    satirlar = ["| Parametre | Aşama | Değer | Birim | Geçerlilik | Varsayım | Kaynak |",
                "|---|---|--:|---|---|:-:|---|"]
    for _, r in p.iterrows():
        bitis = r["gecerlilik_bitis"]
        gecerlilik = f"{bicim.kisa_tarih(r['gecerlilik_baslangic'])} – " + (bicim.kisa_tarih(bitis) if bitis else "")
        varsayim = "✓" if "varsayım" in r["kaynak"].lower() else ""
        kaynak = _baglantili(r["kaynak"].replace("|", "\\|"))
        satirlar.append(f"| `{r['ad']}` | {r['asama']} | {_deger_metni(r['deger'])} | {r['birim']} | "
                        f"{gecerlilik} | {varsayim} | {kaynak} |")
    return "\n".join(satirlar)


# --- v1 sayıları ------------------------------------------------------------------------------

def v1_sayilari(S: Sayilar):
    """v1 verisi bu veritabanında yok; sayılar v1 zamanında v1 koduyla hesaplandı (CLAUDE.md).

    git checkout v1.0 ve v1 veri üreteciyle yeniden üretilebilir.
    """
    kaynak = "CLAUDE.md, v1.0 etiketi (v1 verisi, v1 kodu; bütün dönem tek grafik)"
    S.ekle("v1.toplam_alarm.p_butun_donem", 54, "54/258", kaynak)
    S.ekle("v1.toplam_alarm.laney", 0, "0/258", kaynak)


def butun_donem_p(v: dict, S: Sayilar):
    """v1 ile karşılaştırma için düz p, bütün dönem tek grafik (p̄ bütün vardiyalardan)."""
    o = vardiya_oranlarini_hesapla(v["pres"], v["fire"])
    p_bar = o["kusurlu_kg"].sum() / o["pres_cikis_kg"].sum()
    sigma = np.sqrt(p_bar * (1 - p_bar) / o["pres_cikis_kg"])
    oran = o["kusurlu_kg"] / o["pres_cikis_kg"]
    n = int(((oran > p_bar + 3 * sigma) | (oran < p_bar - 3 * sigma)).sum())
    S.ekle("toplam_alarm.p_butun_donem", n, f"{n}/{len(o)}",
           "vardiya_oranlarini_hesapla; düz p, p̄ bütün vardiyalardan (v1 ile aynı yöntem)")


# --- Ana akış -----------------------------------------------------------------------------

def main():
    sys.stdout.reconfigure(encoding="utf-8")   # Windows konsolu (cp1254) σ, ′ gibi karakterleri basamaz
    GORSELLER.mkdir(parents=True, exist_ok=True)   # docs/gorseller/ekran/ (elle alınan görüntüler) değişmez
    v = veriyi_oku()
    S = Sayilar()
    veri_sayilari(v, S)

    toplam, kabarcik = toplam_kontrol(v), kabarcik_kontrol(v)
    kontrol_sayilari(v, toplam, kabarcik, S)
    butun_donem_p(v, S)
    v1_sayilari(S)

    bedeller = vardiya_bedelleri(v["vardiyalar"]["vardiya_kodu"], *tablolar(v))
    bedel_sayilari(v, bedeller, S)
    zam_sayilari(v, bedeller, S)
    senaryo_sayilari(v, S)
    test_sayisi(S)

    yollar = [grafik_p_ve_laney(toplam), *rapor_gorselleri(v)]
    S.yaz(URETILEN / "sayilar.json")
    blok_yaz(PROJE / "README.md", "rotalar", rota_semasi(v))
    blok_yaz(PROJE / "docs" / "parametreler.md", "parametreler", parametre_tablosu(v))

    print("## Sayılar\n")
    print(S.tablo())
    print("\n## Görseller\n")
    for yol in yollar:
        print(f"- {yol.relative_to(PROJE).as_posix()}")
    print("\n## \"Varsayım\" işaretlenen parametreler (kaynak metninde \"varsayım\" geçiyor)\n")
    for _, r in varsayim_parametreleri(v).iterrows():
        print(f"- {r['ad']} ({r['asama']}, {r['gecerlilik_baslangic']})")


if __name__ == "__main__":
    main()
