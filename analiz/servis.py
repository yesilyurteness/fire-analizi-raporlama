"""Analiz servisi: HTTP uç noktaları.

POST /vardiya-raporu (n8n vardiya sonunda çağırır): başarılı raporu olmayan en eski
vardiyayı raporlar, sonucu vardiya_raporlari tablosuna yazar ve PDF'i cevabın içinde
(base64) ve e-postanın konusunu ve gövdesini (analiz.eposta) döndürür. n8n ayrı bir konteynerde çalıştığı için servisin diskini göremez.

POST /senaryo: "şu kalemin firesi yüzde şu kadar azalırsa" sorusunun yıllık tasarrufu,
enerji, CO2 ve ROI'si (analiz.senaryo). Sonuç veritabanına yazılmaz.

Çalıştırma: uvicorn analiz.servis:uygulama --reload
"""

import base64
import logging
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from analiz.eposta import eposta_olustur
from analiz.rapor import CIKTI_KLASORU, PROJE_KLASORU, pdf_olustur
from analiz.rapor_verisi import rapor_verisi_hazirla
from analiz.senaryo import GecersizIstek, senaryo_hesapla
from analiz.veri_okuma import (
    kusur_sebeplerini_oku, motor_olustur, parametreleri_oku, rapor_kaydini_yaz, rota_asamalari_oku,
    siradaki_vardiyayi_bul, uretim_verilerini_oku, vardiyalari_oku,
)

# Genel seviye WARNING: kütüphanelerin (ör. WeasyPrint) bilgi mesajları gizlenir.
# Servisin kendi logger'ı INFO: "rapor oluşturuldu" gibi mesajlar görünür.
logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)
log.setLevel(logging.INFO)

uygulama = FastAPI(title="Fire analizi servisi")


@uygulama.post("/vardiya-raporu")
def vardiya_raporu():
    """Sıradaki vardiyanın raporunu üretir.

    Düz def (async değil): WeasyPrint ve pandas bloklayan kod; FastAPI düz def
    fonksiyonlarını ayrı bir iş parçacığında çalıştırır, sunucu kilitlenmez.
    """
    motor = motor_olustur()
    vardiya_kodu = siradaki_vardiyayi_bul(motor)
    if vardiya_kodu is None:
        log.info("Raporlanacak vardiya kalmadı.")
        return {"vardiya_kodu": None, "mesaj": "Raporlanacak vardiya kalmadı."}

    try:
        pres_calismalari, fire_kayitlari = uretim_verilerini_oku(motor)
        veri = rapor_verisi_hazirla(
            vardiya_kodu, vardiyalari_oku(motor), pres_calismalari, fire_kayitlari,
            kusur_sebeplerini_oku(motor), rota_asamalari_oku(motor), parametreleri_oku(motor),
        )
        pdf_yolu = pdf_olustur(veri, CIKTI_KLASORU / f"{vardiya_kodu}.pdf")
        eposta = eposta_olustur(veri)
    except Exception as hata:
        # Vardiya atlanmaz: başarılı satırı olmadığı için sonraki çağrıda yeniden denenir.
        log.exception("%s raporu oluşturulamadı.", vardiya_kodu)
        rapor_kaydini_yaz(motor, vardiya_kodu, "hata", None)
        return JSONResponse(
            status_code=500,
            content={"vardiya_kodu": vardiya_kodu, "mesaj": f"Rapor oluşturulamadı: {hata}"},
        )

    # Proje klasörüne göre, "/" ile: Windows'ta da Docker'da da aynı biçimde saklanır.
    rapor_kaydini_yaz(motor, vardiya_kodu, "basarili",
                      pdf_yolu.relative_to(PROJE_KLASORU).as_posix())
    log.info("%s raporu oluşturuldu: %s", vardiya_kodu, pdf_yolu)
    return {
        "vardiya_kodu": vardiya_kodu,
        "durum": veri["durum"],
        "pdf_dosya_adi": pdf_yolu.name,
        "pdf_base64": base64.b64encode(pdf_yolu.read_bytes()).decode("ascii"),
        # n8n Send Email düğümü konu ve gövdeyi buradan alır (metin Python'da üretilir).
        "eposta": eposta,
    }


# --- Senaryo ------------------------------------------------------------------------------

class Degisiklik(BaseModel):
    """Bir kalemin firesindeki azalma. asama için ad, sebep için sebep_id gerekir."""
    tur: Literal["yapisal", "asama", "sebep"]
    azalma_orani: float = Field(gt=0, le=1, description="0'dan büyük, en fazla 1 (0,2 = %20)")
    ad: str | None = Field(default=None, description="Aşama adı (tur = asama)")
    sebep_id: int | None = Field(default=None, description="Sebep numarası (tur = sebep)")


class SenaryoIstegi(BaseModel):
    degisiklikler: list[Degisiklik] = Field(min_length=1)
    baslangic: date | None = Field(default=None, description="Taban dönem başı; boşsa son 120 vardiya")
    bitis: date | None = Field(default=None, description="Taban dönem sonu (dahil)")
    fiyat_tarihi: date | None = Field(default=None, description="Boşsa taban dönemin son vardiyası")
    yatirim_tl: float | None = Field(default=None, gt=0)

    # /docs'taki "Try it out" bu gövdeyle açılır.
    model_config = {"json_schema_extra": {"examples": [{
        "degisiklikler": [
            {"tur": "yapisal", "azalma_orani": 0.10},
            {"tur": "sebep", "sebep_id": 7, "azalma_orani": 0.50},   # Toz boya – kabarcık
        ],
        "yatirim_tl": 500000,
    }]}}


@uygulama.post("/senaryo")
def senaryo(istek: SenaryoIstegi):
    """Fire azalma senaryosunun yıllık etkisi (sağlam ürün sabit modeli).

    Değişken tasarruf ve kapasite kazancı (fırsat, teorik üst sınır) ayrı döner,
    toplanmaz; ROI yalnızca değişken tasarrufla. Hatalı istek 422.
    """
    motor = motor_olustur()
    pres_calismalari, fire_kayitlari = uretim_verilerini_oku(motor)
    try:
        return senaryo_hesapla(
            [d.model_dump(exclude_none=True) for d in istek.degisiklikler],
            vardiyalari_oku(motor), pres_calismalari, fire_kayitlari, kusur_sebeplerini_oku(motor),
            rota_asamalari_oku(motor), parametreleri_oku(motor),
            baslangic=istek.baslangic, bitis=istek.bitis, fiyat_tarihi=istek.fiyat_tarihi,
            yatirim_tl=istek.yatirim_tl,
        )
    except GecersizIstek as hata:
        raise HTTPException(status_code=422, detail=str(hata))
