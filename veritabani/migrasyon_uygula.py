"""Şema migration'larını uygular.

01_sema.sql ve 02_referans_veriler.sql v1 başlangıç şemasıdır ve değişmez.
Sonraki her şema değişikliği veritabani/migrasyonlar/ klasöründe numaralı bir
SQL dosyasıdır (NNN_ad.sql). Uygulanmış bir dosya bir daha değiştirilmez;
düzeltme yeni bir dosyayla yapılır. Dosyalarda begin/commit yazılmaz:
transaction'ı bu uygulayıcı yönetir.

Çalıştırma: python -m veritabani.migrasyon_uygula
"""

import logging
import re
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from analiz.veri_okuma import motor_olustur

log = logging.getLogger(__name__)

MIGRASYON_KLASORU = Path(__file__).parent / "migrasyonlar"

# 3 haneli numara + küçük harfli snake_case ad. Sıralama ada göre yapıldığı için
# numaranın sabit uzunlukta olması gerekir ("10_x" "002_y"den önce sıralanırdı).
AD_BICIMI = re.compile(r"\d{3}_[a-z0-9_]+\.sql")


def bekleyen_migrasyonlari_bul(klasor: Path, uygulanmislar: set[str]) -> list[Path]:
    """Klasördeki henüz uygulanmamış migration dosyalarını uygulanma sırasıyla döner.

    uygulanmislar: daha önce uygulanmış dosyaların adları.
    Klasör yoksa (henüz hiç migration yazılmamışsa) boş liste döner.
    Ad biçimine uymayan ya da uygulanmış bir dosyanın gerisine eklenmiş dosya
    varsa ValueError verir.
    """
    if not klasor.is_dir():
        return []

    dosyalar = sorted(
        (dosya for dosya in klasor.iterdir() if dosya.is_file() and dosya.suffix == ".sql"),
        key=lambda dosya: dosya.name,
    )

    for dosya in dosyalar:
        if not AD_BICIMI.fullmatch(dosya.name):
            raise ValueError(
                f"Migration dosyasının adı NNN_ad.sql biçiminde olmalı: {dosya.name}"
            )

    bekleyenler = [dosya for dosya in dosyalar if dosya.name not in uygulanmislar]

    # Bekleyen bir dosya, uygulanmış en son dosyadan önce sıralanıyorsa araya
    # sonradan eklenmiştir; uygulanırsa şema geçmişi ortamdan ortama farklılaşır.
    if bekleyenler and uygulanmislar:
        son_uygulanan = max(uygulanmislar)
        if bekleyenler[0].name < son_uygulanan:
            raise ValueError(
                f"{bekleyenler[0].name} sıra dışı: {son_uygulanan} zaten uygulanmış. "
                "Yeni migration en büyük numaradan sonra gelmeli."
            )

    return bekleyenler


# Hangi migration'ın ne zaman uygulandığının kaydı. 01_sema.sql'de değil burada
# oluşturulur: sıfırdan kurulumda da mevcut veritabanında da aynı yoldan gelir.
TAKIP_TABLOSU = """
create table if not exists sema_surumleri (
    dosya_adi        text primary key,                   -- örnek: 001_parametreler.sql
    uygulama_zamani  timestamptz not null default now()
)
"""


def uygulanmislari_oku(baglanti: Connection) -> set[str]:
    """Daha önce uygulanmış migration dosyalarının adlarını okur."""
    return set(baglanti.execute(text("select dosya_adi from sema_surumleri")).scalars())


def migrasyonlari_uygula(motor: Engine, klasor: Path = MIGRASYON_KLASORU) -> list[str]:
    """Bekleyen migration'ları sırayla uygular; uygulananların adlarını döner.

    Her dosya, sema_surumleri kaydıyla birlikte kendi transaction'ında uygulanır:
    hata olursa o dosyanın bütün değişiklikleri geri alınır ve sonraki dosyalara
    geçilmez. Önceki dosyalar uygulanmış olarak kalır.
    """
    with motor.begin() as baglanti:
        baglanti.execute(text(TAKIP_TABLOSU))
        uygulanmislar = uygulanmislari_oku(baglanti)

    uygulananlar = []
    for dosya in bekleyen_migrasyonlari_bul(klasor, uygulanmislar):
        try:
            with motor.begin() as baglanti:
                # exec_driver_sql + no_parameters: dosya PostgreSQL'e olduğu gibi gider;
                # içindeki ":ad" ya da "%" parametre sanılmaz. Birden çok komut olabilir.
                baglanti.exec_driver_sql(
                    dosya.read_text(encoding="utf-8"),
                    execution_options={"no_parameters": True},
                )
                baglanti.execute(
                    text("insert into sema_surumleri (dosya_adi) values (:dosya_adi)"),
                    {"dosya_adi": dosya.name},
                )
        except Exception as hata:
            raise RuntimeError(f"{dosya.name} uygulanamadı, değişiklikleri geri alındı") from hata
        log.info("Uygulandı: %s", dosya.name)
        uygulananlar.append(dosya.name)

    if not uygulananlar:
        log.info("Bekleyen migration yok.")
    return uygulananlar


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # Hata olursa istisna yükselir ve program sıfır olmayan kodla biter
    # (Compose'daki service_completed_successfully buna bakar).
    migrasyonlari_uygula(motor_olustur())
