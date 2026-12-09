# Senaryo API'si

[← README](../README.md)

`POST /senaryo` şu soruyu cevaplar: "Bu fire şu oranda azalırsa yılda ne kazanırız ve bir yatırım kaç ayda döner?" Kod `analiz/senaryo.py`'dedir. Sonuç veritabanına yazılmaz. Aynı soru tarayıcıdan [senaryo analizi sayfasıyla](#senaryo-analizi-sayfası-get-senaryo-analizi) da sorulabilir.

## Model: sağlam ürün sabit

Talep aynı kalır; aynı ürün daha az kütükle yapılır. Bir kalemde Δ kg daha az fire şu anlama gelir:
- Δ kg daha az kütük alınır, Δ kg daha az hurda satılır.
- O kaleme kadar (o kalem dahil) harcanan enerji ve malzeme harcanmaz.
- Diğer kalemlerin fire kg'ı değişmez. İkinci dereceden etkiler yok sayılır.

$$\text{tasarruf} = \Delta\text{kg} \times \text{kalemin kg başına değişken kaybı}, \qquad \text{yıllık} = \text{vardiya başına ortalama} \times \text{yıllık vardiya sayısı}$$

Kg başına değerler, rapordaki "Kaybın bedeli – ayrıntı" tablosundakilerle aynıdır; kütle akışı yeniden hesaplanmaz.

**Taban:** varsayılan olarak son 120 vardiya (≈ 3 ay). Bütün taban vardiyaları tek bir tarihin fiyatlarıyla hesaplanır (varsayılan: bitiş tarihi, o da yoksa tabanın son vardiyası). Böylece zammın öncesi ve sonrası karışmaz. Bitişten önce 120'den az vardiya varsa eldekilerin hepsi alınır; 20 vardiyadan kısa tabanda hesap yapılır, ama senaryo sayfası sonucun birkaç vardiyanın dalgalanmasına çok duyarlı olduğunu yazar.

**Kapasite kazancı** ayrı bir blokta verilir. Değişken tasarrufla toplanmaz, geri ödemeye girmez, çünkü teorik üst sınırdır (bkz. [yöntem](yontem.md#kaybın-bedeli)).

**Harcanabilecek azami tutar:** yıllık tasarruf, 1 yılda geri dönecek azami yatırımdır. Geri ödeme hesabı için `/senaryo` bir yatırım tutarı da alır (`yatirim_tl`); tutar verilmezse sonuç, bu iyileştirme için harcanabilecek azami tutar olarak okunmalıdır.

**Geri ödeme:** tutar verilirse iskontosuz basit geri ödeme (ay) ve yıllık getiri oranı hesaplanır. Paranın zaman değeri ve yatırımın işletme maliyeti dahil değildir; NPV ve iç verim oranı v4'te planlanıyor.

## İstek

| Alan | Açıklama |
|---|---|
| `degisiklikler` | En az bir değişiklik. `tur`: `yapisal`, `asama` (+ `ad`) ya da `sebep` (+ `sebep_id`); `azalma_orani`: 0 < x ≤ 1 |
| `baslangic`, `bitis` | Taban dönem (iki uç dahil). İkisi de boşsa son 120 vardiya; yalnızca `bitis` verilirse bitişe kadarki son 120 vardiya (azsa hepsi); `baslangic` verilirse aralık |
| `fiyat_tarihi` | Fiyatların alınacağı tarih; boşsa `bitis`, o da boşsa tabanın son vardiyası |
| `yatirim_tl` | İsteğe bağlı; verilirse geri ödeme hesaplanır |

Aynı kalem iki kez istenirse ya da bir aşama ile aynı aşamanın bir sebebi birlikte istenirse cevap 422 olur. Veri hataları 500 döner.

**v2.1 değişiklik notu:** yalnızca `bitis` verilen isteklerin anlamı değişti. v2.0'da taban verinin başından bitişe kadardı; v2.1'de bitişe kadarki son 120 vardiyadır ve fiyat tarihi verilmezse `bitis` olur. Böylece rapordaki bağlantı (`bitis` = vardiya tarihi) her vardiyada aynı uzunlukta bir tabanla açılır.

```json
{
  "degisiklikler": [
    {"tur": "yapisal", "azalma_orani": 0.10},
    {"tur": "sebep", "sebep_id": 7, "azalma_orani": 0.50}
  ],
  "yatirim_tl": 500000
}
```

## Cevap (kısaltılmış)

Taban: 8 Nisan – 30 Haziran 2026, 120 vardiya, 30 Haziran fiyatları.

```json
{
  "taban": {
    "vardiya_sayisi": 120,
    "fiyat_tarihi": "2026-06-30",
    "yillik_degisken_kayip_tl": 66909134,
    "yillik_kapasite_kaybi_tl": 28804849
  },
  "degisiklikler": [
    {"etiket": "Yapısal fire", "azalma_orani": 0.1,
     "yillik": {"fire_kg": 184825, "degisken_tasarruf_tl": 4927926, "degisken_kaybin_payi": 0.074},
     "cbam_tahmini_kg_kg": {"once": 2.222, "sonra": 2.189, "degisim": -0.033}},
    {"etiket": "Toz boya – kabarcık", "azalma_orani": 0.5,
     "yillik": {"fire_kg": 9932, "degisken_tasarruf_tl": 406270, "degisken_kaybin_payi": 0.006}}
  ],
  "toplam": {"yillik": {"degisken_tasarruf_tl": 5334196, "degisken_kaybin_payi": 0.080}},
  "kapasite": {"yillik_kazanc_tl": 1956451},
  "yatirim": {"tutar_tl": 500000, "geri_odeme_suresi_ay": 1.12, "yillik_getiri_orani": 10.67}
}
```

Cevabın tamamında her değişiklik için enerji (kWh), CO2 (tesis içi ve tedarik zinciri), TL kalemleri (net malzeme, elektrik, doğalgaz, malzeme), randıman ve iki karbon göstergesinin önceki ve sonraki değerleri de bulunur.

## Okuma

| Senaryo | Yıllık tasarruf | Değişken kaybın payı | 1 yılda geri dönecek azami yatırım |
|---|--:|--:|--:|
| Yapısal fire −%10 | 4.927.926 TL | %7,4 | 4.927.926 TL |
| Toz boya – kabarcık −%50 | 406.270 TL | %0,6 | 406.270 TL |

**Yapısal fire:** %10 azalırsa yıllık 4,93 milyon TL tasarruf sağlanır. Bu, yıllık değişken kaybın %7,4'üdür ve 185 t daha az kütük demektir. Yukarıdaki örnek istekteki 500 bin TL'lik yatırım, iki değişiklik birlikte uygulanınca 1,1 ayda döner.

**Kabarcık:** Mart'ta alarm veren sebeptir, ama %50 azalırsa yalnızca 406 bin TL (%0,6) kazandırır. Bu iyileştirme için bir yılda geri dönecek yatırım en fazla bu kadardır.

Kontrol grafikleri yalnızca kusurlu fireyi izler. Paranın büyük kısmı ise grafiklerin izlemediği yapısal firededir. Senaryo bu iki önceliği yan yana koyar.

Deneme: servis çalışırken `http://localhost:8000/docs` sayfasında `/senaryo` → "Try it out", ya da tarayıcıda senaryo analizi sayfası (aşağıda).

## Seçenekler: `GET /senaryo/secenekler`

Senaryo isteğinde seçilebilecek kalemleri ve tarih varsayılanlarını verir: kusur sebebi olan aşamalar (proses sırasıyla), sebepler (`sebep_id`, `asama`, `sebep_adi`, `etiket`), verinin tarih aralığı ve varsayılan taban (`baslangic`, `bitis`, `vardiya_sayisi`, `fiyat_tarihi`). İsteğe bağlı `bitis` parametresi verilirse varsayılan taban, `/senaryo`'nun yalnızca `bitis` verilen istekte kullanacağı tabanın aynısıdır. Bitişten önce vardiya yoksa 422.

```
GET /senaryo/secenekler?bitis=2026-03-11
→ "varsayilan_taban": {"baslangic": "2026-01-01", "bitis": "2026-03-11", "vardiya_sayisi": 100, "fiyat_tarihi": "2026-03-11"}
```

## Senaryo analizi sayfası: `GET /senaryo-analizi`

Tarayıcı için HTML sayfası. Hesap yapmaz: girdileri `POST /senaryo`'ya gönderir, cevabı tablo, kutular ve (iki ya da daha fazla değişiklikte) yatay çubuk grafik olarak gösterir. Kimlik doğrulama yoktur; iç ağ için tasarlandı.

- **Girdiler:** taban dönem, fiyat tarihi, bir ya da birden çok değişiklik (tür, kalem, %5–%100 kaydırıcı) ve isteğe bağlı yatırım tutarı.
- **Sonuçlar:** her değişiklik ve toplam için yıllık tasarruf, azalan kütük, enerji ve CO2; karbon ayak izi ve CBAM önce/sonra; geri ödeme ya da 1 yılda geri dönecek azami yatırım; ayrı bir kutuda kapasite kazancı.
- **Raporla aynı görünüm:** sayfa Jinja2 şablonu ve düz JavaScript'tir. Renkler `analiz/renkler.py`'den, Inter fontu servisten gelir; grafik kütüphanesiz SVG'dir. Dış CDN kullanılmaz: fabrika iç ağında internet olmayabilir.

URL parametreleri (hepsi isteğe bağlı) sayfayı bir değişiklik seçili açar ve hesabı hemen yapar:

| Parametre | Açıklama |
|---|---|
| `tur` | `yapisal`, `asama` ya da `sebep` |
| `ad` | Aşama adı (`tur=asama`) |
| `sebep_id` | Sebep numarası (`tur=sebep`) |
| `oran` | Azalma oranı, 0,05–1 (varsayılan 0,5); kaydırıcının adımına (%5) yuvarlanır |
| `bitis` | Taban dönem sonu; taban bu tarihe kadarki son 120 vardiya, fiyat tarihi `bitis` |

Örnek (11 Mart gündüz raporundaki bağlantı): `/senaryo-analizi?tur=sebep&sebep_id=7&oran=0.5&bitis=2026-03-11`.

Bilinmeyen aşama ya da sebep hata vermez: sayfa varsayılan hâliyle ve bir uyarıyla açılır. Biçim ya da aralık hatası (ör. `oran=2`) 422 döner.

**Rapordaki bağlantı:** öncelikli alarm (yönetici değerlendirmesinin ilk cümlesindeki ve 2. sayfadaki grafikteki sebep) üst sınır aşımıysa bağlantı o sebebi %50 azalma seçili açar. Alarm yoksa, yalnızca alt sınır altı varsa (azaltma anlamsız) ya da yalnızca toplam oran alarmı varsa (sebep karşılığı yok) varsayılan sayfa açılır. Her durumda `bitis` vardiya tarihidir: eski bir vardiyanın raporu yeniden üretildiğinde de sayfa raporun anlattığı dönemi gösterir. Adresin başı `SERVIS_ADRESI` ortam değişkeninden gelir (varsayılan `http://localhost:8000`); e-postadaki bağlantının yöneticinin bilgisayarında açılması için iç ağdaki sunucu adı ya da IP yazılmalıdır.
