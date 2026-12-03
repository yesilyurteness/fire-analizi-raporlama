-- Veritabanı şeması: tablolar ve kısıtlar.
-- Bu dosya, PostgreSQL konteyneri ilk kez oluşturulurken otomatik çalışır.

-- Tesis vardiyaları (günde 2: gündüz ve gece).
create table vardiyalar (
    vardiya_kodu  text primary key,   -- örnek: 20260601-gunduz
    tarih         date not null,
    vardiya_tipi  text not null check (vardiya_tipi in ('gunduz', 'gece')),
    ekip          text not null check (ekip in ('A', 'B', 'C'))
);

-- Bir presin bir vardiyadaki çalışması.
create table pres_calismalari (
    id               serial primary key,
    vardiya_kodu     text not null references vardiyalar (vardiya_kodu),
    pres             text not null check (pres in ('P1', 'P2', 'P3')),
    urun_ailesi      text not null,
    kutuk_giris_kg   numeric not null check (kutuk_giris_kg >= 0),
    pres_cikis_kg    numeric not null check (pres_cikis_kg >= 0),
    yapisal_fire_kg  numeric not null check (yapisal_fire_kg >= 0),
    -- Kütle dengesi: presin girişine giren kütük, çıkan profil ile yapısal firenin toplamına eşittir.
    check (kutuk_giris_kg = pres_cikis_kg + yapisal_fire_kg),
    -- Aynı pres aynı vardiyada yalnızca bir kez kaydedilebilir.
    unique (vardiya_kodu, pres)
);

-- Kusur sebepleri (referans veri). Her sebep bir aşamaya aittir.
create table kusur_sebepleri (
    sebep_id   serial primary key,
    asama      text not null,   -- örnek: toz boya
    sebep_adi  text not null,   -- örnek: kabarcık
    -- Aynı sebep aynı aşamada yalnızca bir kez tanımlanabilir.
    unique (asama, sebep_adi)
);

-- Fire kayıtları: bir vardiyada, bir sebepten kaynaklanan kusurlu fire miktarı.
-- Her kusur, profilin üretildiği vardiyaya kaydedilir.
create table fire_kayitlari (
    id            serial primary key,
    vardiya_kodu  text not null references vardiyalar (vardiya_kodu),
    sebep_id      integer not null references kusur_sebepleri (sebep_id),
    kusurlu_kg    numeric not null check (kusurlu_kg >= 0)
);

-- Vardiya raporları: analiz servisinin her rapor denemesinin kaydı.
create table vardiya_raporlari (
    id                serial primary key,
    vardiya_kodu      text not null references vardiyalar (vardiya_kodu),
    olusturma_zamani  timestamptz not null default now(),
    durum             text not null check (durum in ('basarili', 'hata')),
    pdf_yolu          text             -- hata durumunda boş kalır
);
