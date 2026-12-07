# Senaryo API'si

[← README](../README.md)

`POST /senaryo` şu soruyu cevaplar: "Bu fire şu oranda azalırsa yılda ne kazanırız ve bir yatırım kaç ayda döner?" Kod `analiz/senaryo.py`'dedir. Sonuç veritabanına yazılmaz.

## Model: sağlam ürün sabit

Talep aynı kalır; aynı ürün daha az kütükle yapılır. Bir kalemde Δ kg daha az fire şu anlama gelir:
- Δ kg daha az kütük alınır, Δ kg daha az hurda satılır.
- O kaleme kadar (o kalem dahil) harcanan enerji ve malzeme harcanmaz.
- Diğer kalemlerin fire kg'ı değişmez. İkinci dereceden etkiler yok sayılır.

$$\text{tasarruf} = \Delta\text{kg} \times \text{kalemin kg başına değişken kaybı}, \qquad \text{yıllık} = \text{vardiya başına ortalama} \times \text{yıllık vardiya sayısı}$$

Kg başına değerler, rapordaki "Kaybın bedeli – ayrıntı" tablosundakilerle aynıdır; kütle akışı yeniden hesaplanmaz.

**Taban:** varsayılan olarak son 120 vardiya (≈ 3 ay). Bütün taban vardiyaları tek bir tarihin fiyatlarıyla hesaplanır (varsayılan: tabanın son vardiyası). Böylece zammın öncesi ve sonrası karışmaz.

**Kapasite kazancı** ayrı bir blokta verilir. Değişken tasarrufla toplanmaz, geri ödemeye girmez, çünkü teorik üst sınırdır (bkz. [yöntem](yontem.md#kaybın-bedeli)).

**Harcanabilecek azami tutar:** yıllık tasarruf, 1 yılda geri dönecek azami yatırımdır. Geri ödeme hesabı için `/senaryo` bir yatırım tutarı da alır (`yatirim_tl`); tutar verilmezse sonuç, bu iyileştirme için harcanabilecek azami tutar olarak okunmalıdır.

**Geri ödeme:** tutar verilirse iskontosuz basit geri ödeme (ay) ve yıllık getiri oranı hesaplanır. Paranın zaman değeri ve yatırımın işletme maliyeti dahil değildir; NPV ve iç verim oranı v4'te planlanıyor.

## İstek

| Alan | Açıklama |
|---|---|
| `degisiklikler` | En az bir değişiklik. `tur`: `yapisal`, `asama` (+ `ad`) ya da `sebep` (+ `sebep_id`); `azalma_orani`: 0 < x ≤ 1 |
| `baslangic`, `bitis` | Taban dönem; boşsa son 120 vardiya |
| `fiyat_tarihi` | Fiyatların alınacağı tarih; boşsa tabanın son vardiyası |
| `yatirim_tl` | İsteğe bağlı; verilirse geri ödeme hesaplanır |

Aynı kalem iki kez istenirse ya da bir aşama ile aynı aşamanın bir sebebi birlikte istenirse cevap 422 olur. Veri hataları 500 döner.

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

Deneme: servis çalışırken `http://localhost:8000/docs` sayfasında `/senaryo` → "Try it out".
