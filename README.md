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
