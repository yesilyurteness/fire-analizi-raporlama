// Senaryo analizi sayfası. Hesap yapılmaz: girdiler POST /senaryo'ya gönderilir, cevap
// olduğu gibi gösterilir (yalnızca birim çevirisi: kg → t). Sayılar Türkçe biçimde
// (Intl, "tr-TR": binlik ".", ondalık ","). Metinler textContent ile basılır (HTML kaçışı).
"use strict";

const durum = JSON.parse(document.getElementById("baslangic_durumu").textContent);
const secenekler = durum.secenekler;

const TURLER = [
  ["yapisal", "Yapısal fire"],
  ["asama", "Aşama"],
  ["sebep", "Sebep"],
];
const VARSAYILAN_SATIR = { tur: "yapisal", azalma_orani: 0.1 };

const $ = (id) => document.getElementById(id);

function oge(etiket, ozellikler = {}, cocuklar = []) {
  const e = document.createElement(etiket);
  for (const [ad, deger] of Object.entries(ozellikler)) {
    if (ad === "metin") e.textContent = deger;
    else if (ad === "sinif") e.className = deger;
    else e.setAttribute(ad, deger);
  }
  for (const c of cocuklar) e.append(c);
  return e;
}


// --- 1. Form ---------------------------------------------------------------------------------

function tarihleriDoldur(taban) {
  $("baslangic").value = taban.baslangic;
  $("bitis").value = taban.bitis;
  $("fiyat_tarihi").value = taban.fiyat_tarihi;
}

function tarihSinirlari() {
  const { baslangic, bitis } = secenekler.veri_araligi;
  for (const id of ["baslangic", "bitis"]) {
    $(id).min = baslangic;
    $(id).max = bitis;
  }
}

// "Bitişe kadarki son 120 vardiya": tabanı seçenekler uç noktasına sorar (hesap sunucuda).
async function varsayilanTabaniGetir() {
  const bitis = $("bitis").value;
  const adres = "/senaryo/secenekler" + (bitis ? "?bitis=" + encodeURIComponent(bitis) : "");
  const cevap = await fetch(adres);
  if (!cevap.ok) return hataGoster(await hataMetni(cevap));
  hataGoster(null);
  tarihleriDoldur((await cevap.json()).varsayilan_taban);
}

// Bir değişikliğin kalemi: aynı kalem iki satırda seçilemez (asıl denetim sunucuda).
function kalemAnahtari(d) {
  if (d.tur === "yapisal") return "yapisal";
  return d.tur === "asama" ? "asama:" + d.ad : "sebep:" + d.sebep_id;
}

function kalemSecenekleri(tur) {
  if (tur === "asama") return secenekler.asamalar.map((a) => [a, a]);
  if (tur === "sebep") return secenekler.sebepler.map((s) => [String(s.sebep_id), s.etiket]);
  return [];
}

function satirOlustur(d) {
  const tur = oge("select", { "aria-label": "Tür" },
    TURLER.map(([deger, ad]) => oge("option", { value: deger, metin: ad })));
  const kalem = oge("select", { "aria-label": "Kalem" });
  const kaydirici = oge("input", { type: "range", min: 5, max: 100, step: 5, "aria-label": "Azalma oranı" });
  const oran = oge("span", { sinif: "oran" });
  const sil = oge("button", { type: "button", sinif: "ikincil", metin: "Sil", "aria-label": "Değişikliği sil" });
  const satir = oge("div", { sinif: "degisiklik" }, [tur, kalem, kaydirici, oran, sil]);

  function kalemleriYenile(secili) {
    kalem.replaceChildren(...kalemSecenekleri(tur.value).map(([deger, ad]) => oge("option", { value: deger, metin: ad })));
    // Yapısal firede kalem listesi yok; hücre boş kalır ki kolonlar satırlar arasında hizalı olsun.
    kalem.style.visibility = tur.value === "yapisal" ? "hidden" : "visible";
    if (secili !== undefined) kalem.value = String(secili);
  }

  tur.value = d.tur;
  kalemleriYenile(d.tur === "asama" ? d.ad : d.sebep_id);
  kaydirici.value = Math.round(d.azalma_orani * 100);
  oran.textContent = yuzde(kaydirici.value / 100, 0);

  tur.addEventListener("change", () => { kalemleriYenile(); secimleriGuncelle(); });
  kalem.addEventListener("change", secimleriGuncelle);
  kaydirici.addEventListener("input", () => { oran.textContent = yuzde(kaydirici.value / 100, 0); });
  sil.addEventListener("click", () => { satir.remove(); secimleriGuncelle(); });

  satir.degisiklik = () => {
    const sonuc = { tur: tur.value, azalma_orani: Number(kaydirici.value) / 100 };
    if (tur.value === "asama") sonuc.ad = kalem.value;
    if (tur.value === "sebep") sonuc.sebep_id = Number(kalem.value);
    return sonuc;
  };
  satir.parcalar = { tur, kalem, sil };
  return satir;
}

function satirlar() {
  return [...$("degisiklikler").children];
}

// Başka satırda seçili kalemler pasif; tek satır silinemez.
function secimleriGuncelle() {
  const hepsi = satirlar();
  for (const satir of hepsi) {
    const digerleri = new Set(hepsi.filter((s) => s !== satir).map((s) => kalemAnahtari(s.degisiklik())));
    const { tur, kalem, sil } = satir.parcalar;
    for (const secenek of tur.options) {
      secenek.disabled = secenek.value === "yapisal" && digerleri.has("yapisal");
    }
    for (const secenek of kalem.options) {
      const anahtar = tur.value === "asama" ? "asama:" + secenek.value : "sebep:" + secenek.value;
      secenek.disabled = digerleri.has(anahtar);
    }
    sil.disabled = hepsi.length === 1;
  }
}

function satirEkle(d) {
  $("degisiklikler").append(satirOlustur(d));
  secimleriGuncelle();
}

// Yeni satır: yapısal fire seçili değilse o, seçiliyse henüz seçilmemiş ilk sebep.
function yeniSatir() {
  const secili = new Set(satirlar().map((s) => kalemAnahtari(s.degisiklik())));
  if (!secili.has("yapisal")) return VARSAYILAN_SATIR;
  const sebep = secenekler.sebepler.find((s) => !secili.has("sebep:" + s.sebep_id));
  return sebep ? { tur: "sebep", sebep_id: sebep.sebep_id, azalma_orani: 0.5 } : null;
}

// "500.000" ya da "500000" → 500000; boşsa null; geçersizse NaN.
function yatirimTutari() {
  const metin = $("yatirim").value.trim().replace(/\./g, "").replace(",", ".");
  if (metin === "") return null;
  return /^\d+(\.\d+)?$/.test(metin) ? Number(metin) : NaN;
}

function istekGovdesi() {
  const govde = {
    degisiklikler: satirlar().map((s) => s.degisiklik()),
    baslangic: $("baslangic").value || null,
    bitis: $("bitis").value || null,
    fiyat_tarihi: $("fiyat_tarihi").value || null,
  };
  const yatirim = yatirimTutari();
  if (yatirim !== null) govde.yatirim_tl = yatirim;
  return govde;
}

// 422 cevabı: bizim hatalarımızda detail metindir, şema hatalarında Pydantic listesi.
async function hataMetni(cevap) {
  try {
    const { detail } = await cevap.json();
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((h) => h.msg).join("; ");
  } catch (_) { /* JSON değil */ }
  return "Hesap yapılamadı (HTTP " + cevap.status + ").";
}

function hataGoster(metin) {
  $("hata").hidden = !metin;
  $("hata").textContent = metin || "";
}

async function hesapla(olay) {
  if (olay) olay.preventDefault();
  const govde = istekGovdesi();
  if (Number.isNaN(govde.yatirim_tl) || govde.yatirim_tl === 0) {
    return hataGoster("Yatırım tutarı 0'dan büyük bir sayı olmalı (ör. 500.000).");
  }
  $("hesapla").disabled = true;
  try {
    const cevap = await fetch("/senaryo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(govde),
    });
    if (!cevap.ok) return hataGoster(await hataMetni(cevap));
    hataGoster(null);
    sonucuGoster(await cevap.json());
  } catch (_) {
    hataGoster("Servise ulaşılamadı.");
  } finally {
    $("hesapla").disabled = false;
  }
}


// --- Sayı ve tarih biçimi (yalnızca gösterim; analiz/bicim.py ile aynı kurallar) -------------

// 1234567,891 → "1.234.568" (basamak 0) ya da "1.234.567,89" (basamak 2).
function sayi(deger, basamak = 0) {
  return new Intl.NumberFormat("tr-TR", { minimumFractionDigits: basamak, maximumFractionDigits: basamak })
    .format(deger);
}

// 0,074 → "%7,4".
function yuzde(oran, basamak = 1) {
  return "%" + sayi(oran * 100, basamak);
}

// −0,0331 → "−0,033" (eksi U+2212), 0,5 → "+0,500"; sıfıra yuvarlanan "0,000".
function isaretli(deger, basamak) {
  const yuvarlak = Number(deger.toFixed(basamak));
  if (yuvarlak === 0) return sayi(0, basamak);
  return (deger > 0 ? "+" : "−") + sayi(Math.abs(deger), basamak);
}

// "2026-04-01" → "1 Nisan 2026" (saat dilimi kaymasın diye yerel tarih olarak kurulur).
function tarihMetni(metin) {
  const [y, a, g] = metin.split("-").map(Number);
  return new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", year: "numeric" })
    .format(new Date(y, a - 1, g));
}


// --- 2. Sonuçlar ve kutular --------------------------------------------------------------------

// Tablo satırının hücreleri: [metin, sayı mı].
function etkiHucreleri(etiket, azalma, y) {
  return [
    [etiket, false],
    [azalma === null ? "" : yuzde(azalma, 0), true],
    [sayi(y.degisken_tasarruf_tl), true],
    [yuzde(y.degisken_kaybin_payi), true],
    [sayi(y.fire_kg / 1000, 1), true],          // azalan fire kg = azalan kütük kg
    [sayi(y.elektrik_kwh), true],
    [sayi(y.dogalgaz_kwh), true],
    [sayi(y.co2_tesis_ici_kg / 1000, 1), true],
  ];
}

function tabloSatiri(hucreler, etiket = "td") {
  return oge("tr", {}, hucreler.map(([metin, sayiMi]) => oge(etiket, { sinif: sayiMi ? "sayi" : "", metin })));
}

function sonucTablosu(c) {
  const govde = $("sonuc_tablosu").tBodies[0];
  govde.replaceChildren(...c.degisiklikler.map((d) => tabloSatiri(etkiHucreleri(d.etiket, d.azalma_orani, d.yillik))));
  // Tek değişiklikte toplam satırı aynı satırın tekrarı olurdu.
  $("sonuc_tablosu").tFoot.replaceChildren(
    ...(c.degisiklikler.length > 1 ? [tabloSatiri(etkiHucreleri("Toplam", null, c.toplam.yillik))] : []));
}

function karbonTablosu(toplam) {
  const satirlar = [
    ["Ürün karbon ayak izi (beşikten kapıya)", toplam.karbon_ayak_izi_kg_kg],
    ["CBAM gömülü emisyon tahmini", toplam.cbam_tahmini_kg_kg],
  ];
  $("karbon_tablosu").tBodies[0].replaceChildren(...satirlar.map(([ad, g]) => tabloSatiri([
    [ad, false], [sayi(g.once, 3), true], [sayi(g.sonra, 3), true], [isaretli(g.degisim, 3), true],
  ])));
}

function yatirimKutusu(c) {
  const kutu = $("yatirim_sonucu");
  const tasarruf = c.toplam.yillik.degisken_tasarruf_tl;
  if (c.yatirim === null) {
    // Yatırım verilmediyse yıllık tasarruf, 1 yılda geri dönecek azami yatırımdır.
    kutu.replaceChildren(
      oge("p", { sinif: "buyuk-sayi", metin: sayi(tasarruf) + " TL" }),
      oge("p", { sinif: "dipnot", metin: "1 yılda geri dönecek azami yatırım. Yatırım tutarı girilirse geri ödeme süresi hesaplanır." }));
  } else if (c.yatirim.geri_odeme_suresi_ay === null) {
    kutu.replaceChildren(oge("p", { metin: "Tasarruf yok; geri ödeme süresi hesaplanamaz." }));
  } else {
    kutu.replaceChildren(
      oge("p", { sinif: "buyuk-sayi", metin: sayi(c.yatirim.geri_odeme_suresi_ay, 1) + " ay" }),
      oge("p", { sinif: "dipnot", metin: "Geri ödeme süresi: " + sayi(c.yatirim.tutar_tl) + " TL yatırım, yıllık "
        + sayi(tasarruf) + " TL değişken tasarruf; yıllık getiri " + yuzde(c.yatirim.yillik_getiri_orani) + "." }));
  }
}

function kapasiteKutusu(kapasite) {
  $("kapasite_tutari").textContent = sayi(kapasite.yillik_kazanc_tl) + " TL / yıl";
  $("kapasite_aciklamasi").textContent = kapasite.aciklama;
}

// Notlar: şablondaki sabit not kalır; taban ve varsayım notları her hesapta yeniden yazılır.
function notlar(c) {
  for (const li of $("notlar").querySelectorAll("li.dinamik")) li.remove();
  const t = c.taban;
  const kisaNedeni = t.vardiya_sayisi < secenekler.tam_taban_vardiya_sayisi
    && t.baslangic === secenekler.veri_araligi.baslangic
    ? ` (veri başlangıcı nedeniyle ${secenekler.tam_taban_vardiya_sayisi}'den kısa)` : "";
  const metinler = [
    `Taban: ${tarihMetni(t.baslangic)} – ${tarihMetni(t.bitis)}, ${sayi(t.vardiya_sayisi)} vardiya${kisaNedeni}; `
      + `fiyat tarihi ${tarihMetni(t.fiyat_tarihi)}; yıllık ${sayi(t.yillik_vardiya_sayisi)} vardiya. `
      + `Taban dönemin yıllık değişken kaybı ${sayi(t.yillik_degisken_kayip_tl)} TL.`,
  ];
  const kisaTaban = t.vardiya_sayisi < secenekler.kisa_taban_esigi;
  const kisaUyari = `Taban yalnızca ${sayi(t.vardiya_sayisi)} vardiya; yıllık tahmin birkaç vardiyanın `
    + `dalgalanmasına çok duyarlı.`;
  if (kisaTaban) metinler.push(kisaUyari);
  // Aynı uyarı "Yıllık etki" tablosunun üstünde de (dikkat rengi).
  $("kisa_taban_uyarisi").hidden = !kisaTaban;
  $("kisa_taban_uyarisi").textContent = kisaTaban ? kisaUyari : "";
  metinler.push(c.varsayim);
  $("notlar").append(...metinler.map((metin) => oge("li", { sinif: "dinamik", metin })));
}

function sonucuGoster(c) {
  sonucTablosu(c);
  karbonTablosu(c.toplam);
  yatirimKutusu(c);
  kapasiteKutusu(c.kapasite);
  notlar(c);
  // Tek kalemde grafik tablodaki satırı tekrar eder.
  $("grafik_bolumu").hidden = c.degisiklikler.length < 2;
  grafikCiz(c.degisiklikler);
  $("sonuc").hidden = false;
}


// --- 3. Grafik (SVG, kütüphanesiz) -----------------------------------------------------------

const SVG = "http://www.w3.org/2000/svg";
const GRAFIK = { genislik: 1000, satir: 30, etiket: 320, deger: 130, ust: 4 };

function svgOge(etiket, ozellikler, metin) {
  const e = document.createElementNS(SVG, etiket);
  for (const [ad, deger] of Object.entries(ozellikler)) e.setAttribute(ad, deger);
  if (metin !== undefined) e.textContent = metin;
  return e;
}

// Kalemlere göre yıllık değişken tasarruf: yatay çubuk, büyükten küçüğe. Toplam çubuk olarak
// çizilmez (kalemlerin toplamıdır; tabloda).
function grafikCiz(degisiklikler) {
  const g = GRAFIK;
  const sirali = [...degisiklikler].sort((a, b) => b.yillik.degisken_tasarruf_tl - a.yillik.degisken_tasarruf_tl);
  const enBuyuk = Math.max(...sirali.map((d) => d.yillik.degisken_tasarruf_tl), 0);
  const cubukAlani = g.genislik - g.etiket - g.deger;
  const yukseklik = g.ust * 2 + sirali.length * g.satir;

  const svg = svgOge("svg", { viewBox: `0 0 ${g.genislik} ${yukseklik}`, role: "img",
    "aria-label": "Kalemlere göre yıllık değişken tasarruf" });
  // Sıfır çizgisi: çubukların başladığı yer.
  svg.append(svgOge("line", { class: "eksen", x1: g.etiket, x2: g.etiket, y1: 0, y2: yukseklik }));

  sirali.forEach((d, i) => {
    const tl = d.yillik.degisken_tasarruf_tl;
    const y = g.ust + i * g.satir;
    const uzunluk = enBuyuk > 0 ? (tl / enBuyuk) * cubukAlani : 0;
    const orta = y + g.satir / 2;
    svg.append(
      svgOge("text", { x: g.etiket - 10, y: orta, "text-anchor": "end", "dominant-baseline": "middle" },
        `${d.etiket} (${yuzde(d.azalma_orani, 0)})`),
      svgOge("rect", { class: "cubuk", x: g.etiket, y: y + 6, width: uzunluk, height: g.satir - 12 }),
      svgOge("text", { x: g.etiket + uzunluk + 8, y: orta, "dominant-baseline": "middle" }, sayi(tl) + " TL"),
    );
  });
  $("grafik").replaceChildren(svg);
}


// --- Başlangıç --------------------------------------------------------------------------------

tarihSinirlari();
tarihleriDoldur(secenekler.varsayilan_taban);
satirEkle(durum.on_secim || VARSAYILAN_SATIR);
$("degisiklik_ekle").addEventListener("click", () => {
  const d = yeniSatir();
  if (d) satirEkle(d);
});
$("varsayilan_taban").addEventListener("click", varsayilanTabaniGetir);
$("form").addEventListener("submit", hesapla);
// Bağlantıyla seçili gelen sayfa hemen hesaplar.
if (durum.on_secim) hesapla();
