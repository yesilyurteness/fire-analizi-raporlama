# Alüminyum Ekstrüzyon için Otomatik Fire Analizi ve Vardiya Raporu

[![Testler](https://github.com/yesilyurteness/fire-analizi-raporlama/actions/workflows/testler.yml/badge.svg)](https://github.com/yesilyurteness/fire-analizi-raporlama/actions/workflows/testler.yml)

Her vardiya sonunda üretim ve fire kayıtlarını veritabanından okuyan, fireyi ve bedelini hesaplayan, normal dışı vardiyaları istatistiksel kontrol grafiğiyle işaretleyen ve 4 sayfalık bir PDF raporu yöneticiye e-postayla gönderen bir sistem.

Rapor şu sorulara cevap verir:
- **Ne oldu?** Randıman, fire oranları, kontrol dışı sebepler.
- **Bedeli ne?** TL, boşa giden enerji, CO2.
- **Nereye bakmalı?** Yönetici değerlendirmesi.

Proje, bir ERP/MES sistemini simüle eden **sentetik bir veri seti** üzerinde çalışır: 6 ay, 258 vardiya, 591 pres çalışması, 4.617 fire kaydı.

<p align="center"><img src="docs/gorseller/rapor_sayfa_1.png" width="620" alt="Vardiya raporunun 1. sayfası"></p>

## Öne çıkan bulgular

- **Paranın çoğu kontrol grafiklerinin izlemediği yerde.** Dönem değişken kaybının (30,9 milyon TL) %73,1'i yapısal fireden geliyor; kontrol grafikleri ise yalnızca kusurlu fireyi izliyor.
- **Laney p′, düz p grafiğinin yanlış alarmlarını eledi:** toplam grafikte düz p 121 alarm verdi, Laney p′ 4. Mart'ta veriye gizlenen kabarcık artışını ise toplam grafik değil, toz boya – kabarcık sebep grafiği yakaladı, hem de ilk gününde (2 Mart).
- **4 Nisan enerji zammı ayrıştırıldı.** Zamdan sonra boşa giden enerjinin TL'si arttı; artışın tamamı fiyattan geliyor (+87.226 TL), boşa giden enerji miktarı artmadı (−1.160 TL).
- **Senaryo:** yapısal fire %10 azalırsa yılda 4,93 milyon TL tasarruf sağlanır. Mart'ta alarm veren kabarcık %50 azalırsa bu tutar yalnızca 406 bin TL'dir.

## İçindekiler

1. [Mimari](#mimari)
2. [Rapor nasıl okunur](#rapor-nasıl-okunur)
3. [Veri ve rotalar](#veri-ve-rotalar)
4. [Yöntem](#yöntem)
5. [Kaybın bedeli](#kaybın-bedeli)
6. [Senaryo ve geri ödeme](#senaryo-ve-geri-ödeme)
7. [Rapor tasarımı](#rapor-tasarımı)
8. [Otomasyon: n8n ve e-posta](#otomasyon-n8n-ve-e-posta)
9. [Bulgular](#bulgular)
10. [Kurulum ve çalıştırma](#kurulum-ve-çalıştırma)
11. [Proje yapısı ve testler](#proje-yapısı-ve-testler)
12. [Sınırlamalar ve yol haritası](#sınırlamalar-ve-yol-haritası)
13. [Lisans](#lisans)

Ayrıntılı belgeler: [veri ve veritabanı](docs/veri_ve_veritabani.md) · [yöntem ve formüller](docs/yontem.md) · [parametreler ve kaynaklar](docs/parametreler.md) · [senaryo API'si](docs/senaryo_api.md)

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

**Ne yaptık, neden:**
- **Servisler:** her şey Docker Compose ile çalışır (`postgres`, `migrasyon`, `analiz`, `n8n`).
- **Analiz Python'da, n8n yalnızca zamanlar ve teslim eder:** iş mantığı test edilebilir bir serviste durur. n8n analiz servisini HTTP ile çağırır, cevaptaki PDF'i ve hazır e-posta metnini gönderir.
- **Veri okuma tek modülde** (`analiz/veri_okuma.py`): gerçek bir ERP'ye geçişte yalnızca bu modül değişir.
- **Hesaplanan değer veritabanına yazılmaz:** randıman, TL ve CO2 her raporda kaynak veriden yeniden hesaplanır. Veritabanına yazılan tek çıktı hangi vardiyanın raporlandığıdır.
- **Servis her çağrıda raporlanmamış en eski vardiyayı işler.** Hata veren vardiya atlanmaz, bir sonraki çağrıda yeniden denenir. Belirli bir vardiya da istenebilir; o zaman rapor yeniden üretilir ama kayıt tutulmaz.

## Rapor nasıl okunur

Rapor sabit 4 sayfadır ve okuma derinliğine göre düzenlenmiştir: yönetici 1. sayfada durabilir, ayrıntıyı merak eden devam eder. Örnek: 11 Mart 2026 gündüz vardiyası, kabarcık artışının ortasında.

<table>
<tr>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_1.png"><img src="docs/gorseller/rapor_sayfa_1.png" alt="1. sayfa"></a></td>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_2.png"><img src="docs/gorseller/rapor_sayfa_2.png" alt="2. sayfa"></a></td>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_3.png"><img src="docs/gorseller/rapor_sayfa_3.png" alt="3. sayfa"></a></td>
<td width="25%"><a href="docs/gorseller/rapor_sayfa_4.png"><img src="docs/gorseller/rapor_sayfa_4.png" alt="4. sayfa"></a></td>
</tr>
<tr>
<td valign="top"><b>1. Vardiya özeti</b><br>Durum bandı, üretim ve bedel kutuları, alarm tablosu, kaybın bedeli özeti, en fazla 3 cümlelik yönetici değerlendirmesi ve senaryo sayfasına bağlantı.</td>
<td valign="top"><b>2. Sapma analizi</b><br>Toplam kusur oranının kontrol grafiği, öncelikli alarmın sebep grafiği, enerji sapması (fiyat / miktar).</td>
<td valign="top"><b>3. Maliyet ayrıntısı ve yöntem</b><br>Bütün fire kalemleri TL'ye göre sıralı (Pareto), ek göstergeler, yöntem ve varsayımlar.</td>
<td valign="top"><b>4. Kaynaklar</b><br>Vardiya tarihinde geçerli bütün parametreler, değerleri ve kaynaklarıyla.</td>
</tr>
</table>

**Durum bandı ve renkler:**

| Simge | Seviye | Anlamı |
|:-:|---|---|
| ● | kritik (kırmızı) | Toplam kusur fire oranı üst kontrol sınırının üstünde. |
| ▲ | dikkat (kehribar) | Toplam normal, en az bir sebep üst sınırın üstünde. |
| ▼ | bilgi (gri) | Toplam ya da bir sebep alt sınırın altında. Olağan dışı düşük, incelenmeli; gerçek iyileşme de olabilir, eksik kayıt da. Neden tahmin edilmez. |
| ✓ | iyi (yeşil) | Toplam ve bütün sebepler sınırlar içinde. |
| – | bilgi (gri) | Kontrol sınırları için yeterli geçmiş yok (ilk 19 vardiya). |

Kutulardaki oklar "iyi yön" mantığıyla renklenir: randıman artarsa yeşil, fire artarsa kırmızı. TL, enerji ve CO2 kutularında büyük sayı vardiyanın toplamıdır. Ok ise **kütük kg başına** değeri önceki 30 vardiyayla karşılaştırır; böylece yalnızca daha çok üretilen bir vardiya "daha kötü" görünmez.

Yorum cümleleri kurallarla üretilir (`analiz/yorumlar.py`), dil modeli kullanılmaz. Cümleler yalnızca "ne oldu"yu söyler, neden tahmini yapmaz; her kuralın testi vardır.

## Veri ve rotalar

Sentetik veri seti sabit tohumla üretilir, her çalıştırmada aynıdır. Kapsamı:
- **Dönem:** 1 Ocak – 30 Haziran 2026, hafta içi, günde iki vardiya.
- **Ekip ve pres:** üç ekip haftalık rotasyonla çalışır. Her vardiyada iki pres çalışır, Nisan'dan itibaren vardiyaların yarısında üçüncüsü de.
- **Pres çalışması:** her birinin ürün ailesi, kütük girişi, pres çıkışı ve yapısal firesi vardır. Ayrıca, ürün ailesinden bağımsız olarak, bir son işlem rotası atanır.
- **Kusurlar:** her kusur kaydı 23 sebepten birine ve o sebebin aşamasına bağlıdır.

$$\text{kütük girişi} = \frac{\text{pres çıkışı}}{1 - \text{yapısal fire oranı}}, \qquad \text{kusurlu kg} = \text{aşamaya giren kg} \times \text{sebep oranı} \times U(0{,}5;\ 1{,}5)$$

Veriye analizin bulması gereken iki gerçek gizlendi:
1. **Mart'ta toz boyada kabarcık oranı 2,5 katı.**
2. **4 Nisan 2026 enerji zammı:** doğalgaza %18,61, elektriğe %5,8. Zam oranı gerçek (EPDK duyurusu), üzerine uygulandığı taban fiyat varsayımdır.

### Rotalar

Dört son işlem rotası Pres → Kesme → Termik fırın başlangıcını paylaşır. Veri üretecindeki hedef rota payları: Toz boya %60, Eloksal %20, Ahşap desen %10, Polisaj %10; gerçekleşen paylar [veri sayfasında](docs/veri_ve_veritabani.md#son-işlem-rotası). Şema `rota_asamalari` tablosundan üretilir; okun üstünde yazan rotalar o geçişi kullananlardır, yazısız oklar bütün rotalar içindir.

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

Ayrıntı: [veri üretimi, ER şeması, migrasyon sistemi ve örnek sorgular](docs/veri_ve_veritabani.md).

## Yöntem

### Laney p′ kontrol grafiği

Her vardiya bir alt gruptur. $x_i$ kusurlu kg, $n_i$ payda kg'dır: toplam grafikte pres çıkışı, sebep grafiğinde o sebebin aşamasına giren kg.

$$\bar p = \frac{\sum x_i}{\sum n_i}, \qquad \sigma_{p_i} = \sqrt{\frac{\bar p(1-\bar p)}{n_i}}, \qquad z_i = \frac{p_i - \bar p}{\sigma_{p_i}}, \qquad \sigma_z = \frac{\overline{|z_i - z_{i-1}|}}{1{,}128}$$

$$\text{sınırlar} = \bar p \pm 3\,\sigma_{p_i}\,\sigma_z$$

![Düz p ve Laney p′ grafikleri, aynı veri](docs/gorseller/p_ve_laney_p.png)

**Neden Laney p′:**
- Bir vardiyada binlerce kg ürün geçer. $n_i$ çok büyük olduğu için düz p grafiğinin sınırları ($\sigma_z = 1$) gerçekçi olmayacak kadar daralır. Ürün karması, ekip ya da kalıp gibi olağan vardiya farkları bile alarm olur: düz p grafiği 239 vardiyanın 121'inde alarm verdi.
- Laney p′ bu fazla yayılımı vardiyadan vardiyaya değişimden ($\sigma_z$) ölçer ve sınırları o oranda genişletir. Aynı veride alarm sayısı 4'e indi.
- Daha sade (rotasız) v1 verisinde fark daha keskindi: düz p 54/258, Laney p′ 0/258. Bu v1 sayıları `v1.0` etiketiyle yeniden üretilebilir.

**Raporun kuralları:**
- **Yalnızca geçmiş:** sınırlar yalnızca raporlanan vardiya ve öncesiyle hesaplanır, çünkü rapor anında gelecek bilinmez. En az 20 nokta gerekir.
- **Sebep grafikleri:** toplam oran kabarcık gibi küçük bir sebebin artışını gizler. Bu yüzden 23 sebebin her biri kendi grafiğinde izlenir; paydası, o sebebin aşamasına giren kg'dır.

Formüllerin tamamı, kütle akışı ve kümülatif enerji: [docs/yontem.md](docs/yontem.md).

## Kaybın bedeli

Firenin TL bedeli **iki ayrı göstergedir ve toplanmaz**:

$$\text{değişken kayıp} = \text{kg} \times (\text{kütük fiyatı} - \text{hurda değeri}) + \text{boşa giden elektrik ve doğalgaz TL'si} + \text{boşa giden malzeme TL'si}$$

$$\text{kapasite kaybı} = \text{sabit maliyet} \times \frac{\text{fire kg}}{\text{kütük kg}}$$

**Değişken kayıp** fiilen harcanan paradır. Fire hurda olarak satıldığı için kayıp kütük fiyatının tamamı değil, hurdayla arasındaki farktır. Bir fire, oluştuğu aşamaya kadar (o aşama dahil) harcanan bütün enerjiyi ve malzemeyi boşa götürür: toz boyada ayrılan bir profil, pres, fırın ve boyanın enerjisini de taşır.

**Kapasite kaybı** bir fırsat maliyetidir ve teorik üst sınırdır. Yapısal firenin kaçınılmaz kısmı da buna dahildir. İkisi toplansaydı aynı fire iki kez sayılırdı.

**Fiyatlar vardiya tarihine göre seçilir**, bu yüzden aynı fire kg'ı zamdan önce ve sonra farklı TL'ye mal olur. Boşa giden enerjinin TL'sindeki değişim, 1 Ocak'taki yıllık standart fiyata göre iki parçaya ayrılır:

$$\text{fiyat sapması} = (f - f_\text{std}) \times \text{kWh}, \qquad \text{miktar sapması} = (\text{kWh} - \text{kWh}_\text{std}) \times f_\text{std}$$

**CO2** için iki gösterge hesaplanır: ürün karbon ayak izi (beşikten kapıya) ve CBAM gömülü emisyon tahmini. İkisi de kg CO2-eşd./kg sağlam ürün cinsindendir ve brüt yöntemle hesaplanır. Tesis içinde boşa giden CO2 ile tedarik zincirindeki emisyon (hurdanın geri ergitilmesi) ayrı tutulur.

Bütün değerler `parametreler` tablosundan gelir: değer, birim, kaynak ve geçerlilik dönemiyle. Kaynağı "varsayım" olan satırlar işaretlidir: [docs/parametreler.md](docs/parametreler.md).

## Senaryo ve geri ödeme

`POST /senaryo`, "bu fire şu oranda azalırsa?" sorusunu yıllık TL, kütük, enerji, CO2 ve CBAM etkisine çevirir. Bir yatırım tutarı verilirse geri ödeme süresini de hesaplar.

Model "sağlam ürün sabit" varsayımına dayanır: talep aynı kalır, ürün daha az kütükle yapılır. Δ kg daha az fire, Δ kg daha az kütük alımı ve o kaleme kadar harcanmayan enerji ve malzeme demektir.

| Senaryo | Yıllık tasarruf | Değişken kaybın payı | 1 yılda geri dönecek azami yatırım |
|---|--:|--:|--:|
| Yapısal fire −%10 | 4.927.926 TL | %7,4 | 4.927.926 TL |
| Toz boya – kabarcık −%50 | 406.270 TL | %0,6 | 406.270 TL |

Geri ödeme hesabı için `/senaryo` bir yatırım tutarı da alır; tutar verilmezse sonuç, bu iyileştirme için harcanabilecek azami tutar olarak okunmalıdır.

Taban: son 120 vardiya (8 Nisan – 30 Haziran 2026), 30 Haziran fiyatları. Geri ödeme iskontosuz ve basittir. İstek ve cevap örnekleri: [docs/senaryo_api.md](docs/senaryo_api.md).

### Senaryo analizi sayfası

`http://localhost:8000/senaryo-analizi` adresindeki sayfa, aynı soruyu tarayıcıdan sormayı sağlar. Taban dönem, fiyat tarihi, bir ya da birden çok değişiklik (tür, kalem, %5–%100 kaydırıcı) ve isteğe bağlı yatırım tutarı girilir. Sonuçta her değişiklik ve toplam için yıllık tasarruf, azalan kütük, enerji ve CO2; karbon ayak izi ve CBAM önce/sonra; geri ödeme ve ayrı bir kutuda kapasite kazancı görünür.

<p align="center"><img src="docs/gorseller/ekran/senaryo_sayfasi.png" width="720" alt="Senaryo analizi sayfası"></p>

**Ne yaptık, neden:**
- **Hesap tek yerde:** sayfa Jinja2 şablonu ve düz JavaScript'tir; girdileri `POST /senaryo`'ya gönderir, cevabı gösterir. Tarayıcıda hesap yapılmaz.
- **Raporla aynı görünüm:** renkler `analiz/renkler.py`'den, Inter fontu servisten gelir; grafik kütüphanesiz SVG'dir. Dış CDN kullanılmaz: fabrika iç ağında internet olmayabilir.
- **Rapordan bağlantı:** raporun 1. sayfasında ve e-postada, yönetici değerlendirmesinin altında sayfaya bağlantı vardır. Üst sınırı aşan bir sebep varsa sayfa o sebep %50 azalmış olarak açılır (`?tur=sebep&sebep_id=7&oran=0.5&bitis=2026-03-11`). Taban vardiya tarihine sabittir: eski bir vardiyanın raporu yeniden üretildiğinde de sayfa raporun anlattığı dönemi gösterir.
- **Bağlantı adresi** `SERVIS_ADRESI` ortam değişkeninden okunur (varsayılan `http://localhost:8000`). E-postadaki bağlantının yöneticinin bilgisayarında açılması için iç ağdaki sunucu adı ya da IP yazılmalıdır.
- **Kimlik doğrulama yok:** sayfa ve API iç ağ için tasarlandı; internete açılmamalıdır.

**v2.1 değişiklik notu:** `/senaryo` isteğinde yalnızca `bitis` verilirse taban artık "bitişe kadarki son 120 vardiya"dır (v2.0'da verinin başından bitişe kadardı); fiyat tarihi verilmezse `bitis` olur.

## Rapor tasarımı

Raporun tasarımında izlenen ilkeler:
- **Okuma derinliği:** 1. sayfa tek başına yeterlidir. 2.–4. sayfalar sapmanın, maliyetin ve kaynakların ayrıntısıdır. Her sayfa zorunlu sayfa sonuyla başlar; 258 vardiyanın hepsi tam 4 sayfa çıkar (test edilir).
- **Renk yalnızca anlam taşır** (IBCS yaklaşımı): kırmızı yalnızca "kontrol dışı", gri yardımcı bilgi. Renkler tek dosyada durur (`analiz/renkler.py`).
- **Dipnot ve yorum ayrımı:** `.dipnot` tabloya ya da grafiğe aittir (7 pt, gri, "Not:"). `.yorum` metne aittir (9 pt, sol çizgili).
- **Tutarlılık:**
  - Sayılar sağa hizalıdır; Türkçe sayı biçimi kullanılır (%5,46, 18.909 kg).
  - Font (Inter) repoya gömülüdür, rapor Windows'ta ve Docker'da aynı görünür.
  - 1. sayfadaki öneri ile 2. sayfadaki sebep grafiği aynı sebebi gösterir.
- **Yığın:** grafikler matplotlib ile PNG olarak çizilir, Jinja2 ile HTML'e, WeasyPrint ile PDF'e dönüştürülür. Etkileşimli grafik kütüphaneleri seçilmedi: PDF'te etkileşim yok ve resim dışa aktarımı ek bir tarayıcı ister.

## Otomasyon: n8n ve e-posta

```mermaid
flowchart LR
    T["Schedule Trigger<br/>0 8,20 * * *"] --> H["HTTP Request<br/>POST analiz:8000/vardiya-raporu"]
    H --> I{"vardiya_kodu<br/>boş mu?"}
    I -->|boş: raporlanacak vardiya yok| S(("dur"))
    I -->|dolu| C["Convert to File<br/>pdf_base64 → PDF"]
    C --> E["Send Email (SMTP)<br/>konu, düz metin, HTML + PDF eki"]
```

<p align="center"><img src="docs/gorseller/ekran/n8n_akisi.png" width="720" alt="n8n akışı"></p>

**İş bölümü:**
- **n8n:** vardiya bitişlerinde (08:00, 20:00) analiz servisini çağırır.
- **Servis:** PDF'i base64 olarak ve e-postanın konusunu, düz metnini ve HTML'ini aynı JSON cevapta döndürür.
- **E-posta metni Python'da üretilir** (`analiz/eposta.py`), n8n'de değil. Böylece metin test edilir ve rapordaki cümlelerle aynı kaynaktan gelir.
- **Konu:** yalnızca üst sınır aşımı varsa alarm sayısını taşır ("Vardiya Fire Raporu – 11 Mart 2026 Gündüz (Ekip A) · 1 alarm").
- **Tesis adı:** `TESIS_ADI` ortam değişkeninden okunur.

<p align="center"><img src="docs/gorseller/ekran/eposta.png" width="620" alt="Örnek e-posta"></p>

API, `http://localhost:8000/docs` adresinde denenebilir:

<p align="center"><img src="docs/gorseller/ekran/api_docs.png" width="720" alt="FastAPI /docs sayfası"></p>

<!-- İsteğe bağlı ekran görüntüsü; dosya eklenince yorumdan çıkarın:
<p align="center"><img src="docs/gorseller/ekran/api_senaryo.png" width="720" alt="POST /senaryo denemesi"></p>
-->

## Bulgular

Bütün sayılar dönemin tamamından (258 vardiya) hesaplanmıştır. Kaynak fonksiyonlarıyla birlikte [docs/uretilen/sayilar.json](docs/uretilen/sayilar.json) dosyasındadır.

- **Yapısal fire, kaybın ana kalemi.** Dönem değişken kaybı 30.854.863 TL ve bunun %73,1'i yapısal fireden. Kontrol grafikleri yalnızca kusurlu fireyi izlediği için paranın çoğu grafiklerin görmediği yerde.
- **Mart kabarcık artışı ilk gününde yakalandı.** Toz boya – kabarcık grafiği, Mart'ta toz boyanın çalıştığı 42 vardiyanın 23'ünde üst sınır aşımı verdi; diğer aylarda hiç vermedi. İlk alarm 2 Mart gündüz. Aynı artış toplam fire oranında görünmüyor.
- **Zam sonrası artışın kaynağı fiyat.** 4 Nisan'dan sonra boşa giden enerjinin kütük kg başına TL'si 0,336'dan 0,362'ye çıktı. Fiyat sapması +87.226 TL, miktar sapması −1.160 TL: daha fazla enerji boşa gitmedi, aynı enerji daha pahalıya mal oldu.
- **CO2'de de yapısal fire önde.** Tesis içinde fireyle boşa giden 224,7 t CO2'nin %69,0'ı yapısal fireden. Tedarik zincirindeki metal kaybı (321,0 t) daha büyük bir kalem, ama %2,0'lık ergitme kaybı varsayımına doğrusal bağlı.
- **Kg başına en pahalı fire Ahşap desen:** 61,50 TL/kg, yapısal firenin (26,60 TL/kg) iki katından fazla. Bunun nedeni, fire oluştuğunda bütün aşamaların enerjisini ve malzemesini taşıması.
- **Toplam grafik rota karmasına duyarlı.** Laney p′'nin toplam grafikte verdiği 4 alarmın 4'ü de tek rotalı vardiyalarda. Rotaların kusur oranı farklı: Polisaj %2,7, Ahşap desen %6,4. Sebep grafikleri bundan etkilenmiyor. Karmaya göre düzeltilmiş toplam grafik v3'te planlanıyor.
- **Sonuçlar iki varsayıma duyarlı.** Değişken kaybın %87,9'u net malzeme, yani kütük–hurda fiyat farkı. Fark 1 TL/kg değişirse dönem kaybı 1.084.403 TL değişir; hurda kütüğün %80'i olsaydı kayıp %21,1 artardı.

## Kurulum ve çalıştırma

Gerekenler: Docker ve Docker Compose. Veri üreteci ve testler için Python 3.14.

```bash
git clone https://github.com/yesilyurteness/fire-analizi-raporlama.git
cd fire-analizi-raporlama
cp .env.example .env          # POSTGRES_PASSWORD'ü değiştirin; TESIS_ADI ve SERVIS_ADRESI isteğe bağlı

# 1. Veritabanı, migrasyonlar ve analiz servisi
docker compose up -d --build postgres migrasyon analiz

# 2. Sentetik veri (bilgisayardan, localhost:5433'e yazar)
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m veri_uretici.uret   # UYARI: veritabanındaki mevcut veriyi silip yeniden yazar; yalnızca yeni kurulumda çalıştırın
```

**3. Bir rapor:** en kolayı `http://localhost:8000/docs` sayfasında `POST /vardiya-raporu` → "Try it out" → "Execute". Servis sıradaki raporlanmamış vardiyayı işler; PDF `raporlar/cikti/` klasörüne de yazılır. Komut satırından:

```powershell
# PowerShell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/vardiya-raporu
```

```bash
# bash
curl -X POST http://localhost:8000/vardiya-raporu
```

Cevap bir JSON'dur: `vardiya_kodu`, `durum`, `pdf_dosya_adi`, PDF'in kendisi base64 olarak (`pdf_base64`) ve e-posta metni (`eposta`). Bu yüzden konsolda uzun bir metin görünür; PDF'i açmak için `raporlar/cikti/` klasörüne bakın.

**Belirli bir vardiyanın raporu:** isteğe tarih ve vardiya tipi verilirse o vardiyanın raporu yeniden üretilir. Bu bir yeniden üretimdir: kayıt tutulmaz, otomatik akışın sıradaki vardiyası değişmez. Olmayan vardiya için 404 döner.

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/vardiya-raporu `
  -ContentType "application/json" -Body '{"tarih": "2026-03-11", "vardiya_tipi": "gunduz"}'
```

**Bilmekte yarar olanlar:**
- **Migrasyon:** `migrasyon` servisi tek seferliktir. `docker compose ps -a` çıktısındaki "Exited (0)" normaldir.
- **PDF'ler** `raporlar/cikti/` klasörüne yazılır.
- **API deneme sayfası:** `http://localhost:8000/docs`.
- **Senaryo analizi sayfası:** `http://localhost:8000/senaryo-analizi`.
- **Servisi kullanmadan tek bir vardiyanın raporu:** `python -m analiz.rapor 20260311-gunduz`. Windows'ta WeasyPrint için Pango gerekir (MSYS2).

**n8n:**
1. `docker compose up -d n8n` komutunu çalıştırın ve `http://localhost:5678` adresini açın.
2. Import from File ile `n8n/vardiya_fire_raporu.json` dosyasını içe aktarın.
3. Send Email düğümünde SMTP kimlik bilgisi oluşturup seçin; Gmail için uygulama şifresi kullanılır. Dosyadaki kimlik bilgisi bağlantısı başka kurulumda geçersizdir. Şifre n8n'in kendi şifreli deposunda kalır, repoya girmez.
4. From ve To alanlarına gerçek adresleri yazın (dosyada yer tutucu adresler var).
5. Akışı yayınlayın.

**README görselleri ve sayıları:** `pip install -r requirements-docs.txt` ve `python docs/gorselleri_uret.py`. Script veritabanından yalnızca okur. Rapor sayfalarını, kontrol grafiği görselini, `sayilar.json`'u, rota şemasını ve parametre tablosunu yeniden üretir. `docs/gorseller/ekran/` altındaki ekran görüntülerine dokunmaz.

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

**Testler:**
- **Kapsam:** 260 test, `python -m pytest`. Hiçbiri veritabanı istemez; servis testleri veritabanı fonksiyonlarını sahteleriyle değiştirir.
- **Yaklaşım:** her hesabın elle hesaplanmış bir örneği vardır. Kütle ve enerji dengeleri bütün dönemde kontrol edilir. Rapor testleri gerçek PDF üretip sayfa sayısını, sayfa altındaki boşluğu ve kutu metinlerinin taşmadığını ölçer.
- **CI** (GitHub Actions) iki iş çalıştırır:
  - Ubuntu'da bütün testler;
  - boş bir PostgreSQL 17'de bütün migrasyonlar. Bu iş, ikinci çalışmanın hiçbir şey uygulamadığını ve her parametrenin veri döneminin her günü için tanımlı olduğunu da kontrol eder.

<!-- İsteğe bağlı ekran görüntüsü; dosya eklenince yorumdan çıkarın:
<p align="center"><img src="docs/gorseller/ekran/ci.png" width="720" alt="GitHub Actions çalışması"></p>
-->

## Sınırlamalar ve yol haritası

- **Veri sentetiktir.** Analizin bulduğu örüntüler veriye konan örüntülerdir. Bu bir bilimsel bulgu değil, analiz zincirinin doğru çalıştığının kanıtıdır.
- **Ekonomik parametrelerin çoğu varsayımdır.** Kütük ve hurda fiyatı, aşama tüketimleri ve sabit maliyet gibi değerler kaynak kolonunda gerekçeleriyle işaretlidir. Sonuçların bu varsayımlara duyarlılığı raporun 3. sayfasında ve [yöntemde](docs/yontem.md#duyarlılık) verilir.
- **Toplam kontrol grafiği rota karmasına duyarlıdır** (bkz. Bulgular); düzeltmesi v3'te.
- **Hata bildirimi:** servis hata verirse e-posta gitmez, hata n8n'in çalışma geçmişinde görünür. Ayrı bir hata bildirimi e-postası henüz yok. Hata veren vardiya atlanmaz, sonraki çağrıda yeniden denenir.
- **Geri ödeme hesabı iskontosuzdur;** paranın zaman değeri dahil değildir.
- **Kimlik doğrulama yok:** servis ve senaryo sayfası iç ağ için tasarlandı.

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
