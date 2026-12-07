"""Sentetik veri üreteci.

Simüle ERP için vardiya, pres çalışması ve fire kayıtlarını üretir.
Parametreler CLAUDE.md'deki "Sentetik veri parametreleri" bölümüne dayanır.
"""

import math
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine

TOHUM = 42  # sabit seed: veri her çalıştırmada birebir aynı oluşur
# Rota için aynı tohumdan türetilen ayrı bir akış: ana akış rota çekmediği için
# pres ve kusur değerlerinin çekiliş sırası v1 ile aynı kalır.
ROTA_TOHUMU = [TOHUM, 1]

BASLANGIC_TARIHI = date(2026, 1, 1)
BITIS_TARIHI = date(2026, 6, 30)
EKIPLER = ["A", "B", "C"]

URUN_AILELERI = {  # ürün ailesi: ideal hız (kg/saat, net profil)
    "Kapı-pencere": 1100,
    "Cephe": 1300,
    "Küpeşte/hareketli cam": 900,
}
CALISMA_SURESI_SAAT = 11            # 12 saatlik vardiya − 60 dk mola
KULLANIM_ORANI = (0.55, 0.80)       # üniform aralık
YAPISAL_FIRE_ORANI = (0.12, 0.18)   # üniform aralık
YOGUN_AYLAR = (4, 5, 6)             # Nisan-Haziran
P3_OLASILIGI = 0.5                  # yoğun dönemde P3'ün çalışma olasılığı

ROTA_PAYLARI = {  # son işlem rotası payları; ürün ailesinden bağımsız. Adlar rota_asamalari.rota ile aynı
    "Toz boya": 0.60,
    "Ahşap desen": 0.10,
    "Eloksal": 0.20,
    "Polisaj": 0.10,
}

# Aşamanın toplam pres çıkışına göre kusurlu fire katkısı (v1'deki anlamıyla; toplam %5).
# Kusur üretilirken aşamaya giren profile göre orana çevrilir: asama_oranlarini_hesapla.
ASAMA_ORANLARI = {  # adlar kusur_sebepleri.asama ile aynı
    "Pres": 0.008,
    "Kesme": 0.005,
    "Termik fırın": 0.003,
    "Kimyasal ön işlem": 0.002,
    "Toz boya": 0.020,
    "Kürleme": 0.002,
    "Ahşap desen": 0.001,
    "Eloksal": 0.006,
    "Polisaj": 0.001,
    "Paketleme": 0.002,
}
CARPAN = (0.5, 1.5)        # her kayda uygulanan rastgele çarpanın üniform aralığı
KABARCIK_AYI = 3           # kasıtlı örüntü: Mart
KABARCIK_KATSAYISI = 2.5   # Mart'ta toz boyada kabarcık oranı 2,5 kat

VERITABANI_SUNUCUSU = "localhost"
VERITABANI_PORTU = 5433    # docker-compose.yml'de bilgisayara açılan port


def vardiyalari_uret() -> pd.DataFrame:
    """Dönemdeki her hafta içi gün için gündüz ve gece vardiyalarını üretir."""
    satirlar = []
    gun = BASLANGIC_TARIHI
    while gun <= BITIS_TARIHI:
        if gun.weekday() < 5:  # 0 = pazartesi ... 4 = cuma
            hafta_no = gun.isocalendar().week
            gece_ekibi = EKIPLER[hafta_no % 3]
            gunduz_ekibi = EKIPLER[(hafta_no + 1) % 3]
            for vardiya_tipi, ekip in [("gunduz", gunduz_ekibi), ("gece", gece_ekibi)]:
                satirlar.append({
                    "vardiya_kodu": f"{gun:%Y%m%d}-{vardiya_tipi}",
                    "tarih": gun,
                    "vardiya_tipi": vardiya_tipi,
                    "ekip": ekip,
                })
        gun += timedelta(days=1)
    return pd.DataFrame(satirlar)


def pres_calismalarini_uret(vardiyalar: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Her vardiyada çalışan presler için kütük girişi, pres çıkışı ve yapısal fireyi üretir."""
    aile_adlari = list(URUN_AILELERI)
    satirlar = []
    for vardiya in vardiyalar.itertuples():
        presler = ["P1", "P2"]
        if vardiya.tarih.month in YOGUN_AYLAR and rng.random() < P3_OLASILIGI:
            presler.append("P3")
        for pres in presler:
            urun_ailesi = str(rng.choice(aile_adlari))
            kullanim_orani = rng.uniform(*KULLANIM_ORANI)
            yapisal_fire_orani = rng.uniform(*YAPISAL_FIRE_ORANI)

            ideal_hiz = URUN_AILELERI[urun_ailesi]
            pres_cikis_kg = round(ideal_hiz * CALISMA_SURESI_SAAT * kullanim_orani, 1)
            kutuk_giris_kg = round(pres_cikis_kg / (1 - yapisal_fire_orani), 1)
            # Fark en son hesaplanır; böylece kütle dengesi kısıtı yuvarlama yüzünden bozulmaz.
            yapisal_fire_kg = round(kutuk_giris_kg - pres_cikis_kg, 1)

            satirlar.append({
                "vardiya_kodu": vardiya.vardiya_kodu,
                "pres": pres,
                "urun_ailesi": urun_ailesi,
                "kutuk_giris_kg": kutuk_giris_kg,
                "pres_cikis_kg": pres_cikis_kg,
                "yapisal_fire_kg": yapisal_fire_kg,
            })
    return pd.DataFrame(satirlar)


def rotalari_ata(pres_calismalari: pd.DataFrame, rota_rng: np.random.Generator) -> pd.DataFrame:
    """Her pres çalışmasına ROTA_PAYLARI'na göre bir son işlem rotası atar.

    Ana akışı değil, ayrı rota akışını kullanır; diğer kolonlara dokunmaz.
    """
    sonuc = pres_calismalari.copy()
    secilenler = rota_rng.choice(list(ROTA_PAYLARI), size=len(sonuc), p=list(ROTA_PAYLARI.values()))
    sonuc["rota"] = [str(rota) for rota in secilenler]
    return sonuc


def asama_oranlarini_hesapla(
    rota_asamalari: pd.DataFrame, rota_paylari: dict[str, float] = ROTA_PAYLARI
) -> dict[str, float]:
    """Her aşamanın, o aşamaya giren profile göre kusurlu fire oranını hesaplar.

    Oran = ASAMA_ORANLARI (pres çıkışına göre katkı) ÷ aşamadan geçen rotaların payı.
    Gerekçe: kusur yalnızca aşamaya giren profilden çıkabilir; bu ölçekleme v1'deki
    toplam katkıyı (ortalama %5) korur. Örnek: Eloksal %0,6 ÷ 0,2 = aşamaya girenin %3'ü.
    Bütün rotalardan geçen aşamalarda (Pres, Kesme...) pay 1'dir, oran değişmez.
    """
    if not math.isclose(sum(rota_paylari.values()), 1.0):
        raise ValueError(f"Rota paylarının toplamı 1 olmalı: {sum(rota_paylari.values())}")
    if set(rota_paylari) != set(rota_asamalari["rota"]):
        raise ValueError(
            f"Rota payları ile rota_asamalari'ndaki rotalar aynı olmalı: "
            f"{sorted(rota_paylari)} / {sorted(set(rota_asamalari['rota']))}"
        )

    paylar = (rota_asamalari.assign(pay=rota_asamalari["rota"].map(rota_paylari))
              .groupby("asama")["pay"].sum())
    eksikler = set(ASAMA_ORANLARI) - set(paylar.index)
    if eksikler:
        raise ValueError(f"Hiçbir rotada geçmeyen aşama: {sorted(eksikler)}")
    return {asama: oran / paylar[asama] for asama, oran in ASAMA_ORANLARI.items()}


def maruz_kalan_miktari_hesapla(
    pres_calismalari: pd.DataFrame, rota_asamalari: pd.DataFrame
) -> pd.Series:
    """Her vardiya ve aşama için o aşamadan geçen pres çıkışını (kg) toplar.

    Dönüş: (vardiya_kodu, asama) indeksli seri. Aşamadan hiç profil geçmeyen
    vardiyanın o aşama için satırı yoktur.
    Basitleştirme: önceki aşamalarda ayrılan fire (%1-2) düşülmez.
    """
    birlesik = pres_calismalari.merge(rota_asamalari[["rota", "asama"]], on="rota")
    return birlesik.groupby(["vardiya_kodu", "asama"])["pres_cikis_kg"].sum()


def fire_kayitlarini_uret(
    vardiyalar: pd.DataFrame,
    pres_calismalari: pd.DataFrame,
    kusur_sebepleri: pd.DataFrame,
    rota_asamalari: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Her vardiyada, her kusur sebebi için kusurlu fire miktarını üretir.

    Kusur, sebebin aşamasından geçen profil miktarından üretilir. O vardiyada
    aşamadan hiç profil geçmediyse (örneğin eloksal rotası yoksa) kayıt yazılmaz.
    """
    maruz_kalan = maruz_kalan_miktari_hesapla(pres_calismalari, rota_asamalari)
    asama_oranlari = asama_oranlarini_hesapla(rota_asamalari)
    sebep_sayilari = kusur_sebepleri.groupby("asama").size()

    satirlar = []
    for vardiya in vardiyalar.itertuples():
        for sebep in kusur_sebepleri.itertuples():
            # Aşama oranı, o aşamadaki sebepler arasında eşit paylaştırılır.
            sebep_orani = asama_oranlari[sebep.asama] / sebep_sayilari[sebep.asama]
            if (
                vardiya.tarih.month == KABARCIK_AYI
                and sebep.asama == "Toz boya"
                and sebep.sebep_adi == "kabarcık"
            ):
                sebep_orani *= KABARCIK_KATSAYISI

            # Çarpan, kayıt yazılmayacak olsa da çekilir: böylece ana akışın çekiliş
            # sırası v1 ile aynı kalır ve her kayıt v1'deki çarpanını alır.
            carpan = rng.uniform(*CARPAN)
            maruz_kg = maruz_kalan.get((vardiya.vardiya_kodu, sebep.asama), 0.0)
            if maruz_kg == 0:
                continue
            kusurlu_kg = round(maruz_kg * sebep_orani * carpan, 1)

            satirlar.append({
                "vardiya_kodu": vardiya.vardiya_kodu,
                "sebep_id": sebep.sebep_id,
                "kusurlu_kg": kusurlu_kg,
            })
    return pd.DataFrame(satirlar)


def motor_olustur() -> Engine:
    """Bağlantı bilgilerini .env dosyasından okuyup veritabanı motorunu oluşturur."""
    load_dotenv()
    adres = URL.create(
        "postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=VERITABANI_SUNUCUSU,
        port=VERITABANI_PORTU,
        database=os.environ["POSTGRES_DB"],
    )
    return create_engine(adres)


def veritabanina_yaz(
    motor: Engine,
    vardiyalar: pd.DataFrame,
    pres_calismalari: pd.DataFrame,
    fire_kayitlari: pd.DataFrame,
) -> None:
    """Eski veriyi silip üretilen veriyi tek bir işlem (transaction) içinde yazar.

    Herhangi bir adımda hata olursa hiçbir şey silinmez ve hiçbir tabloya yazılmaz.
    vardiya_raporlari da boşaltılır: eski raporlar eski veriyle üretilmişti; kalırlarsa
    servis o vardiyaları raporlanmış sayardı. Referans tablolara dokunulmaz.
    """
    silinecekler = "vardiya_raporlari, fire_kayitlari, pres_calismalari, vardiyalar"
    with motor.begin() as baglanti:
        print(f"Siliniyor (yeniden üretilecek): {silinecekler}")
        baglanti.execute(text(f"truncate {silinecekler} restart identity"))
        # Sıra önemli: yabancı anahtarlar nedeniyle önce vardiyalar yazılmalı.
        vardiyalar.to_sql("vardiyalar", baglanti, if_exists="append", index=False)
        pres_calismalari.to_sql("pres_calismalari", baglanti, if_exists="append", index=False)
        fire_kayitlari.to_sql("fire_kayitlari", baglanti, if_exists="append", index=False)


if __name__ == "__main__":
    pd.set_option("display.max_columns", None)  # ekrana yazdırırken kolonları gizleme
    pd.set_option("display.width", 200)

    rng = np.random.default_rng(TOHUM)

    vardiyalar = vardiyalari_uret()
    print(vardiyalar.head(6))
    print(f"Toplam vardiya: {len(vardiyalar)}\n")

    pres_calismalari = pres_calismalarini_uret(vardiyalar, rng)
    pres_calismalari = rotalari_ata(pres_calismalari, np.random.default_rng(ROTA_TOHUMU))
    print(pres_calismalari.head())
    print(f"Toplam pres çalışması: {len(pres_calismalari)}")
    print(f"Rota payları: {pres_calismalari['rota'].value_counts(normalize=True).round(3).to_dict()}\n")

    motor = motor_olustur()
    kusur_sebepleri = pd.read_sql(
        "select sebep_id, asama, sebep_adi from kusur_sebepleri order by sebep_id", motor
    )
    rota_asamalari = pd.read_sql("select rota, sira, asama from rota_asamalari", motor)
    fire_kayitlari = fire_kayitlarini_uret(
        vardiyalar, pres_calismalari, kusur_sebepleri, rota_asamalari, rng
    )
    print(fire_kayitlari.head())
    print(f"Toplam fire kaydı: {len(fire_kayitlari)}\n")

    veritabanina_yaz(motor, vardiyalar, pres_calismalari, fire_kayitlari)
    print("Veri veritabanına yazıldı.")
