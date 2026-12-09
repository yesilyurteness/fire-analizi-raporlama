"""Raporu gönderen e-postanın konusu ve gövdesi (düz metin ve HTML).

Metni n8n değil bu modül üretir; n8n yalnızca alanları Send Email düğümüne yerleştirir.
Yeni yorum yazılmaz: bütün cümleler rapor verisinden (durum bandı, kutular, yönetici
değerlendirmesi) gelir. Şablonlar: sablonlar/eposta.txt ve sablonlar/eposta.html.
"""

import os

from jinja2 import Environment, FileSystemLoader, select_autoescape

from analiz import bicim
from analiz.rapor import SABLON_KLASORU, SAYFA_BASLIKLARI

VARSAYILAN_TESIS_ADI = "Alüminyum Ekstrüzyon Tesisi"
IMZA = "Bu e-posta otomatik oluşturulmuştur. Veriler sentetik bir veri setinden alınmıştır."


def tesis_adi() -> str:
    """TESIS_ADI ortam değişkeni; tanımlı değilse ya da boşsa varsayılan ad."""
    return os.environ.get("TESIS_ADI", "").strip() or VARSAYILAN_TESIS_ADI


def giris_cumlesi(tesis: str, tarih: str, vardiya: str, ekip: str) -> str:
    """Ad "i" ile bitiyorsa iyelik eki "'nin" (… Tesisi'nin); bitmiyorsa ek gerektirmeyen cümle.

    Tam Türkçe ünlü uyumu yerine bilerek basit kural: varsayılan ad ve benzerleri ("… Tesisi")
    için doğru, diğer adlarda yanlış ek yazmak yerine eksiz biçim kullanılır.
    """
    if tesis.endswith("i"):
        return (f"{tesis}'nin {tarih} tarihli {vardiya} vardiyasına (Ekip {ekip}) ait "
                f"fire analizi raporu ektedir.")
    return f"Tesis: {tesis} · {tarih} {vardiya} vardiyası (Ekip {ekip}) fire analizi raporu ektedir."


def konu(veri: dict) -> str:
    """"Vardiya Fire Raporu – 11 Mart 2026 Gündüz (Ekip A)"; üst sınır aşımı varsa " · N alarm".

    N: yalnızca üst sınır aşımları (toplam oran + sebepler); alt sınır altı ("bilgi") sayılmaz.
    Geçmiş yetersizse alarm hesaplanmaz, ek yok.
    """
    metin = f"Vardiya Fire Raporu – {veri['tarih_metni']} {veri['vardiya_adi']} (Ekip {veri['ekip']})"
    if veri["yeterli_gecmis"] and veri["ust_alarm_sayisi"] > 0:
        metin += f" · {veri['ust_alarm_sayisi']} alarm"
    return metin


def _kutu(kutular: list[dict], etiket: str) -> dict:
    return next(k for k in kutular if k["etiket"] == etiket)


def ozet_satirlari(veri: dict) -> list[str]:
    """"Vardiya özeti" satırları. Geçmiş yetersizse ortalama yazılmaz, yalnızca değer."""
    ortalamali = veri["yeterli_gecmis"]

    def oran(etiket):
        k = _kutu(veri["kutular"], etiket)
        deger = bicim.yuzde(k["deger"], k["basamak"])
        if ortalamali and k["ortalama"] is not None:
            deger += f" (ort. {bicim.yuzde(k['ortalama'], k['basamak'])})"
        return f"{etiket}: {deger}"

    sebep = str(len(veri["alarmlar"])) if veri["yeterli_gecmis"] else bicim.BOS
    simge = veri["durum"]["simge"]
    return [
        # Geçmiş yetersizken simge "–": madde işaretiyle yan yana anlamsız, yazılmaz.
        veri["durum"]["metin"] if simge == bicim.BOS else f"{simge} {veri['durum']['metin']}",
        oran("Randıman"),
        oran("Kusur fire oranı"),
        f"Değişken kayıp: {bicim.tl(_kutu(veri['bedel_kutulari'], 'Değişken kayıp')['deger'])}",
        f"Kontrol dışı sebep sayısı: {sebep}",
    ]


def sayfa_rehberi() -> str:
    """"Rapor 4 sayfadır: 1. Vardiya özeti, 2. …" (rapordaki sayfa başlıklarından)."""
    sayfalar = ", ".join(f"{i}. {ad}" for i, ad in enumerate(SAYFA_BASLIKLARI, 1))
    return f"Rapor {len(SAYFA_BASLIKLARI)} sayfadır: {sayfalar}."


def eposta_olustur(veri: dict) -> dict:
    """POST /vardiya-raporu cevabındaki "eposta" nesnesi: konu, metin (düz metin), html."""
    baglam = {
        "giris": giris_cumlesi(tesis_adi(), veri["tarih_metni"], veri["vardiya_adi"].lower(),
                               veri["ekip"]),
        "ozet": ozet_satirlari(veri),
        "degerlendirme": veri["yonetici_degerlendirmesi"],
        # Rapordaki bağlantının aynısı (rapor_verisi.senaryo_baglantisi).
        "senaryo_baglantisi": veri["senaryo_baglantisi"],
        "sayfa_rehberi": sayfa_rehberi(),
        "imza": IMZA,
    }
    # Kaçış yalnızca HTML'de; düz metin olduğu gibi.
    ortam = Environment(loader=FileSystemLoader(SABLON_KLASORU),
                        autoescape=select_autoescape(["html"]), keep_trailing_newline=True)
    return {
        "konu": konu(veri),
        "metin": ortam.get_template("eposta.txt").render(**baglam),
        "html": ortam.get_template("eposta.html").render(**baglam),
    }
