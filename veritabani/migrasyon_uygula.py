"""Şema migration'larını uygular.

01_sema.sql ve 02_referans_veriler.sql v1 başlangıç şemasıdır ve değişmez.
Sonraki her şema değişikliği veritabani/migrasyonlar/ klasöründe numaralı bir
SQL dosyasıdır (NNN_ad.sql). Uygulanmış bir dosya bir daha değiştirilmez;
düzeltme yeni bir dosyayla yapılır.
"""

import re
from pathlib import Path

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
