"""POST /vardiya-raporu ve POST /senaryo uç noktalarının testleri.

Veritabanı ve rapor fonksiyonları monkeypatch ile sahteleriyle değiştirilir;
testler veritabanına dokunmaz, gerçek PDF üretmez.
"""

import base64
import json
import re

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from analiz import servis

SAHTE_PDF = b"%PDF-1.7 sahte rapor"
SAHTE_DURUM = {"seviye": "iyi", "simge": "✓", "metin": "Toplam fire normal."}
SAHTE_EPOSTA = {"konu": "Vardiya Fire Raporu – 1 Ocak 2026 Gündüz (Ekip A)", "metin": "Merhaba,",
                "html": "<p>Merhaba,</p>"}
VARDIYALAR = ["20260101-gunduz", "20260101-gece", "20260311-gunduz"]


@pytest.fixture
def yazilan_kayitlar(monkeypatch, tmp_path):
    """Veritabanı fonksiyonlarını sahteleriyle değiştirir; tabloya yazılanları liste olarak verir.

    Sahte siradaki_vardiyayi_bul gerçeği gibi davranır: "basarili" kaydı olmayan ilk vardiya.
    """
    kayitlar = []

    def siradaki(motor):
        raporlanan = {kod for kod, durum, _ in kayitlar if durum == "basarili"}
        return next((kod for kod in VARDIYALAR if kod not in raporlanan), None)

    monkeypatch.setattr(servis, "motor_olustur", lambda: None)
    monkeypatch.setattr(servis, "siradaki_vardiyayi_bul", siradaki)
    monkeypatch.setattr(servis, "rapor_kaydini_yaz",
                        lambda motor, kod, durum, yol: kayitlar.append((kod, durum, yol)))
    monkeypatch.setattr(servis, "uretim_verilerini_oku", lambda motor: (None, None))
    monkeypatch.setattr(servis, "vardiyalari_oku", lambda motor: pd.DataFrame({"vardiya_kodu": VARDIYALAR}))
    monkeypatch.setattr(servis, "kusur_sebeplerini_oku", lambda motor: None)
    monkeypatch.setattr(servis, "rota_asamalari_oku", lambda motor: None)
    monkeypatch.setattr(servis, "parametreleri_oku", lambda motor: None)
    monkeypatch.setattr(servis, "rapor_verisi_hazirla", lambda kod, *tablolar: {"durum": SAHTE_DURUM})
    monkeypatch.setattr(servis, "eposta_olustur", lambda veri: SAHTE_EPOSTA)
    monkeypatch.setattr(servis, "pdf_olustur", sahte_pdf_olustur)
    # PDF'ler gerçek proje klasörüne değil, testin geçici klasörüne yazılır.
    monkeypatch.setattr(servis, "PROJE_KLASORU", tmp_path)
    monkeypatch.setattr(servis, "CIKTI_KLASORU", tmp_path / "raporlar" / "cikti")
    return kayitlar


def sahte_pdf_olustur(veri, cikti_yolu):
    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    cikti_yolu.write_bytes(SAHTE_PDF)
    return cikti_yolu


def hatali_pdf_olustur(veri, cikti_yolu):
    raise RuntimeError("WeasyPrint çalışmadı")


def rapor_istegi(govde=None):
    istemci = TestClient(servis.uygulama)
    return istemci.post("/vardiya-raporu") if govde is None else istemci.post("/vardiya-raporu", json=govde)


def test_vardiya_kalmadiysa_mesaj_doner_ve_kayit_yazilmaz(yazilan_kayitlar, monkeypatch):
    monkeypatch.setattr(servis, "siradaki_vardiyayi_bul", lambda motor: None)

    cevap = rapor_istegi()

    assert cevap.status_code == 200
    assert cevap.json() == {"vardiya_kodu": None, "mesaj": "Raporlanacak vardiya kalmadı."}
    assert yazilan_kayitlar == []


def test_govdesiz_rapor_kaydedilir_ve_pdf_cevapta_doner(yazilan_kayitlar):
    cevap = rapor_istegi()

    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["vardiya_kodu"] == "20260101-gunduz"
    assert govde["durum"] == SAHTE_DURUM
    assert govde["pdf_dosya_adi"] == "20260101-gunduz.pdf"
    assert base64.b64decode(govde["pdf_base64"]) == SAHTE_PDF
    # n8n'in Send Email düğümü konu ve gövdeyi bu nesneden alır.
    assert govde["eposta"] == SAHTE_EPOSTA
    assert yazilan_kayitlar == [
        ("20260101-gunduz", "basarili", "raporlar/cikti/20260101-gunduz.pdf")
    ]


def test_rapor_hata_verirse_hata_kaydedilir_ve_500_doner(yazilan_kayitlar, monkeypatch):
    monkeypatch.setattr(servis, "pdf_olustur", hatali_pdf_olustur)

    cevap = rapor_istegi()

    assert cevap.status_code == 500
    assert cevap.json() == {
        "vardiya_kodu": "20260101-gunduz",
        "mesaj": "Rapor oluşturulamadı: WeasyPrint çalışmadı",
    }
    assert yazilan_kayitlar == [("20260101-gunduz", "hata", None)]


# --- POST /senaryo ---------------------------------------------------------------------------

@pytest.fixture
def senaryo_verisi(monkeypatch):
    """Okuma fonksiyonları test_senaryo'daki el örneğini (V1, 3 Nisan) döndürür."""
    from testler.test_kutle_akisi import ORNEK_ROTALAR, ornek
    from testler.test_senaryo import PARAMETRELER, SEBEPLER, VARDIYA

    monkeypatch.setattr(servis, "motor_olustur", lambda: None)
    monkeypatch.setattr(servis, "uretim_verilerini_oku", lambda motor: ornek())
    monkeypatch.setattr(servis, "vardiyalari_oku", lambda motor: VARDIYA)
    monkeypatch.setattr(servis, "kusur_sebeplerini_oku", lambda motor: SEBEPLER)
    monkeypatch.setattr(servis, "rota_asamalari_oku", lambda motor: ORNEK_ROTALAR)
    monkeypatch.setattr(servis, "parametreleri_oku", lambda motor: PARAMETRELER)


def senaryo_istegi(govde):
    return TestClient(servis.uygulama).post("/senaryo", json=govde)


def test_secenekler_uc_noktasi(senaryo_verisi):
    istemci = TestClient(servis.uygulama)
    cevap = istemci.get("/senaryo/secenekler")
    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["asamalar"] == ["Pres", "Kesme", "Toz boya", "Eloksal", "Paketleme"]
    assert govde["sebepler"][2] == {"sebep_id": 3, "asama": "Toz boya", "sebep_adi": "kabarcık",
                                    "etiket": "Toz boya – kabarcık"}
    assert govde["varsayilan_taban"] == {"baslangic": "2026-04-03", "bitis": "2026-04-03",
                                         "vardiya_sayisi": 1, "fiyat_tarihi": "2026-04-03"}

    # bitis verilirse fiyat tarihi bitis; öncesinde vardiya yoksa 422, biçim hatası da 422.
    assert istemci.get("/senaryo/secenekler?bitis=2026-04-04").json()["varsayilan_taban"][
        "fiyat_tarihi"] == "2026-04-04"
    assert istemci.get("/senaryo/secenekler?bitis=2026-04-02").status_code == 422
    assert istemci.get("/senaryo/secenekler?bitis=11-03-2026").status_code == 422


def sayfa(adres):
    """GET /senaryo-analizi...: (cevap, sayfaya gömülü başlangıç durumu ya da None)."""
    cevap = TestClient(servis.uygulama).get(adres)
    eslesme = re.search(r'id="baslangic_durumu">(.*?)</script>', cevap.text, re.S)
    return cevap, json.loads(eslesme.group(1)) if eslesme else None


def test_senaryo_sayfasi_200_ve_varsayilan_hali(senaryo_verisi):
    cevap, durum = sayfa("/senaryo-analizi")

    assert cevap.status_code == 200
    assert cevap.headers["content-type"].startswith("text/html")
    assert '<link rel="stylesheet" href="/statik/senaryo_analizi.css">' in cevap.text
    assert '<script src="/statik/senaryo_analizi.js"></script>' in cevap.text
    assert "http://" not in cevap.text and "https://" not in cevap.text   # dış kaynak (CDN) yok
    assert durum["on_secim"] is None
    assert durum["secenekler"]["varsayilan_taban"]["bitis"] == "2026-04-03"
    assert servis.SECIM_BULUNAMADI not in cevap.text
    # Renkler raporla aynı kaynaktan.
    assert f"--kritik: {servis.RENKLER['kritik']};" in cevap.text
    assert f"--ana-veri: {servis.RENKLER['ana_veri']};" in cevap.text
    assert f"--dikkat-zemin: {servis.RENKLER['dikkat_zemin']};" in cevap.text   # kısa taban uyarısı
    # Kısa taban uyarısı ve grafik bölümü başta gizli; JavaScript sonuca göre açar.
    assert '<p class="kisa-taban" id="kisa_taban_uyarisi" hidden></p>' in cevap.text
    assert '<section class="bolum" id="grafik_bolumu" hidden>' in cevap.text


@pytest.mark.parametrize("adres", ["/statik/senaryo_analizi.js", "/statik/senaryo_analizi.css",
                                   "/yazi-tipleri/Inter-Regular.ttf", "/yazi-tipleri/Inter-SemiBold.ttf"])
def test_statik_dosyalar_servisten(adres):
    assert TestClient(servis.uygulama).get(adres).status_code == 200


@pytest.mark.parametrize("sorgu, beklenen", [
    ("tur=sebep&sebep_id=3&oran=0.5", {"tur": "sebep", "sebep_id": 3, "azalma_orani": 0.5}),
    ("tur=asama&ad=Toz%20boya&oran=0.2", {"tur": "asama", "ad": "Toz boya", "azalma_orani": 0.2}),
    ("tur=yapisal&oran=1", {"tur": "yapisal", "azalma_orani": 1.0}),
    ("tur=yapisal", {"tur": "yapisal", "azalma_orani": 0.5}),                  # oran varsayılanı %50
    ("tur=yapisal&oran=0.33", {"tur": "yapisal", "azalma_orani": 0.35}),       # kaydırıcı adımına (%5)
])
def test_url_parametreleriyle_on_secim(senaryo_verisi, sorgu, beklenen):
    cevap, durum = sayfa(f"/senaryo-analizi?{sorgu}")
    assert cevap.status_code == 200
    assert durum["on_secim"] == beklenen


def test_bitis_parametresi_tabani_ve_fiyat_tarihini_doldurur(senaryo_verisi):
    _, durum = sayfa("/senaryo-analizi?tur=sebep&sebep_id=3&oran=0.5&bitis=2026-04-04")
    assert durum["secenekler"]["varsayilan_taban"] == {
        "baslangic": "2026-04-03", "bitis": "2026-04-03", "vardiya_sayisi": 1, "fiyat_tarihi": "2026-04-04"}


@pytest.mark.parametrize("sorgu", ["tur=sebep&sebep_id=99", "tur=asama&ad=Yok", "tur=sebep"])
def test_bilinmeyen_secim_varsayilan_sayfa_ve_uyari(senaryo_verisi, sorgu):
    cevap, durum = sayfa(f"/senaryo-analizi?{sorgu}")
    assert cevap.status_code == 200
    assert durum["on_secim"] is None
    assert servis.SECIM_BULUNAMADI in cevap.text


@pytest.mark.parametrize("sorgu", ["tur=sebep&sebep_id=3&oran=2", "tur=yapisal&oran=0.01",
                                   "tur=bilinmeyen", "bitis=2026-04-02"])
def test_hatali_sayfa_parametresi_422(senaryo_verisi, sorgu):
    assert TestClient(servis.uygulama).get(f"/senaryo-analizi?{sorgu}").status_code == 422


def test_senaryo_basarili(senaryo_verisi):
    cevap = senaryo_istegi({"degisiklikler": [{"tur": "yapisal", "azalma_orani": 0.1}],
                            "yatirim_tl": 500000})

    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["taban"]["fiyat_tarihi"] == "2026-04-03"
    assert govde["taban"]["vardiya_sayisi"] == 1
    assert govde["toplam"]["yillik"]["degisken_tasarruf_tl"] == pytest.approx(0.1 * 5969.5875 * 500)
    assert govde["yatirim"]["geri_odeme_suresi_ay"] == pytest.approx(500000 / 298479.375 * 12)
    assert govde["degisiklikler"][0]["etiket"] == "Yapısal fire"
    assert "iskontosuz basit geri ödeme" in govde["varsayim"]


def test_senaryo_tarihler_json_dan_okunur(senaryo_verisi):
    cevap = senaryo_istegi({"degisiklikler": [{"tur": "yapisal", "azalma_orani": 0.1}],
                            "fiyat_tarihi": "2026-04-04"})

    assert cevap.status_code == 200
    assert cevap.json()["toplam"]["yillik"]["elektrik_tl"] == pytest.approx(3375 * 4.232)


@pytest.mark.parametrize("govde", [
    {},                                                                        # degisiklikler yok
    {"degisiklikler": []},
    {"degisiklikler": [{"tur": "yapisal", "azalma_orani": 1.5}]},
    {"degisiklikler": [{"tur": "yapisal", "azalma_orani": 0}]},
    {"degisiklikler": [{"tur": "pres", "azalma_orani": 0.1}]},
    {"degisiklikler": [{"tur": "yapisal", "azalma_orani": 0.1}], "yatirim_tl": -5},
    {"degisiklikler": [{"tur": "yapisal", "azalma_orani": 0.1}], "baslangic": "dün"},
])
def test_senaryo_sema_hatasi_422(senaryo_verisi, govde):
    assert senaryo_istegi(govde).status_code == 422


@pytest.mark.parametrize("degisiklikler, mesaj", [
    ([{"tur": "asama", "ad": "Toz boya", "azalma_orani": 0.2},
      {"tur": "sebep", "sebep_id": 3, "azalma_orani": 0.1}],
     "Aşama ve aynı aşamanın sebebi birlikte azaltılamaz: Toz boya – kabarcık"),
    ([{"tur": "yapisal", "azalma_orani": 0.1}, {"tur": "yapisal", "azalma_orani": 0.2}],
     "Aynı kalem iki kez azaltılamaz: Yapısal fire"),
    ([{"tur": "asama", "ad": "Boyahane", "azalma_orani": 0.1}], "Bilinmeyen aşama: 'Boyahane'"),
    ([{"tur": "sebep", "sebep_id": 99, "azalma_orani": 0.1}], "Bilinmeyen sebep: 99"),
])
def test_senaryo_anlam_hatasi_422_ve_mesaj(senaryo_verisi, degisiklikler, mesaj):
    cevap = senaryo_istegi({"degisiklikler": degisiklikler})

    assert cevap.status_code == 422
    assert cevap.json() == {"detail": mesaj}


def test_senaryo_bos_taban_422(senaryo_verisi):
    cevap = senaryo_istegi({"degisiklikler": [{"tur": "yapisal", "azalma_orani": 0.1}],
                            "baslangic": "2026-05-01"})
    assert cevap.status_code == 422
    assert cevap.json() == {"detail": "Taban dönemde vardiya yok."}


# --- Gövdeli istek: belirli bir vardiyanın raporu, kayıt tutulmaz ---------------------------

def test_govdeli_rapor_uretilir_kayit_yazilmaz(yazilan_kayitlar):
    cevap = rapor_istegi({"tarih": "2026-03-11", "vardiya_tipi": "gunduz"})

    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["vardiya_kodu"] == "20260311-gunduz"
    assert govde["pdf_dosya_adi"] == "20260311-gunduz.pdf"
    assert base64.b64decode(govde["pdf_base64"]) == SAHTE_PDF
    assert govde["eposta"] == SAHTE_EPOSTA
    assert yazilan_kayitlar == []


def test_govdeli_istek_siradaki_vardiyayi_degistirmez(yazilan_kayitlar):
    once = servis.siradaki_vardiyayi_bul(None)
    # Sıradaki vardiyanın kendisi bile gövdeyle istense raporlanmış sayılmaz.
    rapor_istegi({"tarih": "2026-01-01", "vardiya_tipi": "gunduz"})
    rapor_istegi({"tarih": "2026-03-11", "vardiya_tipi": "gunduz"})

    assert servis.siradaki_vardiyayi_bul(None) == once == "20260101-gunduz"
    # Otomatik akış kaldığı yerden devam eder.
    assert rapor_istegi().json()["vardiya_kodu"] == "20260101-gunduz"
    assert rapor_istegi().json()["vardiya_kodu"] == "20260101-gece"


def test_govdeli_istek_hata_verirse_500_ve_kayit_yazilmaz(yazilan_kayitlar, monkeypatch):
    monkeypatch.setattr(servis, "pdf_olustur", hatali_pdf_olustur)

    cevap = rapor_istegi({"tarih": "2026-03-11", "vardiya_tipi": "gunduz"})

    assert cevap.status_code == 500
    assert cevap.json()["vardiya_kodu"] == "20260311-gunduz"
    assert yazilan_kayitlar == []


def test_olmayan_vardiya_404(yazilan_kayitlar):
    cevap = rapor_istegi({"tarih": "2026-03-14", "vardiya_tipi": "gunduz"})   # cumartesi

    assert cevap.status_code == 404
    assert cevap.json() == {"detail": "Vardiya bulunamadı: 20260314-gunduz"}
    assert yazilan_kayitlar == []


@pytest.mark.parametrize("govde", [
    {"tarih": "11.03.2026", "vardiya_tipi": "gunduz"},          # tarih biçimi
    {"tarih": "2026-02-30", "vardiya_tipi": "gunduz"},          # olmayan gün
    {"tarih": "2026-03-11", "vardiya_tipi": "sabah"},           # bilinmeyen vardiya tipi
    {"tarih": "2026-03-11", "vardiya": "gunduz"},               # yanlış alan adı
    {"tarih": "2026-03-11"},                                    # eksik alan
    {"tarih": "2026-03-11", "vardiya_tipi": "gunduz", "kayit": True},   # fazla alan
])
def test_gecersiz_govde_422(yazilan_kayitlar, govde):
    assert rapor_istegi(govde).status_code == 422
    assert yazilan_kayitlar == []


# --- Cevap modelleri ---------------------------------------------------------------------------

def test_rapor_cevabi_modele_uyar(yazilan_kayitlar):
    govde = rapor_istegi().json()

    servis.VardiyaRaporu.model_validate(govde)
    assert set(govde) == set(servis.VardiyaRaporu.model_fields)


def test_docs_semalari_cevabin_gercek_yapisini_gosterir():
    sema = servis.uygulama.openapi()
    rapor = sema["paths"]["/vardiya-raporu"]["post"]
    cevap_semasi = rapor["responses"]["200"]["content"]["application/json"]["schema"]
    assert {r["$ref"].rsplit("/", 1)[1] for r in cevap_semasi["anyOf"]} == {"VardiyaRaporu", "VardiyaKalmadi"}
    assert set(rapor["responses"]) >= {"200", "404", "422", "500"}
    alanlar = sema["components"]["schemas"]["VardiyaRaporu"]["properties"]
    assert alanlar["eposta"] == {"$ref": "#/components/schemas/Eposta"}
    assert set(sema["components"]["schemas"]["Eposta"]["properties"]) == {"konu", "metin", "html"}

    senaryo = sema["paths"]["/senaryo"]["post"]["responses"]["200"]["content"]["application/json"]
    assert senaryo["schema"] == {"$ref": "#/components/schemas/SenaryoCevabi"}


def test_docs_aciklamalari_kullaniciya_yonelik():
    sema = servis.uygulama.openapi()
    for yol in ("/vardiya-raporu", "/senaryo"):
        aciklama = sema["paths"][yol]["post"]["description"]
        assert "def" not in aciklama and "async" not in aciklama
    assert "kayıt tutulmaz" in sema["paths"]["/vardiya-raporu"]["post"]["description"]


def _anahtarlar(deger, yol=""):
    """İç içe sözlük ve listelerin bütün anahtar yolları (liste elemanları "[]" ile)."""
    if isinstance(deger, dict):
        return {y for k, v in deger.items() for y in {f"{yol}.{k}"} | _anahtarlar(v, f"{yol}.{k}")}
    if isinstance(deger, list):
        return {y for v in deger for y in _anahtarlar(v, f"{yol}[]")}
    return set()


def test_senaryo_cevap_modeli_hicbir_alani_dusurmez(senaryo_verisi):
    """FastAPI modelde olmayan alanı atar: model, senaryo_hesapla'nın bütün alanlarını içermeli."""
    from testler.test_kutle_akisi import ORNEK_ROTALAR, ornek
    from testler.test_senaryo import PARAMETRELER, SEBEPLER, VARDIYA

    degisiklikler = [{"tur": "yapisal", "azalma_orani": 0.1},
                     {"tur": "asama", "ad": "Toz boya", "azalma_orani": 0.2}]
    dogrudan = servis.senaryo_hesapla(degisiklikler, VARDIYA, *ornek(), SEBEPLER, ORNEK_ROTALAR,
                                      PARAMETRELER, yatirim_tl=500000)
    cevap = senaryo_istegi({"degisiklikler": degisiklikler, "yatirim_tl": 500000})

    assert cevap.status_code == 200
    assert _anahtarlar(cevap.json()) == _anahtarlar(dogrudan)


def test_senaryo_yatirimsiz_cevap(senaryo_verisi):
    cevap = senaryo_istegi({"degisiklikler": [{"tur": "yapisal", "azalma_orani": 0.1}]})

    assert cevap.status_code == 200
    assert cevap.json()["yatirim"] is None
