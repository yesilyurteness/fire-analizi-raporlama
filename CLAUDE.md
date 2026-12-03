# CLAUDE.md

Bu dosya, bu repoda çalışırken Claude Code'un uyması gereken bağlamı ve kuralları içerir.

## Proje

Alüminyum ekstrüzyon tesisi için otomatik fire analizi ve vardiya raporlama sistemi. Her vardiya sonunda üretim ve fire kayıtları veritabanından okunur, randıman ve fire analizi yapılır, p-kontrol grafiğiyle normal dışı vardiyalar işaretlenir, tek sayfalık PDF rapor üretilip yöneticiye e-postayla gönderilir. Veri seti sentetiktir ve bir ERP/MES sistemini simüle eder.

Ayrıntılı teknoloji kararları: https://claude.ai/artifact/Jkm3DnkwtCHgd3DKYx7smo

## Çalışma kuralları (önemli)

1. **Commit ve push yapma.** Tüm commit'leri kullanıcı kendisi atar. Commit mesajı önerebilirsin, ama `git commit` ve `git push` çalıştırma. Commit'lere ya da PR'lara Co-Authored-By veya başka bir atıf satırı ekleme.
2. **Önce açıkla, onay al, sonra yap.** Her adımda ne yapacağını ve neden yapacağını kısaca açıkla, kullanıcının onayını bekle. Kullanıcı kodun her satırını anlamak ve mülakatta anlatabilmek istiyor: küçük adımlarla ilerle, büyük dosyaları tek seferde yazma.
3. **Dil:** Kullanıcıyla Türkçe konuş. Projede İngilizce isim kullanılmaz: tablo, kolon, değişken, fonksiyon, sınıf, dosya ve klasör adları Türkçe yazılır, ancak Türkçe karakter içermez (ç→c, ğ→g, ı→i, ö→o, ş→s, ü→u; örneğin "kalip_degisim_suresi"). İsimlerde snake_case kullanılır. Kod içi yorumlar, docstring'ler ve kullanıcıya görünen metinler (rapor, e-posta, log mesajları) normal Türkçe karakterlerle yazılır. Python ve SQL anahtar kelimeleri ile kütüphane fonksiyonları (select, def, pandas.read_sql vb.) değiştirilemeyeceği için olduğu gibi kalır.
4. **Şifreler:** `.env` dosyasını okuma, yazma, içeriğini gösterme. Şifre gereken yerlerde `.env.example` ve ortam değişkenleri kullanılır.
5. **README dili:** README'de staj, firma ya da "veri verilmedi" gibi kişisel hikâyeler geçmez. Veri seti yalnızca "sentetik veri seti" olarak tanıtılır. README'yi kullanıcı onayı olmadan değiştirme.
6. **Doğrulama:** Bir hesap yazdığında birim testini de yaz ve çalıştır. "Çalışıyor" demeden önce testin geçtiğini göster.
7. **Basit tut.** Amaç basit düzeyde çalışan bir sistem. Kullanıcı istemedikçe yeni tablo, kolon, kısıt ya da özellik önerme.

## Mimari

```
PostgreSQL (simüle ERP) → n8n (vardiya sonu tetikleyici) → FastAPI analiz servisi
  → SQLAlchemy ile veri okuma → pandas ile fire/randıman analizi → p-kontrol grafiği
  → Plotly + Jinja2 + WeasyPrint ile PDF rapor → n8n → e-posta (SMTP)
```

- n8n analiz servisini **HTTP Request** düğümüyle çağırır (`/vardiya-raporu`). Execute Command kullanılmaz.
- Tüm servisler Docker Compose ile çalışır: `postgres`, `n8n`, `analiz`. Konteynerler arasında adres olarak servis adları kullanılır (`postgres:5432`, `analiz:8000`), `localhost` değil.
- PostgreSQL bilgisayarda **5433** portuna bağlıdır (yerel bir PostgreSQL 5432'yi kullanıyor olabilir).
- Veri okuma ayrı bir modülde durur; gerçek ERP'ye geçişte yalnızca o modül değişir.

## Geliştirme sırası

1. **Veritabanı:** PostgreSQL Docker'da; şema (`veritabani/01_sema.sql`) ve referans veriler. ← **şu an buradayız**
2. Sentetik veri üreteci (Python) ve veritabanına yükleme
3. Python analiz modülü + pytest testleri + PDF rapor
4. FastAPI uç noktası (yerelde test)
5. Docker Compose'a `analiz` ve `n8n` servislerinin eklenmesi
6. n8n akışı ve e-posta teslimi

## Veritabanı şeması

Rapor tesis vardiyası başına üretilir (günde 2: gündüz ve gece). Bir vardiyada birden fazla pres çalışabilir.

### Dosyalar

- `veritabani/01_sema.sql`: tablolar ve kısıtlar
- `veritabani/02_referans_veriler.sql`: kusur sebepleri

Bu klasör `docker-compose.yml` içinde konteynerin `/docker-entrypoint-initdb.d` klasörüne bağlanır. PostgreSQL bu dosyaları **yalnızca veritabanı ilk kez oluşturulurken** (volume boşken) ada göre sırayla çalıştırır. Şema değiştiğinde veritabanını sıfırlamak için `docker compose down -v` gerekir; bu komut tüm veriyi siler, çalıştırmadan önce kullanıcıya sor.

### Tablolar

| Tablo | Kolonlar |
|---|---|
| `vardiyalar` | `vardiya_kodu` (PK, örnek `20260601-gunduz`), `tarih`, `vardiya_tipi` (gunduz/gece), `ekip` (A/B/C) |
| `pres_calismalari` | `id` (PK), `vardiya_kodu` (FK), `pres` (P1/P2/P3), `urun_ailesi`, `kutuk_giris_kg`, `pres_cikis_kg`, `yapisal_fire_kg` |
| `kusur_sebepleri` | `sebep_id` (PK), `asama`, `sebep_adi` |
| `fire_kayitlari` | `id` (PK), `vardiya_kodu` (FK), `sebep_id` (FK), `kusurlu_kg` |
| `vardiya_raporlari` | `id` (PK), `vardiya_kodu` (FK), `olusturma_zamani`, `durum`, `pdf_yolu` |

### Kısıtlar

- Tüm kg değerleri 0 veya daha büyük.
- `kutuk_giris_kg = pres_cikis_kg + yapisal_fire_kg`

### Varsayım

- Her kusur, profilin üretildiği vardiyaya kaydedilir.

### Rapor sırası

Servis her çağrıda `vardiya_raporlari` tablosunda başarılı kaydı olmayan en eski vardiyayı işler. Böylece aynı vardiya iki kez raporlanmaz.

## Sentetik veri parametreleri

Süreç yapısı:
- 3 pres; normalde 2'si aktif, Nisan-Haziran yoğun döneminde günlerin bir kısmında 3'ü
- Pres hattı 2 × 12 saat (08-20, 20-08), 3 ekip haftalık gece rotasyonu; molalar 60 dk/vardiya
- Yüzey işlem tek vardiya (08-18); kayıtları gündüz vardiyasına bağlanır
- Haftada 5 gün, 6 ay (Ocak-Haziran)
- Rotalar: toz boya %50, toz boya + ahşap %10, eloksal %20, polisaj %5, ham %15

Dağılımlar:
- Kalıp değişim sayısı: Poisson, ortalama 4/vardiya
- Kalıp değişim süresi: lognormal, medyan 30 dk
- Arıza: vardiya başına olasılık %15, süre üstel (ortalama 45 dk); arızaların %10'u dış servis (ortalama 240 dk)
- Malzeme bekleme: gamma(2, 5)
- Performans oranı: üniform %80-95
- Yapısal fire: kütüğün %12-18'i (üniform)
- Toz boya kusur sebepleri: portakallanma, kabarcık, çapak, iğne deliği, çizik, renk tonu farkı, akma, yağ izi, yapışma testi başarısız, kalınlık 60-120 µm dışı

Kasıtlı örüntüler (analizde bulunmalı, README'de açıkça belirtilecek):
- C ekibi gece vardiyasında arıza olasılığı 2 kat
- Mart ayında toz boyada kabarcık oranı 2,5 kat

Kaynaklar:
- Oberhausen, Zhu & Cooper (2022), Resources, Conservation & Recycling 179: baskı sonu kütüğün %5-15'i, kütükten profile verim %76-82 — https://par.nsf.gov/servlets/purl/10346838
- Kalıp değişimi manuel sistemlerde 30-60 dk — https://mkaluprofile.com/aluminum-extrusion-machine/
- 6063 yaşlandırma — https://aluminium-guide.com/6063-aluminum-tempers/
- Boya red oranları — https://www.pcimag.com/articles/93797-when-good-parts-coat-bad-stripping-reject-components-to-salvage-profits
