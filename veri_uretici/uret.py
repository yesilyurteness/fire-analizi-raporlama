"""Sentetik veri üreteci.

Simüle ERP için vardiya, pres çalışması ve fire kayıtlarını üretir.
Parametreler CLAUDE.md'deki "Sentetik veri parametreleri" bölümüne dayanır.
"""

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine

TOHUM = 42  # sabit seed: veri her çalıştırmada birebir aynı oluşur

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

ASAMA_ORANLARI = {  # aşamanın kusurlu fire oranı (pres çıkışına göre); adlar kusur_sebepleri.asama ile aynı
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


def fire_kayitlarini_uret(
    vardiyalar: pd.DataFrame,
    pres_calismalari: pd.DataFrame,
    kusur_sebepleri: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Her vardiyada, her kusur sebebi için kusurlu fire miktarını üretir."""
    toplam_cikis = pres_calismalari.groupby("vardiya_kodu")["pres_cikis_kg"].sum()
    sebep_sayilari = kusur_sebepleri.groupby("asama").size()

    satirlar = []
    for vardiya in vardiyalar.itertuples():
        for sebep in kusur_sebepleri.itertuples():
            # Aşama oranı, o aşamadaki sebepler arasında eşit paylaştırılır.
            sebep_orani = ASAMA_ORANLARI[sebep.asama] / sebep_sayilari[sebep.asama]
            if (
                vardiya.tarih.month == KABARCIK_AYI
                and sebep.asama == "Toz boya"
                and sebep.sebep_adi == "kabarcık"
            ):
                sebep_orani *= KABARCIK_KATSAYISI

            carpan = rng.uniform(*CARPAN)
            kusurlu_kg = round(toplam_cikis[vardiya.vardiya_kodu] * sebep_orani * carpan, 1)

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
    """Üretilen veriyi tek bir işlem (transaction) içinde veritabanına yazar.

    Herhangi bir tabloda hata olursa hiçbir tabloya yazılmaz.
    """
    with motor.begin() as baglanti:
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
    print(pres_calismalari.head())
    print(f"Toplam pres çalışması: {len(pres_calismalari)}\n")

    motor = motor_olustur()
    kusur_sebepleri = pd.read_sql(
        "select sebep_id, asama, sebep_adi from kusur_sebepleri order by sebep_id", motor
    )
    fire_kayitlari = fire_kayitlarini_uret(vardiyalar, pres_calismalari, kusur_sebepleri, rng)
    print(fire_kayitlari.head())
    print(f"Toplam fire kaydı: {len(fire_kayitlari)}\n")

    veritabanina_yaz(motor, vardiyalar, pres_calismalari, fire_kayitlari)
    print("Veri veritabanına yazıldı.")
