"""Veritabanından veri okuma ve rapor kaydı yazma.

Analiz kodunun veritabanına dokunduğu tek yer burasıdır. Gerçek bir ERP'ye
geçişte yalnızca bu modül değişir.
"""

import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine

# Varsayılanlar bilgisayardan çalışmak için; konteynerde docker-compose.yml
# VERITABANI_SUNUCUSU=postgres, VERITABANI_PORTU=5432 verir.
VERITABANI_SUNUCUSU = "localhost"
VERITABANI_PORTU = 5433    # docker-compose.yml'de bilgisayara açılan port


def motor_olustur() -> Engine:
    """Bağlantı bilgilerini ortam değişkenlerinden (.env varsa oradan da) okuyup motoru oluşturur."""
    load_dotenv()   # .env yoksa (konteyner) bir şey yapmaz; var olan değişkenleri ezmez
    adres = URL.create(
        "postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("VERITABANI_SUNUCUSU", VERITABANI_SUNUCUSU),
        port=int(os.environ.get("VERITABANI_PORTU", VERITABANI_PORTU)),
        database=os.environ["POSTGRES_DB"],
    )
    return create_engine(adres)


def vardiyalari_oku(motor: Engine) -> pd.DataFrame:
    """Vardiyaların kodunu, tarihini, tipini ve ekibini okur."""
    return pd.read_sql("select vardiya_kodu, tarih, vardiya_tipi, ekip from vardiyalar", motor)


def kusur_sebeplerini_oku(motor: Engine) -> pd.DataFrame:
    """Kusur sebeplerinin numarasını, aşamasını ve adını okur."""
    return pd.read_sql(
        "select sebep_id, asama, sebep_adi from kusur_sebepleri order by sebep_id", motor
    )


def rota_asamalari_oku(motor: Engine) -> pd.DataFrame:
    """Her rotanın aşamalarını sırasıyla okur."""
    return pd.read_sql("select rota, sira, asama from rota_asamalari order by rota, sira", motor)


def parametreleri_oku(motor: Engine) -> pd.DataFrame:
    """Bütün parametre satırlarını geçerlilik dönemleriyle okur (seçim: analiz.parametreler)."""
    return pd.read_sql(
        "select ad, asama, deger, birim, kaynak, gecerlilik_baslangic, gecerlilik_bitis"
        " from parametreler",
        motor,
    )


def uretim_verilerini_oku(motor: Engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bütün vardiyaların pres çalışmalarını ve fire kayıtlarını okur."""
    pres_calismalari = pd.read_sql(
        "select vardiya_kodu, rota, kutuk_giris_kg, pres_cikis_kg, yapisal_fire_kg"
        " from pres_calismalari",
        motor,
    )
    fire_kayitlari = pd.read_sql(
        "select vardiya_kodu, sebep_id, kusurlu_kg from fire_kayitlari",
        motor,
    )
    return pres_calismalari, fire_kayitlari


# Başarılı raporu olmayan vardiyalar, zaman sırasıyla. Alfabetik sırada "gece"
# "gunduz"den önce geleceği için vardiya tipi case ile sıralanır.
RAPORLANMAMIS_VARDIYALAR_SQL = """
    select v.vardiya_kodu
    from vardiyalar v
    where not exists (
        select 1 from vardiya_raporlari r
        where r.vardiya_kodu = v.vardiya_kodu and r.durum = 'basarili'
    )
    order by v.tarih, case v.vardiya_tipi when 'gunduz' then 0 else 1 end
"""


def siradaki_vardiyayi_bul(motor: Engine) -> str | None:
    """Başarılı raporu olmayan en eski vardiyanın kodunu döndürür; kalmadıysa None."""
    with motor.connect() as baglanti:
        return baglanti.execute(text(RAPORLANMAMIS_VARDIYALAR_SQL + " limit 1")).scalar()


def rapor_kaydini_yaz(motor: Engine, vardiya_kodu: str, durum: str, pdf_yolu: str | None) -> None:
    """vardiya_raporlari tablosuna bir satır ekler. olusturma_zamani'nı veritabanı doldurur."""
    with motor.begin() as baglanti:   # begin: blok hatasız biterse commit eder
        baglanti.execute(
            text("insert into vardiya_raporlari (vardiya_kodu, durum, pdf_yolu)"
                 " values (:vardiya_kodu, :durum, :pdf_yolu)"),
            {"vardiya_kodu": vardiya_kodu, "durum": durum, "pdf_yolu": pdf_yolu},
        )
