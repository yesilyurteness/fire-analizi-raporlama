# Analiz servisi: FastAPI + WeasyPrint. Bilgisayardaki Python sürümüyle aynı.
FROM python:3.14-slim

# WeasyPrint için en az sistem paketi (belgelerdeki Debian listesi: Pango, HarfBuzz).
# tzdata: TZ=Europe/Istanbul'un çalışması için; yoksa rapor saati UTC olur.
# Font gerekmez: Inter repoda (analiz/sablonlar/yazi_tipleri).
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /uygulama

# Önce yalnızca requirements: kod değişince paket katmanı önbellekten gelir.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY analiz ./analiz
# Migration uygulayıcısı ve dosyaları: docker-compose.yml'deki migrasyon servisi
# aynı imajla "python -m veritabani.migrasyon_uygula" çalıştırır.
COPY veritabani ./veritabani

EXPOSE 8000
# 0.0.0.0: konteyner dışından (bilgisayardan, n8n'den) gelen istekleri de dinler.
CMD ["uvicorn", "analiz.servis:uygulama", "--host", "0.0.0.0", "--port", "8000"]
