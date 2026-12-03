"""Veritabanından veri okuma.

Analiz kodunun veritabanına dokunduğu tek yer burasıdır. Gerçek bir ERP'ye
geçişte yalnızca bu modül değişir.
"""

import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine

VERITABANI_SUNUCUSU = "localhost"
VERITABANI_PORTU = 5433    # docker-compose.yml'de bilgisayara açılan port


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


def vardiyalari_oku(motor: Engine) -> pd.DataFrame:
    """Vardiyaların kodunu, tarihini ve tipini okur (zaman sırasına dizmek için)."""
    return pd.read_sql("select vardiya_kodu, tarih, vardiya_tipi from vardiyalar", motor)


def kusur_sebeplerini_oku(motor: Engine) -> pd.DataFrame:
    """Kusur sebeplerinin numarasını, aşamasını ve adını okur."""
    return pd.read_sql(
        "select sebep_id, asama, sebep_adi from kusur_sebepleri order by sebep_id", motor
    )


def uretim_verilerini_oku(motor: Engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bütün vardiyaların pres çalışmalarını ve fire kayıtlarını okur."""
    pres_calismalari = pd.read_sql(
        "select vardiya_kodu, kutuk_giris_kg, pres_cikis_kg, yapisal_fire_kg"
        " from pres_calismalari",
        motor,
    )
    fire_kayitlari = pd.read_sql(
        "select vardiya_kodu, sebep_id, kusurlu_kg from fire_kayitlari",
        motor,
    )
    return pres_calismalari, fire_kayitlari
