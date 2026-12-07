-- Parametre tablosu: maliyet, enerji ve emisyon hesaplarının varsayımları.
-- Her değer kaynağı ve geçerlilik dönemiyle tutulur; varsayımlar koda gömülmez.
-- Değerler 002_parametre_degerleri.sql'de.

-- Çakışma kısıtında "ad ile =" kullanabilmek için (PostgreSQL ile birlikte gelir).
create extension if not exists btree_gist;

create table parametreler (
    id                    serial primary key,
    ad                    text not null,     -- örnek: dogalgaz_fiyati, elektrik_tuketimi
    asama                 text not null,     -- kusur_sebepleri.asama yazımıyla aynı, ya da 'Tesis geneli'
    deger                 numeric not null check (deger >= 0),
    birim                 text not null,     -- örnek: TL/kWh, kWh/kg
    aciklama              text not null,
    kaynak                text not null check (kaynak <> ''),   -- "Ad (yıl), bağlantı" ya da "varsayım: gerekçe"
    gecerlilik_baslangic  date not null,
    gecerlilik_bitis      date,              -- boş: hâlâ geçerli. Bitiş günü dönemin içinde değildir.
    check (gecerlilik_bitis is null or gecerlilik_bitis > gecerlilik_baslangic),
    -- Aynı parametrenin (ad + aşama) iki dönemi çakışamaz. Dönemler yarı açık [başlangıç, bitiş):
    -- bir dönemin bitişi sonrakinin başlangıcına eşitse arada ne boşluk ne çakışma olur.
    exclude using gist (
        ad with =,
        asama with =,
        daterange(gecerlilik_baslangic, gecerlilik_bitis, '[)') with &&
    )
);
