"""Analiz servisi: HTTP uç noktaları.

POST /vardiya-raporu (n8n vardiya sonunda gövdesiz çağırır): başarılı raporu olmayan en eski
vardiyayı raporlar, sonucu vardiya_raporlari tablosuna yazar ve PDF'i cevabın içinde
(base64) ve e-postanın konusunu ve gövdesini (analiz.eposta) döndürür. n8n ayrı bir
konteynerde çalıştığı için servisin diskini göremez. Gövdeyle (tarih + vardiya_tipi)
çağrılırsa o vardiyanın raporu yeniden üretilir ama tabloya yazılmaz: sıradaki vardiya
(siradaki_vardiyayi_bul) ve otomatik akış etkilenmez.

POST /senaryo: "şu kalemin firesi yüzde şu kadar azalırsa" sorusunun yıllık tasarrufu,
enerji, CO2 ve ROI'si (analiz.senaryo). Sonuç veritabanına yazılmaz.

GET /senaryo-analizi (v2.1): tarayıcı için senaryo sayfası (Jinja2 şablonu + düz JavaScript,
analiz/statik/). Hesap tarayıcıda yapılmaz, sayfa POST /senaryo'yu çağırır. Açılır listeler
ve tarih varsayılanları GET /senaryo/secenekler ile aynı fonksiyondan (senaryo_secenekleri)
gelir ve sayfaya gömülür; URL parametreleriyle gelen ön seçim sunucuda denetlenir (test
edilebilir). Font ve JS/CSS servisten sunulur: iç ağda internet olmayabilir, CDN yok.
Kimlik doğrulama yok: iç ağ için tasarlandı.

Cevap modelleri (Pydantic) /docs'ta cevabın gerçek yapısını gösterir; FastAPI cevabı bu
modellere göre doğrular ve modelde olmayan alanı atar (testler alanların eksiksiz olduğunu
kontrol eder).

Uç nokta fonksiyonları düz def (async değil): WeasyPrint ve pandas bloklayan kod; FastAPI
düz def fonksiyonlarını ayrı bir iş parçacığında çalıştırır, sunucu kilitlenmez.
Docstring'ler /docs'ta açıklama olarak görünür; bu yüzden kullanıcıya yöneliktir.

Çalıştırma: uvicorn analiz.servis:uygulama --reload
"""

import base64
import logging
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field

from analiz.eposta import eposta_olustur, tesis_adi
from analiz.rapor import CIKTI_KLASORU, PROJE_KLASORU, SABLON_KLASORU, pdf_olustur
from analiz.rapor_verisi import rapor_verisi_hazirla
from analiz.renkler import RENKLER
from analiz.senaryo import GecersizIstek, senaryo_hesapla, senaryo_secenekleri
from analiz.veri_okuma import (
    kusur_sebeplerini_oku, motor_olustur, parametreleri_oku, rapor_kaydini_yaz, rota_asamalari_oku,
    siradaki_vardiyayi_bul, uretim_verilerini_oku, vardiyalari_oku,
)

# Genel seviye WARNING: kütüphanelerin (ör. WeasyPrint) bilgi mesajları gizlenir.
# Servisin kendi logger'ı INFO: "rapor oluşturuldu" gibi mesajlar görünür.
logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)
log.setLevel(logging.INFO)

uygulama = FastAPI(title="Fire analizi servisi", version="2.1.0")   # /docs başlığındaki sürüm

# Senaryo sayfasının JS/CSS'i ve rapordaki Inter fontu servisten sunulur: fabrika iç ağında
# internet olmayabilir, dış CDN kullanılmaz.
STATIK_KLASORU = Path(__file__).resolve().parent / "statik"
uygulama.mount("/statik", StaticFiles(directory=STATIK_KLASORU), name="statik")
uygulama.mount("/yazi-tipleri", StaticFiles(directory=SABLON_KLASORU / "yazi_tipleri"), name="yazi_tipleri")
SABLONLAR = Jinja2Templates(directory=SABLON_KLASORU)   # .html şablonlarında otomatik kaçış açık


# --- Vardiya raporu: istek ve cevap modelleri -------------------------------------------------

class VardiyaSecimi(BaseModel):
    """Raporu yeniden üretilecek vardiya (vardiyalar tablosundaki tarih ve vardiya_tipi)."""
    # Yanlış yazılmış alan (ör. "vardiya") sessizce yok sayılmasın, 422 versin.
    model_config = ConfigDict(extra="forbid", json_schema_extra={
        "examples": [{"tarih": "2026-03-11", "vardiya_tipi": "gunduz"}]})

    tarih: date = Field(description="Vardiyanın tarihi (gece vardiyası başladığı günün tarihini taşır)")
    vardiya_tipi: Literal["gunduz", "gece"] = Field(description="gunduz (08–20) ya da gece (20–08)")


class Durum(BaseModel):
    """Raporun 1. sayfasındaki durum bandı."""
    seviye: Literal["kritik", "dikkat", "bilgi", "iyi"]
    simge: str = Field(description="● kritik, ▲ dikkat, ▼ bilgi, ✓ iyi; – yeterli geçmiş yok")
    metin: str


class Eposta(BaseModel):
    """Raporu gönderen e-posta; n8n Send Email düğümü alanları buradan alır."""
    konu: str
    metin: str = Field(description="Düz metin gövde")
    html: str = Field(description="HTML gövde (satır içi stil)")


class VardiyaRaporu(BaseModel):
    vardiya_kodu: str = Field(examples=["20260311-gunduz"])
    durum: Durum
    pdf_dosya_adi: str = Field(examples=["20260311-gunduz.pdf"])
    pdf_base64: str = Field(description="PDF raporun kendisi, base64 ile kodlanmış")
    eposta: Eposta


class VardiyaKalmadi(BaseModel):
    vardiya_kodu: None = Field(description="Raporlanacak vardiya kalmadıysa boş")
    mesaj: str


class Hata(BaseModel):
    detail: str


class RaporHatasi(BaseModel):
    vardiya_kodu: str
    mesaj: str


@uygulama.post(
    "/vardiya-raporu",
    response_model=VardiyaRaporu | VardiyaKalmadi,
    responses={404: {"model": Hata, "description": "Böyle bir vardiya yok"},
               500: {"model": RaporHatasi, "description": "Rapor oluşturulamadı"}},
)
def vardiya_raporu(secim: VardiyaSecimi | None = Body(default=None)):
    """Vardiya raporunu (PDF) ve e-posta metnini üretir.

    - **Gövdesiz:** raporu henüz oluşturulmamış en eski vardiyayı raporlar ve vardiyayı
      raporlanmış olarak kaydeder. Otomatik akış (n8n) böyle çağırır. Raporlanacak
      vardiya kalmadıysa `vardiya_kodu` boş döner.
    - **Gövdeyle** (`tarih`, `vardiya_tipi`): o vardiyanın raporunu yeniden üretir;
      kayıt tutulmaz, sıradaki vardiya değişmez. Böyle bir vardiya yoksa 404.

    PDF ayrıca sunucuda `raporlar/cikti/` klasörüne yazılır.
    """
    motor = motor_olustur()
    kayit_tut = secim is None   # yalnızca otomatik akış vardiya_raporlari'na yazar
    vardiyalar = vardiyalari_oku(motor)

    if kayit_tut:
        vardiya_kodu = siradaki_vardiyayi_bul(motor)
        if vardiya_kodu is None:
            log.info("Raporlanacak vardiya kalmadı.")
            return {"vardiya_kodu": None, "mesaj": "Raporlanacak vardiya kalmadı."}
    else:
        vardiya_kodu = f"{secim.tarih:%Y%m%d}-{secim.vardiya_tipi}"
        if vardiya_kodu not in set(vardiyalar["vardiya_kodu"]):
            raise HTTPException(status_code=404, detail=f"Vardiya bulunamadı: {vardiya_kodu}")

    try:
        pres_calismalari, fire_kayitlari = uretim_verilerini_oku(motor)
        veri = rapor_verisi_hazirla(
            vardiya_kodu, vardiyalar, pres_calismalari, fire_kayitlari,
            kusur_sebeplerini_oku(motor), rota_asamalari_oku(motor), parametreleri_oku(motor),
        )
        pdf_yolu = pdf_olustur(veri, CIKTI_KLASORU / f"{vardiya_kodu}.pdf")
        eposta = eposta_olustur(veri)
    except Exception as hata:
        log.exception("%s raporu oluşturulamadı.", vardiya_kodu)
        if kayit_tut:
            # Vardiya atlanmaz: başarılı satırı olmadığı için sonraki çağrıda yeniden denenir.
            rapor_kaydini_yaz(motor, vardiya_kodu, "hata", None)
        return JSONResponse(
            status_code=500,
            content={"vardiya_kodu": vardiya_kodu, "mesaj": f"Rapor oluşturulamadı: {hata}"},
        )

    if kayit_tut:
        # Proje klasörüne göre, "/" ile: Windows'ta da Docker'da da aynı biçimde saklanır.
        rapor_kaydini_yaz(motor, vardiya_kodu, "basarili",
                          pdf_yolu.relative_to(PROJE_KLASORU).as_posix())
        log.info("%s raporu oluşturuldu: %s", vardiya_kodu, pdf_yolu)
    else:
        log.info("%s raporu yeniden üretildi (kayıt tutulmadı): %s", vardiya_kodu, pdf_yolu)
    return {
        "vardiya_kodu": vardiya_kodu,
        "durum": veri["durum"],
        "pdf_dosya_adi": pdf_yolu.name,
        "pdf_base64": base64.b64encode(pdf_yolu.read_bytes()).decode("ascii"),
        # n8n Send Email düğümü konu ve gövdeyi buradan alır (metin Python'da üretilir).
        "eposta": eposta,
    }


# --- Senaryo: istek ve cevap modelleri --------------------------------------------------------

class Degisiklik(BaseModel):
    """Bir kalemin firesindeki azalma. asama için ad, sebep için sebep_id gerekir."""
    tur: Literal["yapisal", "asama", "sebep"] = Field(
        description="yapisal: yapısal fire; asama: bir aşamanın bütün kusurları; sebep: tek kusur sebebi")
    azalma_orani: float = Field(gt=0, le=1, description="0'dan büyük, en fazla 1 (0,2 = %20)")
    ad: str | None = Field(default=None, description="Aşama adı (tur = asama), ör. \"Toz boya\"")
    sebep_id: int | None = Field(default=None, description="Sebep numarası (tur = sebep), ör. 7 = kabarcık")


class SenaryoIstegi(BaseModel):
    degisiklikler: list[Degisiklik] = Field(min_length=1)
    baslangic: date | None = Field(default=None, description="Taban dönem başı (dahil); boşsa bitiş tarihine "
                                   "(o da boşsa verinin sonuna) kadarki son 120 vardiya, daha azı varsa hepsi")
    bitis: date | None = Field(default=None, description="Taban dönem sonu (dahil); boşsa verinin sonu")
    fiyat_tarihi: date | None = Field(default=None, description="Fiyatların alınacağı tarih; boşsa bitiş tarihi, "
                                      "o da boşsa taban dönemin son vardiyası")
    yatirim_tl: float | None = Field(default=None, gt=0,
                                     description="İsteğe bağlı; verilirse geri ödeme süresi hesaplanır")

    # /docs'taki "Try it out" bu gövdeyle açılır.
    model_config = {"json_schema_extra": {"examples": [{
        "degisiklikler": [
            {"tur": "yapisal", "azalma_orani": 0.10},
            {"tur": "sebep", "sebep_id": 7, "azalma_orani": 0.50},   # Toz boya – kabarcık
        ],
        "yatirim_tl": 500000,
    }]}}


class Taban(BaseModel):
    baslangic: date
    bitis: date
    vardiya_sayisi: int
    fiyat_tarihi: date
    yillik_vardiya_sayisi: float
    yillik_degisken_kayip_tl: float
    yillik_kapasite_kaybi_tl: float


class YillikEtki(BaseModel):
    """Yıllık azalma: fire, boşa gitmeyen enerji ve CO2, değişken tasarruf ve kalemleri."""
    fire_kg: float
    elektrik_kwh: float
    dogalgaz_kwh: float
    co2_tesis_ici_kg: float
    co2_tedarik_zinciri_kg: float
    net_malzeme_tl: float
    elektrik_tl: float
    dogalgaz_tl: float
    malzeme_tl: float
    degisken_tasarruf_tl: float
    degisken_kaybin_payi: float = Field(description="Tasarrufun taban değişken kayba oranı (0,074 = %7,4)")


class OnceSonra(BaseModel):
    once: float
    sonra: float


class OnceSonraDegisim(OnceSonra):
    degisim: float


class Kapasite(BaseModel):
    yillik_kazanc_tl: float = Field(description="Fırsat maliyeti; değişken tasarrufla toplanmaz")


class Etki(BaseModel):
    yillik: YillikEtki
    randiman: OnceSonra
    cbam_tahmini_kg_kg: OnceSonraDegisim
    karbon_ayak_izi_kg_kg: OnceSonraDegisim


class DegisiklikSonucu(Etki):
    tur: Literal["yapisal", "asama", "sebep"]
    ad: str | None
    sebep_id: int | None
    etiket: str = Field(examples=["Toz boya – kabarcık"])
    azalma_orani: float
    kapasite: Kapasite


class KapasiteToplam(Kapasite):
    aciklama: str


class Yatirim(BaseModel):
    tutar_tl: float
    geri_odeme_suresi_ay: float | None = Field(description="İskontosuz basit geri ödeme; tasarruf yoksa boş")
    yillik_getiri_orani: float | None


class SenaryoCevabi(BaseModel):
    taban: Taban
    varsayim: str
    degisiklikler: list[DegisiklikSonucu]
    toplam: Etki = Field(description="Bütün değişiklikler birlikte")
    kapasite: KapasiteToplam
    yatirim: Yatirim | None = Field(description="yatirim_tl verilmediyse boş")


@uygulama.post("/senaryo", response_model=SenaryoCevabi,
               responses={422: {"description": "Hatalı istek (ör. aynı kalem iki kez)"}})
def senaryo(istek: SenaryoIstegi):
    """Fire azalma senaryosunun yıllık etkisi.

    Model "sağlam ürün sabit"tir: aynı ürün daha az kütükle yapılır. Daha az fire, o kadar
    daha az kütük alımı ve o kaleme kadar harcanmayan enerji ve malzeme demektir. Sonuç
    yıllık değişken tasarruf, enerji, CO2 ve CBAM etkisidir.

    Kapasite kazancı (fırsat maliyeti, teorik üst sınır) ayrı döner, tasarrufla toplanmaz.
    `yatirim_tl` verilirse geri ödeme süresi hesaplanır; verilmezse yıllık tasarruf, bu
    iyileştirme için bir yılda geri dönecek azami yatırım olarak okunabilir.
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


# --- Senaryo seçenekleri -----------------------------------------------------------------------

class SebepSecenegi(BaseModel):
    sebep_id: int
    asama: str
    sebep_adi: str
    etiket: str = Field(examples=["Toz boya – kabarcık"])


class TarihAraligi(BaseModel):
    baslangic: date
    bitis: date


class VarsayilanTaban(TarihAraligi):
    vardiya_sayisi: int
    fiyat_tarihi: date


class SenaryoSecenekleri(BaseModel):
    asamalar: list[str] = Field(description="Kusur sebebi olan aşamalar, proses sırasıyla")
    sebepler: list[SebepSecenegi]
    veri_araligi: TarihAraligi = Field(description="Veritabanındaki ilk ve son vardiyanın tarihi")
    varsayilan_taban: VarsayilanTaban = Field(
        description="Yalnızca bitiş tarihi verilen (ya da tarihsiz) senaryo isteğinin kullanacağı taban")
    tam_taban_vardiya_sayisi: int = Field(description="Varsayılan taban uzunluğu (vardiya)")
    kisa_taban_esigi: int = Field(description="Bundan kısa tabanda sonuç birkaç vardiyanın dalgalanmasına çok duyarlı")


def _secenekler(motor, bitis: date | None) -> dict:
    try:
        return senaryo_secenekleri(vardiyalari_oku(motor), kusur_sebeplerini_oku(motor), bitis=bitis)
    except GecersizIstek as hata:
        raise HTTPException(status_code=422, detail=str(hata))


@uygulama.get("/senaryo/secenekler", response_model=SenaryoSecenekleri,
              responses={422: {"description": "Bitiş tarihinden önce vardiya yok"}})
def secenekler(bitis: date | None = None):
    """Senaryo isteğinde seçilebilecek aşamalar ve sebepler, verinin tarih aralığı ve varsayılan taban.

    `bitis` verilirse varsayılan taban, o tarihe kadarki (dahil) son 120 vardiyadır (daha azı
    varsa hepsi); fiyat tarihi de `bitis` olur.
    """
    return _secenekler(motor_olustur(), bitis)


# --- Senaryo analizi sayfası --------------------------------------------------------------------

SECIM_BULUNAMADI = "Bağlantıdaki seçim bulunamadı; sayfa varsayılan hâliyle açıldı."


def on_secim(tur: str | None, ad: str | None, sebep_id: int | None, oran: float,
             secenekler: dict) -> tuple[dict | None, str | None]:
    """URL parametrelerinden sayfanın ilk değişiklik satırı ve (varsa) uyarı.

    Bilinmeyen aşama ya da sebep hata vermez: bağlantıyla gelen kullanıcı hata sayfası
    yerine varsayılan sayfayı ve bir uyarı görür. Oran kaydırıcının adımına (%5) yuvarlanır.
    """
    if tur is None:
        return None, None
    oran = round(oran * 20) / 20
    if tur == "yapisal":
        return {"tur": tur, "azalma_orani": oran}, None
    if tur == "asama" and ad in secenekler["asamalar"]:
        return {"tur": tur, "ad": ad, "azalma_orani": oran}, None
    if tur == "sebep" and sebep_id in {s["sebep_id"] for s in secenekler["sebepler"]}:
        return {"tur": tur, "sebep_id": sebep_id, "azalma_orani": oran}, None
    return None, SECIM_BULUNAMADI


@uygulama.get("/senaryo-analizi", response_class=HTMLResponse,
              responses={422: {"description": "Hatalı parametre (ör. oran 1'den büyük)"}})
def senaryo_analizi(
    istek: Request,
    tur: Literal["yapisal", "asama", "sebep"] | None = None,
    ad: str | None = Query(default=None, description="Aşama adı (tur = asama)"),
    sebep_id: int | None = Query(default=None, description="Sebep numarası (tur = sebep)"),
    oran: float = Query(default=0.5, ge=0.05, le=1, description="Azalma oranı (0,5 = %50), %5 adımla"),
    bitis: date | None = Query(default=None, description="Taban dönem sonu; taban bu tarihe kadarki son 120 vardiya"),
):
    """Senaryo analizi sayfası (tarayıcı için HTML).

    Hesap `POST /senaryo` ile yapılır; sayfa yalnızca girdileri toplar ve sonucu gösterir.
    URL parametreleriyle bir değişiklik seçili açılır, ör.
    `/senaryo-analizi?tur=sebep&sebep_id=7&oran=0.5&bitis=2026-03-11`. Kimlik doğrulama
    yoktur: iç ağ için tasarlanmıştır.
    """
    secenekler = _secenekler(motor_olustur(), bitis)
    secim, uyari = on_secim(tur, ad, sebep_id, oran, secenekler)
    return SABLONLAR.TemplateResponse(istek, "senaryo_analizi.html", {
        "tesis_adi": tesis_adi(),
        "renkler": RENKLER,
        # Tarihler JSON'a "2026-03-11" biçiminde (tojson date nesnesini tanımaz).
        "baslangic_durumu": jsonable_encoder({"secenekler": secenekler, "on_secim": secim}),
        "uyari": uyari,
    })
