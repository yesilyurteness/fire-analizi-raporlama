"""Rapor grafikleri (matplotlib → PNG → base64 metin).

Grafikler sayfayla aynı yazı tipini (repodaki Inter dosyaları) ve aynı renk
paletini (analiz/renkler.py) kullanır; böylece Windows'ta ve Docker'da aynı görünür.
"""

import base64
import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # ekranda pencere açmadan, yalnızca dosyaya çizim

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter

from analiz.bicim import VARDIYA_ADLARI, yuzde
from analiz.renkler import RENKLER

YAZI_TIPI_KLASORU = Path(__file__).resolve().parent / "sablonlar" / "yazi_tipleri"
for _dosya in YAZI_TIPI_KLASORU.glob("*.ttf"):
    font_manager.fontManager.addfont(str(_dosya))
plt.rcParams["font.family"] = "Inter"


def _png_base64(sekil) -> str:
    """Grafiği PNG olarak belleğe yazar ve HTML'e gömülecek base64 metnine çevirir."""
    tampon = io.BytesIO()
    sekil.savefig(tampon, format="png", dpi=200, bbox_inches="tight")
    plt.close(sekil)
    return base64.b64encode(tampon.getvalue()).decode("ascii")


def _eksenleri_sadelestir(eksen, yazi_boyutu: float = 8) -> None:
    """Üst ve sağ çerçeveyi kaldırır; eksenleri ve yazıları yardımcı griye çeker."""
    eksen.spines["top"].set_visible(False)
    eksen.spines["right"].set_visible(False)
    eksen.spines["left"].set_color(RENKLER["yardimci"])
    eksen.spines["bottom"].set_color(RENKLER["yardimci"])
    eksen.tick_params(colors=RENKLER["yardimci"], labelcolor=RENKLER["metin"],
                      labelsize=yazi_boyutu)
    eksen.grid(axis="y", color=RENKLER["bant"], linewidth=0.6)
    eksen.set_axisbelow(True)


def sinir_disi_noktalari(tablo: pd.DataFrame) -> tuple[list[int], list[int]]:
    """Sınır dışı noktaların sıra numaraları: (üst sınırın üstündekiler, alt sınırın altındakiler).

    tablo: kusur_fire_orani, ust_sinir ve sinir_disi kolonları; index 0'dan başlayan sıra.
    """
    disarida = tablo[tablo["sinir_disi"]]
    ustte = disarida["kusur_fire_orani"] > disarida["ust_sinir"]
    return list(disarida.index[ustte]), list(disarida.index[~ustte])


def kontrol_grafigi_ciz(
    kontrol_tablosu: pd.DataFrame,
    genislik: float = 7.2,
    yukseklik: float = 2.3,
    basamak: int = 1,
    etiket_araligi: int = 5,
    yazi_boyutu: float = 8,
    sinirlar: bool = True,
) -> str:
    """Son vardiyaların oranını Laney p′ kontrol bandıyla çizer.

    Aynı fonksiyon büyük toplam grafiğini ve sebep grafiklerini çizer;
    boyut, eksen ondalığı ve etiket aralığı parametredir.
    sinirlar=False: geçmiş kısayken yalnızca oran çizgisi ve "bu vardiya" halkası
    çizilir; bant, merkez çizgi ve sınır dışı noktalar çizilmez.
    """
    tablo = kontrol_tablosu.reset_index(drop=True)
    x = list(range(len(tablo)))
    son = len(tablo) - 1

    sekil, eksen = plt.subplots(figsize=(genislik, yukseklik))

    if sinirlar:
        # Kontrol bandı: iki sınır arasındaki alan. Sınırlar n'ye göre değiştiği için basamaklı.
        eksen.fill_between(x, tablo["alt_sinir"] * 100, tablo["ust_sinir"] * 100,
                           step="mid", color=RENKLER["bant"], linewidth=0)
        eksen.plot(x, tablo["merkez_cizgi"] * 100, color=RENKLER["yardimci"], linewidth=1)
    eksen.plot(x, tablo["kusur_fire_orani"] * 100, color=RENKLER["ana_veri"], linewidth=1.8,
               marker="o", markersize=3.5)

    # Sınır dışı noktalar ve raporlanan vardiya (vurgu halkası). Kırmızı yalnızca üst sınır
    # aşımı; alt sınırın altı sorun sayılmaz, belirgin gri (koyu kenarlı) çizilir.
    if sinirlar:
        ustte, altta = sinir_disi_noktalari(tablo)
        eksen.scatter(ustte, tablo.loc[ustte, "kusur_fire_orani"] * 100,
                      color=RENKLER["kritik"], s=40, zorder=3)
        eksen.scatter(altta, tablo.loc[altta, "kusur_fire_orani"] * 100,
                      color=RENKLER["yardimci"], edgecolors=RENKLER["ana_veri"],
                      linewidths=0.8, s=40, zorder=3)
    eksen.scatter([son], [tablo["kusur_fire_orani"].iloc[-1] * 100], s=140,
                  facecolors="none", edgecolors=RENKLER["vurgu"], linewidths=1.8, zorder=4)

    # Bant kenarlarının ve merkez çizginin adları sağ uca doğrudan yazılır.
    bosluk = 6 / genislik
    if sinirlar:
        for kolon, ad in [("ust_sinir", "Üst sınır"), ("merkez_cizgi", "Merkez"),
                          ("alt_sinir", "Alt sınır")]:
            eksen.text(son + bosluk, tablo[kolon].iloc[-1] * 100, ad,
                       va="center", fontsize=yazi_boyutu, color=RENKLER["metin"])

    # X ekseni: son vardiyadan geriye doğru her etiket_araligi vardiyada bir.
    etiketler = [f"{t:%d.%m}\n{VARDIYA_ADLARI[tip]}"
                 for t, tip in zip(tablo["tarih"], tablo["vardiya_tipi"])]
    adimlar = list(range(son, -1, -etiket_araligi))[::-1]
    eksen.set_xticks(adimlar, [etiketler[i] for i in adimlar])
    # Sağdaki pay sınır yazıları için; sınırsız grafikte gerekmez.
    sag_pay = bosluk + 4 * yazi_boyutu / genislik if sinirlar else 0.5
    eksen.set_xlim(-0.5, son + sag_pay)
    eksen.yaxis.set_major_formatter(FuncFormatter(lambda v, _: yuzde(v / 100, basamak)))
    _eksenleri_sadelestir(eksen, yazi_boyutu)
    return _png_base64(sekil)

