"""Analiz servisi: n8n'in vardiya sonunda çağırdığı HTTP uç noktası.

Her çağrıda başarılı raporu olmayan en eski vardiyayı raporlar, sonucu
vardiya_raporlari tablosuna yazar ve PDF'i cevabın içinde (base64) döndürür.
n8n ayrı bir konteynerde çalıştığı için servisin diskini göremez.

Çalıştırma: uvicorn analiz.servis:uygulama --reload
"""

import base64
import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from analiz.rapor import CIKTI_KLASORU, PROJE_KLASORU, pdf_olustur
from analiz.rapor_verisi import rapor_verisi_hazirla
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
    }
