"""Raporun renk paleti (IBCS yaklaşımı: grafikler nötr, renk yalnızca anlam taşıdığı yerde).

Hem grafikler (matplotlib) hem HTML şablonu bu sözlüğü kullanır; renkler tek
yerden yönetilir. Her renkli öğenin yanında bir simge veya yazılı açıklama bulunur.
"""

RENKLER = {
    "metin": "#1F2937",
    "ana_veri": "#334155",      # kontrol grafiği çizgisi
    "yardimci": "#9CA3AF",      # merkez çizgi, eksenler, gri oklar
    "dipnot": "#6B7280",        # tablo dipnotları: gri, 7 pt'de okunur (beyaz zeminde kontrast ≈ 4,8)
    "bant": "#E5E7EB",          # kontrol bandı dolgusu
    "cerceve": "#D1D5DB",       # bölüm çerçeveleri: bant renginin bir ton koyusu
    "vurgu": "#0E7490",         # bu vardiyanın halkası
    "iyi": "#15803D",
    "dikkat": "#B45309",        # kehribar (sarı beyaz zeminde okunmuyor)
    "kritik": "#B91C1C",        # yalnızca "kontrol dışı" anlamında
    # Durum bandı zeminleri: aynı renklerin beyazla karışmış çok açık tonları.
    "iyi_zemin": "#E8F3EC",
    "dikkat_zemin": "#F8EEE6",
    "kritik_zemin": "#F8E8E8",
    "bilgi_zemin": "#F3F4F6",
}
