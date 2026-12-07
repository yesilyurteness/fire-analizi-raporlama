-- Rotaların aşama sırası (referans veri).
-- Kesme yaşlandırmadan (Termik fırın) önce gelir: profil presten çıkınca boya kesilir.
-- Eloksal hattı kendi yağ alma ve dağlama banyolarını içerir; "Kimyasal ön işlem"
-- toz boyanın ön işlem hattıdır, eloksal rotasında yoktur.

insert into rota_asamalari (rota, sira, asama) values
    ('Toz boya', 1, 'Pres'),
    ('Toz boya', 2, 'Kesme'),
    ('Toz boya', 3, 'Termik fırın'),
    ('Toz boya', 4, 'Kimyasal ön işlem'),
    ('Toz boya', 5, 'Toz boya'),
    ('Toz boya', 6, 'Kürleme'),
    ('Toz boya', 7, 'Paketleme'),

    -- Toz boya rotası + kürlemeden sonra desen transferi.
    ('Ahşap desen', 1, 'Pres'),
    ('Ahşap desen', 2, 'Kesme'),
    ('Ahşap desen', 3, 'Termik fırın'),
    ('Ahşap desen', 4, 'Kimyasal ön işlem'),
    ('Ahşap desen', 5, 'Toz boya'),
    ('Ahşap desen', 6, 'Kürleme'),
    ('Ahşap desen', 7, 'Ahşap desen'),
    ('Ahşap desen', 8, 'Paketleme'),

    ('Eloksal', 1, 'Pres'),
    ('Eloksal', 2, 'Kesme'),
    ('Eloksal', 3, 'Termik fırın'),
    ('Eloksal', 4, 'Eloksal'),
    ('Eloksal', 5, 'Paketleme'),

    ('Polisaj', 1, 'Pres'),
    ('Polisaj', 2, 'Kesme'),
    ('Polisaj', 3, 'Termik fırın'),
    ('Polisaj', 4, 'Polisaj'),
    ('Polisaj', 5, 'Paketleme');
