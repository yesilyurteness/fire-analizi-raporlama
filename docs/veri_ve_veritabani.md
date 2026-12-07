# Veri ve veritabanı

[← README](../README.md)

Sistem, bir ERP/MES sisteminin tutacağı yapıda kayıtlar içeren **sentetik bir veri seti** üzerinde çalışır. Bu sayfa verinin nasıl üretildiğini, veritabanı şemasını ve ürün rotalarını anlatır.

## Veri nasıl üretildi

Veri `veri_uretici/uret.py` ile üretilir. Tohum sabittir (`TOHUM = 42`), bu yüzden her çalıştırmada aynı veri seti oluşur. Rota çekimi ayrı bir rastgele akıştan gelir (`ROTA_TOHUMU = [42, 1]`). Böylece rota eklenmesi, v1'deki pres değerlerini değiştirmedi.

### Dönem, vardiyalar, ekipler

- **Dönem:** 1 Ocak – 30 Haziran 2026, yalnızca hafta içi. Toplam 258 vardiya.
- **Vardiyalar:** günde iki vardiya, gündüz (08–20) ve gece (20–08). Gece vardiyası başladığı günün tarihini taşır.
- **Ekipler:** A, B ve C haftalık rotasyonla çalışır. ISO hafta numarası $n$ için gece ekibi $[A,B,C]_{n \bmod 3}$, gündüz ekibi $[A,B,C]_{(n+1) \bmod 3}$; üçüncü ekip izindedir.
- **Presler:** her vardiyada P1 ve P2 çalışır. Nisan–Haziran yoğun döneminde vardiyaların yarısında P3 de devreye girer.

### Pres çalışması

Her pres çalışmasına üç ürün ailesinden biri eşit olasılıkla atanır. İdeal hızlar şöyledir: Kapı-pencere 1100, Cephe 1300, Küpeşte/hareketli cam 900 kg/saat (net profil).

$$\text{pres çıkışı} = \text{ideal hız} \times 11\ \text{saat} \times \text{kullanım oranı}$$

$$\text{kütük girişi} = \frac{\text{pres çıkışı}}{1 - \text{yapısal fire oranı}}, \qquad \text{yapısal fire} = \text{kütük girişi} - \text{pres çıkışı}$$

- **11 saat:** 12 saatlik vardiyadan bir saatlik mola düşülmüştür.
- **Kullanım oranı:** üniform %55–80. Kalıp değişimi, arıza ve yavaş çalışmayı tek sayıda toplar.
- **Yapısal fire oranı:** üniform %12–18. Baskı sonu, baş ve son kesimler gibi sürecin doğası gereği oluşan kayıptır.
- **Yuvarlama:** pres çıkışı ve kütük 1 ondalığa yuvarlanır, yapısal fire en son fark olarak hesaplanır. Böylece veritabanındaki `kütük = çıkış + yapısal fire` kısıtı yuvarlama yüzünden bozulmaz.

### Son işlem rotası

Her pres çalışmasına ürün ailesinden bağımsız bir rota atanır: Toz boya %60, Ahşap desen %10, Eloksal %20, Polisaj %10. Gerçekleşen paylar (pres çalışması sayısına göre): Toz boya %59,9, Eloksal %19,8, Polisaj %11,5, Ahşap desen %8,8. Rotaların aşamaları için bkz. [README: rotalar](../README.md#rotalar).

### Fire kayıtları

Her vardiyada, aşaması o vardiyada çalışmış her kusur sebebi için bir kayıt yazılır. Bir aşama çalışmadıysa, örneğin o vardiyada hiç eloksal rotası yoksa, o aşamanın sebepleri için kayıt yazılmaz. Kayıt yokluğu 0 anlamına gelmez.

$$\text{kusurlu kg} = \text{aşamaya giren kg} \times \text{sebep oranı} \times U(0{,}5;\ 1{,}5)$$

- **Aşamaya giren kg:** rotası o aşamadan geçen pres çalışmalarının pres çıkışı toplamı.
- **Sebep oranı:** aşama oranı ÷ aşamadan geçen rotaların toplam payı, sonra aşamadaki sebep sayısına eşit bölünür. Bu ölçekleme, aşamanın toplam pres çıkışına katkısını aşağıdaki tablodaki gibi tutar (toplam ≈ %5).

| Aşama | Oran | Aşama | Oran |
|---|--:|---|--:|
| Pres | %0,8 | Kürleme | %0,2 |
| Kesme | %0,5 | Ahşap desen | %0,1 |
| Termik fırın | %0,3 | Eloksal | %0,6 |
| Kimyasal ön işlem | %0,2 | Polisaj | %0,1 |
| Toz boya | %2,0 | Paketleme | %0,2 |

23 kusur sebebi `kusur_sebepleri` tablosundadır. Bunların 10'u toz boyadadır (kabarcık, portakallanma, iğne deliği vb.).

### Analizin bulması gereken gizli gerçekler

Veriye bilerek iki örüntü konuldu. Amaç, analizin önceden bilinen bir sapmayı bulup bulmadığını sınamak.

1. **Mart'ta toz boyada kabarcık oranı 2,5 katı** (`KABARCIK_KATSAYISI`). Toplam fire oranında görünmez, sebep düzeyindeki kontrol grafiğinde görünür (bkz. [yöntem](yontem.md#laney-p-kontrol-grafiği)).
2. **4 Nisan 2026 enerji zammı:** sanayi doğalgazına %18,61, orta gerilim sanayi elektriğine %5,8. Bu gerçek bir olaydır, EPDK 3 Nisan 2026'da duyurmuştur. Zam oranı gerçek, taban fiyat varsayımdır. Zam verinin kendisinde değil, `parametreler` tablosunda yeni bir geçerlilik dönemi olarak durur.

### Kaynaklar

- Oberhausen, Zhu & Cooper (2022), *Resources, Conservation & Recycling* 179: baskı sonu fire kütüğün %5–15'i, kütükten profile verim %76–82. https://par.nsf.gov/servlets/purl/10346838
- Kalıp değişimi manuel sistemlerde 30–60 dk. https://mkaluprofile.com/aluminum-extrusion-machine/
- Toz boyada red oranları. https://www.pcimag.com/articles/93797-when-good-parts-coat-bad-stripping-reject-components-to-salvage-profits

## Veritabanı

PostgreSQL 17, Docker'da çalışır. Şema `veritabani/01_sema.sql` ve `02_referans_veriler.sql` (v1 başlangıcı, dondurulmuş) ile `veritabani/migrasyonlar/` altındaki numaralı dosyalardan oluşur.

```mermaid
erDiagram
    vardiyalar ||--o{ pres_calismalari : "vardiya_kodu"
    vardiyalar ||--o{ fire_kayitlari : "vardiya_kodu"
    vardiyalar ||--o{ vardiya_raporlari : "vardiya_kodu"
    kusur_sebepleri ||--o{ fire_kayitlari : "sebep_id"
    rota_asamalari }o..o{ pres_calismalari : "rota"
    rota_asamalari }o..o{ kusur_sebepleri : "asama"

    vardiyalar {
        text vardiya_kodu PK "20260311-gunduz"
        date tarih
        text vardiya_tipi "gunduz / gece"
        text ekip "A / B / C"
    }
    pres_calismalari {
        int id PK
        text vardiya_kodu FK
        text pres "P1 / P2 / P3"
        text urun_ailesi
        text rota "005'ten beri boş olamaz"
        numeric kutuk_giris_kg
        numeric pres_cikis_kg
        numeric yapisal_fire_kg
    }
    rota_asamalari {
        text rota PK
        int sira PK
        text asama
    }
    kusur_sebepleri {
        int sebep_id PK
        text asama
        text sebep_adi
    }
    fire_kayitlari {
        int id PK
        text vardiya_kodu FK
        int sebep_id FK
        numeric kusurlu_kg
    }
    vardiya_raporlari {
        int id PK
        text vardiya_kodu FK
        timestamp olusturma_zamani
        text durum "basarili / hata"
        text pdf_yolu
    }
    parametreler {
        int id PK
        text ad
        text asama
        numeric deger
        text birim
        text kaynak
        date gecerlilik_baslangic
        date gecerlilik_bitis
    }
    sema_surumleri {
        text dosya_adi PK
        timestamp uygulama_zamani
    }
```

Kesikli çizgiler yabancı anahtar değil, ad eşleşmesidir. `parametreler` ve `sema_surumleri` başka tabloya bağlı değildir.

**Kısıtlar:**
- Bütün kg değerleri ≥ 0.
- `kutuk_giris_kg = pres_cikis_kg + yapisal_fire_kg`.
- Bir rota aynı aşamadan bir kez geçer.
- Parametre dönemleri çakışmaz.

**Hesaplanan değer yazılmaz.** Randıman, TL ya da CO2 veritabanında tutulmaz, her raporda kaynak veriden yeniden hesaplanır. Veritabanına yazılan tek çıktı, hangi vardiyanın raporlandığını gösteren `vardiya_raporlari` kaydıdır.

### Migrasyon sistemi

Alembic yerine düz SQL dosyaları ve küçük bir uygulayıcı kullanılır (`veritabani/migrasyon_uygula.py`). Şema az değiştiği ve değişiklikleri SQL olarak okumak öğretici olduğu için bu yol seçildi.

- Dosyalar `NNN_ad.sql` biçimindedir ve sırayla uygulanır. Uygulananlar `sema_surumleri` tablosuna yazılır.
- Her dosya, kaydıyla birlikte tek transaction'da çalışır. Hata olursa geri alınır, sonraki dosyalara geçilmez, çıkış kodu 1 olur.
- Uygulanmış dosya değiştirilmez; düzeltme yeni dosyayla yapılır.
- Docker Compose'daki tek seferlik `migrasyon` servisi bekleyenleri uygular. `analiz` servisi ancak migrasyon başarılı olunca başlar.

**Örnek: `rota` kolonu (genişlet, doldur, daralt).**
1. `003` rota tablosunu ve boş olabilen `rota` kolonunu ekler.
2. Veri üreteci kolonu doldurur.
3. `005` kolonu `not null` yapar.

Böylece hiçbir adımda mevcut veri geçersiz kalmaz.

| Dosya | Ne yapar |
|---|---|
| `001_parametreler.sql` | Parametre tablosu, geçerlilik dönemi ve çakışma kısıtı |
| `002_parametre_degerleri.sql` | Enerji, fiyat, emisyon ve maliyet değerleri; 4 Nisan zammı |
| `003_rotalar.sql` | `rota_asamalari` tablosu, `pres_calismalari.rota` |
| `004_rota_asamalari.sql` | Dört rotanın aşama sıraları |
| `005_rota_zorunlu.sql` | `rota` boş olamaz |
| `006_kutuk_cbam_emisyonu.sql` | CBAM göstergesi için kütüğün doğrudan emisyon değeri |

### Örnek sorgular

Bir vardiyada aşama bazında kusurlu kg:

```sql
select k.asama, sum(f.kusurlu_kg) as kusurlu_kg
from fire_kayitlari f
join kusur_sebepleri k using (sebep_id)
where f.vardiya_kodu = '20260311-gunduz'
group by k.asama
order by kusurlu_kg desc;
```

Bir tarihte geçerli elektrik fiyatı (yarı açık aralık):

```sql
select deger, birim, kaynak
from parametreler
where ad = 'elektrik_fiyati' and asama = 'Tesis geneli'
  and gecerlilik_baslangic <= date '2026-04-07'
  and (gecerlilik_bitis is null or date '2026-04-07' < gecerlilik_bitis);
```

## Rotalar

Dört rota ortak bir başlangıcı paylaşır: Pres → Kesme → Termik fırın. Ayrıştıkları yer son işlemdir. Şema README'de, `rota_asamalari` tablosundan üretilir ([README: rotalar](../README.md#rotalar)).

**Ortak aşama firesinin rotalara dağıtılması.** Bir fire kaydında rota yoktur, yalnızca sebep (dolayısıyla aşama) vardır. Kesme gibi ortak bir aşamanın firesi, o aşamadan geçen rotalara pres çıkışları oranında dağıtılır:

$$\text{kusurlu kg}_{a,r} = \text{kusurlu kg}_a \times \frac{\text{pres çıkışı}_r}{\sum_{r' \ni a} \text{pres çıkışı}_{r'}}$$

Burada $r' \ni a$, $a$ aşamasından geçen rotalardır. Aynı taban hem veri üretecinde hem kontrol grafiğinin paydasında kullanılır. Kütle akışı testleri bütün dönemde `kütük = sağlam + yapısal + kusurlu` dengesini kontrol eder.
