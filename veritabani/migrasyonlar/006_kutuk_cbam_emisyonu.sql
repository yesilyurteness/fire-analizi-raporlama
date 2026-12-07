-- Kütüğün CBAM doğrudan gömülü emisyonu: "CBAM gömülü emisyon tahmini" göstergesinin girdisi.
-- kutuk_gomulu_emisyon (14,8; beşikten kapıya, izabe elektriği dahil) CBAM'de kullanılamaz:
-- metallerde dolaylı (elektrik) emisyon CBAM dışındadır. İki gösterge iki ayrı parametre kullanır.

insert into parametreler
    (ad, asama, deger, birim, aciklama, kaynak, gecerlilik_baslangic, gecerlilik_bitis)
values
('kutuk_cbam_dogrudan_emisyon', 'Tesis geneli', 1.700, 'kg CO2-eşd./kg',
 'Kütüğün (işlenmemiş alüminyum, KN 7601) CBAM doğrudan gömülü emisyonu: Türkiye varsayılan değeri, birincil üretim rotası (K); dolaylı emisyon alüminyumda sayılmaz. Yalnızca CBAM gömülü emisyon tahmininde kullanılır; ürün karbon ayak izi kutuk_gomulu_emisyon (14,8) ile hesaplanır. Varsayım: kütük menşei Türkiye; ithal kütükte menşe ülkenin varsayılan değeri geçerli olur. AB, varsayılan değer kullanan ithalatçıya 2026''da %10, 2027''de %20, 2028''den itibaren %30 işaretleme payı uygular; bu gösterge ithalatçı beyanı değil, tesis tahmini olduğu için uygulanmadı.',
 'Avrupa Komisyonu, Uygulama Yönetmeliği (AB) 2025/2621 Ek I, (AB) 2026/1740 ile düzeltilmiş; bilgi amaçlı varsayılan değer tablosu (10.08.2026), https://taxation-customs.ec.europa.eu/document/download/1c05d211-80cb-4aaa-8ef0-e08005a95d7e_en?filename=DV%20correcting%20act_final%20update_06.08.xlsx. Brüt yöntem (tüketilen kütüğün tamamı, payda satılabilir ürün): Komisyon, Guidance No. 3 (Ağustos 2026), s. 34 ve 107. İşaretleme payı oranları: ikincil kaynak (cbamguide.com), birincil metinden doğrulanmadı.',
 '2026-01-01', null);
