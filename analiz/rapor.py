"""Vardiya raporu (4 sayfa): HTML (Jinja2) ve PDF (WeasyPrint).

Okuma derinliği, sabit sayfa düzeni (SAYFA_BASLIKLARI):
1. "Vardiya özeti": durum, kutular, alarmlar, kaybın bedeli özeti, yönetici değerlendirmesi.
2. "Sapma analizi": kontrol grafikleri (toplam ve en fazla 1 sebep), enerji sapması.
3. "Maliyet ayrıntısı ve yöntem": TL Pareto tablosu, ek göstergeler, yöntem ve varsayımlar.
4. "Kaynaklar": vardiya tarihinde geçerli parametreler.

Akış: rapor_verisi (hesaplar) → grafikler (PNG) → HTML şablonu → PDF.

Kullanım: python -m analiz.rapor 20260310-gunduz
"""

import sys
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML, Document

from analiz import bicim
from analiz.grafikler import kontrol_grafigi_ciz
from analiz.rapor_verisi import (
    GRAFIK_VARDIYA_SAYISI, KARSILASTIRMA_VARDIYA_SAYISI, SON_VARDIYA_SAYISI, rapor_verisi_hazirla,
)
from analiz.renkler import RENKLER

PROJE_KLASORU = Path(__file__).resolve().parent.parent
SABLON_KLASORU = Path(__file__).resolve().parent / "sablonlar"
CIKTI_KLASORU = PROJE_KLASORU / "raporlar" / "cikti"
# Sayfa adları: 2.–4. sayfanın başlığı ve e-postadaki sayfa rehberi (1. sayfada başlık yazılmaz).
SAYFA_BASLIKLARI = ["Vardiya özeti", "Sapma analizi", "Maliyet ayrıntısı ve yöntem", "Kaynaklar"]


def html_olustur(veri: dict) -> str:
    """Rapor verisini ve grafikleri Jinja2 şablonuna yerleştirir."""
    ortam = Environment(loader=FileSystemLoader(SABLON_KLASORU), autoescape=True)
    ortam.filters.update({
        "yuzde": bicim.yuzde, "degisim": bicim.degisim, "puan": bicim.puan, "kg": bicim.kg, "isaretli_kg": bicim.isaretli_kg,
        "tl": bicim.tl, "isaretli_tl": bicim.isaretli_tl, "isaretli_binlik": bicim.isaretli_binlik, "isaretli_yuzde": bicim.isaretli_yuzde,
        "binlik": bicim.binlik, "sayi": bicim.sayi, "kisa_tarih": bicim.kisa_tarih,
    })
    sablon = ortam.get_template("vardiya_raporu.html")

    grafikler = {
        # Geçmiş kısayken de çizilir, ama sınırsız (yalnızca oran çizgisi ve halka).
        "toplam": kontrol_grafigi_ciz(veri["kontrol_tablosu"], basamak=2,
                                      sinirlar=veri["yeterli_gecmis"]),
        # Sebep grafikleri de tam genişlikte, alt alta; yalnızca biraz daha alçak.
        "sebepler": [kontrol_grafigi_ciz(a["grafik_tablosu"], yukseklik=1.6, basamak=2)
                     for a in veri["sebep_grafikleri"]],
    }
    return sablon.render(
        **veri,
        grafikler=grafikler,
        renk=RENKLER,
        grafik_vardiya_sayisi=GRAFIK_VARDIYA_SAYISI,
        son_vardiya_sayisi=SON_VARDIYA_SAYISI,
        karsilastirma_vardiya_sayisi=KARSILASTIRMA_VARDIYA_SAYISI,
        sayfa_basliklari=SAYFA_BASLIKLARI,
        olusturma_zamani=datetime.now().strftime("%d.%m.%Y %H:%M"),
    )


def belge_olustur(veri: dict) -> Document:
    """HTML'i sayfalara dizer. base_url, şablondaki font dosyalarının bulunması için gerekli."""
    return HTML(string=html_olustur(veri), base_url=SABLON_KLASORU.as_uri() + "/").render()


def pdf_olustur(veri: dict, cikti_yolu: Path) -> Path:
    """Raporu PDF olarak kaydeder ve dosya yolunu döndürür."""
    cikti_yolu = Path(cikti_yolu)
    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    belge_olustur(veri).write_pdf(cikti_yolu)
    return cikti_yolu


if __name__ == "__main__":
    from analiz.veri_okuma import (
        kusur_sebeplerini_oku, motor_olustur, parametreleri_oku, rota_asamalari_oku,
        uretim_verilerini_oku, vardiyalari_oku,
    )

    vardiya_kodu = sys.argv[1]
    motor = motor_olustur()
    pres_calismalari, fire_kayitlari = uretim_verilerini_oku(motor)
    veri = rapor_verisi_hazirla(
        vardiya_kodu, vardiyalari_oku(motor), pres_calismalari, fire_kayitlari,
        kusur_sebeplerini_oku(motor), rota_asamalari_oku(motor), parametreleri_oku(motor),
    )
    yol = pdf_olustur(veri, CIKTI_KLASORU / f"{vardiya_kodu}.pdf")
    print(f"Rapor oluşturuldu: {yol}")
