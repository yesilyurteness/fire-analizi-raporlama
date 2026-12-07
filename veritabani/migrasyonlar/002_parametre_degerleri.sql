-- Parametre değerleri (v2 başlangıcı). Veri dönemi: 1 Ocak – 30 Haziran 2026.
-- Değer değişikliği bu dosyada yapılmaz: yeni bir migration eski satırın
-- gecerlilik_bitis'ini kapatır ve yeni dönemi ekler.
--
-- Birim kuralı: tüketim ve malzeme değerleri "aşamaya giren 1 kg metal başına"dır
-- (Pres aşamasında kütük, diğerlerinde profil).
-- Doğalgaz kWh olarak tutulur (1 Sm³ = 10,64 kWh, EPDK tarifelerindeki dönüşüm).
-- Basitleştirme: IPCC emisyon faktörü alt ısıl değere göredir; aradaki ~%10'luk
-- ısıl değer farkı yok sayılır.

insert into parametreler
    (ad, asama, deger, birim, aciklama, kaynak, gecerlilik_baslangic, gecerlilik_bitis)
values

-- Enerji tüketimi -------------------------------------------------------------

('dogalgaz_tuketimi', 'Pres', 0.195, 'kWh/kg',
 'Kütük ısıtma fırını; kaynaktaki 175–215 kWh/t aralığının ortası.',
 'aluminium-guide.com, Gas saving in production of aluminum profiles (Valder & Pfeifer, Otto Junker 2014 atfıyla), https://aluminium-guide.com/gas-saving-production-aluminum-profiles/',
 '2026-01-01', null),

('elektrik_tuketimi', 'Pres', 0.30, 'kWh/kg',
 'Pres ana tahriki ve yardımcı ekipman.',
 'varsayım: kaynak bulunamadı; hidrolik pres tesisin en büyük elektrik tüketicisi olduğu için en yüksek elektrik değerlerinden biri seçildi',
 '2026-01-01', null),

('elektrik_tuketimi', 'Kesme', 0.01, 'kWh/kg',
 'Testere motorları.',
 'varsayım: kesme kısa süreli bir işlem, toplam içinde ihmal edilebilir düzeyde',
 '2026-01-01', null),

('dogalgaz_tuketimi', 'Termik fırın', 0.080, 'kWh/kg',
 'Yaşlandırma fırını; kaynaktaki 75–85 kWh/t aralığının ortası.',
 'aluminium-guide.com, Gas saving in production of aluminum profiles (Valder & Pfeifer, Otto Junker 2014 atfıyla), https://aluminium-guide.com/gas-saving-production-aluminum-profiles/',
 '2026-01-01', null),

('dogalgaz_tuketimi', 'Kimyasal ön işlem', 0.10, 'kWh/kg',
 'Banyo ısıtma ve kurutma.',
 'varsayım: kürleme fırınından düşük sıcaklıkta çalıştığı için ondan düşük seçildi',
 '2026-01-01', null),

('elektrik_tuketimi', 'Kimyasal ön işlem', 0.03, 'kWh/kg',
 'Pompalar ve havalandırma.',
 'varsayım: yardımcı ekipman, küçük pay',
 '2026-01-01', null),

('elektrik_tuketimi', 'Toz boya', 0.05, 'kWh/kg',
 'Boya kabini fanları ve toz geri kazanım sistemi.',
 'varsayım: fan ve siklon yükü, pres elektriğinden çok düşük',
 '2026-01-01', null),

('dogalgaz_tuketimi', 'Kürleme', 0.25, 'kWh/kg',
 'Kürleme fırını (180–200 °C).',
 'varsayım: yaşlandırmadan kısa sürer ama askı ve konveyör de ısıtıldığı için ondan yüksek seçildi',
 '2026-01-01', null),

('dogalgaz_tuketimi', 'Ahşap desen', 0.15, 'kWh/kg',
 'Desen transfer fırını.',
 'varsayım: kürlemeden kısa çevrim olduğu için ondan düşük seçildi',
 '2026-01-01', null),

('elektrik_tuketimi', 'Eloksal', 1.00, 'kWh/kg',
 'Doğrultucu ve banyo soğutması.',
 'varsayım: son işlemlerin en enerji yoğunu olduğu için en yüksek elektrik değeri verildi',
 '2026-01-01', null),

('elektrik_tuketimi', 'Polisaj', 0.10, 'kWh/kg',
 'Fırça ve taşlama motorları.',
 'varsayım: mekanik işlem, eloksalden çok düşük',
 '2026-01-01', null),

('elektrik_tuketimi', 'Paketleme', 0.005, 'kWh/kg',
 'Folyo sarma ve taşıma.',
 'varsayım: ihmal edilebilir düzeyde',
 '2026-01-01', null),

('dogalgaz_tuketimi', 'Geri ergitme', 0.92, 'kWh/kg',
 'Firenin yeniden kütüğe dönüşmesi: ergitme 660–700 + bekletme 30–50 + homojenizasyon 195–205 kWh/t (toplam 885–955), aralığın ortası. Tedarik zincirinde gerçekleşir; TL''ye değil, enerji ve CO2 göstergelerine girer.',
 'aluminium-guide.com, Gas saving in production of aluminum profiles (Valder & Pfeifer, Otto Junker 2014 atfıyla), https://aluminium-guide.com/gas-saving-production-aluminum-profiles/',
 '2026-01-01', null),

('ergitme_kaybi_orani', 'Geri ergitme', 0.02, 'oran (0–1)',
 'Geri ergitmede cürufa giden metal payı. Tedarik zincirinde gerçekleşir; TL''ye değil, CO2 göstergesine girer.',
 'varsayım: temiz iç hurda için bulunan tek örnek %0,6 (eski, tek tesis); boyalı hurdada kayıp arttığı için daha temkinli seçildi',
 '2026-01-01', null),

-- Emisyon ---------------------------------------------------------------------

('elektrik_emisyon_faktoru', 'Tesis geneli', 0.478, 'kg CO2-eşd./kWh',
 'Dağıtım hattından bağlı tüketim noktası emisyon faktörü (2022). CBAM kapsamında metaller için dolaylı (elektrik) emisyonlar sayılmaz; bu faktör CBAM göstergesine girmez.',
 'ETKB, Türkiye Elektrik Üretimi ve Elektrik Tüketim Noktası Emisyon Faktörleri Bilgi Formu, 2022 dönemi (yayım 06.12.2024), https://enerji.gov.tr//Media/Dizin/EVCED/tr/%C3%87evreVe%C4%B0klim/%C4%B0klimDe%C4%9Fi%C5%9Fikli%C4%9Fi/EmisyonFaktorleri/2022_Uretim_Tuketim_EF.pdf',
 '2026-01-01', null),

('dogalgaz_emisyon_faktoru', 'Tesis geneli', 0.202, 'kg CO2/kWh',
 'Doğal gaz varsayılan CO2 faktörü 56.100 kg/TJ (alt ısıl değer) ÷ 277.778 kWh/TJ.',
 'IPCC (2006), 2006 IPCC Guidelines for National Greenhouse Gas Inventories, Cilt 2, Bölüm 2, Tablo 2.3, https://www.ipcc-nggip.iges.or.jp/public/2006gl/pdf/2_Volume2/V2_2_Ch2_Stationary_Combustion.pdf',
 '2026-01-01', null),

('kutuk_gomulu_emisyon', 'Tesis geneli', 14.8, 'kg CO2-eşd./kg',
 'Birincil alüminyumun 2023 küresel ortalama sera gazı yoğunluğu (madenden külçe dökümüne, cradle-to-gate). Kütük tamamen birincil varsayıldı; geri dönüştürülmüş içerik bu değeri düşürür.',
 'IAI, Low carbon aluminium factsheet, https://international-aluminium.org/landing/low-carbon-aluminium-factsheet/',
 '2026-01-01', null),

-- Fiyat ve maliyet (2026 ilk yarısı) -----------------------------------------
-- Gizli gerçek: 4 Nisan 2026'da sanayi doğalgazına %18,61, orta gerilimden bağlı
-- sanayi elektriğine %5,8 zam (gerçek olay). Aynı fire kg bu tarihten sonra daha
-- pahalıya mal olur.

('elektrik_fiyati', 'Tesis geneli', 4.00, 'TL/kWh',
 'Orta gerilimden bağlı sanayi aboneliği, 4 Nisan 2026 zammından önce.',
 'varsayım: EPDK''nın Ocak 2026 sanayi orta gerilim tarifesi resmi tablodan doğrulanamadı; büyüklük tahmini',
 '2026-01-01', '2026-04-04'),

('elektrik_fiyati', 'Tesis geneli', 4.232, 'TL/kWh',
 'Zam sonrası: 4,00 × 1,058.',
 'Taban fiyat varsayım (önceki dönem); artış oranı: EPDK duyurusu, 3 Nisan 2026, orta gerilimden bağlı sanayi abone grubuna %5,8 (haber: NTV, Medyascope, Euronews), https://www.ntv.com.tr/ntvpara/elektrik-ve-dogalgaza-yuzde-25-zam-1718657',
 '2026-04-04', null),

('dogalgaz_fiyati', 'Tesis geneli', 1.70, 'TL/kWh',
 'Sanayi doğalgazı, 4 Nisan 2026 zammından önce.',
 'varsayım: BOTAŞ''ın 2026 başı sanayi satış tarifesi resmi tablodan doğrulanamadı; büyüklük tahmini',
 '2026-01-01', '2026-04-04'),

('dogalgaz_fiyati', 'Tesis geneli', 2.016, 'TL/kWh',
 'Zam sonrası: 1,70 × 1,1861.',
 'Taban fiyat varsayım (önceki dönem); artış oranı: EPDK duyurusu, 3 Nisan 2026, sanayi tüketicilerine ortalama %18,61 (BOTAŞ toptan satış fiyatlarına dayalı; haber: NTV), https://www.ntv.com.tr/ntvpara/elektrik-ve-dogalgaza-yuzde-25-zam-1718657',
 '2026-04-04', null),

('kutuk_fiyati', 'Tesis geneli', 155, 'TL/kg',
 'Ekstrüzyon kütüğü alış fiyatı.',
 'varsayım: kabaca (LME ~3.200 $/t + kütük primi ~400 $/t) × ~43 TL/$; bileşenler doğrulanmadı',
 '2026-01-01', null),

('hurda_degeri', 'Tesis geneli', 130, 'TL/kg',
 'İç hurdanın kütük tedarikçisine iade değeri. Net malzeme kaybı = kütük fiyatı − hurda değeri.',
 'varsayım: kütük fiyatının yaklaşık %85''i',
 '2026-01-01', null),

('malzeme_maliyeti', 'Kimyasal ön işlem', 1.5, 'TL/kg',
 'Yağ alma ve dönüşüm kaplama kimyasalları.',
 'varsayım: boya ve eloksal kimyasallarından düşük pay',
 '2026-01-01', null),

('malzeme_maliyeti', 'Toz boya', 12, 'TL/kg',
 'Toz boya sarfiyatı.',
 'varsayım: profil kg başına ~0,05 kg toz × ~240 TL/kg toz',
 '2026-01-01', null),

('malzeme_maliyeti', 'Ahşap desen', 20, 'TL/kg',
 'Desen transfer folyosu (boyanın üstüne ek malzeme).',
 'varsayım: boyadan pahalı ek kaplama malzemesi',
 '2026-01-01', null),

('malzeme_maliyeti', 'Eloksal', 3, 'TL/kg',
 'Asit, sızdırmazlık ve renklendirme kimyasalları.',
 'varsayım: banyolar uzun ömürlü, kg başına sarfiyat düşük',
 '2026-01-01', null),

('malzeme_maliyeti', 'Paketleme', 2, 'TL/kg',
 'Koruyucu folyo ve ambalaj.',
 'varsayım: küçük pay',
 '2026-01-01', null),

('sabit_maliyet', 'Tesis geneli', 300000, 'TL/vardiya',
 'Personel, amortisman ve genel giderler. Kapasite kaybı (fırsat maliyeti) göstergesinin girdisi; değişken kayıpla toplanmaz.',
 'varsayım: 3 preslik tesis için büyüklük tahmini',
 '2026-01-01', null),

('yillik_vardiya_sayisi', 'Tesis geneli', 500, 'vardiya/yıl',
 'Senaryo sonuçlarını yıllığa çevirmek için.',
 'varsayım: 250 iş günü × 2 vardiya (veri yalnızca hafta içi)',
 '2026-01-01', null);
