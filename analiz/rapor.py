"""Tek sayfalık vardiya raporu.

Akış: rapor verisi (pandas) → grafikler (matplotlib, PNG) → HTML (Jinja2) → PDF (WeasyPrint).

Kullanım: python -m analiz.rapor 20260310-gunduz
"""

import base64
import io
import sys
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # ekranda pencere açmadan, yalnızca dosyaya çizim

import matplotlib.pyplot as plt
import pandas as pd
from jinja2 import Environment, FileSystemLoader
from matplotlib.ticker import FuncFormatter
from weasyprint import HTML

from analiz.kontrol_grafigi import laney_p_hesapla, sebep_bazinda_laney_p, zaman_sirasina_diz
from analiz.oranlar import vardiya_oranlarini_hesapla

EN_AZ_GECMIS = 20           # sınır hesabı için gereken en az vardiya sayısı (raporlanan dahil)
GRAFIK_VARDIYA_SAYISI = 30  # kontrol grafiğinde gösterilen son vardiya sayısı
EN_COK_FIRE_SAYISI = 5      # sebep grafiğindeki çubuk sayısı

PROJE_KLASORU = Path(__file__).resolve().parent.parent
SABLON_KLASORU = Path(__file__).resolve().parent / "sablonlar"
CIKTI_KLASORU = PROJE_KLASORU / "raporlar" / "cikti"

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
         "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
VARDIYA_ADLARI = {"gunduz": "Gündüz", "gece": "Gece"}

# Grafik renkleri
SERI_RENGI = "#257de0"     # veri serisi (mavi)
ALARM_RENGI = "#dc3c3d"    # sınır dışı / alarm (her zaman yazılı açıklamayla birlikte)
YAZI_RENGI = "#191919"
IKINCIL_RENK = "#666666"   # sınırlar, merkez çizgi, eksen yazıları
IZGARA_RENGI = "#e7e7e7"
EKSEN_RENGI = "#c2c2c2"


# --- 1. Rapor verisi (veritabanına ve dosyaya dokunmaz) ---------------------

def rapor_verisi_hazirla(
    vardiya_kodu: str,
    vardiyalar: pd.DataFrame,
    pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame,
    kusur_sebepleri: pd.DataFrame,
) -> dict:
    """Bir vardiyanın raporunda gösterilecek bütün değerleri hazırlar.

    Kontrol sınırları yalnızca raporlanan vardiya ve öncesindeki vardiyalarla
    hesaplanır; gelecekteki veri kullanılmaz.
    """
    # Raporlanan vardiya ve öncesindeki vardiyalar (zaman sırasıyla).
    sirali = zaman_sirasina_diz(vardiyalar)
    konum = sirali.index[sirali["vardiya_kodu"] == vardiya_kodu][0]
    gecmis = sirali.loc[:konum]
    vardiya = sirali.loc[konum]

    # Temel oranlar.
    oranlar = vardiya_oranlarini_hesapla(pres_calismalari, fire_kayitlari)
    bu_vardiya = oranlar.loc[vardiya_kodu]

    # Bu vardiyada en çok fire veren sebepler (büyükten küçüğe).
    bu_vardiyanin_firesi = fire_kayitlari[fire_kayitlari["vardiya_kodu"] == vardiya_kodu]
    en_cok_fire = (
        bu_vardiyanin_firesi.groupby("sebep_id")["kusurlu_kg"].sum()
        .sort_values(ascending=False)
        .head(EN_COK_FIRE_SAYISI)
        .reset_index()
        .merge(kusur_sebepleri, on="sebep_id")   # sol tablonun sırası korunur
    )

    tarih = vardiya["tarih"]
    veri = {
        "vardiya_kodu": vardiya_kodu,
        "tarih_metni": f"{tarih.day} {AYLAR[tarih.month - 1]} {tarih.year}",
        "vardiya_adi": VARDIYA_ADLARI[vardiya["vardiya_tipi"]],
        "ekip": vardiya["ekip"],
        "kutuk_giris_kg": bu_vardiya["kutuk_giris_kg"],
        "saglam_urun_kg": bu_vardiya["saglam_urun_kg"],
        "randiman": bu_vardiya["randiman"],
        "yapisal_fire_orani": bu_vardiya["yapisal_fire_orani"],
        "kusur_fire_orani": bu_vardiya["kusur_fire_orani"],
        "en_cok_fire": en_cok_fire.to_dict("records"),
        "yeterli_gecmis": len(gecmis) >= EN_AZ_GECMIS,
        "toplam_sinir_disi": False,
        "alarmlar": [],
        "kontrol_tablosu": None,
    }

    # Geçmiş yetersizse sınır ve alarm hesaplanmaz.
    if veri["yeterli_gecmis"]:
        uretim = oranlar.reset_index()   # vardiya_kodu, kusurlu_kg, pres_cikis_kg, ...

        # Toplam kusur fire oranı (son satır raporlanan vardiya).
        toplam = laney_p_hesapla(uretim, gecmis)
        veri["toplam_sinir_disi"] = bool(toplam["sinir_disi"].iloc[-1])
        veri["kontrol_tablosu"] = toplam.tail(GRAFIK_VARDIYA_SAYISI)

        # Sebep bazında: bu vardiyada sınır dışı olan sebepler.
        sebep = sebep_bazinda_laney_p(fire_kayitlari, uretim, gecmis)
        alarm = sebep[(sebep["vardiya_kodu"] == vardiya_kodu) & sebep["sinir_disi"]]
        alarm = alarm.merge(kusur_sebepleri, on="sebep_id")
        veri["alarmlar"] = alarm[
            ["sebep_id", "asama", "sebep_adi", "kusur_fire_orani", "alt_sinir", "ust_sinir"]
        ].to_dict("records")

    veri["alarm_sayisi"] = len(veri["alarmlar"]) + int(veri["toplam_sinir_disi"])
    return veri


# --- 2. Grafikler (matplotlib → PNG → base64 metin) ---------------------------

def _png_base64(sekil) -> str:
    """Grafiği PNG olarak belleğe yazar ve HTML'e gömülecek base64 metnine çevirir."""
    tampon = io.BytesIO()
    sekil.savefig(tampon, format="png", dpi=200, bbox_inches="tight")
    plt.close(sekil)
    return base64.b64encode(tampon.getvalue()).decode("ascii")


def _yuzde_ekseni(deger, _konum) -> str:
    return "%" + f"{deger:.1f}".replace(".", ",")


def _eksenleri_sadelestir(eksen) -> None:
    """Üst ve sağ çerçeveyi kaldırır, eksen ve yazıları ikincil renge çeker."""
    eksen.spines["top"].set_visible(False)
    eksen.spines["right"].set_visible(False)
    eksen.spines["left"].set_color(EKSEN_RENGI)
    eksen.spines["bottom"].set_color(EKSEN_RENGI)
    eksen.tick_params(colors=IKINCIL_RENK, labelsize=8)


def kontrol_grafigi_ciz(kontrol_tablosu: pd.DataFrame) -> str:
    """Son vardiyaların kusur fire oranını Laney p′ sınırlarıyla çizer."""
    tablo = kontrol_tablosu.reset_index(drop=True)
    x = list(range(len(tablo)))
    son = len(tablo) - 1

    sekil, eksen = plt.subplots(figsize=(7.2, 2.6))
    eksen.grid(axis="y", color=IZGARA_RENGI, linewidth=0.8)
    eksen.set_axisbelow(True)

    # Sınırlar her vardiyada n'ye göre değiştiği için basamaklı çizilir.
    for kolon in ["ust_sinir", "alt_sinir"]:
        eksen.plot(x, tablo[kolon] * 100, color=IKINCIL_RENK, linewidth=1,
                   linestyle="--", drawstyle="steps-mid")
    eksen.plot(x, tablo["merkez_cizgi"] * 100, color=IKINCIL_RENK, linewidth=1)
    eksen.plot(x, tablo["kusur_fire_orani"] * 100, color=SERI_RENGI, linewidth=2,
               marker="o", markersize=4)

    # Sınır dışı noktalar ve raporlanan vardiya.
    disarida = tablo[tablo["sinir_disi"]]
    eksen.scatter(disarida.index, disarida["kusur_fire_orani"] * 100,
                  color=ALARM_RENGI, s=45, zorder=3)
    eksen.scatter([son], [tablo["kusur_fire_orani"].iloc[-1] * 100], s=150,
                  facecolors="none", edgecolors=YAZI_RENGI, linewidths=1.5, zorder=4)

    # Çizgilerin adları sağ uca doğrudan yazılır (ayrı açıklama kutusu yerine).
    for kolon, ad in [("ust_sinir", "Üst sınır"), ("merkez_cizgi", "Merkez"),
                      ("alt_sinir", "Alt sınır")]:
        eksen.text(son + 0.8, tablo[kolon].iloc[-1] * 100, ad,
                   va="center", fontsize=8, color=IKINCIL_RENK)

    # X ekseni: her 5 vardiyada bir tarih ve vardiya tipi.
    etiketler = [f"{t:%d.%m}\n{VARDIYA_ADLARI[tip]}"
                 for t, tip in zip(tablo["tarih"], tablo["vardiya_tipi"])]
    adimlar = list(range(son, -1, -5))[::-1]   # son vardiyadan geriye doğru
    eksen.set_xticks(adimlar, [etiketler[i] for i in adimlar])
    eksen.set_xlim(-0.5, son + 4)
    eksen.yaxis.set_major_formatter(FuncFormatter(_yuzde_ekseni))
    _eksenleri_sadelestir(eksen)
    return _png_base64(sekil)


def sebep_grafigi_ciz(en_cok_fire: list[dict], alarm_sebepleri: set) -> str:
    """Bu vardiyada en çok fire veren sebepleri yatay çubuklarla çizer."""
    # Yatay çubukta ilk eleman en altta çizilir; en büyük üstte olsun diye ters çevrilir.
    sebepler = list(reversed(en_cok_fire))
    etiketler = [f"{s['asama']} – {s['sebep_adi']}" for s in sebepler]
    degerler = [s["kusurlu_kg"] for s in sebepler]
    renkler = [ALARM_RENGI if s["sebep_id"] in alarm_sebepleri else SERI_RENGI for s in sebepler]

    sekil, eksen = plt.subplots(figsize=(7.2, 0.4 * len(sebepler) + 0.4))
    cubuklar = eksen.barh(etiketler, degerler, color=renkler, height=0.6)

    # Değerler çubuk ucuna yazılır; bu yüzden x eksenine gerek yok.
    en_buyuk = max(degerler)
    for cubuk, deger in zip(cubuklar, degerler):
        eksen.text(deger + en_buyuk * 0.01, cubuk.get_y() + cubuk.get_height() / 2,
                   f"{deger:.1f} kg".replace(".", ","), va="center", fontsize=8,
                   color=YAZI_RENGI)
    eksen.set_xlim(0, en_buyuk * 1.18)
    eksen.xaxis.set_visible(False)
    _eksenleri_sadelestir(eksen)
    eksen.spines["bottom"].set_visible(False)
    eksen.tick_params(axis="y", labelcolor=YAZI_RENGI, length=0)
    return _png_base64(sekil)


# --- 3. HTML ve PDF ------------------------------------------------------------

def _yuzde(deger: float, basamak: int = 1) -> str:
    """0,0523 → "%5,2" (Türkçe ondalık virgül)."""
    return "%" + f"{deger * 100:.{basamak}f}".replace(".", ",")


def _kg(deger: float) -> str:
    """17836,7 → "17.837 kg" (Türkçe binlik nokta)."""
    return f"{deger:,.0f}".replace(",", ".") + " kg"


def html_olustur(veri: dict) -> str:
    """Rapor verisini ve grafikleri Jinja2 şablonuna yerleştirir."""
    ortam = Environment(loader=FileSystemLoader(SABLON_KLASORU), autoescape=True)
    ortam.filters["yuzde"] = _yuzde
    ortam.filters["kg"] = _kg
    sablon = ortam.get_template("vardiya_raporu.html")

    alarm_sebepleri = {a["sebep_id"] for a in veri["alarmlar"]}
    kontrol_grafigi = (
        kontrol_grafigi_ciz(veri["kontrol_tablosu"]) if veri["yeterli_gecmis"] else None
    )
    sebep_grafigi = (   # fire kaydı olmayan vardiyada çizilecek çubuk yok
        sebep_grafigi_ciz(veri["en_cok_fire"], alarm_sebepleri) if veri["en_cok_fire"] else None
    )
    return sablon.render(
        **veri,
        kontrol_grafigi=kontrol_grafigi,
        sebep_grafigi=sebep_grafigi,
        grafik_vardiya_sayisi=GRAFIK_VARDIYA_SAYISI,
        olusturma_zamani=datetime.now().strftime("%d.%m.%Y %H:%M"),
    )


def pdf_olustur(veri: dict, cikti_yolu: Path) -> Path:
    """Raporu PDF olarak kaydeder ve dosya yolunu döndürür."""
    cikti_yolu = Path(cikti_yolu)
    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_olustur(veri)).write_pdf(cikti_yolu)
    return cikti_yolu


if __name__ == "__main__":
    from analiz.veri_okuma import (
        kusur_sebeplerini_oku, motor_olustur, uretim_verilerini_oku, vardiyalari_oku,
    )

    vardiya_kodu = sys.argv[1]
    motor = motor_olustur()
    pres_calismalari, fire_kayitlari = uretim_verilerini_oku(motor)
    veri = rapor_verisi_hazirla(
        vardiya_kodu, vardiyalari_oku(motor), pres_calismalari, fire_kayitlari,
        kusur_sebeplerini_oku(motor),
    )
    yol = pdf_olustur(veri, CIKTI_KLASORU / f"{vardiya_kodu}.pdf")
    print(f"Rapor oluşturuldu: {yol}")
