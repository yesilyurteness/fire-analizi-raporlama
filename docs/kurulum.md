# Kurulum ve çalıştırma

[← README](../README.md)

Bu sayfa sistemin kurulumunu, rapor üretmenin yollarını ve n8n akışının içe aktarılmasını anlatır. Kısa kurulum README'dedir.

## Kurulum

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

**Ortam değişkenleri** (`.env.example`):
- `POSTGRES_PASSWORD`: veritabanı şifresi.
- `TESIS_ADI`: e-postada geçen tesis adı (varsayılan "Alüminyum Ekstrüzyon Tesisi").
- `SERVIS_ADRESI`: rapordaki ve e-postadaki senaryo bağlantısının başı (varsayılan `http://localhost:8000`). E-postadaki bağlantının yöneticinin bilgisayarında açılması için iç ağdaki sunucu adı ya da IP yazılmalıdır.

## Rapor üretmek

**Servis nasıl çalışır:** `POST /vardiya-raporu` her çağrıda raporlanmamış en eski vardiyayı işler ve sonucu `vardiya_raporlari` tablosuna yazar. Hata veren vardiya atlanmaz, bir sonraki çağrıda yeniden denenir. Raporlanacak vardiya kalmadıysa cevapta `vardiya_kodu` boştur.

**Sıradaki vardiyanın raporu:** en kolayı `http://localhost:8000/docs` sayfasında `POST /vardiya-raporu` → "Try it out" → "Execute". PDF `raporlar/cikti/` klasörüne de yazılır. Komut satırından:

```powershell
# PowerShell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/vardiya-raporu
```

```bash
# bash
curl -X POST http://localhost:8000/vardiya-raporu
```

Cevap bir JSON'dur: `vardiya_kodu`, `durum`, `pdf_dosya_adi`, PDF'in kendisi base64 olarak (`pdf_base64`) ve e-posta metni (`eposta`: `konu`, `metin`, `html`). Bu yüzden konsolda uzun bir metin görünür; PDF'i açmak için `raporlar/cikti/` klasörüne bakın.

**Belirli bir vardiyanın raporu:** isteğe tarih ve vardiya tipi verilirse o vardiyanın raporu yeniden üretilir. Bu bir yeniden üretimdir: kayıt tutulmaz, otomatik akışın sıradaki vardiyası değişmez. Olmayan vardiya için 404 döner.

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/vardiya-raporu `
  -ContentType "application/json" -Body '{"tarih": "2026-03-11", "vardiya_tipi": "gunduz"}'
```

**Servisi kullanmadan tek bir vardiyanın raporu:** sanal ortam etkinken `python -m analiz.rapor 20260311-gunduz`. Tabloya kayıt yazmaz. Windows'ta WeasyPrint için Pango gerekir (MSYS2).

**Bilmekte yarar olanlar:**
- **Migrasyon:** `migrasyon` servisi tek seferliktir. `docker compose ps -a` çıktısındaki "Exited (0)" normaldir; logu `docker compose logs migrasyon`.
- **PDF'ler** `raporlar/cikti/` klasörüne yazılır.
- **API deneme sayfası:** `http://localhost:8000/docs`.
- **Senaryo analizi sayfası:** `http://localhost:8000/senaryo-analizi`.
- **Port çakışması:** konteyner açıkken bilgisayarda ayrıca uvicorn başlatılırsa 8000 portu çakışır.

## n8n akışı

1. `docker compose up -d n8n` komutunu çalıştırın ve `http://localhost:5678` adresini açın.
2. Import from File ile `n8n/vardiya_fire_raporu.json` dosyasını içe aktarın.
3. Send Email düğümünde SMTP kimlik bilgisi oluşturup seçin; Gmail için uygulama şifresi kullanılır. Dosyadaki kimlik bilgisi bağlantısı başka kurulumda geçersizdir. Şifre n8n'in kendi şifreli deposunda kalır, repoya girmez.
4. From ve To alanlarına gerçek adresleri yazın (dosyada yer tutucu adresler var).
5. Akışı yayınlayın.

**İş bölümü:**
- **n8n:** vardiya bitişlerinde (08:00, 20:00) analiz servisini çağırır, cevaptaki PDF'i ve hazır e-posta metnini gönderir.
- **Servis:** PDF'i base64 olarak ve e-postanın konusunu, düz metnini ve HTML'ini aynı JSON cevapta döndürür.
- **E-posta metni Python'da üretilir** (`analiz/eposta.py`), n8n'de değil. Böylece metin test edilir ve rapordaki cümlelerle aynı kaynaktan gelir.
- **Konu:** yalnızca üst sınır aşımı varsa alarm sayısını taşır ("Vardiya Fire Raporu – 11 Mart 2026 Gündüz (Ekip A) · 1 alarm").
- **Tesis adı:** `TESIS_ADI` ortam değişkeninden okunur.

## README görselleri ve sayıları

```bash
pip install -r requirements-docs.txt
python docs/gorselleri_uret.py
```

Script veritabanından yalnızca okur ve analiz fonksiyonlarını çağırır; hesap tekrar yazılmaz. Şunları yeniden üretir:
- rapor sayfası görselleri ve kontrol grafiği görseli (`docs/gorseller/`);
- `docs/uretilen/sayilar.json`: README'deki her sayı, değeri ve kaynak fonksiyonuyla;
- README'deki rota şeması (`<!-- uret:rotalar -->` bloğu) ve [parametreler.md](parametreler.md)'deki tablo.

Blokların dışındaki metne ve `docs/gorseller/ekran/` altındaki ekran görüntülerine dokunmaz.
