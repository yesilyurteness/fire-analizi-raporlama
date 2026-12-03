-- Referans veriler: aşamalara göre kusur sebepleri.
-- Aşama ve sebep adları raporda görüneceği için Türkçe karakterlerle yazılır.
-- sebep_id otomatik verildiği için burada yazılmaz.

insert into kusur_sebepleri (asama, sebep_adi) values
    ('Pres', 'kalıp izi'),
    ('Pres', 'boyut dışı'),

    ('Kesme', 'boy hatası'),

    ('Termik fırın', 'eğrilik'),

    ('Kimyasal ön işlem', 'leke'),

    ('Toz boya', 'portakallanma'),
    ('Toz boya', 'kabarcık'),
    ('Toz boya', 'çapak'),
    ('Toz boya', 'iğne deliği'),
    ('Toz boya', 'çizik'),
    ('Toz boya', 'renk tonu farkı'),
    ('Toz boya', 'akma'),
    ('Toz boya', 'yağ izi'),
    ('Toz boya', 'yapışma testi başarısız'),
    ('Toz boya', 'kalınlık dışı'),

    ('Kürleme', 'eksik pişme'),

    ('Ahşap desen', 'desen kayması'),

    ('Eloksal', 'renk farkı'),
    ('Eloksal', 'askı izi'),
    ('Eloksal', 'lekelenme'),

    ('Polisaj', 'yetersiz parlaklık'),
    ('Polisaj', 'çizik'),

    ('Paketleme', 'taşıma hasarı');
