"""bekleyen_migrasyonlari_bul testleri. Veritabanı gerekmez: geçici klasör kullanılır."""

import pytest

from veritabani.migrasyon_uygula import bekleyen_migrasyonlari_bul


def dosyalari_olustur(klasor, *adlar):
    """Verilen adlarla boş dosyalar oluşturur."""
    for ad in adlar:
        (klasor / ad).write_text("", encoding="utf-8")


def adlar(dosyalar):
    return [dosya.name for dosya in dosyalar]


def test_hicbiri_uygulanmamissa_hepsi_sirali_doner(tmp_path):
    # Ters sırada oluşturulur: sıralama dosya sisteminden değil fonksiyondan gelmeli.
    dosyalari_olustur(tmp_path, "003_c.sql", "002_b.sql", "001_a.sql")
    assert adlar(bekleyen_migrasyonlari_bul(tmp_path, set())) == [
        "001_a.sql", "002_b.sql", "003_c.sql",
    ]


def test_uygulanmislar_atlanir(tmp_path):
    dosyalari_olustur(tmp_path, "001_a.sql", "002_b.sql", "003_c.sql")
    assert adlar(bekleyen_migrasyonlari_bul(tmp_path, {"001_a.sql"})) == [
        "002_b.sql", "003_c.sql",
    ]


def test_hepsi_uygulanmissa_bos_liste(tmp_path):
    dosyalari_olustur(tmp_path, "001_a.sql", "002_b.sql")
    assert bekleyen_migrasyonlari_bul(tmp_path, {"001_a.sql", "002_b.sql"}) == []


def test_sql_olmayan_dosyalar_atlanir(tmp_path):
    dosyalari_olustur(tmp_path, "001_a.sql", ".gitkeep", "notlar.txt")
    assert adlar(bekleyen_migrasyonlari_bul(tmp_path, set())) == ["001_a.sql"]


@pytest.mark.parametrize("hatali_ad", ["10_x.sql", "001-parametreler.sql", "001_Parametre.sql"])
def test_ad_bicimine_uymayan_dosya_hata_verir(tmp_path, hatali_ad):
    dosyalari_olustur(tmp_path, "001_a.sql", hatali_ad)
    with pytest.raises(ValueError, match=hatali_ad):
        bekleyen_migrasyonlari_bul(tmp_path, set())


def test_sira_disi_bekleyen_dosya_hata_verir(tmp_path):
    # 003 uygulanmışken 002 bekliyor: 002 araya sonradan eklenmiş.
    dosyalari_olustur(tmp_path, "001_a.sql", "002_b.sql", "003_c.sql")
    with pytest.raises(ValueError, match="002_b.sql sıra dışı"):
        bekleyen_migrasyonlari_bul(tmp_path, {"001_a.sql", "003_c.sql"})


def test_klasor_yoksa_bos_liste(tmp_path):
    assert bekleyen_migrasyonlari_bul(tmp_path / "migrasyonlar", set()) == []
