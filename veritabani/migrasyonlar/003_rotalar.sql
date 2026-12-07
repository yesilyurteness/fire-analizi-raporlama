-- Son işlem rotaları: her pres çalışmasının rotası ve her rotanın aşama sırası.
-- Rota adları, rotanın son işlem aşamasının adıyla aynıdır.

-- Her rotanın profilin geçtiği aşamaları sırasıyla. Veri üreteci hangi kusurun hangi
-- rotada çıkabileceğini, analiz kümülatif enerjiyi buradan okur.
-- Değerler 004_rota_asamalari.sql'de.
create table rota_asamalari (
    rota   text not null check (rota in ('Toz boya', 'Ahşap desen', 'Eloksal', 'Polisaj')),
    sira   integer not null check (sira > 0),
    asama  text not null,   -- kusur_sebepleri.asama yazımıyla aynı
    primary key (rota, sira),
    -- Bir rota aynı aşamadan iki kez geçmez.
    unique (rota, asama)
);

-- "Genişlet, doldur, daralt" yönteminin ilk adımı: kolon önce boş olabilir, çünkü
-- v1 satırlarının rotası yok (varsayılan bir değer veriye yanlış bilgi yazardı).
-- Veri yeniden üretildikten sonra 005 migration'ı kolonu not null yapar.
alter table pres_calismalari
    add column rota text check (rota in ('Toz boya', 'Ahşap desen', 'Eloksal', 'Polisaj'));
