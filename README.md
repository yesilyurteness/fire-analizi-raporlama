# Alüminyum Ekstrüzyon Hattı için Otomatik Fire Analizi ve Vardiya Raporlama Sistemi

> **Durum:** Geliştiriliyor

## Proje nedir?

Alüminyum profil üretiminde kütüğün önemli bir kısmı satılabilir ürüne dönüşmeden kaybolur. Bu kaybın bir bölümü sürecin doğası gereğidir (baskı sonu, baş ve son kesimler), bir bölümü ise önlenebilir kalite hatalarından kaynaklanır (çizik, boyut dışı, boya kabarcığı, renk farkı vb.). İki kaybı birbirinden ayırmadan ve düzenli olarak izlemeden, hangi iyileştirmenin öncelikli olduğunu bilmek mümkün değildir.

Bu proje, bir alüminyum ekstrüzyon tesisinin üretim verilerini her vardiya sonunda otomatik olarak işleyen bir raporlama sistemidir. Sistem:

- Vardiya kapandığında üretim ve fire kayıtlarını veritabanından okur,
- Kütükten paketlenmiş ürüne kadar randımanı hesaplar, yapısal fireyi kusur firesinden ayırır,
- Fire sebeplerini ve aşamaları kayıp büyüklüğüne göre sıralar,
- İstatistiksel süreç kontrolü ile normal dışı vardiyaları tespit edip işaretler,
- Sonuçları grafikli, tek sayfalık bir rapora dönüştürür ve yöneticiye otomatik olarak gönderir.

Proje, pres, kesme, yaşlandırma fırını ve toz boya / eloksal / polisaj rotalarından oluşan tipik bir ekstrüzyon tesisini modelleyen **sentetik bir veri seti** üzerinde çalışır. Veri seti, üretim kayıtlarını bir ERP/MES sisteminin tutacağı yapıda simüle eder.

## Sistem akışı

```mermaid
flowchart TD
    A[("PostgreSQL<br/>Simüle ERP / MES")]
    B["n8n<br/>Vardiya sonu tetikleyici"]
    C["FastAPI<br/>Analiz servisi"]
    D["Veri okuma<br/>SQLAlchemy"]
    E["Fire ve randıman analizi<br/>pandas"]
    F["İstatistiksel süreç kontrolü<br/>p-kontrol grafiği"]
    G["Rapor üretimi<br/>Plotly + HTML → PDF"]
    H["n8n<br/>Rapor teslimi"]
    I["Yönetici<br/>E-posta"]

    B -->|HTTP isteği| C
    C --> D
    A -->|Vardiya ve fire kayıtları| D
    D --> E
    E --> F
    F --> G
    G -->|PDF + özet| H
    H --> I
    G -.->|Rapor kaydı| A
```

1. **Veri kaynağı:** Vardiya, pres çalışması ve fire kayıtları, bir ERP/MES sistemini simüle eden PostgreSQL veritabanında tutulur.
2. **Tetikleme:** Her vardiya bitiminde n8n iş akışı, analiz servisine bir HTTP isteği gönderir.
3. **Veri okuma:** Analiz servisi, henüz raporlanmamış vardiyanın kayıtlarını veritabanından okur.
4. **Analiz:** Yapısal fire, aşama bazlı kusur firesi, randıman ve fire sebebi sıralaması hesaplanır.
5. **İstatistiksel kontrol:** Vardiyanın fire oranı p-kontrol grafiğinin sınırlarıyla karşılaştırılır; sınırı aşan değerler alarm olarak işaretlenir.
6. **Rapor:** Sonuçlar grafikli, tek sayfalık bir PDF rapora dönüştürülür ve vardiyanın raporlandığı veritabanına kaydedilir.
7. **Teslim:** n8n, PDF raporu kısa bir özet metniyle birlikte yöneticiye e-posta ile gönderir. Herhangi bir adımda hata oluşursa bildirim e-postası gönderilir.

## Veri üretimi

Sistem, bir ERP/MES sisteminin tutacağı yapıda kayıtlar içeren **sentetik bir veri seti** üzerinde çalışır. Veri seti Python ile üretilir ve sabit bir seed kullanıldığı için her çalıştırmada birebir aynı oluşur.

### Dönem ve vardiya yapısı

- **Dönem:** Ocak-Haziran 2026, yalnızca hafta içi günler.
- **Vardiyalar:** Her gün iki vardiya vardır: gündüz (08-20) ve gece (20-08).
- **Ekipler:** Üç ekip (A, B, C) haftalık rotasyonla çalışır. Her hafta bir ekip gündüzde, bir ekip gecede çalışır, üçüncü ekip izindedir.
- **Presler:** Her vardiyada iki pres (P1, P2) çalışır. Nisan-Haziran yoğun döneminde vardiyaların yarısında üçüncü pres (P3) de devreye girer.

### Pres çıkışı ve kütük girişi

Her pres çalışmasına üç ürün ailesinden biri eşit olasılıkla atanır. Her ailenin bir ideal hızı vardır: Kapı-pencere 1100, Cephe 1300, Küpeşte/hareketli cam 900 kg/saat.

    pres_cikis_kg  = ideal_hiz × 11 saat × kullanim_orani
    kutuk_giris_kg = pres_cikis_kg / (1 − yapisal_fire_orani)
    yapisal_fire_kg = kutuk_giris_kg − pres_cikis_kg

- **11 saat:** 12 saatlik vardiyadan bir saatlik mola düşüldükten sonra kalan süre.
- **Kullanım oranı (%55-80):** Kalıp değişimi, arıza ve yavaş çalışma gibi kayıpları tek bir oranda toplar.
- **Yapısal fire oranı (%12-18):** Baskı sonu, baş ve son kesimler gibi sürecin doğası gereği oluşan kayıp.

### Fire kayıtları

Her vardiyada 23 kusur sebebinin her biri için bir fire kaydı üretilir:

    kusurlu_kg = vardiyanın toplam pres çıkışı × sebep oranı × rastgele çarpan (0,5-1,5)

Her aşamanın pres çıkışına göre bir fire oranı vardır. Bu oran, o aşamadaki sebepler arasında eşit paylaştırılır.

| Aşama | Oran |
|---|---|
| Pres | %0,8 |
| Kesme | %0,5 |
| Termik fırın | %0,3 |
| Kimyasal ön işlem | %0,2 |
| Toz boya | %2,0 |
| Kürleme | %0,2 |
| Ahşap desen | %0,1 |
| Eloksal | %0,6 |
| Polisaj | %0,1 |
| Paketleme | %0,2 |
| **Toplam** | **%5,0** |

### Dağılım

Tüm rastgele değerler, belirli aralıklarda üniform dağılımdan çekilir. Aralıklar aşağıdaki sektör kaynaklarıyla tutarlı olacak şekilde seçilmiştir. Örneğin yapısal fire ve kusur firesi birlikte, kaynaklardaki %76-82'lik kütükten profile verim aralığına yakın bir verim verir.

### Kasıtlı örüntü

Veri setine bilerek bir örüntü eklenmiştir: **Mart ayında toz boyadaki kabarcık oranı normalin 2,5 katıdır.** Amaç, analiz yönteminin önceden bilinen bir sapmayı yakalayıp yakalamadığını test etmektir. Rapor bu artışı göstermiyorsa yöntemde bir sorun vardır.

### Kaynaklar

- Oberhausen, Zhu & Cooper (2022), *Resources, Conservation & Recycling* 179: baskı sonu fire kütüğün %5-15'i, kütükten profile verim %76-82. https://par.nsf.gov/servlets/purl/10346838
- Kalıp değişimi manuel sistemlerde 30-60 dk. https://mkaluprofile.com/aluminum-extrusion-machine/
- Toz boyada red oranları. https://www.pcimag.com/articles/93797-when-good-parts-coat-bad-stripping-reject-components-to-salvage-profits

## Kullanılan teknolojiler

| Katman | Teknoloji | Neden |
|---|---|---|
| Veri üretimi | Python (NumPy, pandas) | Kalıp değişim sayısı, arıza süresi, fire oranı gibi değişkenler süreçlerine uygun olasılık dağılımlarından üretilir; sabit bir seed ile veri seti her seferinde birebir tekrar oluşturulabilir. |
| Veritabanı | PostgreSQL | Ücretsiz, açık kaynak ve kapasite sınırı olmayan, üretim ortamlarında yaygın kullanılan ilişkisel veritabanı. Referans tablolar ve yabancı anahtarlar ile veri bütünlüğü sağlanır. |
| Veri okuma | SQLAlchemy | Veritabanı erişimini tek bir katmanda toplar; PostgreSQL, Microsoft SQL Server ve Oracle'ı aynı arayüzle destekler. |
| Servis | FastAPI | Analiz servisini bağımsız, test edilebilir bir HTTP servisi olarak sunar; hata durumunda anlamlı yanıt döndürerek iş akışının hatayı yakalamasını sağlar. |
| Analiz | pandas, NumPy, SciPy | Randıman zinciri, fire dağılımı ve kontrol sınırları adım adım ve birim testleriyle doğrulanabilir şekilde hesaplanır. |
| Raporlama | Plotly, Jinja2, WeasyPrint | Grafikler ve HTML şablonundan her cihazda açılabilen tek sayfalık PDF rapor üretilir. |
| Orkestrasyon | n8n | Vardiya sonu tetikleme, servis çağrısı, hata bildirimi ve rapor teslimini görsel bir iş akışında yönetir. |
| Teslim | E-posta (SMTP) | Her kurumda bulunan, resmi ve kayıt altında tutulan iletişim kanalı; rapor PDF eki olarak doğrudan yöneticinin gelen kutusuna ulaşır. |
| Çalıştırma ortamı | Docker Compose | Veritabanı, n8n ve analiz servisi tek komutla, her bilgisayarda aynı şekilde çalışır. |
| Test ve sürüm kontrolü | pytest, Git | Hesaplamaların doğruluğu birim testleriyle güvence altına alınır. |

### Gerçek üretim ortamına entegrasyon

Sistem, sentetik veri yerine gerçek bir üretim ortamında çalışacak şekilde tasarlanmıştır:

- **Veri kaynağı değiştirilebilir.** Veri okuma işlemleri ayrı bir katmanda toplandığı için gerçek bir ERP veya MES sistemine (SQL Server, Oracle ya da API üzerinden SAP gibi) geçişte yalnızca bu katman ve bağlantı ayarları uyarlanır; analiz ve raporlama kodu değişmez.
- **Kurum sunucusunda çalışabilir.** Tüm servisler Docker konteynerleri olarak paketlendiği için tesis içindeki bir sunucuya ya da bulut ortamına aynı yapılandırmayla kurulabilir.
- **Teslim kanalı esnektir.** Rapor teslimi n8n iş akışında tek bir adımdır; alıcı listesi kolayca değiştirilebilir, gerekirse Microsoft Teams gibi kurumsal mesajlaşma araçlarına uyarlanabilir.
- **Lisans maliyeti yoktur.** Kullanılan teknolojilerin tamamı kurum içi kullanımda kendi sunucunuzda ücretsiz çalıştırılabilir.
