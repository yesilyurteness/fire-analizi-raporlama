"""analiz.rapor modülünün testleri: PDF oluşuyor mu, sabit 4 sayfalık düzene sığıyor mu (3. sayfanın
altında en az 15 mm boşlukla), sayfalar doğru içerikle başlıyor mu, özet kutularındaki metinler
taşıyor mu, dipnot ve yorum sınıfları doğru kullanılıyor mu."""

from datetime import timedelta

import pytest

from weasyprint.formatting_structure.boxes import BlockBox, MarginBox, TextBox

from analiz.rapor import belge_olustur, html_olustur, pdf_olustur
from analiz.rapor_verisi import rapor_verisi_hazirla
from testler.ornek_veri import DUZENLI, SICRAMALI, ornek_veri

SAYFA_SAYISI = 4
# 1. sayfada üst bilgi ve sayfa başlığı yok, büyük başlık bloğuyla başlar.
SAYFA_BASLIKLARI = ["Vardiya Fire Raporu", "Sapma analizi", "Maliyet ayrıntısı ve yöntem", "Kaynaklar"]
PX_MM = 25.4 / 96
EN_AZ_BOSLUK_MM = 15     # 1. ve 3. sayfanın altında
GERCEK_EN_FAZLA_KALEM = 10   # gerçek veride bir vardiyadaki en fazla kalem satırı (20260123-gunduz)

# En kalabalık durum: toplam oran + 4 sebep alarmı (2 grafik + tabloda 4 satır).
KALABALIK = {1: SICRAMALI, 2: DUZENLI, 3: SICRAMALI, 4: SICRAMALI, 5: SICRAMALI}

DURUMLAR = {
    "ilk vardiya (tek noktalı grafik)": (0, None, 0),
    "geçmiş yetersiz": (5, None, 0),
    "alarm yok": (20, None, 0),
    "toplam + 1 sebep alarmı": (21, None, 0),
    "toplam + 4 sebep alarmı": (21, KALABALIK, 0),
    # Örnek verinin tarihleri Nisan'a kaydırılır: zamdan sonra, fiyat sapmalı.
    "toplam + 4 sebep alarmı, zamdan sonra": (21, KALABALIK, 100),
}


def rapor_verisi(sira, sebep_degerleri=None, gun_kaydir=0):
    kodlar, vardiyalar, *tablolar = ornek_veri(sebep_degerleri)
    vardiyalar = vardiyalar.assign(tarih=vardiyalar["tarih"] + timedelta(days=gun_kaydir))
    return rapor_verisi_hazirla(kodlar[sira], vardiyalar, *tablolar)


def _metin(kutular) -> str:
    """Kutulardaki bütün metin, boşluklarla birleştirilmiş (satır sonları tek boşluk)."""
    parcalar = [k.text for kutu in kutular for k in kutu.descendants() if hasattr(k, "text")]
    return " ".join(" ".join(parcalar).split())


def sayfa_metni(sayfa) -> str:
    """Sayfanın bütün metni: gövde, üst bilgi ve altbilgi."""
    return _metin([sayfa._page_box])


def govde_metni(sayfa) -> str:
    """Yalnızca sayfa gövdesi (kenar boşluğundaki üst bilgi ve altbilgi hariç)."""
    return _metin([k for k in sayfa._page_box.children if not isinstance(k, MarginBox)])


def ustbilgi_metni(sayfa) -> str:
    return _metin([k for k in sayfa._page_box.children
                   if isinstance(k, MarginBox) and k.at_keyword == "@top-center"])


@pytest.mark.parametrize("ad", DURUMLAR)
def test_pdf_olusur_ve_dort_sayfa_basliklari_sabit(tmp_path, ad):
    veri = rapor_verisi(*DURUMLAR[ad])
    sayfalar = belge_olustur(veri).pages

    # Sabit düzen: her sayfa kendi başlığıyla başlar; içerik sığmazsa fazladan sayfa oluşur.
    assert len(sayfalar) == SAYFA_SAYISI
    ustbilgi = (f"Vardiya Fire Raporu · {veri['tarih_metni']} {veri['vardiya_adi'].lower()} "
                f"· Ekip {veri['ekip']}")
    for i, (sayfa, baslik) in enumerate(zip(sayfalar, SAYFA_BASLIKLARI)):
        assert ustbilgi_metni(sayfa) == ("" if i == 0 else ustbilgi)
        assert govde_metni(sayfa).startswith(baslik), baslik
    yol = pdf_olustur(veri, tmp_path / "rapor.pdf")
    assert yol.read_bytes()[:4] == b"%PDF"


@pytest.mark.parametrize("ad", ["alarm yok", "toplam + 4 sebep alarmı, zamdan sonra"])
def test_sayfa_icerikleri(ad):
    ilk, ikinci, ucuncu, dorduncu = (sayfa_metni(s) for s in
                                     belge_olustur(rapor_verisi(*DURUMLAR[ad])).pages)

    # 1. sayfa: ne oldu, bedeli ne, ne yapılmalı.
    for ifade in ["Üretim ve fire", "Alarm sayısı", "Kaybın bedeli", "Değişken kayıp",
                  "Boşa giden enerji", "Kapasite kaybı", "teorik üst sınır", "Boşa giden CO2",
                  "CBAM gömülü emisyon", "ayrı maliyet kavramlarıdır, toplanmaz",
                  "Yöntem ve varsayımlar: s. 3", "kaynaklar: s. 4", "Alarm veren sebepler",
                  "Kaybın bedeli – özet",
                  "Yönetici değerlendirmesi"]:
        assert ifade in ilk, ifade
    # Kaldırılan kutu metinleri.
    for ifade in ["ok: kütük kg başına", "bu vardiya", "Fiyat sapması", "Miktar sapması"]:
        assert ifade not in ilk, ifade
    # 2. sayfa: kontrol grafikleri ve enerji sapması.
    for ifade in ["Laney p′ kontrol grafiği", "Enerji maliyeti – fiyat ve miktar sapması",
                  "Yıllık standart fiyat"]:
        assert ifade in ikinci, ifade
    # 3. sayfa: ayrıntı, ek göstergeler, yöntem; uzun ayrıntı dipnotu tabloya dönüştü.
    for ifade in ["Kaybın bedeli – ayrıntı", "Ek göstergeler", "Kapasite kaybı – yapısal fire",
                  "Tedarik zinciri – metal kaybı CO2'si", "CBAM gömülü emisyon tahmini",
                  "Yöntem ve varsayımlar", "Teorik üst sınır"]:
        assert ifade in ucuncu, ifade
    assert "Tedarik zincirinde (TL'ye" not in ucuncu
    # Parametre değerleri yöntem metninde tekrar edilmez, 4. sayfadaki tabloda.
    assert "0,478" not in ucuncu
    for ifade in ["Bu vardiyanın tarihinde geçerli parametreler", "Elektrik emisyon faktörü", "0,478",
                  "ETKB 2022", "Ergitme kaybı oranı %2,0 – 01.01.2026"]:
        assert ifade in dorduncu, ifade


def test_yonetici_degerlendirmesi_ilk_sayfada_ve_tekrarsiz():
    veri = rapor_verisi(*DURUMLAR["toplam + 4 sebep alarmı, zamdan sonra"])
    ilk, _, ucuncu, _ = (sayfa_metni(s) for s in belge_olustur(veri).pages)

    assert 1 <= len(veri["yonetici_degerlendirmesi"]) <= 3
    for cumle in veri["yonetici_degerlendirmesi"]:
        assert " ".join(cumle.split()) in ilk
    # Yapısal fire cümlesi yalnızca 1. sayfada; 3. sayfadaki ayrıntı yorumunda tekrarlanmaz.
    assert "Değişken kaybın yapısal fireden gelen" in ilk
    assert "Değişken kaybın yapısal fireden gelen" not in ucuncu


def en_genis_degerler(veri):
    """Kutulara en geniş metni verecek gerçekçi üst sınırlar: değişim %999,9, TL ortalaması
    999.999 (6 hane), kg 999.999."""
    for k in veri["kutular"]:
        k.update(fark=0.9999, yon="▲", ok_rengi="kritik")
        if k["tur"] == "kg":
            k.update(deger=999_999, ortalama=999_999)
        else:
            k.update(deger=0.9999, ortalama=0.9999)
    for k in veri["bedel_kutulari"]:
        k.update(fark=9.999, yon="▲", ok_rengi="kritik",
                 deger=99_999_999 if k["tur"] in ("tl", "co2") else 99.99,
                 ortalama={0: 999_999, 2: 99.99, 3: 9.999}[k["olcu_basamak"]])
    return veri


def kutu_tasmalari(sayfa) -> list[tuple[float, str]]:
    """Özet kutularındaki her metin parçasının kutunun iç sağ kenarını ne kadar aştığı (px)."""
    sonuc = []

    def gez(kutu, sag=None):
        siniflar = (kutu.element.get("class") or "").split() if kutu.element_tag else []
        if "kutu" in siniflar:
            sag = kutu.content_box_x() + kutu.width
        if isinstance(kutu, TextBox) and sag is not None:
            sonuc.append((kutu.position_x + kutu.width - sag, kutu.text))
        for alt in getattr(kutu, "children", []):
            gez(alt, sag)

    gez(sayfa._page_box)
    return sonuc


@pytest.mark.parametrize("en_genis", [False, True])
def test_kutu_metinleri_tasmaz(en_genis):
    veri = rapor_verisi(*DURUMLAR["toplam + 4 sebep alarmı, zamdan sonra"])
    if en_genis:
        veri = en_genis_degerler(veri)
    tasmalar = kutu_tasmalari(belge_olustur(veri).pages[0])

    assert tasmalar  # kutular bulundu
    assert [t for t in tasmalar if t[0] > 0] == []


def test_zamdan_sonra_fiyat_sapmasi_raporda():
    veri = rapor_verisi(*DURUMLAR["toplam + 4 sebep alarmı, zamdan sonra"])

    assert veri["enerji_sapmasi"]["fiyat_sapmasi"] > 0
    assert "Fiyat sapması +" in veri["sapma_yorumu"]
    # Alarm tablosunda fazla firenin bedeli değişken kayıp TL/kg ile.
    kalemler = {s["kalem"]: s for s in veri["kalemler"]}
    for a in veri["alarmlar"]:
        assert a["fazla_fire_tl"] == pytest.approx(a["fazla_fire_kg"] * kalemler[a["asama"]]["tl_kg"])


def test_altbilgi_kisa_ve_sayfa_numarali():
    sayfalar = belge_olustur(rapor_verisi(*DURUMLAR["toplam + 1 sebep alarmı"])).pages

    for i, sayfa in enumerate(sayfalar, 1):
        metin = sayfa_metni(sayfa)
        assert f"{i}/{len(sayfalar)}" in metin
        assert "Sentetik veri seti" in metin
        # Eski uzun yöntem metni altbilgide değil, yöntem bölümünde.
        assert "Bu rapor otomatik oluşturulmuştur" not in metin


def _siniftaki_kutular(sayfalar, sinif):
    """Sınıfı taşıyan blok kutular (satır ve metin kutuları değil)."""
    return [k for s in sayfalar for k in s._page_box.descendants()
            if isinstance(k, BlockBox) and k.element_tag == "div"
            and sinif in (k.element.get("class") or "").split()]


def test_dipnot_ve_yorum_tek_kurala_uyar():
    veri = rapor_verisi(*DURUMLAR["toplam + 4 sebep alarmı, zamdan sonra"])
    html = html_olustur(veri)
    sayfalar = belge_olustur(veri).pages

    # Eski sınıflar kullanılmıyor; bütün dipnotlar ve yorumlar aynı iki sınıfla.
    assert 'class="aciklama"' not in html and "kutu-notu" not in html
    dipnotlar = _siniftaki_kutular(sayfalar, "dipnot")
    yorumlar = _siniftaki_kutular(sayfalar, "yorum")
    assert len(dipnotlar) >= 8 and len(yorumlar) >= 4
    for d in dipnotlar:
        assert _metin([d]).startswith("Not:")
        assert d.style["font_size"] == pytest.approx(7 * 4 / 3)          # 7 pt
        assert d.style["margin_top"].value <= 2 * 4 / 3                  # tabloya yapışık
    for y in yorumlar:
        assert not _metin([y]).startswith("Not:")
        assert y.style["font_size"] == pytest.approx(9 * 4 / 3)          # gövde puntosu
        assert y.style["margin_top"].value >= 6 * 4 / 3                  # dipnottan ayrık
        assert y.style["border_left_width"] > 0
    # Dipnot gri, yorum koyu.
    assert dipnotlar[0].style["color"] != yorumlar[0].style["color"]


def _alt_bosluk_mm(sayfa) -> float:
    kutu = sayfa._page_box
    govde = [c for c in kutu.children if not isinstance(c, MarginBox)]
    son = max(d.position_y + d.margin_height() for c in govde for d in c.descendants()
              if d.element_tag in ("section", "div") and hasattr(d, "margin_height"))
    return (kutu.content_box_y() + kutu.height - son) * PX_MM


def test_ilk_sayfada_en_az_15_mm_bosluk():
    # En kalabalık 1. sayfa: toplam + 4 sebep alarmı (alarm tablosunda 4 satır, özet tablosunda
    # yapısal + 4 kalem + "Diğer") ve senaryo bağlantısı. Ölçüm (v2.1): 28 mm.
    sayfalar = belge_olustur(rapor_verisi(*DURUMLAR["toplam + 4 sebep alarmı"])).pages
    assert len(sayfalar) == SAYFA_SAYISI
    assert _alt_bosluk_mm(sayfalar[0]) >= EN_AZ_BOSLUK_MM


@pytest.mark.parametrize("ad, ust_alarmli", [("alarm yok", False), ("toplam + 1 sebep alarmı", True),
                                             ("geçmiş yetersiz", False)])
def test_senaryo_baglantisi_ilk_sayfada_ve_tiklanabilir(monkeypatch, ad, ust_alarmli):
    monkeypatch.setenv("SERVIS_ADRESI", "http://fire-sunucu:8000")
    veri = rapor_verisi(*DURUMLAR[ad])
    baglanti = veri["senaryo_baglantisi"]
    assert baglanti["url"].startswith("http://fire-sunucu:8000/senaryo-analizi?")
    assert ("tur=sebep" in baglanti["url"]) == ust_alarmli
    sayfalar = belge_olustur(veri).pages

    # Metin 1. sayfada, yönetici değerlendirmesinden sonra; başka sayfada yok.
    ilk = govde_metni(sayfalar[0])
    assert ilk.index(baglanti["metin"]) > ilk.index("Yönetici değerlendirmesi")
    assert all(baglanti["metin"] not in govde_metni(s) for s in sayfalar[1:])
    # PDF'te tıklanabilir dış bağlantı (WeasyPrint: (tür, hedef, dikdörtgen, kutu)).
    assert [(tur, hedef) for tur, hedef, *_ in sayfalar[0].links] == [("external", baglanti["url"])]


def test_ucuncu_sayfada_en_az_15_mm_bosluk():
    # En sıkışık durum: zam sonrası (parametre tablosunda iki fiyat satırı) ve gerçek veride
    # görülen en fazla kalem satırı (kalem tablosu kopyalanarak 10 satıra tamamlanır).
    veri = rapor_verisi(*DURUMLAR["toplam + 4 sebep alarmı, zamdan sonra"])
    kalemler = veri["kalemler"]
    for i in range(GERCEK_EN_FAZLA_KALEM - len(kalemler)):
        kalemler.append({**kalemler[-1], "kalem": f"Ek kalem {i + 1}"})
    sayfalar = belge_olustur(veri).pages

    assert len(sayfalar) == SAYFA_SAYISI
    assert _alt_bosluk_mm(sayfalar[2]) >= EN_AZ_BOSLUK_MM


@pytest.mark.parametrize("ad, iki_fiyat", [("alarm yok", False),
                                            ("toplam + 4 sebep alarmı, zamdan sonra", True)])
def test_parametre_tablosu_vardiya_tarihine_gore(ad, iki_fiyat):
    dorduncu = sayfa_metni(belge_olustur(rapor_verisi(*DURUMLAR[ad])).pages[3])

    # Zamdan önce fiyat yıllık standart fiyatla aynı (tek satır); sonra iki satır.
    assert ("Elektrik fiyatı – yıllık standart" in dorduncu) is iki_fiyat
    assert ("Elektrik fiyatı (= yıllık standart)" in dorduncu) is not iki_fiyat
    assert ("4,232" in dorduncu) is iki_fiyat
