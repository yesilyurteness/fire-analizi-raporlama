# CLAUDE.md

Bu dosya, bu repoda çalışırken Claude Code'un uyması gereken bağlamı ve kuralları içerir.

## Proje

Alüminyum ekstrüzyon tesisi için otomatik fire analizi ve vardiya raporlama sistemi. Her vardiya sonunda üretim ve fire kayıtları veritabanından okunur, randıman ve fire analizi yapılır, Laney p′ kontrol grafiğiyle normal dışı vardiyalar işaretlenir, 4 sayfalık PDF rapor (3 sayfa rapor + kaynaklar sayfası) üretilip yöneticiye e-postayla gönderilir. Veri seti sentetiktir ve bir ERP/MES sistemini simüle eder.

Ayrıntılı teknoloji kararları: https://claude.ai/artifact/Jkm3DnkwtCHgd3DKYx7smo

## Çalışma kuralları (önemli)

1. **Commit ve push yapma.** Tüm commit'leri kullanıcı kendisi atar. Commit mesajı önerebilirsin, ama `git commit` ve `git push` çalıştırma. Commit'lere ya da PR'lara Co-Authored-By veya başka bir atıf satırı ekleme.
2. **Önce açıkla, onay al, sonra yap.** Her adımda ne yapacağını ve neden yapacağını kısaca açıkla, kullanıcının onayını bekle. Kullanıcı kodun her satırını anlamak ve mülakatta anlatabilmek istiyor: küçük adımlarla ilerle, büyük dosyaları tek seferde yazma.
3. **Dil:** Kullanıcıyla Türkçe konuş. Projede İngilizce isim kullanılmaz: tablo, kolon, değişken, fonksiyon, sınıf, dosya ve klasör adları Türkçe yazılır, ancak Türkçe karakter içermez (ç→c, ğ→g, ı→i, ö→o, ş→s, ü→u; örneğin "kalip_degisim_suresi"). İsimlerde snake_case kullanılır. Kod içi yorumlar, docstring'ler ve kullanıcıya görünen metinler (rapor, e-posta, log mesajları) normal Türkçe karakterlerle yazılır. Python ve SQL anahtar kelimeleri ile kütüphane fonksiyonları (select, def, pandas.read_sql vb.) değiştirilemeyeceği için olduğu gibi kalır.
4. **Şifreler:** `.env` dosyasını okuma, yazma, içeriğini gösterme. Şifre gereken yerlerde `.env.example` ve ortam değişkenleri kullanılır.
5. **README dili:** README'de staj, firma ya da "veri verilmedi" gibi kişisel hikâyeler geçmez. Veri seti yalnızca "sentetik veri seti" olarak tanıtılır. README'yi kullanıcı onayı olmadan değiştirme.
6. **Doğrulama:** Bir hesap yazdığında birim testini de yaz ve çalıştır. "Çalışıyor" demeden önce testin geçtiğini göster.
7. **Kapsam:** Her sürümde yalnızca `YOL_HARITASI.md`'deki ve onaylanan plandaki işleri yap. Plan dışı yeni tablo, kolon ya da özellik önerme; gerekli görürsen gerekçesiyle sor.

## Mimari

```
PostgreSQL (simüle ERP) → n8n (vardiya sonu tetikleyici) → FastAPI analiz servisi
  → SQLAlchemy ile veri okuma → pandas ile fire/randıman analizi → Laney p′ kontrol grafiği
  → matplotlib (PNG) → Jinja2 (HTML) → WeasyPrint (PDF) rapor → n8n → e-posta (SMTP)
```

- n8n analiz servisini **HTTP Request** düğümüyle çağırır (`/vardiya-raporu`). Execute Command kullanılmaz.
- v2.1: yönetici senaryo analizi sayfasını (`/senaryo-analizi`) tarayıcıdan açar; rapordaki ve e-postadaki bağlantı oraya gider.
- Tüm servisler Docker Compose ile çalışır: `postgres`, `n8n`, `analiz`. Konteynerler arasında adres olarak servis adları kullanılır (`postgres:5432`, `analiz:8000`), `localhost` değil.
- PostgreSQL bilgisayarda **5433** portuna bağlıdır (yerel bir PostgreSQL 5432'yi kullanıyor olabilir).
- Veri okuma ayrı bir modülde durur; gerçek ERP'ye geçişte yalnızca o modül değişir.
- Kontrol grafiği olarak Laney p′ kullanılır: vardiya başına alt grup binlerce kg olduğu için düz p-grafiğinin sınırları çok daralır; Laney p′ vardiyalar arası doğal dalgalanmayı hesaba katar.

## Geliştirme sırası

1. **Veritabanı:** PostgreSQL Docker'da; şema (`veritabani/01_sema.sql`) ve referans veriler.
2. Sentetik veri üreteci (Python) ve veritabanına yükleme
3. Python analiz modülü + pytest testleri + PDF rapor
4. FastAPI uç noktası (yerelde test)
5. Docker Compose'a `analiz` ve `n8n` servislerinin eklenmesi
6. n8n akışı ve e-posta teslimi
7. README güncellemesi (ertelenenler listesi)

v1 bu sırayla tamamlandı. v2 ve sonrası: `YOL_HARITASI.md`.

## Durum ve alınan kararlar

**v1 tamamlandı** (`v1.0` etiketi). **v2 tamamlandı ve push edildi** (kapsam: `YOL_HARITASI.md`; adımlar: rota, enerji/CO2 (7), maliyet (8), rapor entegrasyonu (9), senaryo/ROI (10), rapor tasarım turu (11), e-posta (12), README ve belgeler (13), API düzeltmesi (14)). n8n akışı "v2.0" sürüm adıyla yayında; CI yeşil, `v2.0` etiketi atıldı. **v2.1 tamamlandı** (senaryo analizi sayfası ve rapordan/e-postadan bağlantı; A: sayfa, B: bağlantı, C: belgeler). Senaryo sayfasının ekran görüntüsü README'de; README'nin genel sadeleştirmesi yapıldı (bkz. "README sadeleştirmesi"). **Bekleyen:** `v2.1` etiketi (kullanıcı atacak), isteğe bağlı GitHub Release notu ve LinkedIn paylaşımı. **Sonra:** v3 planlaması (`YOL_HARITASI.md`).

v2.1 kararları:

- **Sayfa (`GET /senaryo-analizi`):** Jinja2 şablonu (`sablonlar/senaryo_analizi.html`) + düz JavaScript ve CSS (`analiz/statik/`, `/statik` altında sunulur). Hesap yalnızca `POST /senaryo`'da; JS yalnızca gösterir (tek birim çevirisi kg → t). Sayı biçimi `bicim.py` kurallarıyla aynı (`%7,4`, `−0,033`, U+2212). Renkler `RENKLER`'den CSS değişkenlerine (`--dikkat-zemin`); Inter `/yazi-tipleri` altında servisten. Dış CDN yok. Streamlit değil (v4).
- **Grafik elle SVG:** bağımlılık ve lisans yok, yatay çubuk basit; tek nötr renk, değer etiketi çubuğun sağında, kılavuz çizgisi yok. Yalnızca 2 ve daha fazla değişiklikte görünür (tek kalemde tabloyu tekrar eder). Toplam satırı da yalnızca 2+ değişiklikte.
- **Ön seçim sunucuda:** `/senaryo-analizi?tur=&ad=&sebep_id=&oran=&bitis=` parametreleri sunucuda denetlenir ve sayfaya gömülü JSON'a (`baslangic_durumu`) yazılır; pytest JS çalıştırmadan test eder. Bilinmeyen aşama/sebep hata vermez: varsayılan sayfa + gri uyarı (`SECIM_BULUNAMADI`). Biçim/aralık hatası 422 (oran 0,05–1). Oran kaydırıcı adımına (%5) yuvarlanır. Ön seçimle açılan sayfa hemen hesaplar; ön seçimsiz sayfa "Yapısal fire %10" satırıyla açılır, hesaplamaz.
- **Seçenekler (`GET /senaryo/secenekler`, `senaryo_secenekleri`):** aşamalar (sebep_id sırasıyla, proses sırası), sebepler, veri aralığı, varsayılan taban, 120 ve 20 eşikleri. Sayfa aynı fonksiyonun çıktısını gömer; "Bitişe kadarki son 120 vardiya" düğmesi uç noktayı çağırır.
- **Yalnızca `bitis` (API değişikliği):** taban bitişe kadarki son 120 vardiya (azsa hepsi, hata yok), `fiyat_tarihi` boşsa `bitis` (`varsayilan_fiyat_tarihi`). v2.0'da verinin başından bitişe kadardı; değişiklik notu `docs/senaryo_api.md`'de (README sadeleştirmesinde README'den çıktı). Gerekçe: rapordaki bağlantı vardiya tarihine sabit; eski vardiyanın raporu yeniden üretildiğinde sayfa raporun dönemini gösterir, aynı rapor hep aynı bağlantıyı verir. 11 Mart için taban 100 vardiya.
- **Kısa taban (`KISA_TABAN_ESIGI = 20`):** alt sınır yok, hesap yapılır (Ocak başı raporlarının bağlantısı da çalışsın). 20'den kısa tabanda "Yıllık etki" tablosunun üstünde kehribar satır ve notlarda aynı cümle: "Taban yalnızca N vardiya; yıllık tahmin birkaç vardiyanın dalgalanmasına çok duyarlı." Taban veri başlangıcı nedeniyle 120'den kısaysa notlardaki taban satırında "(veri başlangıcı nedeniyle 120'den kısa)".
- **Kapasite kutusu ikincil:** gri kutu, "değişken tasarrufla toplanmaz" etiketi, sayı normal punto ve kalın değil (asıl sonuç değişken tasarruf). Yatırım verilmezse yatırım kutusunda "1 yılda geri dönecek azami yatırım".
- **Bağlantı (`rapor_verisi.senaryo_baglantisi`, `veri["senaryo_baglantisi"]`):** öncelikli alarm (`oncelikli_alarmlar`, (a) cümlesi ve 2. sayfadaki grafikle aynı) üst sınır aşımıysa `?tur=sebep&sebep_id=…&oran=0.5&bitis=…`, metin "Bu sebebi azaltmanın yıllık etkisini görmek için: senaryo analizi →"; alarm yok / yalnızca alt sınır altı (azaltma anlamsız) / yalnızca toplam alarmı (sebep karşılığı yok) / geçmiş yetersizse yalnızca `?bitis=…`, metin "Fire azaltma senaryolarını denemek için: senaryo analizi →". Gerçek veride 23 vardiyada sebep seçili, 235'te varsayılan.
- **Rapordaki yeri:** yönetici değerlendirmesi çerçevesinin içinde, listenin altında, 8,5 pt `vurgu` rengi, `nowrap`; WeasyPrint PDF'te tıklanabilir yapar (test `page.links`'i kontrol eder). "→" Inter'de var. 1. sayfa için de en az 15 mm alt boşluk testi (en kalabalık durumda 28 mm); gerçek veride 258 vardiyanın hepsi 4 sayfa, 1. sayfada en az 48,1 mm, 3. sayfada 19,0 mm.
- **E-postada:** değerlendirmenin altında, sayfa rehberinden önce. Düz metinde metin ve bir alt satırda açık adres (düz metinde bağlantı tıklanamaz); HTML'de `<a href>`. "HTML ile düz metin aynı bilgi" testi adres satırını ayrı kontrol eder (HTML'de href).
- **`SERVIS_ADRESI`:** ortam değişkeni, varsayılan `http://localhost:8000`, sondaki "/" atılır; Compose'da `${SERVIS_ADRESI:-…}`, `.env.example`'da. E-postadaki bağlantının yöneticinin bilgisayarında açılması için iç ağ adresi gerekir.
- **Güvenlik:** kimlik doğrulama yok; README'de "iç ağ için tasarlandı" (sınırlamalarda da).
- **API sürümü** 2.1.0 (/docs başlığı).

v2 kararları:

- **Son işlem rotası ürün ailesinden bağımsız bir pay:** her pres çalışmasının rotası (toz boya / eloksal / polisaj) ürün ailesine bağlı değil, ayrı bir payla seçilir.
- **Kapasite kaybı ayrı gösterge:** kapasite kaybı (sabit maliyetler, "fırsat maliyeti") değişken kayıpla toplanmaz, ayrı gösterilir. Formül: sabit maliyet × fire kg ÷ kütük kg = sabit × (1 − randıman). Açıklamasında "teorik üst sınır: yapısal firenin prosesin doğası gereği kaçınılmaz kısmı da dahil" ifadesi geçer; tamamı kurtarılabilir değildir.
- **Değişken kayıp (`analiz/maliyet.py`):** net malzeme (kütük fiyatı − hurda değeri) + boşa giden elektrik ve doğalgaz TL'si (ayrı) + malzeme (boya, kimyasal, ambalaj; enerjiyle aynı kümülatif kural, aşama dahil). Fiyatlar vardiya tarihine göre. Raporda enerji TL'si ayrı kutuda; değişim fiyat sapması ve miktar sapması olarak ayrıştırılır (9. adım).
- **CI:** `.github/workflows/testler.yml`, main'e push ve PR'da Ubuntu + Python 3.14 + Pango paketleriyle `python -m pytest`. Hiçbir test veritabanı istemez. İkinci iş `migrasyon`: GitHub'ın `postgres:17` servisinde 01/02 + bütün migration'lar, ikinci çalışmada "Bekleyen migration yok", ve parametrelerin 2026-01-01 – 2026-06-30 arasında boşluksuz olduğu kontrol edilir.
- **Migration:** Alembic değil, düz SQL + kendi uygulayıcımız (`veritabani/migrasyon_uygula.py`); takip tablosu `sema_surumleri`, uygulayıcı oluşturur. Her dosya kendi transaction'ında; hata olursa geri alınır, sonraki dosyalara geçilmez, çıkış kodu 1.
- **`migrasyon` servisi:** Compose'da tek seferlik servis, `analiz` imajıyla `python -m veritabani.migrasyon_uygula` çalıştırır; `analiz` `service_completed_successfully` ile ona bağlı (migration başarısızsa analiz başlamaz). Ortam değişkenleri `analiz` ile aynı, bilinçli olarak tekrar yazıldı. Dockerfile `veritabani/`'yı da kopyalar.
- **Parametre tablosu (`001_parametreler.sql`, değerler `002_parametre_degerleri.sql`):** parametre `ad` + `asama` ile tanımlanır (`asama` boş değil; tesis geneli için `'Tesis geneli'`). Geçerlilik yarı açık `[başlangıç, bitiş)`, `bitis` boşsa hâlâ geçerli; çakışmayı `btree_gist` exclusion kısıtı engeller, boşluğu CI kontrolü yakalar. Değer seçimi vardiyanın `tarih`'ine göre. Değer değişikliği yeni migration'la: eski satırın `bitis`'i kapatılır, yeni dönem eklenir. Birimler aşamaya giren 1 kg metal başına; doğalgaz kWh (1 Sm³ = 10,64 kWh; IPCC alt ısıl değer farkı ~%10 yok sayıldı).
- **Gizli gerçek (gerçek olay):** 4 Nisan 2026'dan itibaren sanayi doğalgazına %18,61, orta gerilim sanayi elektriğine %5,8 zam; taban fiyatlar varsayım.
- **Emisyon:** elektrik 0,478 kg CO2-eşd./kWh (ETKB 2022, dağıtım hattından bağlı tüketim noktası; 0,442 üretim faktörüdür, kullanılmaz). CBAM göstergesinde metallerde dolaylı (elektrik) emisyon sayılmaz.
- **Hurda:** TL'de net malzeme kaybı = kütük fiyatı − hurda değeri. Geri ergitme enerjisi ve ergitme kaybı TL'ye girmez (hurda fiyatının içinde); enerji/CO2 göstergelerinde "tedarik zincirinde" etiketiyle görünür.
- **Rota payları** veri üretecinin kodunda kalır (parametre tablosunda değil).
- **Sebep paydası aşamaya giren kg:** bir sebebin Laney p′ paydası, sebebin aşamasından geçen rotaların pres çıkışı toplamıdır (`asamaya_giren_kg_hesapla`). Aşamanın çalışmadığı vardiya o sebebin grafiğine girmez (0 sayılmaz); sebebin son noktası raporlanan vardiya değilse alarm gösterilmez; 20 nokta eşiği her sebebe ayrı uygulanır. `laney_p_hesapla` paydayı nötr `payda_kg` kolonundan alır; çağıran kendi kolonunu bu ada çevirir.
- **Alt sınırın altı "bilgi":** kırmızı yalnızca üst sınır aşımı. Toplam ya da sebep oranı alt sınırın altındaysa durum bandı gri "bilgi" (▼, "olağan dışı düşük, incelenmesi önerilir"), tabloda kırmızı değil, grafikte koyu kenarlı gri nokta; yorum kök neden önermez. Neden tahmini yapılmaz: iyileşme de olabilir, eksik kayıt da. Alarm sayısı değişmez (nokta istatistiksel olarak sınır dışı).
- **Toplam grafik rota karmasına duyarlı:** v2 verisinde Laney p′ toplamda 4/239 alarm verdi, hepsi tek rotalı vardiyalarda (rotaya göre beklenen toplam oran: Polisaj ≈ %2,8, Eloksal ≈ %4,8, Toz boya ≈ %5,2, Ahşap desen ≈ %6,2). Kabul edildi, README'de belgelenecek; karmaya göre düzeltilmiş toplam grafik v3'te (`YOL_HARITASI.md`).
- **Kütle akışı ve kümülatif enerji (`analiz/kutle_akisi.py`, `analiz/enerji_emisyon.py`):** ortak aşama firesi rotalara pres çıkışları oranında dağıtılır (üretici ve kontrol grafiği paydasıyla aynı taban). Fire, oluştuğu aşama dahil, Pres'ten o aşamaya kadarki enerjiyi götürür; yapısal fire yalnızca Pres'in enerjisini taşır; tüketim parametresi olmayan aşamada tüketim 0, zorunlu parametre (emisyon faktörü vb.) yoksa hata. Testlerde kütle dengesi (kütük = sağlam + yapısal + kusurlu) ve enerji dengesi (tüketilen = boşa giden + sağlamda kalan) bütün dönemde kontrol edilir.
- **İki karbon göstergesi, brüt yöntem:** "Ürün karbon ayak izi (beşikten kapıya)" = (kütük × 14,8 + tesis elektriği × 0,478 + doğalgaz × 0,202) ÷ sağlam ürün. "CBAM gömülü emisyon tahmini" = (kütük × 1,700 + doğalgaz × 0,202) ÷ sağlam ürün; elektrik yok (metallerde dolaylı emisyon CBAM dışı), 14,8 izabe elektriğini içerdiği için CBAM'de kullanılmaz. Brüt: tüketilen kütüğün tamamı öncül, payda satılabilir ürün, hurda için düşüş yok (Komisyon, Guidance No. 3, Ağustos 2026, s. 34 ve 107). 1,700: Türkiye, KN 7601, (AB) 2025/2621 Ek I, (AB) 2026/1740 ile düzeltilmiş; işaretleme payı uygulanmadı (006). "Tahmini": doğrulanmış beyan değil.
- **Bulgu (gerçek veri, 7c):** yapısal fire, tesis içinde boşa giden CO2'nin %69'u; kontrol grafikleri yalnızca kusurlu fireyi (%31) izler. Tedarik zincirindeki metal kaybı (321 t) en büyük tek kalem, ama `ergitme_kaybi_orani` varsayımına (0,02) dayanıyor; oran yarıya inerse kalem de yarıya iner. Bu duyarlılık raporda ve `docs/yontem.md`'de (README sınırlamalarından bağlantılı).
- **Bulgu (gerçek veri, 8b):** dönem değişken kaybı 30,9 milyon TL; %87,9'u net malzeme, yani `kutuk_fiyati` (155) ve `hurda_degeri` (130) varsayımlarına dayanıyor. Hurda değeri kütüğün %80'i (124 TL/kg, fark 31) olsaydı değişken kayıp %21,1 artardı (37,4 milyon TL); fark her 1 TL/kg değiştiğinde dönem kaybı ≈ 1,08 milyon TL değişir. Raporda ve `docs/yontem.md`'de metal kaybı duyarlılığıyla birlikte (README sınırlamalarından bağlantılı). Kalemlere göre: yapısal fire %73,1, toz boya %12,5, pres %3,3, eloksal %3,1, diğerleri %2,1 ve altı. Kapasite kaybı 14,9 milyon TL (değişkenin 0,48 katı), %78'i yapısal fireden.
- **Rapor düzeni, okuma derinliği (9. adım, 11. adımda sabitlendi):** sabit 4 sayfa; 2.–4. sayfa zorunlu sayfa sonuyla (`.sayfa-basligi`, `break-before: page`) başlar, her birinde üst bilgi ("Vardiya Fire Raporu · tarih vardiya · Ekip X") ve sayfa başlığı. 1. sayfada üst bilgi ve sayfa başlığı yok (`@page :first`), yalnızca büyük başlık bloğu: durum bandı, "Üretim ve fire" ve "Kaybın bedeli" kutu sıraları, kutuların altında tek satırlık dipnot (toplanmaz, CO2 tesis içi, s. 3/s. 4), alarm tablosu (fazla firenin bedeli kolonuyla), "Kaybın bedeli – özet" (yapısal fire + en büyük 4 kusur kalemi + "Diğer (n kalem)"; artan tek kalemse kendisi), "Yönetici değerlendirmesi". 2. sayfa "Sapma analizi": toplam kontrol grafiği, en fazla 1 sebep grafiği, enerji sapması tablosu. 3. sayfa "Maliyet ayrıntısı ve yöntem": "Kaybın bedeli – ayrıntı", "Ek göstergeler", "Yöntem ve varsayımlar". 4. sayfa "Kaynaklar": parametre tablosu. CBAM kutusu 1. sayfada, ürün karbon ayak izi Ek göstergelerde.
- **Neden 4 sayfa (11. adım):** 3. sayfaya ayrıntı tablosu + Ek göstergeler + yöntem maddeleri + parametre tablosu, okunur puntoyla (yöntem 7,5 pt) ve 15 mm alt boşlukla sığmadı (≈333 mm içerik, sınır 254 mm). Parametre tablosu ayrı 4. sayfada; yöntem maddeleri başka yerde yazan bilgiler çıkarılarak kısaltıldı. Test: zam sonrası (iki fiyat satırı) + gerçek veride görülen en fazla 10 kalem satırıyla 3. sayfanın altında en az 15 mm boşluk; 258 vardiyanın hepsi 4 sayfa, 3. sayfada en az 19 mm boşluk.
- **En fazla 1 sebep grafiği (11. adım):** enerji sapması 2. sayfaya taşınınca 2 sebep grafiğiyle sayfa ~58 mm taşıyordu (gerçek veride hiç 2 sebep alarmı oluşmadı, sentetik kalabalık durumda oluştu). Çizilen sebep, yönetici değerlendirmesinin (a) cümlesindeki sebeptir (`oncelikli_alarmlar`: önce üst sınır aşımı, sonra en büyük fazla fire); 1. sayfadaki öneri ile 2. sayfadaki grafik aynı sebebi gösterir. Grafiği çizilmeyenler için başlığın altında "+N sebep daha kontrol dışı; ayrıntı 1. sayfadaki alarm tablosunda." Alarm tablosunun sırası değişmez (fazla fireye göre).
- **Yönetici değerlendirmesi (11. adım):** 1. sayfanın sonunda en fazla 3 cümle; yeni yorum kuralı yok, var olan cümleler seçilir: (a) `eylem_cumlesi`: öncelikli alarmın "… önerilir." ile biten son cümlesi, yoksa ilk cümlesi; önünde "Aşama – sebep:" etiketi, cümle aşama adını zaten içeriyorsa etiketsiz; yalnızca toplam alarmında toplam yorumunun eylem cümlesi; alarm yoksa "Kontrol dışı sebep yok."; (b) yapısal firenin payı; (c) en büyük kusur kalemi, "bu aşamada kontrol dışı sebep var" eki olmadan ((a) zaten söyler). Özet tablosunun altında yorum yok. 3. sayfadaki ayrıntı yorumunda yalnızca yeni bilgi: ilk 3 aşamanın payı ve kg başına en pahalı fire; ikisi de yoksa yorum kutusu çizilmez.
- **Dipnot ve yorum (11. adım):** iki sınıf, bütün bölümlerde aynı kural. `.dipnot` tabloya/grafiğe/kutulara aittir: hemen altında (üst boşluk 1,5 pt), 7 pt, gri (`renkler.py`'de `dipnot` #6B7280; `yardimci` 7 pt'de okunmuyordu), CSS ile "Not:" ile başlar. `.yorum` metne aittir: 9 pt, koyu, sol çizgili, üstünde 7 pt boşluk. Test sınıfları ve stilleri kontrol eder.
- **Kutular (11. adım):** alt satır tek satır, "ok değişim · ort. değer birim" (örnek "▲ %8,7 · ort. 5,54 TL/kg"); "▲ %8,7 · 6,02 TL/kg (ort. 5,54)" biçimi kutuya (iç genişlik ≈ 31 mm) sığmadı. Alt satır ve not 6,5 pt, `nowrap` (6,8 pt'de "toplam + 4 sebep kontrol dışı" bile taşıyordu). Test gerçekçi üst sınırlarla (%999,9 değişim, 999.999 TL/kg ortalama) hiçbir kutu metninin kutunun sağ kenarını aşmadığını ölçer. Alarm kutusu "N sebep kontrol dışı"; kapasite kutusunda "teorik üst sınır" notu.
- **Ek göstergeler ve parametre tablosu (11. adım):** ayrıntı tablosunun uzun dipnotu "Ek göstergeler" tablosuna dönüştü (kapasite kaybı yapısal/kusurlu, tedarik zinciri geri ergitme doğalgazı ve CO2'si, metal kaybı CO2'si, ürün karbon ayak izi, CBAM); dipnotta yalnızca sıralama ve "(alarm)". 4. sayfadaki parametre tablosu (parametre, değer, birim, geçerlilik başlangıcı, kaynak) `gecerli_parametreler(..., satirlar=True)` ile vardiya tarihinde geçerli satırlardan; fiyat yıllık standart fiyattan farklıysa iki satır, aynıysa "(= yıllık standart)". Değer, birim ve tarih tablodan; kısa kaynak metni ve gösterim adı kodda (`bedel_verisi.RAPOR_PARAMETRELERI`), tam kaynak tablonun `kaynak` kolonunda (`parametreleri_oku` artık bu kolonu da okur). Oran parametreleri (`YUZDE_GOSTERILENLER`, şimdilik ergitme kaybı oranı) yüzde gösterilir, birim "–". Zam sonrası fiyat satırının kısa kaynağı "Önceki fiyat × EPDK zam oranı" (doğalgazda da: tam kaynak EPDK duyurusu, BOTAŞ toptan fiyatlarına dayalı). Yöntem metninde parametre değeri tekrar edilmez.
- **Pay çubukları ve bileşen çubuğu eklenmedi (11. adım):** pay ve kümülatif pay sütunları yeterli.
- **E-posta metni Python'da (`analiz/eposta.py`, 12. adım):** `POST /vardiya-raporu` cevabında `eposta` nesnesi (`konu`, `metin`, `html`); n8n yalnızca alanları Send Email düğümüne yerleştirir. Şablonlar `sablonlar/eposta.txt` ve `eposta.html` (Jinja2; HTML yalnızca satır içi stil, tablo ve `<style>` yok, sistem fontu: istemciler gömülü fontu desteklemez). Konu "Vardiya Fire Raporu – 11 Mart 2026 Gündüz (Ekip A)", üst sınır aşımı varsa " · N alarm" (`ust_alarm_sayisi`: yalnızca üst sınır aşımları, toplam + sebepler; alt sınır altı "bilgi" sayılmaz; geçmiş yetersizse ek yok). Rapordaki "Alarm sayısı" kutusu ve durum bandı değişmedi, iki yönü de sayar. Gövde: "Merhaba,", giriş cümlesi, "Vardiya özeti" (durum satırı, randıman ve kusur fire oranı ortalamayla, değişken kayıp, kontrol dışı sebep sayısı), "Yönetici değerlendirmesi" (rapordaki cümleler, numaralı), sayfa rehberi (`rapor.SAYFA_BASLIKLARI`, rapordaki sayfa başlıklarıyla aynı kaynak), imza. Yeni yorum kuralı yok. Geçmiş yetersizse ortalama ve "önceki vardiya yok" yazılmaz, durum simgesi "–" yazılmaz. Tesis adı `TESIS_ADI` ortam değişkeninden (varsayılan "Alüminyum Ekstrüzyon Tesisi"; Compose'da `${TESIS_ADI:-…}`, `.env.example`'da); firma adı hiçbir yerde geçmez. Ek kuralı bilerek basit: ad "i" ile bitiyorsa "'nin", bitmiyorsa eksiz cümle ("Tesis: … · tarih vardiya vardiyası (Ekip X) fire analizi raporu ektedir."). Testler örnek veriyle (veritabanı yok): alarmlı, alarmsız, geçmişsiz, yalnızca alt sınır altı, üst + alt karışık; HTML ile düz metin aynı bilgiyi aynı sırayla içerir.
- **Alt sınır altı için (a) cümlesi (12. adım):** `eylem_cumlesi` önceliği: üst sınır aşımı > alt sınır altı > alarm yok; her düzeyde önce sebep (`oncelikli_alarmlar`), sonra toplam (`toplam_yon`). Üst sınır aşımı yok, alt sınır altı varsa `dusuk_cumlesi`: "{Aşama} – {sebep} olağan dışı düşük; nedeni incelenmeli (gerçek iyileşme ya da eksik kayıt olabilir)." ya da toplam için "Kusur fire oranı olağan dışı düşük; …". "Alt sınırın altı bilgi" kararıyla aynı: neden tahmin edilmez. Rapordaki yönetici değerlendirmesi ve e-posta aynı cümleyi kullanır. Durum bandı ve sebep grafiği yorumu değişmedi ("olağan dışı düşük, incelenmesi önerilir"). Gerçek veride 18 Şubat gece: konuda ek yok, (a) toplam cümlesi.
- **kg Pareto grafiği yerine TL Pareto tablosu:** "Kaybın bedeli – ayrıntı" bütün kalemleri (yapısal dahil) değişken kayba göre azalan sıralar; kolonlar kg, elektrik/doğalgaz kWh, CO2, TL, pay, kümülatif pay, TL/kg. v1'in Pareto yorumu TL'ye taşındı: kusurlu firenin değişken kaybında ilk 3 aşamanın payı (kusur kalemi 3'ten fazlaysa; azsa hep %100 olur, yazılmaz).
- **Kutularda karşılaştırma hacimden bağımsız:** değişken kayıp, boşa giden enerji ve CO2'de büyük sayı toplamdır, ok ise kütük kg başına değeri önceki 30 vardiyanınkiyle karşılaştırır (yöntem bölümünde açıklanır). Kapasite kaybı ve CBAM doğrudan karşılaştırılır; CBAM ortalaması sağlam ürünle ağırlıklı. Kutular `min-width: 0` ile eşit genişlikte.
- **Enerji sapması, esnek bütçe:** fiyat sapması = (fiyat − standart fiyat) × kWh; miktar sapması = (kWh − standart kWh) × standart fiyat; standart kWh = önceki 30 vardiyada kütük kg başına kWh × bu vardiyanın kütüğü (hacim farkı sapmaya girmez). Standart fiyat "yıllık standart fiyat (1 Ocak)": 1 Ocak'ta geçerli parametre. "Sapmanın büyük kısmı …" cümlesi yalnızca büyük bileşen |fiyat| + |miktar|'ın 2/3'ünden fazlaysa yazılır.
- **Fazla firenin bedeli:** alarm tablosunda fazla kg × aşamanın değişken kayıp TL/kg'ı; kapasite kaybı dahil değil. Bu vardiyada aşamanın kusur kaydı yoksa boş.
- **Yöntem ve varsayımlar bölümü:** kısa başlıklı gruplar, iki sütun, 7,5 pt; her madde "–" ile başlayan tek fikir (`<ul>/<li>`, asılı girinti). İçerik: değişken kayıp tanımı, hurda değeri duyarlılığı (net malzeme payı, fark 1 TL/kg değişince kayıp, hurda kütüğün %80'i olsaydı değişim), kapasite kaybının "teorik üst sınır" açıklaması, tedarik zinciri ve metal kaybının ergitme kaybı oranı duyarlılığı, karbon göstergelerinin tanımı, karşılaştırma kuralı, kontrol grafiği ve veri. Parametre değerleri 4. sayfadaki tabloda.
- **Senaryo (`analiz/senaryo.py`, `POST /senaryo`, 10. adım):** model "sağlam ürün sabit": talep aynı, ürün daha az kütükle yapılır; Δ kg daha az fire = Δ kg daha az kütük ve hurda, o kaleme kadarki (dahil) enerji ve malzeme harcanmaz; diğer kalemlerin kg'ı sabit (ikinci dereceden etki yok sayıldı). Tasarruf = Δ kg × kalemin kg başına değerleri (rapordaki ayrıntı tablosu); kütle akışı yeniden hesaplanmaz. Değişiklik türleri yapısal / aşama / sebep (`sebep_id`; payı sebep kg ÷ aşamanın kusur kg'ı); oran 0 < x ≤ 1; aynı kalem iki kez ya da aşama + aynı aşamanın sebebi birlikte istenirse 422 (`GecersizIstek`; veri hataları 500 kalır). Taban: tarih aralığı ya da son 120 vardiya; bütün taban vardiyaları tek `fiyat_tarihi`'nin parametreleriyle (varsayılan tabanın son vardiyası; `vardiya_bedelleri(parametre_tarihi=...)`). Yıllık = vardiya başına ortalama × `yillik_vardiya_sayisi`. Cevapta taban yıllık değişken ve kapasite kaybı, tasarrufun yıllık değişken kayba oranı, CBAM ve karbon ayak izi önce/sonra (payda sabit). Kapasite kazancı ayrı blokta, değişkenle toplanmaz, ROI'ye girmez; birleşik istekte birlikte hesaplanır (oran doğrusal değil). ROI: iskontosuz basit geri ödeme (ay) ve yıllık getiri oranı; paranın zaman değeri ve işletme maliyeti dahil değil (NPV/IRR v4'te). Sonuç veritabanına yazılmaz.
- **Bulgu (gerçek veri, 10b; son 120 vardiya 8 Nisan – 30 Haziran, 30 Haziran fiyatları):** yıllık değişken kayıp 66,9 milyon TL, kapasite kaybı 28,8 milyon TL. Yapısal fire %10 azalırsa yıllık 4,93 milyon TL (değişken kaybın %7,4'ü), 185 t kütük, CBAM −0,033 kg/kg; 500 bin TL yatırım 1,2 ayda döner. Kabarcık %50 azalırsa 406 bin TL (%0,6). Yapısal firenin ağırlığı kontrol grafiklerinin izlemediği yerde: 7c ve 8b bulgularıyla aynı yön.
- **README ve belgeler (13. adım, sadeleştirmede güncellendi):** README portfolyo için sade, ayrıntı `docs/` altında: `veri_ve_veritabani.md` (veri üretimi, gizli gerçekler, erDiagram, migrasyon sistemi, örnek sorgular), `yontem.md` (bütün formüller, Laney p′ alarm tablosu, duyarlılık), `parametreler.md` (üretilen tablo), `senaryo_api.md`, `rapor_tasarimi.md` (sayfalar, tasarım ilkeleri), `kurulum.md` (ayrıntılı kurulum, rapor üretme, n8n içe aktarma, görsel üretme). Lisans MIT (`LICENSE`); Inter OFL.
- **README sadeleştirmesi (v2.1 sonrası):** README'de formül yok (hepsi `docs/yontem.md`'de). Bölümler: giriş (sentetik veri ilk paragrafta, üç soru, iki çıktı), Örnek çıktılar (Vardiya raporu; Senaryo analizi sayfası + küçük `api_docs.png`), Bulgular (5 madde), Mimari, Teknolojiler (her biri projedeki rolüyle tek ifade; işe alım taramaları için), Rapor nasıl okunur (durum tablosu, renk kuralı), Veri ve rotalar (`### Rotalar` başlığı korunur: docs'tan `README.md#rotalar` bağlantısı), Yöntem (Neden Laney p′ + `p_ve_laney_p.png`, Kaybın bedeli, Senaryo; kısa metin + docs bağlantısı), Otomasyon, Kurulum (kısa), Proje yapısı ve testler, Sınırlamalar, Lisans. İçindekiler yok (GitHub üretir). Mermaid: mimari ve rotalar (README), erDiagram (veri sayfası); n8n akış şeması kaldırıldı. Kural: gerçek ekran görüntüsü olan bir şey ayrıca şemayla tekrar gösterilmez. Yazım "CO2".
- **Görseller ve sayılar (`docs/gorselleri_uret.py`):** tekrar çalıştırılabilir, veritabanından yalnızca okur, analiz fonksiyonlarını çağırır (hesap tekrar yazılmaz). Üretir: `docs/gorseller/rapor_sayfa_1..4.png` (20260311-gunduz) ve `p_ve_laney_p.png` (her vardiyada yalnızca geçmişle, düz p = σ_z'siz); `docs/uretilen/sayilar.json` (her sayı değer, metin ve kaynakla); README'deki `<!-- uret:rotalar -->` bloğu (`rota_asamalari`'ndan tek mermaid şeması) ve `docs/parametreler.md`'deki `<!-- uret:parametreler -->` bloğu (bütün parametre satırları; kaynağında "varsayım" geçen ✓, ham URL'ler "[kaynak](url)"). Blok dışındaki metne dokunmaz. README'deki sayılar elle yazılır ama `sayilar.json`'daki değerlerdir. `pypdfium2` (PDF→PNG) yalnızca `requirements-docs.txt`'de, Docker imajında değil. Sadeleştirmede kütle akışı, kabarcık, kalem, zam, CO2, v1–v2 ve e-posta görselleri kaldırıldı. README'nin "Bulgular" bölümünde 5 bulgu (yapısal fire payı, düz p 121 / Laney p′ 4, Mart kabarcık, zam kaynağı, senaryo farkı); CO2 payı, kg başına en pahalı fire ve hurda duyarlılığı `docs/yontem.md`'de.
- **Ekran görüntüleri:** kullanıcı verir, `docs/gorseller/ekran/` altında (`eposta.png`, `n8n_akisi.png`, `api_docs.png`, `senaryo_sayfasi.png`; isteğe bağlı `api_senaryo.png` ve `ci.png` için README'de yer kalmadı). Script bu klasöre hiç dokunmaz.
- **v1 sayıları `docs/yontem.md`'de** (sadeleştirmeden önce README'deydi): v1 verisi güncel veritabanında yok; worktree/erp_v1 ile yeniden hesaplanmadı. `sayilar.json`'da kaynak "CLAUDE.md, v1.0 etiketi" (düz p 54/258, Laney p′ 0/258, bütün dönem tek grafik); belgede "`v1.0` etiketiyle yeniden üretilebilir". Karşılaştırma için v2'de aynı yöntemle düz p 137/258 hesaplanır.
- **Senaryo "azami yatırım" çerçevesiyle** (tablo `docs/senaryo_api.md`'de; README'de Bulgular'ın 5. maddesi ve senaryo sayfası açıklaması): tabloda geri ödeme yerine "1 yılda geri dönecek azami yatırım" (= yıllık tasarruf); yatırım tutarı verilmezse sonuç harcanabilecek azami tutar olarak okunur.
- **Belge dili:** kod ve komut adları dışında "migrasyon", "kimlik bilgisi" (migration, credential değil); n8n düğüm adları arayüzdeki gibi İngilizce. 4 Nisan için "zam oranı gerçek (EPDK), taban fiyat varsayım" ayrımı yazılır. README'de n8n hata bildirimi e-postasının henüz olmadığı sınırlama olarak geçer.
- **Belirli vardiyanın raporu ve cevap modelleri (14. adım):** `POST /vardiya-raporu` isteğe bağlı gövde alır: `{"tarih": "2026-03-11", "vardiya_tipi": "gunduz"}` (alan adları `vardiyalar` tablosundaki gibi; fazla ya da yanlış adlı alan `extra="forbid"` ile 422). Gövdesiz davranış aynı (sıradaki vardiya, `vardiya_raporlari`'na yazılır). Gövdeyle: o vardiyanın raporu yeniden üretilir, PDF `raporlar/cikti/`'ye de yazılır ama `vardiya_raporlari`'na hiçbir şey yazılmaz (hata durumunda da); `siradaki_vardiyayi_bul` çağrılmaz, otomatik akış etkilenmez. Olmayan vardiya 404 (`vardiyalari_oku` ile kontrol), geçersiz biçim 422 (Pydantic). Cevaplar Pydantic modelleriyle (`VardiyaRaporu | VardiyaKalmadi`, 404 `Hata`, 500 `RaporHatasi`; `SenaryoCevabi` ve alt modelleri); /docs'ta gerçek şema görünür. FastAPI modelde olmayan alanı attığı için test, `/senaryo` cevabının anahtar yollarının `senaryo_hesapla` çıktısıyla birebir aynı olduğunu kontrol eder. Docstring'ler /docs açıklaması olduğu için kullanıcıya yönelik; "düz def (async değil)" gibi uygulama notları modül docstring'inde ve yorumlarda. n8n akış dosyası değişmedi. Gerçek veride denendi: 11 Mart gündüz gövdeli istekte `vardiya_raporlari` satır sayısı ve sıradaki vardiya değişmedi.
- **Healthcheck `-h localhost`:** ilk kurulumda 01/02'yi çalıştıran geçici sunucu yalnızca Unix soketini dinler; `-h` olmadan o sırada "healthy" denir ve TCP ile bağlanan `migrasyon` reddedilir.

v1 kararları ve gerekçeleri:

- **Laney p′:** v1 verisinde düz p-grafiği 54/258 yanlış alarm verdi, Laney p′ 0 (v2 verisi için bkz. v2 kararları).
- **Yalnızca geçmiş veri:** kontrol sınırları yalnızca raporlanan vardiya ve öncesiyle hesaplanır (rapor anında gelecek bilinmez); 20 vardiyadan kısa geçmişte alarm verilmez.
- **Sebep bazında Laney p′:** Mart kabarcık artışı toplam oranda görünmüyor, sebep düzeyinde görünüyor.
- **Grafikler matplotlib:** Plotly değil, çünkü PDF'te etkileşim yok ve Kaleido Chrome istiyor. Zincir: matplotlib → Jinja2 → WeasyPrint.
- **Rapor düzeni:** v1'de en fazla 2 sayfa (v2'de sabit 4, bkz. v2 kararları); bölümler çerçeveli ve sayfa arasında bölünmez; Pareto aşama bazında (sebep düzeyinde dağılım çok düz; v2'de kg grafiği yerine TL tablosu). Renkler `analiz/renkler.py`'de (IBCS yaklaşımı: renk yalnızca anlam taşıdığı yerde). Özet kutularında ok renkleri "iyi yön" mantığıyla. Font Inter, repoya gömülü (Windows ve Docker'da aynı görünüm).
- **Yorumlar kurallarla üretilir** (`analiz/yorumlar.py`, LLM yok): yalnızca "ne oldu"yu söyler, neden tahmini yapmaz; her kural test edilir.
- **Fazla fire merkez çizgiye göre:** kusurlu kg − merkez çizgi × pres çıkışı (üst sınıra göre hesap fazlayı küçük gösterir).
- **Geçmiş azken sınırsız grafik:** 20 vardiya eşiği değişmez, ama toplam grafik yine çizilir: yalnızca oran çizgisi ve "bu vardiya" halkası (bant, merkez, alarm noktası yok); başlık "Kusur fire oranı (eldeki N vardiya)", yorum sınırların ne zaman hesaplanacağını söyler. Sebep grafikleri bu durumda yok.
- **Servis (`analiz/servis.py`):** v1'de tek uç nokta `POST /vardiya-raporu` (v2'de `/senaryo` ve gövdeli istek, bkz. v2 kararları); `basarili` satırı olmayan en eski vardiyayı (tarih, sonra gündüz/gece) raporlar, sonucu `basarili`/`hata` olarak `vardiya_raporlari`'na yazar. Hata veren vardiya atlanmaz, sonraki çağrıda yeniden denenir. Vardiya kalmadıysa 200 + `{"vardiya_kodu": null, "mesaj": ...}`.
- **Cevap JSON + base64:** PDF ham dosya yerine JSON içinde base64 döner (`vardiya_kodu`, `durum`, `pdf_dosya_adi`, `pdf_base64`, v2'de `eposta`); HTTP başlıkları Türkçe karakter taşıyamadığı için tek JSON daha basit. n8n'de "Convert to File" ile eke dönüşür.
- **`pdf_yolu` proje klasörüne göre**, `/` ile (`raporlar/cikti/<kod>.pdf`): Windows'ta ve Docker'da aynı biçim.
- **`opentelemetry-api<1.46` sabit:** FastAPI 0.165, 1.46'daki `get_logger` imza değişikliğiyle uyumsuz (her istek TypeError verir). FastAPI düzeltilince kaldırılabilir.
- **Loglama:** genel seviye WARNING (WeasyPrint'in adım logları gizli), servisin kendi logger'ı INFO.
- **Dockerfile:** `python:3.14-slim` (bilgisayardaki sürüm); sistem paketleri yalnızca WeasyPrint belgelerindeki en az liste (`libpango-1.0-0`, `libpangoft2-1.0-0`, `libharfbuzz-subset0`) + `tzdata` (yoksa `TZ` çalışmaz, rapor saati UTC olur). Sistem fontu yok: şablondaki bütün karakterler repodaki Inter'de var. uvicorn `0.0.0.0:8000`. `.dockerignore` `.env`'i imaja sokmaz.
- **Veritabanı adresi ortam değişkeninden:** `motor_olustur`, `VERITABANI_SUNUCUSU` / `VERITABANI_PORTU` okur; yoksa `localhost:5433` (bilgisayar). Compose `postgres:5432` verir. Bunlar şifre olmadığı için `.env`'de değil, `docker-compose.yml`'de. `veri_uretici/uret.py` kendi sabitini kullanır (yalnızca bilgisayardan çalışır).
- **Healthcheck:** postgres'te `pg_isready -h localhost` (v2'de `-h` eklendi, bkz. v2 kararları); `analiz` `service_healthy` olunca başlar.
- **`raporlar/cikti` bağlama:** konteynerdeki `/uygulama/raporlar/cikti` bilgisayardaki klasöre bağlı; PDF'ler bilgisayarda görünür, `pdf_yolu` iki ortamda aynı.
- **n8n sürümü sabit (`3.4.4`):** beklenmedik sürüm değişikliği olmasın diye (bkz. OpenTelemetry sorunu). Saat dilimi `TZ` ve `GENERIC_TIMEZONE` = Europe/Istanbul; veri `n8n_data` volume'ünde.

- **n8n akışı (`n8n/vardiya_fire_raporu.json`, v1.0):** Schedule Trigger (`0 8,20 * * *`, vardiya bitişleri) → HTTP Request (`POST http://analiz:8000/vardiya-raporu`, zaman aşımı 60 sn; `localhost` değil, konteynerde localhost n8n'in kendisi) → IF (`vardiya_kodu` boş değil; boşsa akış durur) → Convert to File (`pdf_base64` → binary, dosya adı `pdf_dosya_adi`) → Send Email (SMTP, PDF ekli; v2'de biçim "Both": konu, düz metin ve HTML `$('HTTP Request').item.json.eposta`'dan; `$json` Convert to File'ın çıktısı olduğu için HTTP düğümüne adla başvurulur). Elle çalıştırma n8n'deki "Execute workflow" ile. Servis 500 dönerse HTTP düğümü hata verir, e-posta gitmez; hata n8n'in çalışma geçmişinde görünür.
- **Repodaki akış dosyası temizdir:** e-posta adresleri yer tutucu (`rapor@ornek.com`, `yonetici@ornek.com`); SMTP şifresi dosyada yok (n8n credential'ları kendi veritabanında şifreli tutar, dışa aktarmaz).

## Sonraki adımlar için notlar

- **Akışı içe aktarırken:** n8n → Import from File; SMTP credential'ını yeniden oluştur (sunucu, port, kullanıcı, uygulama şifresi) ve Send Email düğümünde seç (dosyadaki credential kimliği başka kurulumda geçersizdir); From/To'ya gerçek adresleri gir; akışı publish et.
- **README güncel (13. adım):** README ve `docs/` değişikliği yine kullanıcı onayıyla. Sayı değişirse önce `python docs/gorselleri_uret.py` (requirements-docs.txt), sonra README'deki sayılar `sayilar.json`'a göre güncellenir.
- **n8n yayında:** akış "v2.0" sürüm adıyla yayınlandı; zamanlayıcı 08:00 ve 20:00'de sıradaki vardiyayı raporlayıp `vardiya_raporlari`'na yazar. Yalnızca veritabanı ve servis için: `docker compose up -d --build postgres migrasyon analiz`.
- **v1 verisi ve raporları:** yedek `$HOME\yedekler\erp_v1_veri.dump` (repo dışında, silinmez); v1 PDF'leri `raporlar/cikti_v1/` (git dışı).
- **Çalıştırma:** `docker compose up -d --build`; arayüzler `localhost:8000/docs` ve `localhost:5678`. `migrasyon` için `docker compose ps -a`'da "Exited (0)" normaldir; logu `docker compose logs migrasyon`. Konteyner açıkken bilgisayarda ayrıca uvicorn başlatılırsa 8000 portu çakışır.
- **Windows geliştirme ortamı:** WeasyPrint için MSYS2 + Pango kurulu, `WEASYPRINT_DLL_DIRECTORIES` (`C:\msys64\mingw64\bin`) tanımlı. Testler: `python -m pytest`; örnek rapor: `python -m analiz.rapor 20260310-gunduz` (çıktı `raporlar/cikti/`); servis: `uvicorn analiz.servis:uygulama` (deneme sayfası `/docs`). Veri üreteci `vardiya_raporlari`'nı boşaltır (eski raporlar eski veriyle üretilmişti); `python -m analiz.rapor` tabloya yazmaz, yalnızca servis yazar.
- **Veritabanı kontrolleri (Windows):** kullanıcıya kontrol sorgusu pgAdmin'de çalıştırılacak düz SQL olarak verilir. PowerShell 5.1, `docker exec` argümanlarındaki iç içe çift tırnakları siler; `psql -c "..."` boş sonuç verir. Komut satırı gerekirse SQL argüman olarak değil stdin'den verilir: `"select ...;" | docker exec -i fire-postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` (ASCII sorgularla denendi; Türkçe karakter PowerShell 5.1'de bozulabilir).
- **v2 ve sonrası:** kapsam, gizli gerçekler ve "bitti" ölçütleri `YOL_HARITASI.md`'de.

## Veritabanı şeması

Rapor tesis vardiyası başına üretilir (günde 2: gündüz ve gece). Bir vardiyada birden fazla pres çalışabilir.

### Dosyalar

- `veritabani/01_sema.sql`: tablolar ve kısıtlar
- `veritabani/02_referans_veriler.sql`: kusur sebepleri
- `veritabani/migrasyonlar/`: v2 ve sonrasındaki şema değişiklikleri; `veritabani/migrasyon_uygula.py` uygular. `01` ve `02` v1 başlangıç şeması olarak dondurulmuştur, değişiklik yalnızca migration ile yapılır.
- **Migration kuralı:** uygulanmış migration dosyası değiştirilmez, düzeltme yeni dosyayla yapılır. Ad biçimi `NNN_ad.sql` (3 haneli numara, küçük harfli snake_case). Dosyada `begin`/`commit` yazılmaz: her dosya, `sema_surumleri` kaydıyla birlikte uygulayıcının açtığı tek transaction'da çalışır.

Bu klasör `docker-compose.yml` içinde konteynerin `/docker-entrypoint-initdb.d` klasörüne bağlanır. PostgreSQL bu dosyaları **yalnızca veritabanı ilk kez oluşturulurken** (volume boşken) ada göre sırayla çalıştırır (`.py` dosyalarını ve alt klasörleri atlar). Şema değişikliği `migrasyonlar/` altına yeni bir dosyayla yapılır; `migrasyon` servisi `docker compose up` sırasında bekleyenleri uygular, veri silinmez. `docker compose down -v` tüm veriyi siler; çalıştırmadan önce kullanıcıya sor.

### Tablolar

| Tablo | Kolonlar |
|---|---|
| `vardiyalar` | `vardiya_kodu` (PK, örnek `20260601-gunduz`), `tarih`, `vardiya_tipi` (gunduz/gece), `ekip` (A/B/C) |
| `pres_calismalari` | `id` (PK), `vardiya_kodu` (FK), `pres` (P1/P2/P3), `urun_ailesi`, `kutuk_giris_kg`, `pres_cikis_kg`, `yapisal_fire_kg`, `rota` (v2: migration 003, 005'ten beri boş olamaz) |
| `rota_asamalari` (v2, migration 003/004) | `rota`, `sira`, `asama`; PK (`rota`, `sira`), bir rota aynı aşamadan bir kez geçer |
| `kusur_sebepleri` | `sebep_id` (PK), `asama`, `sebep_adi` |
| `fire_kayitlari` | `id` (PK), `vardiya_kodu` (FK), `sebep_id` (FK), `kusurlu_kg` |
| `vardiya_raporlari` | `id` (PK), `vardiya_kodu` (FK), `olusturma_zamani`, `durum`, `pdf_yolu` |
| `parametreler` (v2, migration 001) | `id` (PK), `ad`, `asama`, `deger`, `birim`, `aciklama`, `kaynak`, `gecerlilik_baslangic`, `gecerlilik_bitis` |
| `sema_surumleri` (uygulayıcı oluşturur) | `dosya_adi` (PK), `uygulama_zamani` |

### Kısıtlar

- Tüm kg değerleri 0 veya daha büyük.
- `kutuk_giris_kg = pres_cikis_kg + yapisal_fire_kg`

### Varsayım

- Her kusur, profilin üretildiği vardiyaya kaydedilir.

### Rapor sırası

Servis her çağrıda `vardiya_raporlari` tablosunda başarılı kaydı olmayan en eski vardiyayı işler. Böylece aynı vardiya iki kez raporlanmaz.

## Sentetik veri parametreleri

Veri üreteci sabit bir seed kullanır; aynı veri seti her çalıştırmada birebir yeniden oluşur. `vardiya_raporlari` tablosu üretilmez, onu analiz servisi doldurur.

### vardiyalar
- Dönem: 1 Ocak – 30 Haziran 2026, yalnızca hafta içi (pazartesi-cuma).
- Her gün 2 vardiya: gündüz (08-20) ve gece (20-08). Gece vardiyası başladığı günün tarihini taşır.
- Ekip rotasyonu haftalıktır. ISO hafta numarası n için gece ekibi = [A, B, C][n mod 3], gündüz ekibi = [A, B, C][(n+1) mod 3]; kalan ekip izindedir.

### pres_calismalari
- Her vardiyada P1 ve P2 çalışır. Nisan-Haziran yoğun döneminde vardiyaların %50'sinde P3 de çalışır.
- Ürün ailesi her pres çalışması için eşit olasılıkla seçilir:

| urun_ailesi | İdeal hız (kg/saat, net profil) |
|---|---|
| Kapı-pencere | 1100 |
| Cephe | 1300 |
| Küpeşte/hareketli cam | 900 |

- Rota (son işlem) her pres çalışması için ürün ailesinden bağımsız seçilir: Toz boya %60, Ahşap desen %10, Eloksal %20, Polisaj %10. Rotaların aşamaları `rota_asamalari`'nda (004). Rota ayrı bir rastgele akıştan çekilir (`ROTA_TOHUMU = [42, 1]`); ana akış rota çekmediği için pres değerleri v1 ile aynıdır.
- Pres çıkışı: `pres_cikis_kg = ideal_hiz × 11 saat × kullanim_orani`
  - 11 saat: 12 saatlik vardiyadan 60 dk mola düşülmüş süre.
  - `kullanim_orani` üniform %55-80. Bu oran kalıp değişimi, arıza ve yavaş çalışma gibi bütün kayıpları tek bir sayıda toplar.
- Kütük girişi: `kutuk_giris_kg = pres_cikis_kg / (1 − yapisal_fire_orani)`. `yapisal_fire_orani` üniform %12-18.
- Yuvarlama: `pres_cikis_kg` ve `kutuk_giris_kg` 1 ondalık basamağa yuvarlanır. `yapisal_fire_kg` en son, ikisinin farkı olarak hesaplanır. Böylece kütle dengesi kısıtı yuvarlama yüzünden ihlal edilmez.

### fire_kayitlari
- Her vardiyada, aşaması o vardiyada çalışan (en az bir pres çalışmasının rotasında bulunan) her sebep için bir kayıt üretilir. Aşama çalışmadıysa kayıt yazılmaz (0 değil).
- `kusurlu_kg = sebebin aşamasına giren kg × sebep oranı × rastgele çarpan`, 1 ondalık basamağa yuvarlanır.
  - Aşamaya giren kg: rotası o aşamadan geçen pres çalışmalarının `pres_cikis_kg` toplamı.
  - Sebep oranı: aşama oranı ÷ aşamadan geçen rotaların toplam payı, sonra aşamadaki sebep sayısına eşit bölünür. Ölçekleme, aşamanın toplam pres çıkışına göre katkısını v1'deki gibi tutar (toplam ≈ %5).
  - Rastgele çarpan: üniform 0,5-1,5. Kayıt yazılmasa da her (vardiya, sebep) çifti için çekilir; böylece ana akış v1 ile hizalı kalır.
- Aşama oranları (aşamanın toplam pres çıkışına göre katkısı, toplam %5):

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

### Kasıtlı örüntü (analizde bulunmalı, README'de açıkça belirtilecek)
- Mart ayında toz boyada kabarcık oranı 2,5 kat.

### Kaynaklar
- Oberhausen, Zhu & Cooper (2022), Resources, Conservation & Recycling 179: baskı sonu kütüğün %5-15'i, kütükten profile verim %76-82 — https://par.nsf.gov/servlets/purl/10346838
- Kalıp değişimi manuel sistemlerde 30-60 dk — https://mkaluprofile.com/aluminum-extrusion-machine/
- Boya red oranları — https://www.pcimag.com/articles/93797-when-good-parts-coat-bad-stripping-reject-components-to-salvage-profits
