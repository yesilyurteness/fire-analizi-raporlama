"""POST /vardiya-raporu uç noktasının testleri.

Veritabanı ve rapor fonksiyonları monkeypatch ile sahteleriyle değiştirilir;
testler veritabanına dokunmaz, gerçek PDF üretmez.
"""

import base64

import pytest
from fastapi.testclient import TestClient

from analiz import servis

SAHTE_PDF = b"%PDF-1.7 sahte rapor"
SAHTE_DURUM = {"seviye": "iyi", "simge": "✓", "metin": "Toplam fire normal."}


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
