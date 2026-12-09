# Alüminyum Ekstrüzyon için Otomatik Fire Analizi ve Vardiya Raporu

[![Testler](https://github.com/yesilyurteness/fire-analizi-raporlama/actions/workflows/testler.yml/badge.svg)](https://github.com/yesilyurteness/fire-analizi-raporlama/actions/workflows/testler.yml)

Alüminyum ekstrüzyon tesisinde her vardiya sonunda üretim ve fire kayıtlarını okuyan, fireyi ve bedelini hesaplayan, normal dışı vardiyaları istatistiksel kontrol grafiğiyle işaretleyen ve yöneticiye rapor gönderen bir sistem. Proje, bir ERP/MES sistemini simüle eden **sentetik bir veri seti** üzerinde çalışır: 1 Ocak – 30 Haziran 2026, 258 vardiya, 591 pres çalışması, 4.617 fire kaydı.

Rapor şu sorulara cevap verir:
- **Ne oldu?** Randıman, fire oranları, kontrol dışı sebepler.
- **Bedeli ne?** TL, boşa giden enerji, CO2.
- **Nereye bakmalı?** Yönetici değerlendirmesi.

İki çıktı:
- **Otomatik vardiya raporu:** her vardiya sonunda 4 sayfalık PDF ve e-posta.
- **Senaryo analizi sayfası:** "bu fire azalırsa yılda ne kazanırız?" sorusunu yanıtlayan etkileşimli sayfa; rapordaki alarmdan tek tıkla açılır.

Ayrıntılı belgeler: [yöntem ve formüller](docs/yontem.md) · [veri ve veritabanı](docs/veri_ve_veritabani.md) · [parametreler ve kaynaklar](docs/parametreler.md) · [senaryo API'si](docs/senaryo_api.md) · [rapor tasarımı](docs/rapor_tasarimi.md) · [kurulum](docs/kurulum.md)

## Örnek çıktılar

### Vardiya raporu

Örnek: 11 Mart 2026 gündüz vardiyası, Mart'taki kabarcık artışının ortasında.

<p align="center"><img src="docs/gorseller/rapor_sayfa_1.png" width="620" alt="Vardiya raporunun 1. sayfası"></p>

<table>
<tr>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_1.png"><img src="docs/gorseller/rapor_sayfa_1.png" alt="1. sayfa"></a></td>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_2.png"><img src="docs/gorseller/rapor_sayfa_2.png" alt="2. sayfa"></a></td>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_3.png"><img src="docs/gorseller/rapor_sayfa_3.png" alt="3. sayfa"></a></td>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_4.png"><img src="docs/gorseller/rapor_sayfa_4.png" alt="4. sayfa"></a></td>
</tr>
<tr>
<td valign="top"><b>1. Vardiya özeti</b><br>Durum, kutular, alarmlar, yönetici değerlendirmesi.</td>
<td valign="top"><b>2. Sapma analizi</b><br>Kontrol grafikleri, enerji sapması.</td>
<td valign="top"><b>3. Maliyet ve yöntem</b><br>Kalemlerin TL bedeli, varsayımlar.</td>
<td valign="top"><b>4. Kaynaklar</b><br>Geçerli parametreler ve kaynakları.</td>
</tr>
</table>

Rapor PDF ekiyle e-postayla gönderilir; e-postada vardiya özeti, yönetici değerlendirmesi ve senaryo sayfasının bağlantısı yer alır.

<p align="center"><img src="docs/gorseller/ekran/eposta.png" width="620" alt="Örnek e-posta"></p>

### Senaryo analizi sayfası

<p align="center"><img src="docs/gorseller/ekran/senaryo_sayfasi.png" width="720" alt="Senaryo analizi sayfası"></p>

Taban dönem seçilir, bir ya da birden çok fire kalemi için azalma oranı girilir. Sayfa yıllık TL tasarrufunu, azalan kütük, enerji ve CO2'yi ve 1 yılda geri dönecek azami yatırımı gösterir.
Rapordaki bağlantı, üst sınırı aşan bir sebep varsa sayfayı o sebep seçili açar.
Hesap yalnızca `POST /senaryo`'da yapılır; sayfa sonucu gösterir.

Bütün uç noktalar FastAPI'nin `/docs` sayfasında denenebilir:

<p align="center"><img src="docs/gorseller/ekran/api_docs.png" width="480" alt="FastAPI /docs sayfası"></p>

## Bulgular

Sayılar dönemin tamamından hesaplanmıştır; değerleri ve kaynak fonksiyonları [docs/uretilen/sayilar.json](docs/uretilen/sayilar.json) dosyasındadır.

- **Paranın çoğu kontrol grafiklerinin izlemediği yerde.** Dönem değişken kaybının (30.854.863 TL) %73,1'i yapısal fireden geliyor; kontrol grafikleri ise yalnızca kusurlu fireyi izliyor.
- **Laney p′ yanlış alarmları eledi.** Toplam kusur oranı grafiğinde düz p 239 vardiyanın 121'inde sınır dışı nokta verdi, Laney p′ 4'ünde (ilk 19 vardiyada sınır için gereken 20 vardiyalık geçmiş yok).
- **Mart kabarcık artışı sebep grafiğinde yakalandı.** Toz boya – kabarcık grafiği Mart'ta toz boyanın çalıştığı 42 vardiyanın 23'ünde üst sınır aşımı verdi, diğer aylarda hiç vermedi; ilk alarm 2 Mart gündüz. Aynı artış toplam kusur oranında görünmüyor.
- **Zam sonrası artışın kaynağı fiyat.** 4 Nisan'dan sonraki vardiyalarda boşa giden enerjinin kütük kg başına TL'si 0,336'dan 0,362'ye çıktı. Bu vardiyaların toplamında fiyat sapması +87.226 TL, miktar sapması −1.160 TL: daha fazla enerji boşa gitmedi, aynı enerji daha pahalıya mal oldu.
- **Alarm veren sebep küçük, alarm vermeyen yapısal fire büyük.** Son 120 vardiyalık tabanda (8 Nisan – 30 Haziran) kabarcık %50 azalırsa yılda 406.270 TL kazanılır (değişken kaybın %0,6'sı); yapısal fire %10 azalırsa 4.927.926 TL (%7,4).

## Mimari

```mermaid
flowchart LR
    DB[("PostgreSQL<br/>simüle ERP/MES")]
    M["migrasyon<br/>şema güncelleme"]
    N["n8n<br/>08:00 ve 20:00"]
    subgraph A["analiz servisi (FastAPI)"]
        direction TB
        A1["veri okuma<br/>SQLAlchemy"] --> A2["fire, bedel, CO2<br/>pandas"]
        A2 --> A3["Laney p′<br/>kontrol grafiği"]
        A3 --> A4["grafik: matplotlib<br/>HTML: Jinja2<br/>PDF: WeasyPrint"]
        A4 --> A5["e-posta metni"]
    end
    Y["Yönetici"]

    M -->|SQL migrasyonları| DB
    N -->|"POST /vardiya-raporu"| A
    DB --> A1
    A -->|"JSON: PDF (base64) + e-posta"| N
    A -.->|rapor kaydı| DB
    N -->|SMTP, PDF ekli| Y
    Y -.->|"tarayıcı: /senaryo-analizi"| A
```

- **Analiz Python'da, n8n yalnızca zamanlar ve teslim eder:** iş mantığı test edilebilir bir serviste durur. n8n servisi HTTP ile çağırır, cevaptaki PDF'i ve hazır e-posta metnini gönderir.
- **Veri okuma tek modülde** (`analiz/veri_okuma.py`): gerçek bir ERP'ye geçişte yalnızca bu modül değişir.
- **Hesaplanan değer veritabanına yazılmaz:** randıman, TL ve CO2 her raporda kaynak veriden yeniden hesaplanır. Veritabanına yazılan tek çıktı hangi vardiyanın raporlandığıdır.

## Teknolojiler

- **Python 3.14:** analiz, servis ve veri üreteci
- **PostgreSQL 17:** simüle ERP/MES veritabanı
- **SQLAlchemy + psycopg:** veritabanından okuma (tek modül)
- **pandas, NumPy:** fire, randıman, bedel ve kontrol sınırı hesapları
- **FastAPI + Pydantic, uvicorn:** analiz servisi ve senaryo API'si, şemalı istek ve cevap
- **matplotlib:** kontrol grafikleri (PNG)
- **Jinja2:** rapor, e-posta ve senaryo sayfası şablonları
- **WeasyPrint:** HTML'den PDF
- **JavaScript + SVG:** senaryo sayfası, kütüphanesiz
- **n8n:** vardiya sonu zamanlama ve e-posta teslimi (SMTP)
- **Docker Compose:** `postgres`, `migrasyon`, `analiz`, `n8n` servisleri
- **pytest:** 260 birim ve entegrasyon testi
- **GitHub Actions:** testler ve boş veritabanında migrasyon kontrolü

## Rapor nasıl okunur

Rapor okuma derinliğine göre düzenlenmiştir: 1. sayfa tek başına yeterlidir, 2.–4. sayfalar ayrıntıdır. Durum bandı vardiyanın kontrol grafiklerindeki yerini tek satırda söyler:

| Simge | Seviye | Anlamı |
|:-:|---|---|
| ● | kritik (kırmızı) | Toplam kusur fire oranı üst kontrol sınırının üstünde. |
| ▲ | dikkat (kehribar) | Toplam normal, en az bir sebep üst sınırın üstünde. |
| ▼ | bilgi (gri) | Toplam ya da bir sebep alt sınırın altında: olağan dışı düşük, incelenmeli. Neden tahmin edilmez. |
| ✓ | iyi (yeşil) | Toplam ve bütün sebepler sınırlar içinde. |
| – | bilgi (gri) | Kontrol sınırları için yeterli geçmiş yok (ilk 19 vardiya). |

Renk yalnızca anlam taşır: kırmızı yalnızca "kontrol dışı", gri yardımcı bilgi. Kutulardaki oklar "iyi yön" mantığıyla renklenir (randıman artarsa yeşil, fire artarsa kırmızı) ve değeri **kütük kg başına** önceki 30 vardiyayla karşılaştırır; böylece yalnızca daha çok üretilen bir vardiya "daha kötü" görünmez. Sayfa düzeni ve tasarım ilkeleri: [docs/rapor_tasarimi.md](docs/rapor_tasarimi.md).

## Veri ve rotalar

Sentetik veri seti sabit tohumla üretilir, her çalıştırmada aynıdır. Hafta içi günde iki vardiya çalışılır; her vardiyada iki ya da üç pres çalışır ve her pres çalışmasına, ürün ailesinden bağımsız olarak, bir son işlem rotası atanır. Her kusur kaydı 23 sebepten birine ve o sebebin aşamasına bağlıdır.

Veriye analizin bulması gereken iki gerçek gizlendi:
1. **Mart'ta toz boyada kabarcık oranı 2,5 katı.**
2. **4 Nisan 2026 enerji zammı:** doğalgaza %18,61, elektriğe %5,8. Zam oranı gerçek (EPDK duyurusu), üzerine uygulandığı taban fiyat varsayımdır.

### Rotalar

Dört son işlem rotası Pres → Kesme → Termik fırın başlangıcını paylaşır. Şema `rota_asamalari` tablosundan üretilir; okun üstünde yazan rotalar o geçişi kullananlardır, yazısız oklar bütün rotalar içindir.

<!-- uret:rotalar -->
```mermaid
flowchart LR
    A0["Pres"]
    A1["Kesme"]
    A2["Termik fırın"]
    A3["Kimyasal ön işlem"]
    A4["Polisaj"]
    A5["Eloksal"]
    A6["Toz boya"]
    A7["Paketleme"]
    A8["Kürleme"]
    A9["Ahşap desen"]
    A0 --> A1
    A1 --> A2
    A2 -->|"Ahşap desen, Toz boya"| A3
    A3 -->|"Ahşap desen, Toz boya"| A6
    A6 -->|"Ahşap desen, Toz boya"| A8
    A8 -->|"Ahşap desen"| A9
    A9 -->|"Ahşap desen"| A7
    A2 -->|"Eloksal"| A5
    A5 -->|"Eloksal"| A7
    A2 -->|"Polisaj"| A4
    A4 -->|"Polisaj"| A7
    A8 -->|"Toz boya"| A7
```
<!-- /uret:rotalar -->

Veri üretimi, rota payları, ER şeması, migrasyon sistemi ve örnek sorgular: [docs/veri_ve_veritabani.md](docs/veri_ve_veritabani.md).

## Yöntem

### Neden Laney p′

![Düz p ve Laney p′ grafikleri, aynı veri](docs/gorseller/p_ve_laney_p.png)

Her vardiya kontrol grafiğinde bir alt gruptur ve binlerce kg ürün içerir. Alt grup bu kadar büyük olunca düz p grafiğinin sınırları gerçekçi olmayacak kadar daralır; ürün karması, ekip ya da kalıp gibi olağan vardiya farkları bile alarm olur. Laney p′ vardiyadan vardiyaya doğal dalgalanmayı ölçer ve sınırları o oranda genişletir: aynı veride alarm sayısı 121'den 4'e indi. Sınırlar yalnızca raporlanan vardiya ve öncesiyle hesaplanır, ve 23 sebebin her biri kendi grafiğinde izlenir, çünkü toplam oran küçük bir sebebin artışını gizler. Formüller ve kurallar: [docs/yontem.md](docs/yontem.md#laney-p-kontrol-grafiği).

### Kaybın bedeli

Firenin TL bedeli iki ayrı göstergedir ve toplanmaz. **Değişken kayıp** fiilen harcanan paradır: kütük ile hurda arasındaki fiyat farkı ve firenin oluştuğu aşamaya kadar harcanan enerji ve malzeme. **Kapasite kaybı** bir fırsat maliyeti ve teorik üst sınırdır. Fiyatlar vardiya tarihine göre seçilir; CO2 için ürün karbon ayak izi ve CBAM gömülü emisyon tahmini hesaplanır. Formüller ve duyarlılık: [docs/yontem.md](docs/yontem.md#kaybın-bedeli).

### Senaryo

`POST /senaryo`, "bu fire şu oranda azalırsa?" sorusunu "sağlam ürün sabit" varsayımıyla yıllık TL, kütük, enerji, CO2 ve CBAM etkisine çevirir; yatırım tutarı verilirse geri ödemeyi hesaplar. İstek, cevap ve sayfa parametreleri: [docs/senaryo_api.md](docs/senaryo_api.md).

## Otomasyon: n8n ve e-posta

<p align="center"><img src="docs/gorseller/ekran/n8n_akisi.png" width="720" alt="n8n akışı"></p>

n8n, vardiya bitişlerinde (08:00 ve 20:00) analiz servisini `POST /vardiya-raporu` ile çağırır; raporlanacak vardiya yoksa akış durur.
Varsa cevaptaki base64 PDF'i dosyaya çevirir ve servisin hazırladığı konu, düz metin ve HTML ile e-postayı SMTP üzerinden gönderir.
E-posta metni n8n'de değil Python'da üretilir (`analiz/eposta.py`), böylece test edilir. Akışı içe aktarma: [docs/kurulum.md](docs/kurulum.md#n8n-akışı).

## Kurulum ve çalıştırma

Gerekenler: Docker ve Docker Compose. Veri üreteci ve testler için Python 3.14.

```bash
git clone https://github.com/yesilyurteness/fire-analizi-raporlama.git
cd fire-analizi-raporlama
cp .env.example .env          # POSTGRES_PASSWORD'ü değiştirin
docker compose up -d --build postgres migrasyon analiz

python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m veri_uretici.uret   # UYARI: veritabanındaki mevcut veriyi silip yeniden yazar
```

Ardından:
- **Rapor:** `http://localhost:8000/docs` → `POST /vardiya-raporu` → "Try it out". PDF `raporlar/cikti/` klasörüne yazılır.
- **Senaryo analizi sayfası:** `http://localhost:8000/senaryo-analizi`.
- **n8n:** `docker compose up -d n8n`, sonra `http://localhost:5678`.

Belirli bir vardiyanın raporu, ortam değişkenleri, n8n akışının içe aktarılması ve README görsellerinin üretilmesi: [docs/kurulum.md](docs/kurulum.md).

## Proje yapısı ve testler

```
analiz/                 analiz servisi
  veri_okuma.py           veritabanına dokunan tek modül
  oranlar.py              randıman, fire oranları, aşamaya giren kg
  kontrol_grafigi.py      Laney p′
  kutle_akisi.py          aşama bazında kütle akışı
  enerji_emisyon.py       kümülatif enerji, CO2, karbon göstergeleri
  maliyet.py              değişken kayıp, kapasite kaybı
  bedel_verisi.py         vardiya bedelleri, enerji sapması, parametre tablosu
  senaryo.py              senaryo ve geri ödeme
  yorumlar.py             kural tabanlı cümleler
  rapor_verisi.py         raporun bütün verisi
  grafikler.py, rapor.py  matplotlib, Jinja2, WeasyPrint
  eposta.py               e-posta konusu ve gövdesi
  servis.py               FastAPI: /vardiya-raporu, /senaryo, /senaryo/secenekler, /senaryo-analizi
  sablonlar/              rapor, e-posta ve senaryo sayfası şablonları, Inter fontu
  statik/                 senaryo sayfasının JavaScript'i ve CSS'i
veri_uretici/uret.py    sentetik veri üreteci
veritabani/             başlangıç şeması, migrasyonlar, uygulayıcı
n8n/                    akış dosyası
testler/                pytest
docs/                   ayrıntılı belgeler, görseller, görsel üretim script'i
```

- **260 test** (`python -m pytest`); hiçbiri veritabanı istemez, servis testleri veritabanı fonksiyonlarını sahteleriyle değiştirir.
- **Her hesabın elle hesaplanmış bir örneği vardır.** Kütle ve enerji dengeleri bütün dönemde kontrol edilir; rapor testleri gerçek PDF üretip sayfa sayısını, sayfa altındaki boşluğu ve kutu metinlerinin taşmadığını ölçer.
- **CI** (GitHub Actions): Ubuntu'da bütün testler ve boş bir PostgreSQL 17'de bütün migrasyonlar (ikinci çalışmanın hiçbir şey uygulamadığı ve her parametrenin veri döneminin her günü için tanımlı olduğu da kontrol edilir).

## Sınırlamalar ve yol haritası

- **Veri sentetiktir.** Analizin bulduğu örüntüler veriye konan örüntülerdir. Bu bir bilimsel bulgu değil, analiz zincirinin doğru çalıştığının kanıtıdır.
- **Ekonomik parametrelerin çoğu varsayımdır.** Kütük ve hurda fiyatı, aşama tüketimleri ve sabit maliyet gibi değerler kaynak kolonunda gerekçeleriyle işaretlidir; sonuçların bunlara duyarlılığı [yöntemde](docs/yontem.md#duyarlılık).
- **Toplam kontrol grafiği rota karmasına duyarlıdır:** Laney p′'nin 4 toplam alarmının 4'ü de tek rotalı vardiyalarda. Sebep grafikleri etkilenmez; karmaya göre düzeltilmiş toplam grafik v3'te.
- **Hata bildirimi ve teslim güvencesi yok:** servis hata verirse e-posta gitmez, hata n8n'in çalışma geçmişinde görünür; vardiya atlanmaz, sonraki çağrıda yeniden denenir. Ama e-posta teslimi başarısız olursa (ör. geçersiz alıcı adresi) vardiya yine de raporlanmış sayılır ve yeniden gönderilmez, çünkü kayıt rapor üretilince yazılır. Böyle bir vardiyanın raporu gövdeli istekle yeniden üretilebilir ([kurulum](docs/kurulum.md#rapor-üretmek)); düzeltmesi v3'te.
- **Geri ödeme hesabı iskontosuzdur;** paranın zaman değeri dahil değildir.
- **Kimlik doğrulama yok:** servis ve senaryo sayfası iç ağ için tasarlandı, internete açılmamalıdır.

| Sürüm | Soru | Durum |
|---|---|---|
| v1 | Ne oldu? Fire tespiti ve otomatik vardiya raporu | `v1.0` |
| v2 | Bunun bedeli ne? TL, enerji, CO2, senaryo | `v2.0` |
| v2.1 | Senaryo analizi sayfası, rapordan ve e-postadan bağlantı | bu sürüm |
| v3 | Neden oldu? Proses verisi, ML ile fire tahmini, OEE, karmaya göre düzeltilmiş kontrol grafiği | planlandı |
| v4 | Ne yapmalıyız? Onaylı öneri akışı, aksiyon takibi, Monte Carlo, NPV | planlandı |

Ayrıntı: [YOL_HARITASI.md](YOL_HARITASI.md).

## Lisans

Kod [MIT lisansı](LICENSE) ile yayımlanmıştır. Repodaki Inter fontu SIL Open Font License 1.1 ile dağıtılır ([OFL.txt](analiz/sablonlar/yazi_tipleri/OFL.txt)).
