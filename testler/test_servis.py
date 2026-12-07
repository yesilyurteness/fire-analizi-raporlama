"""POST /vardiya-raporu ve POST /senaryo uç noktalarının testleri.

Veritabanı ve rapor fonksiyonları monkeypatch ile sahteleriyle değiştirilir;
testler veritabanına dokunmaz, gerçek PDF üretmez.
"""

import base64

import pytest
from fastapi.testclient import TestClient

from analiz import servis

SAHTE_PDF = b"%PDF-1.7 sahte rapor"
SAHTE_DURUM = {"seviye": "iyi", "simge": "✓", "metin": "Toplam fire normal."}
SAHTE_EPOSTA = {"konu": "Vardiya Fire Raporu – 1 Ocak 2026 Gündüz (Ekip A)", "metin": "Merhaba,",
                "html": "<p>Merhaba,</p>"}


@pytest.fixture
def yazilan_kayitlar(monkeypatch, tmp_path):
    """Veritabanı fonksiyonlarını sahteleriyle değiştirir; tabloya yazılanları liste olarak verir."""
    kayitlar = []
    monkeypatch.setattr(servis, "motor_olustur", lambda: None)
    monkeypatch.setattr(servis, "siradaki_vardiyayi_bul", lambda motor: "20260101-gunduz")
    monkeypatch.setattr(servis, "rapor_kaydini_yaz",
                        lambda motor, kod, durum, yol: kayitlar.append((kod, durum, yol)))
    monkeypatch.setattr(servis, "uretim_verilerini_oku", lambda motor: (None, None))
    monkeypatch.setattr(servis, "vardiyalari_oku", lambda motor: None)
    monkeypatch.setattr(servis, "kusur_sebeplerini_oku", lambda motor: None)
    monkeypatch.setattr(servis, "rota_asamalari_oku", lambda motor: None)
    monkeypatch.setattr(servis, "parametreleri_oku", lambda motor: None)
    monkeypatch.setattr(servis, "rapor_verisi_hazirla", lambda kod, *tablolar: {"durum": SAHTE_DURUM})
    monkeypatch.setattr(servis, "eposta_olustur", lambda veri: SAHTE_EPOSTA)
    # PDF'ler gerçek proje klasörüne değil, testin geçici klasörüne yazılır.
    monkeypatch.setattr(servis, "PROJE_KLASORU", tmp_path)
    monkeypatch.setattr(servis, "CIKTI_KLASORU", tmp_path / "raporlar" / "cikti")
    return kayitlar


def sahte_pdf_olustur(veri, cikti_yolu):
    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    cikti_yolu.write_bytes(SAHTE_PDF)
    return cikti_yolu


def test_vardiya_kalmadiysa_mesaj_doner_ve_kayit_yazilmaz(yazilan_kayitlar, monkeypatch):
    monkeypatch.setattr(servis, "siradaki_vardiyayi_bul", lambda motor: None)

    cevap = TestClient(servis.uygulama).post("/vardiya-raporu")

    assert cevap.status_code == 200
    assert cevap.json() == {"vardiya_kodu": None, "mesaj": "Raporlanacak vardiya kalmadı."}
    assert yazilan_kayitlar == []


def test_basarili_rapor_kaydedilir_ve_pdf_cevapta_doner(yazilan_kayitlar, monkeypatch):
    monkeypatch.setattr(servis, "pdf_olustur", sahte_pdf_olustur)

    cevap = TestClient(servis.uygulama).post("/vardiya-raporu")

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
    def hatali_pdf_olustur(veri, cikti_yolu):
        raise RuntimeError("WeasyPrint çalışmadı")

    monkeypatch.setattr(servis, "pdf_olustur", hatali_pdf_olustur)

    cevap = TestClient(servis.uygulama).post("/vardiya-raporu")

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
