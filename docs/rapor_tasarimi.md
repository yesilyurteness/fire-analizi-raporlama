# Rapor tasarımı

[← README](../README.md)

Bu sayfa vardiya raporunun düzenini ve tasarımında izlenen ilkeleri anlatır. Durum seviyeleri ve renk kuralı README'deki "Rapor nasıl okunur" bölümündedir.

## Sayfalar

Rapor sabit 4 sayfadır ve okuma derinliğine göre düzenlenmiştir: yönetici 1. sayfada durabilir, ayrıntıyı merak eden devam eder.

| Sayfa | İçerik |
|---|---|
| 1. Vardiya özeti | Durum bandı, üretim ve bedel kutuları, alarm tablosu, kaybın bedeli özeti, en fazla 3 cümlelik yönetici değerlendirmesi ve senaryo sayfasına bağlantı. |
| 2. Sapma analizi | Toplam kusur oranının kontrol grafiği, öncelikli alarmın sebep grafiği, enerji sapması (fiyat / miktar). |
| 3. Maliyet ayrıntısı ve yöntem | Bütün fire kalemleri TL'ye göre sıralı (Pareto), ek göstergeler, yöntem ve varsayımlar. |
| 4. Kaynaklar | Vardiya tarihinde geçerli bütün parametreler, değerleri ve kaynaklarıyla. |

## İlkeler

- **Okuma derinliği:** 1. sayfa tek başına yeterlidir. 2.–4. sayfalar sapmanın, maliyetin ve kaynakların ayrıntısıdır. Her sayfa zorunlu sayfa sonuyla başlar; 258 vardiyanın hepsi tam 4 sayfa çıkar (test edilir).
- **Renk yalnızca anlam taşır** (IBCS yaklaşımı): kırmızı yalnızca "kontrol dışı", gri yardımcı bilgi. Renkler tek dosyada durur (`analiz/renkler.py`).
- **Dipnot ve yorum ayrımı:** `.dipnot` tabloya ya da grafiğe aittir (7 pt, gri, "Not:"). `.yorum` metne aittir (9 pt, sol çizgili).
- **Tutarlılık:**
  - Sayılar sağa hizalıdır; Türkçe sayı biçimi kullanılır (%5,46, 18.909 kg).
  - Font (Inter) repoya gömülüdür, rapor Windows'ta ve Docker'da aynı görünür.
  - 1. sayfadaki öneri ile 2. sayfadaki sebep grafiği aynı sebebi gösterir.
- **Kural tabanlı yorumlar:** yorum cümleleri kurallarla üretilir (`analiz/yorumlar.py`), dil modeli kullanılmaz. Cümleler yalnızca "ne oldu"yu söyler, neden tahmini yapmaz; her kuralın testi vardır.
- **Yığın:** grafikler matplotlib ile PNG olarak çizilir, Jinja2 ile HTML'e, WeasyPrint ile PDF'e dönüştürülür. Etkileşimli grafik kütüphaneleri seçilmedi: PDF'te etkileşim yok ve resim dışa aktarımı ek bir tarayıcı ister.
