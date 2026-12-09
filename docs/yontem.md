# Yöntem

[← README](../README.md)

Bu sayfa raporun bütün hesaplarını formülleriyle anlatır. Her formülün kodu `analiz/` altındadır ve her hesabın birim testi vardır. Sayılar bütün dönemin (1 Ocak – 30 Haziran 2026, 258 vardiya) verisinden hesaplanmıştır; kaynağı `docs/uretilen/sayilar.json`.

- [Temel oranlar](#temel-oranlar)
- [Laney p′ kontrol grafiği](#laney-p-kontrol-grafiği)
- [Kütle akışı ve kümülatif enerji](#kütle-akışı-ve-kümülatif-enerji)
- [Kaybın bedeli](#kaybın-bedeli)
- [Enerji sapması](#enerji-sapması)
- [CO2 ve karbon göstergeleri](#co2-ve-karbon-göstergeleri)
- [Duyarlılık](#duyarlılık)

## Temel oranlar

`analiz/oranlar.py`. Oranlar her zaman kg toplamlarından hesaplanır, vardiya oranlarının ortalaması alınmaz.

$$\text{randıman} = \frac{\text{sağlam ürün}}{\text{kütük}} = \frac{\text{kütük} - \text{yapısal fire} - \text{kusurlu fire}}{\text{kütük}}$$

$$\text{yapısal fire oranı} = \frac{\text{yapısal fire}}{\text{kütük}}, \qquad \text{kusur fire oranı} = \frac{\text{kusurlu fire}}{\text{pres çıkışı}}$$

Kusur fire oranının paydası pres çıkışıdır, çünkü kusur pres çıkışından sonra oluşur. **Bir sebebin oranında payda, o sebebin aşamasına giren kg'dır** (`asamaya_giren_kg_hesapla`). Örneğin eloksal sebeplerinin paydası yalnızca eloksal rotasının pres çıkışıdır. Toplam pres çıkışı kullanılsaydı, eloksal rotasının az olduğu vardiyada eloksal kusurları düşük görünürdü.

Dönem değerleri: randıman %80,7, yapısal fire oranı %15,1, kusur fire oranı %4,95.

## Laney p′ kontrol grafiği

`analiz/kontrol_grafigi.py`. Her vardiya bir alt gruptur; $x_i$ kusurlu kg, $n_i$ payda kg.

$$p_i = \frac{x_i}{n_i}, \qquad \bar p = \frac{\sum x_i}{\sum n_i}, \qquad \sigma_{p_i} = \sqrt{\frac{\bar p (1 - \bar p)}{n_i}}$$

Düz p grafiğinde sınırlar $\bar p \pm 3\sigma_{p_i}$'dir. Laney p′, vardiyalar arası doğal dalgalanmayı ayrıca ölçer:

$$z_i = \frac{p_i - \bar p}{\sigma_{p_i}}, \qquad \sigma_z = \frac{\overline{MR}}{1{,}128}, \quad MR_i = |z_i - z_{i-1}|$$

$$\text{sınırlar} = \bar p \pm 3\,\sigma_{p_i}\,\sigma_z \qquad (\text{alt sınır en az } 0)$$

**Neden Laney p′:** bir vardiyada binlerce kg ürün geçer. $n_i$ çok büyük olduğu için $\sigma_{p_i}$ çok küçülür ve düz p grafiğinin sınırları gerçekçi olmayacak kadar daralır. Vardiyalar arasındaki olağan farklar (ürün karması, ekip, kalıp) bile alarm olur. $\sigma_z$ bu fazla yayılımı ölçer:
- $\sigma_z \approx 1$ ise süreç binom varsayımına uyar ve Laney p′ düz p ile aynı sonucu verir;
- $\sigma_z > 1$ ise sınırlar o oranda genişler.

| Veri | Düz p | Laney p′ |
|---|--:|--:|
| v1 (rotasız), bütün dönem tek grafik | 54/258 | 0/258 |
| v2 (rotalı), bütün dönem tek grafik | 137/258 | – |
| v2 (rotalı), yalnızca geçmişle | 121/239 | 4/239 |

Ayrıntılar:
- v1 sayıları v1 zamanında v1 koduyla hesaplandı ve `v1.0` etiketiyle yeniden üretilebilir.
- "Yalnızca geçmişle" raporun kuralıdır: her vardiyanın sınırları yalnızca o vardiya ve öncesiyle hesaplanır, çünkü rapor anında gelecek bilinmez. En az 20 nokta gerekir, bu yüzden değerlendirilen vardiya sayısı 239'dur.

**Kurallar:**
- **Üst sınır aşımı alarmdır** (kırmızı).
- **Alt sınırın altı "bilgi"dir** (gri). Neden tahmin edilmez: gerçek iyileşme de olabilir, eksik kayıt da.
- **Fazla fire** merkez çizgiye göre hesaplanır: $x_i - \bar p \, n_i$. Üst sınıra göre hesaplanırsa fazla olduğundan küçük görünür.
- **Sebep grafikleri:** her sebep kendi grafiğine sahiptir. Aşamanın çalışmadığı vardiya o grafiğe girmez (0 sayılmaz). 20 nokta eşiği her sebebe ayrı uygulanır.

**Toplam grafik rota karmasına duyarlıdır.** Rotaların kusur oranları farklıdır; dönemde gerçekleşen değerler Polisaj %2,7, Eloksal %4,7, Toz boya %5,2, Ahşap desen %6,4. Bu yüzden yalnızca tek rotanın çalıştığı bir vardiya, süreçte bir sorun olmadan sınır dışına çıkabilir. v2 verisindeki 4 toplam alarmın 4'ü de tek rotalı vardiyalardadır. Karmaya göre düzeltilmiş toplam grafik v3'te planlanıyor ([YOL_HARITASI.md](../YOL_HARITASI.md)). Sebep grafikleri bundan etkilenmez, çünkü paydaları zaten aşamaya giren kg'dır.

**Mart kabarcık artışı:** toz boya – kabarcık grafiği, Mart'ta toz boyanın çalıştığı 42 vardiyanın 23'ünde üst sınır aşımı verdi; diğer aylarda hiç vermedi. İlk alarm 2 Mart gündüz. Aynı artış toplam fire oranında görünmez, çünkü kabarcık toplam kusurun küçük bir parçasıdır.

## Kütle akışı ve kümülatif enerji

`analiz/kutle_akisi.py`, `analiz/enerji_emisyon.py`.

Bir aşamada ayrılan fire, Pres'ten o aşamaya kadar, o aşama dahil, harcanan bütün enerjiyi ve malzemeyi boşa götürür. $r$ rotasında $k$. aşamada ayrılan fire için:

$$\text{boşa giden kWh} = \text{kg} \times \sum_{j \le k} e_j, \qquad \text{boşa giden malzeme TL} = \text{kg} \times \sum_{j \le k} m_j$$

- $e_j$: aşamaya giren kg başına tüketim. Elektrik ve doğalgaz ayrı tutulur.
- $m_j$: boya, kimyasal ve ambalaj maliyeti.
- **Yapısal fire** Pres'te ayrılır, yalnızca Pres'in enerjisini taşır.
- **Eksik parametre:** tüketim parametresi olmayan aşamada tüketim 0 sayılır. Zorunlu bir parametre (fiyat, emisyon faktörü) yoksa hesap hata verir; sessizce 0 sayılmaz.

Testler bütün dönemde iki dengeyi kontrol eder:
- **kütle:** kütük = sağlam + yapısal + kusurlu;
- **enerji:** tüketilen = boşa giden + sağlam üründe kalan.

## Kaybın bedeli

`analiz/maliyet.py`. Fiyatlar vardiyanın tarihinde geçerli parametrelerden alınır. Firenin TL bedeli iki ayrı göstergedir ve **birbiriyle toplanmaz**.

**Değişken kayıp:** fire yüzünden fiilen harcanan para.

$$\text{değişken kayıp} = \underbrace{\text{kg} \times (\text{kütük fiyatı} - \text{hurda değeri})}_{\text{net malzeme}} + \text{boşa giden kWh}_\text{elk} \times f_\text{elk} + \text{boşa giden kWh}_\text{gaz} \times f_\text{gaz} + \text{boşa giden malzeme TL}$$

Fire hurda olarak satılır, bu yüzden kayıp kütük fiyatının tamamı değil, hurdayla arasındaki farktır. Firenin geri ergitme enerjisi ve ergitme kaybı TL'ye eklenmez, çünkü ikisi de hurda fiyatının içindedir. Bunlar enerji ve CO2 göstergelerinde "tedarik zincirinde" etiketiyle görünür.

**Kapasite kaybı (fırsat maliyeti):**

$$\text{kapasite kaybı} = \text{sabit maliyet} \times \frac{\text{fire kg}}{\text{kütük kg}} = \text{sabit maliyet} \times (1 - \text{randıman})$$

Bu bir teorik üst sınırdır: yapısal firenin, prosesin doğası gereği kaçınılmaz kısmı da dahildir. Boşalan kapasite ancak satılabilir ürüne dönüşürse (talep varsa) kazanca dönüşür. Değişken kayıpla toplanırsa aynı fire iki kez sayılmış olur.

**Dönem sonuçları:**
- Değişken kayıp: 30.854.863 TL.
- Kalemlere göre: yapısal fire %73,1, toz boya %12,5, pres %3,3, eloksal %3,1, kesme %2,1; diğerleri %1,3 ve altı.
- Kapasite kaybı: 14.901.032 TL; %78,1'i yapısal fireden.
- Kg başına en pahalı fire Ahşap desen: 61,50 TL/kg, yapısal firenin (26,60 TL/kg) iki katından fazla. En uzun rotada Paketleme'den hemen önce ayrıldığı için Pres'ten itibaren yedi aşamanın enerjisini ve malzemesini taşır.

**Raporda kutular hacimden bağımsız karşılaştırılır.** Kutudaki büyük sayı vardiyanın toplamıdır. Ok ise kütük kg başına değeri önceki 30 vardiyanın ortalamasıyla karşılaştırır. Böylece yalnızca daha çok üretilen bir vardiya "daha kötü" görünmez.

**Fazla firenin bedeli:** alarm tablosunda fazla kg × aşamanın kg başına değişken kaybı.

## Enerji sapması

`analiz/bedel_verisi.py` (`enerji_sapmasi`). Boşa giden enerjinin TL'sindeki değişim, esnek bütçe mantığıyla fiyat ve miktar etkisine ayrılır:

$$\text{fiyat sapması} = (f - f_\text{std}) \times \text{kWh}, \qquad \text{miktar sapması} = (\text{kWh} - \text{kWh}_\text{std}) \times f_\text{std}$$

- $f_\text{std}$: yıllık standart fiyat, yani 1 Ocak'ta geçerli fiyat.
- $\text{kWh}_\text{std}$: önceki 30 vardiyada kütük kg başına boşa giden kWh × bu vardiyanın kütüğü. Hacim farkı sapmaya girmez.

4 Nisan zammından önce fiyat sapması 0 TL'dir, beklendiği gibi. Zamdan sonra fiyat sapması +87.226 TL, miktar sapması −1.160 TL'dir. Yani boşa giden enerjinin kütük kg başına TL'si 0,336'dan 0,362'ye çıktı, ama bu artış daha fazla enerji boşa gittiği için değil, fiyat yükseldiği için oldu.

## CO2 ve karbon göstergeleri

**Tesis içinde boşa giden CO2:**

$$\text{CO}_2 = \text{boşa giden kWh}_\text{elk} \times 0{,}478 + \text{boşa giden kWh}_\text{gaz} \times 0{,}202$$

Elektrik faktörü tüketim noktası faktörüdür (ETKB 2022). Doğalgaz faktörü IPCC 2006'dan alınmıştır.

**Tedarik zincirinde (ayrı gösterilir, tesis içiyle toplanmaz):**
- **Geri ergitme:** fire kg × ergitme doğalgazı × doğalgaz faktörü.
- **Metal kaybı:** fire kg × ergitme kaybı oranı × kütüğün gömülü emisyonu. Geri ergitmede cürufa giden metal yeniden üretilmek zorundadır.

**Sağlam ürünün iki karbon göstergesi**, ikisi de brüt yöntemle hesaplanır: tüketilen kütüğün tamamı sayılır, payda satılabilir üründür, hurda için düşüş yapılmaz.

$$\text{ürün karbon ayak izi} = \frac{\text{kütük} \times 14{,}8 + \text{tesis elektriği} \times 0{,}478 + \text{doğalgaz} \times 0{,}202}{\text{sağlam ürün}}$$

$$\text{CBAM gömülü emisyon tahmini} = \frac{\text{kütük} \times 1{,}700 + \text{doğalgaz} \times 0{,}202}{\text{sağlam ürün}}$$

- **Ürün karbon ayak izi (beşikten kapıya):** 14,8, birincil alüminyumun izabe elektriği dahil ayak izidir (IAI).
- **CBAM gömülü emisyon tahmini:** metallerde dolaylı (elektrik) emisyon CBAM'e girmediği için elektrik yoktur. Kütük değeri de Türkiye için AB varsayılan değeridir (1,700, KN 7601). "Tahmin" denmesinin nedeni, doğrulanmış bir CBAM beyanı olmamasıdır.

Dönem ortalaması (sağlam ürünle ağırlıklı): ürün karbon ayak izi 18,76, CBAM tahmini 2,22 kg CO2-eşd./kg.

**Dönem CO2'si:**
- Tesis içi: 224,7 t; yapısal fire payı %69,0.
- Tedarik zinciri: geri ergitme 201,5 t, metal kaybı 321,0 t.

## Duyarlılık

Sonuçların en çok dayandığı iki varsayım:

- **Kütük fiyatı – hurda değeri farkı** (155 − 130 = 25 TL/kg, ikisi de varsayım). Değişken kaybın %87,9'u net malzemedir.
  - Fark her 1 TL/kg değiştiğinde dönem kaybı 1.084.403 TL değişir.
  - Hurda değeri kütüğün %80'i olsaydı (fark 31 TL/kg), değişken kayıp %21,1 artardı.
- **Ergitme kaybı oranı** (%2,0, varsayım). Tedarik zincirindeki metal kaybı CO2'si (321,0 t) bu orana doğrusal bağlıdır: oran yarıya inerse bu kalem de yarıya iner.

Bütün parametreler ve kaynakları: [parametreler.md](parametreler.md).
