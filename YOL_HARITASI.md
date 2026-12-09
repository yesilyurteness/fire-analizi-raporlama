# Yol haritası

Her sürüm yöneticinin bir sorusuna cevap verir. Her sürüm kendi başına çalışır hâlde biter ve Git'te etiketlenir. Her yeni veri parçasının içine, analizin bulması gereken bir "gizli gerçek" konur (v1'deki Mart kabarcığı gibi).

| Sürüm | Soru | Tema |
|---|---|---|
| v1 ✓ | Ne oldu? | Fire tespiti ve otomatik vardiya raporu |
| v2 ✓ | Bunun bedeli ne? | Ekonomik ve çevresel etki |
| v2.1 | Azaltırsak ne kazanırız? | Senaryo analizi sayfası |
| v3 | Neden oldu? | Kök neden, tahmin ve üretim performansı |
| v4 | Ne yapmalıyız? | Karar desteği ve yapay zekâ |

## v2: Kaybın bedeli

- **Altyapı:** GitHub Actions ile CI; n8n hata bildirimi; migration yapısı (`veritabani/migrasyonlar/`, veri silmeden şema güncelleme).
- **Veri:** parametre tablosu (ad, değer, birim, kaynak ya da "varsayım", geçerlilik başlangıç/bitiş); her pres çalışmasına son işlem rotası (toz boya / eloksal / polisaj; ürün ailesinden bağımsız pay); kusurlar rotaya göre üretilir.
- **Gizli gerçek:** bir dönem doğalgaz fiyatı artar; aynı fire kg o dönemde daha pahalıya mal olur.
- **Hesaplar:** aşama bazında kütle akışı; kümülatif enerji (elektrik ve doğalgaz ayrı); boşa giden CO2 ve sağlam ürünün kg başına gömülü emisyonu (CBAM göstergesi); maliyet iki ayrı gösterge: değişken kayıp (net malzeme = kütük fiyatı − hurda değeri, enerji, boya/kimyasal; geri ergitme enerjisi ve ergitme kaybı (cürufa giden metal) hurda fiyatının içinde olduğu için TL'ye eklenmez, enerji ve CO2 göstergelerinde "tedarik zincirinde" etiketiyle görünür) ve kapasite kaybı (sabit maliyetler, "fırsat maliyeti" etiketiyle).
- **Senaryo:** kural tabanlı what-if ("toz boya firesi %20 azalırsa"), ROI ve geri ödeme süresi; `POST /senaryo` uç noktası.
- **Rapor:** vardiya raporuna maliyet, enerji, CO2 kutuları ve aşama bazında maliyet Pareto'su.
- **Rapor tasarım turu (senaryodan sonra, README'den önce):** kutuların sadeleştirilmesi; 1. sayfadaki ve son sayfadaki boş alanlar; "Yöntem ve varsayımlar" bölümünün okunaklılığı; altbilginin kısaltılması; görsel hiyerarşi. README'deki örnek rapor görseli bu turdan sonra alınır.
- **Bitti:** her vardiya raporu TL/kWh/CO2 gösteriyor, senaryo uç noktası çalışıyor, testler var, README güncel, `v2.0` etiketi.

## v2.1: Senaryo analizi sayfası

- **Sayfa:** `GET /senaryo-analizi`, FastAPI'nin sunduğu tek HTML sayfası (Jinja2 + düz JavaScript). Hesap yalnızca `POST /senaryo`'da; sayfa girdileri toplar ve sonucu gösterir. Açılır listeler için `GET /senaryo/secenekler`. Streamlit değil (v4'te).
- **Görünüm:** rapordaki renkler ve Inter fontu servisten; grafik kütüphanesiz SVG; dış CDN yok (iç ağda internet olmayabilir).
- **Bağlantı:** raporun 1. sayfasında ve e-postada yönetici değerlendirmesinin altında; alarm veren sebep varsa sayfa o sebep %50 azalmış olarak açılır, taban vardiya tarihine sabit. Adres `SERVIS_ADRESI` ortam değişkeninden.
- **API değişikliği:** `/senaryo`'da yalnızca `bitis` verilirse taban bitişe kadarki son 120 vardiya, fiyat tarihi `bitis`.
- **Güvenlik:** kimlik doğrulama yok, iç ağ için tasarlandı.
- **Bitti:** testler geçiyor (sayfa, seçenekler, ön seçim, rapor ve e-postadaki bağlantı), 258 vardiyanın hepsi hâlâ 4 sayfa, README güncel, `v2.1` etiketi.

## v3: Kaybın nedeni

- **Veri:** proses parametreleri (kütük sıcaklığı, pres hızı, kalıp ömrü, kürleme sıcaklığı, kabin nemi, boya partisi, eloksal banyo sıcaklığı); fire kayıtlarına pres ve rota; kütük partisi ve tedarikçi; duruş ve kalıp değişimi tablosu (devreye alma firesi dahil); dalgalı "ölçülmüş" enerji.
- **Gizli gerçekler:** kabarcık düşük kürleme sıcaklığı ve yüksek nemle artar; kalıp ömrü uzadıkça boyut dışı artar; bir tedarikçinin kütüğünde yapısal fire yüksek; bir dönem fırında enerji kaçağı; uzun kalıp değişiminden sonra devreye alma firesi artar.
- **Analitik:** ML ile fire tahmini (Random Forest, Gradient Boosting; zamana göre train-test); SHAP ile açıklama ("ilişki" olarak, "kesin neden" olarak değil); genişletilmiş what-if; enerji anomalisi (kontrol grafiği, Isolation Forest); OEE; SMED analizi.
- **Karmaya göre düzeltilmiş toplam kontrol grafiği:** her vardiyanın beklenen kusur oranı rota karmasından hesaplanır, gerçek oran onunla kıyaslanır. Gerekçe: v2 doğrulamasında Laney p′ toplam grafiğin verdiği 4 alarmın hepsi tek rotalı vardiyalardan geldi; sinyal süreçten değil ürün karmasından.
- **Yapısal fire izleme ve kütük boyu analizi:** v2'de yapısal fire, tesis içinde boşa giden CO2'nin %69'u çıktı; v3'teki tedarikçi gizli gerçeğiyle birlikte ele alınacak.
- **Rapor:** haftalık/aylık yönetici raporu (n8n, Pazartesi).
- **Teslim güvencesi:** `vardiya_raporlari` kaydı n8n gönderimi başarılı olduktan sonra yazılsın (ör. teslim bildirimi uç noktası) ve n8n'e hata akışı (Error Workflow) eklensin.
- **MLOps:** model dosyası ve meta verisi, aylık yeniden eğitim, model kartı.
- **Bitti:** model gizli ilişkileri buluyor (testle kontrol), haftalık rapor otomatik, OEE hesaplanıyor, `v3.0` etiketi.

## v4: Karar ve eylem

- **AI öneri katmanı:** sentetik kalite el kitabı (kusur nedenleri, kontrol listeleri, 8D); alarmda RAG + LLM taslak eylem önerisi, "AI taslağı, onay bekliyor" etiketiyle; n8n ile onay/ret/düzenle akışı.
- **Aksiyon takibi:** iyileştirme aksiyonları tablosu; önce/sonra analizi (kontrol grafiğiyle doğrulama, gerçekleşen tasarruf).
- **Gizli gerçek:** bir dönemde uygulanan iyileştirmenin etkisi; sistem bu değişimi yakalamalı.
- **Belirsizlik:** Monte Carlo ile tasarruf ve ROI aralıkları; iyileştirme fırsatlarının önceliklendirilmesi. NPV ve iç verim oranı (v2 senaryosu iskontosuz basit geri ödeme verir: paranın zaman değeri ve yatırımın işletme maliyeti dahil değil).
- **Sunum:** Streamlit dashboard (Docker'da); bulut dağıtımı ve demo bağlantısı.
- **Bitti:** taslak öneri ve onay akışı çalışıyor, aksiyon etkisi ölçülüyor, dashboard ve bulut demosu erişilebilir, `v4.0` etiketi.

## Ortak ilkeler

- Varsayımlar koda gömülmez; kaynağı ve geçerlilik tarihiyle parametre tablosunda durur. Emin olunmayan sayı gerçekmiş gibi sunulmaz.
- Hesaplanmış değerler veritabanına yazılmaz; her seferinde kaynak veriden hesaplanır.
- Sentetik veride ML'in bulduğu ilişkiler, veri üretecine konan ilişkilerdir; bu bir bilimsel bulgu değil, analiz zincirinin doğru çalıştığının kanıtıdır ve README'de böyle anlatılır.
