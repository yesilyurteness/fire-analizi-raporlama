"""Rapor testleri için küçük, elle hesaplanabilir örnek veri.

Her vardiyada tek pres çalışır: kütük 1000, çıkış 850, yapısal fire 150 kg.
Kusurlu kg değerleri sebep başına liste olarak verilir (zaman sırasıyla).
Pres çalışmalarının rotası, buradaki bütün aşamalardan geçen tek bir test rotasıdır:
her sebebin paydası (aşamaya giren kg) vardiyanın pres çıkışına (850) eşittir.
"""

from datetime import date

import pandas as pd

from testler.test_parametreler import migrasyon_parametreleri

SEBEP_ADLARI = {
    1: ("Toz boya", "kabarcık"),
    2: ("Pres", "kalıp izi"),
    3: ("Kesme", "boy hatası"),
    4: ("Eloksal", "askı izi"),
    5: ("Paketleme", "taşıma hasarı"),
}
TEST_ROTASI = "Test"
DUZENLI = [20, 24] * 11                # 22 vardiya, alarm vermez
SICRAMALI = [30, 34] * 10 + [30, 80]   # 22 vardiya, son vardiyada sıçrama


def ornek_veri(sebep_degerleri: dict | None = None, gun_sayisi: int = 11):
    """1 Ocak'tan başlayarak gun_sayisi × 2 vardiyalık veri hazırlar.

    Dönüş: (vardiya kodları, vardiyalar, pres_calismalari, fire_kayitlari, kusur_sebepleri,
            rota_asamalari, parametreler)
    Parametreler migration dosyalarındaki gerçek değerlerdir (maliyet, enerji, emisyon).
    """
    if sebep_degerleri is None:
        sebep_degerleri = {1: SICRAMALI, 2: DUZENLI}

    satirlar = [
        (f"202601{gun:02d}-{tip}", date(2026, 1, gun), tip, "A")
        for gun in range(1, gun_sayisi + 1)
        for tip in ["gunduz", "gece"]
    ]
    vardiyalar = pd.DataFrame(satirlar, columns=["vardiya_kodu", "tarih", "vardiya_tipi", "ekip"])
    kodlar = list(vardiyalar["vardiya_kodu"])

    pres = pd.DataFrame({
        "vardiya_kodu": kodlar, "rota": TEST_ROTASI, "kutuk_giris_kg": 1000.0,
        "pres_cikis_kg": 850.0, "yapisal_fire_kg": 150.0,
    })
    fire = pd.DataFrame(
        [(kod, sebep_id, degerler[i])
         for sebep_id, degerler in sebep_degerleri.items()
         for i, kod in enumerate(kodlar)],
        columns=["vardiya_kodu", "sebep_id", "kusurlu_kg"],
    )
    sebepler = pd.DataFrame(
        [(sebep_id, *SEBEP_ADLARI[sebep_id]) for sebep_id in sebep_degerleri],
        columns=["sebep_id", "asama", "sebep_adi"],
    )
    # Rota Pres ile başlar (kütle akışı bunu ister); sıra sebep paydasını etkilemez.
    asamalar = ["Pres", "Kesme", "Toz boya", "Eloksal", "Paketleme"]
    rota_asamalari = pd.DataFrame({
        "rota": TEST_ROTASI, "sira": range(1, len(asamalar) + 1), "asama": asamalar,
    })
    return kodlar, vardiyalar, pres, fire, sebepler, rota_asamalari, migrasyon_parametreleri()
