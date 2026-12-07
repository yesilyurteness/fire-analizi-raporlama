-- "Genişlet, doldur, daralt" yönteminin son adımı (ilk adım: 003_rotalar.sql).
-- Veri rotalı olarak yeniden üretildi; bundan sonra rotasız pres çalışması kabul edilmez.
-- Rotası boş bir satır kalmışsa komut hata verir ve bu migration geri alınır.
alter table pres_calismalari alter column rota set not null;
