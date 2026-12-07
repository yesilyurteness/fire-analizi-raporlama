# Parametreler ve kaynaklar

[← README](../README.md)

Maliyet, enerji ve CO2 hesaplarındaki bütün sayılar `parametreler` tablosundan gelir; koda gömülü değer yoktur. Her satırda değer, birim, kaynak ve geçerlilik dönemi bulunur.

- **Geçerlilik:** her satır `[başlangıç, bitiş)` aralığında geçerlidir; bitiş boşsa hâlâ geçerlidir. Bir vardiyanın hesabında, o vardiyanın tarihinde geçerli satır kullanılır. Bu yüzden aynı fire kg'ı 4 Nisan zammından önce ve sonra farklı TL'ye mal olur.
- **Değişiklik:** değerler migrasyonla değişir. Eski satırın bitişi kapatılır, yeni dönem eklenir. Çakışan dönemleri veritabanı kısıtı (`btree_gist` exclusion) engeller. Boşluk kalmadığını CI denetler.
- **Birimler:** tüketim ve malzeme değerleri, o aşamaya giren 1 kg metal başınadır. Doğalgaz kWh olarak tutulur (1 Sm³ = 10,64 kWh).
- **Varsayım işareti:** kaynak metninde "varsayım" geçen satırlar ✓ ile işaretlidir. Bu değerler doğrulanmış veri değil, büyüklük tahminidir; gerekçesi kaynak kolonundadır.
- **4 Nisan fiyatları:** zam oranı gerçek (EPDK duyurusu, 3 Nisan 2026: sanayi doğalgazına %18,61, orta gerilim sanayi elektriğine %5,8), üzerine uygulandığı taban fiyat varsayımdır. Bu nedenle iki satır da işaretlidir.
- **Duyarlılık:** değişken kaybın büyük kısmı `kutuk_fiyati` ile `hurda_degeri` arasındaki farka, tedarik zincirindeki metal kaybı CO2'si `ergitme_kaybi_orani` varsayımına dayanır. Etkilerinin büyüklüğü için bkz. [yöntem: duyarlılık](yontem.md#duyarlılık).

Tablo `docs/gorselleri_uret.py` ile veritabanından üretilir; elle düzenlenmez.

<!-- uret:parametreler -->
| Parametre | Aşama | Değer | Birim | Geçerlilik | Varsayım | Kaynak |
|---|---|--:|---|---|:-:|---|
| `dogalgaz_emisyon_faktoru` | Tesis geneli | 0,202 | kg CO2/kWh | 01.01.2026 –  |  | IPCC (2006), 2006 IPCC Guidelines for National Greenhouse Gas Inventories, Cilt 2, Bölüm 2, Tablo 2.3, [kaynak](https://www.ipcc-nggip.iges.or.jp/public/2006gl/pdf/2_Volume2/V2_2_Ch2_Stationary_Combustion.pdf) |
| `dogalgaz_fiyati` | Tesis geneli | 1,7 | TL/kWh | 01.01.2026 – 04.04.2026 | ✓ | varsayım: BOTAŞ'ın 2026 başı sanayi satış tarifesi resmi tablodan doğrulanamadı; büyüklük tahmini |
| `dogalgaz_fiyati` | Tesis geneli | 2,016 | TL/kWh | 04.04.2026 –  | ✓ | Taban fiyat varsayım (önceki dönem); artış oranı: EPDK duyurusu, 3 Nisan 2026, sanayi tüketicilerine ortalama %18,61 (BOTAŞ toptan satış fiyatlarına dayalı; haber: NTV), [kaynak](https://www.ntv.com.tr/ntvpara/elektrik-ve-dogalgaza-yuzde-25-zam-1718657) |
| `dogalgaz_tuketimi` | Ahşap desen | 0,15 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: kürlemeden kısa çevrim olduğu için ondan düşük seçildi |
| `dogalgaz_tuketimi` | Geri ergitme | 0,92 | kWh/kg | 01.01.2026 –  |  | aluminium-guide.com, Gas saving in production of aluminum profiles (Valder & Pfeifer, Otto Junker 2014 atfıyla), [kaynak](https://aluminium-guide.com/gas-saving-production-aluminum-profiles/) |
| `dogalgaz_tuketimi` | Kimyasal ön işlem | 0,1 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: kürleme fırınından düşük sıcaklıkta çalıştığı için ondan düşük seçildi |
| `dogalgaz_tuketimi` | Kürleme | 0,25 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: yaşlandırmadan kısa sürer ama askı ve konveyör de ısıtıldığı için ondan yüksek seçildi |
| `dogalgaz_tuketimi` | Pres | 0,195 | kWh/kg | 01.01.2026 –  |  | aluminium-guide.com, Gas saving in production of aluminum profiles (Valder & Pfeifer, Otto Junker 2014 atfıyla), [kaynak](https://aluminium-guide.com/gas-saving-production-aluminum-profiles/) |
| `dogalgaz_tuketimi` | Termik fırın | 0,08 | kWh/kg | 01.01.2026 –  |  | aluminium-guide.com, Gas saving in production of aluminum profiles (Valder & Pfeifer, Otto Junker 2014 atfıyla), [kaynak](https://aluminium-guide.com/gas-saving-production-aluminum-profiles/) |
| `elektrik_emisyon_faktoru` | Tesis geneli | 0,478 | kg CO2-eşd./kWh | 01.01.2026 –  |  | ETKB, Türkiye Elektrik Üretimi ve Elektrik Tüketim Noktası Emisyon Faktörleri Bilgi Formu, 2022 dönemi (yayım 06.12.2024), [kaynak](https://enerji.gov.tr//Media/Dizin/EVCED/tr/%C3%87evreVe%C4%B0klim/%C4%B0klimDe%C4%9Fi%C5%9Fikli%C4%9Fi/EmisyonFaktorleri/2022_Uretim_Tuketim_EF.pdf) |
| `elektrik_fiyati` | Tesis geneli | 4 | TL/kWh | 01.01.2026 – 04.04.2026 | ✓ | varsayım: EPDK'nın Ocak 2026 sanayi orta gerilim tarifesi resmi tablodan doğrulanamadı; büyüklük tahmini |
| `elektrik_fiyati` | Tesis geneli | 4,232 | TL/kWh | 04.04.2026 –  | ✓ | Taban fiyat varsayım (önceki dönem); artış oranı: EPDK duyurusu, 3 Nisan 2026, orta gerilimden bağlı sanayi abone grubuna %5,8 (haber: NTV, Medyascope, Euronews), [kaynak](https://www.ntv.com.tr/ntvpara/elektrik-ve-dogalgaza-yuzde-25-zam-1718657) |
| `elektrik_tuketimi` | Eloksal | 1 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: son işlemlerin en enerji yoğunu olduğu için en yüksek elektrik değeri verildi |
| `elektrik_tuketimi` | Kesme | 0,01 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: kesme kısa süreli bir işlem, toplam içinde ihmal edilebilir düzeyde |
| `elektrik_tuketimi` | Kimyasal ön işlem | 0,03 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: yardımcı ekipman, küçük pay |
| `elektrik_tuketimi` | Paketleme | 0,005 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: ihmal edilebilir düzeyde |
| `elektrik_tuketimi` | Polisaj | 0,1 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: mekanik işlem, eloksalden çok düşük |
| `elektrik_tuketimi` | Pres | 0,3 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: kaynak bulunamadı; hidrolik pres tesisin en büyük elektrik tüketicisi olduğu için en yüksek elektrik değerlerinden biri seçildi |
| `elektrik_tuketimi` | Toz boya | 0,05 | kWh/kg | 01.01.2026 –  | ✓ | varsayım: fan ve siklon yükü, pres elektriğinden çok düşük |
| `ergitme_kaybi_orani` | Geri ergitme | 0,02 | oran (0–1) | 01.01.2026 –  | ✓ | varsayım: temiz iç hurda için bulunan tek örnek %0,6 (eski, tek tesis); boyalı hurdada kayıp arttığı için daha temkinli seçildi |
| `hurda_degeri` | Tesis geneli | 130 | TL/kg | 01.01.2026 –  | ✓ | varsayım: kütük fiyatının yaklaşık %85'i |
| `kutuk_cbam_dogrudan_emisyon` | Tesis geneli | 1,7 | kg CO2-eşd./kg | 01.01.2026 –  |  | Avrupa Komisyonu, Uygulama Yönetmeliği (AB) 2025/2621 Ek I, (AB) 2026/1740 ile düzeltilmiş; bilgi amaçlı varsayılan değer tablosu (10.08.2026), [kaynak](https://taxation-customs.ec.europa.eu/document/download/1c05d211-80cb-4aaa-8ef0-e08005a95d7e_en?filename=DV%20correcting%20act_final%20update_06.08.xlsx). Brüt yöntem (tüketilen kütüğün tamamı, payda satılabilir ürün): Komisyon, Guidance No. 3 (Ağustos 2026), s. 34 ve 107. İşaretleme payı oranları: ikincil kaynak (cbamguide.com), birincil metinden doğrulanmadı. |
| `kutuk_fiyati` | Tesis geneli | 155 | TL/kg | 01.01.2026 –  | ✓ | varsayım: kabaca (LME ~3.200 $/t + kütük primi ~400 $/t) × ~43 TL/$; bileşenler doğrulanmadı |
| `kutuk_gomulu_emisyon` | Tesis geneli | 14,8 | kg CO2-eşd./kg | 01.01.2026 –  |  | IAI, Low carbon aluminium factsheet, [kaynak](https://international-aluminium.org/landing/low-carbon-aluminium-factsheet/) |
| `malzeme_maliyeti` | Ahşap desen | 20 | TL/kg | 01.01.2026 –  | ✓ | varsayım: boyadan pahalı ek kaplama malzemesi |
| `malzeme_maliyeti` | Eloksal | 3 | TL/kg | 01.01.2026 –  | ✓ | varsayım: banyolar uzun ömürlü, kg başına sarfiyat düşük |
| `malzeme_maliyeti` | Kimyasal ön işlem | 1,5 | TL/kg | 01.01.2026 –  | ✓ | varsayım: boya ve eloksal kimyasallarından düşük pay |
| `malzeme_maliyeti` | Paketleme | 2 | TL/kg | 01.01.2026 –  | ✓ | varsayım: küçük pay |
| `malzeme_maliyeti` | Toz boya | 12 | TL/kg | 01.01.2026 –  | ✓ | varsayım: profil kg başına ~0,05 kg toz × ~240 TL/kg toz |
| `sabit_maliyet` | Tesis geneli | 300.000 | TL/vardiya | 01.01.2026 –  | ✓ | varsayım: 3 preslik tesis için büyüklük tahmini |
| `yillik_vardiya_sayisi` | Tesis geneli | 500 | vardiya/yıl | 01.01.2026 –  | ✓ | varsayım: 250 iş günü × 2 vardiya (veri yalnızca hafta içi) |
<!-- /uret:parametreler -->

Rota payları (Toz boya %60, Ahşap desen %10, Eloksal %20, Polisaj %10) ve aşama fire oranları bu tabloda değildir. Bunlar ekonomik parametre değil, sentetik verinin üretim ayarıdır; veri üretecinin kodunda durur ([veri ve veritabanı](veri_ve_veritabani.md#veri-nasıl-üretildi)).
