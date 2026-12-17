# zirdeli

[**English**](README.md) · [Hızlı başlangıç](#hızlı-başlangıç) · [Web portalı](#web-portalı) · [Rapor biçimleri](#rapor-biçimleri) · [CLI seçenekleri](#seçenek-özeti)

HTTP ve HTTPS yanıt sürelerini ölçün, hataları anlık izleyin ve her testi ayrı bir raporda inceleyin. Yerel portalı Türkçe veya İngilizce kullanabilirsiniz.

**Yalnızca sahibi olduğunuz veya açıkça test izni aldığınız sistemlerde kullanın.**

## Hızlı başlangıç

Python 3.11 veya daha yeni bir sürümle terminalde şu komutları çalıştırın.

```bash
git clone https://github.com/cumakurt/zirdeli.git
cd zirdeli
make install
.venv/bin/python -m zirdeli --webgui
```

[Yerel portalı](http://127.0.0.1:8765) açın. Sağ üstteki **TR** ve **EN** düğmeleriyle dil seçin. Tarayıcı seçiminizi hatırlar. Sunucuyu durdurmak için terminalde **Ctrl+C** tuşlarına basın.

![Canlı ekranda sıralı ölçümün yanıt süreleri, p95, HTTP durum kodları ve istemci kaynak kullanımı](docs/screenshots/live-tr.png)

*Ekran görüntüleri örnek verilerle hazırlandı. Canlı ekranında 100 istek planlanan bir testin ilk 64 yanıtını görüyorsunuz.*

---

## Geliştirici

**Cuma KURT** – cumakurt@gmail.com  
https://www.linkedin.com/in/cuma-kurt-34414917/  
https://github.com/cumakurt/zirdeli

---

## Gereksinimler

- Python 3.11+
- Yapılandırma: `config.yaml` (isteğe bağlı) veya ortam değişkenleri `ZIRDELI_*`
- **brotli**: `Content-Encoding: br` kullanan siteler için (bağımlılıklarda dahil)

## Kurulum

```bash
./install.sh
```

Betik `.venv` oluşturur, bağımlılıkları kurar ve `reports/` ile `.zirdeli_data/` dizinlerini hazırlar. Mevcut `.env` dosyanızı korur. Dosya yoksa geçerli ayarlarla oluşturur. Test araçları için `./install.sh --dev` kullanabilirsiniz.

İsterseniz `make install` veya `pip install -e .` de kullanabilirsiniz. Tüm hedefler için aşağıdaki [Makefile](#makefile) bölümüne bakın.

---

## Kullanım

### Web portalı

#### Test

Test izniniz olan tek bir HTTP veya HTTPS adresi girin. Hazır bir profil seçin, istek sayısıyla süre sınırını kontrol edin ve yetkinizi onaylayın. **Testi başlat** sizi Canlı ekranına götürür. Portal yalnızca girdiğiniz URL’yi ölçer, siteyi taramaz.

![Test formunda seçili Orta profili, 100 istek ve 120 saniyelik süre sınırı](docs/screenshots/test-tr.png)

| Portal modu | Sınırlar ve durma koşulları |
| --- | --- |
| Sıralı ölçüm | 1–10.000 istek seçebilirsiniz. Varsayılan ayar 10 istek ve 60 saniyedir. İstemci istekler arasında bir saniye bekler ve yönlendirmeleri izlemez. İlk hatada, istek sayısına ulaşınca veya süre dolunca test biter. |
| Aggressive ve Force | Süre sınırı iki modda da geçerlidir. Portal aynı anda en fazla iki bağlantıya ve herhangi bir saniyelik aralıkta en fazla beş HTTP gönderimine izin verir. Formda veya sunucunun `stress.max_rps` ayarında daha düşük bir sınır varsa o uygulanır. |

#### Canlı

- **Deneme**, **HTTP gönderimi** ve **Tam yanıt** farklı olayları sayar. Yeniden deneme veya yönlendirme ek bir HTTP gönderimine yol açabilir. İstemci yanıt gövdesinin tamamını okuduğunda tam yanıt sayacı artar.
- **p95**, kaydedilen yanıtların %95’inin aşmadığı süreyi gösterir. Zaman aşımı, DNS ve TLS hatalarını ayrı sayaçlardan izleyebilirsiniz.
- CPU ve bellek (RSS) değerleri portal işlemine aittir. Aktarım hızları ve düşen paket sayaçları test makinesinin tüm trafiğini kapsar. Bu değerlerden hedefe giden yoldaki paket kaybı hesaplanamaz. Çok kısa testlerde CPU veya hız örneği bulunmayabilir.

**Durdur** testi bitirir ve o ana kadarki ölçümleri kaydeder. Sunucu tarayıcı bağlantısının kesildiğini algıladığında da testi durdurur. **Ekranı temizle** yalnızca açık olan Canlı veya Analiz görünümünü temizler. Kayıtlı raporlar korunur. Test sürüyorsa yeni ölçümler ve toplam sayaçlar tekrar görünür.

#### Analiz

**Test seçin** listesinden hedefe, başlangıç zamanına ve moda göre kayıtlı bir test açın. Örnekte 363 denemenin 361’ine yanıt alınmış, ikisi zaman aşımına uğramış. HTTP hata yanıtları da yanıt oranına dahildir. Gecikme yüzdeliklerini değerlendirirken durum kodlarını da inceleyin.

![Analiz ekranında kayıtlı test seçimi, indirme bağlantıları, yanıt oranı ve gecikme yüzdelikleri](docs/screenshots/analysis-tr.png)

#### Raporlar

Listeyi hedefe, tarihe veya moda göre filtreleyin. Aynı URL için yapılan tekrarlar dahil her test ayrı satırda görünür. **İncele** seçili testin analizini açar. Satırdaki üç indirme bağlantısı o teste aittir.

![Farklı hedefler ve aynı sağlık denetimi adresine ait iki ayrı testin listelendiği Raporlar ekranı](docs/screenshots/reports-tr.png)

**Sil** seçili testin HTML, JSON ve PDF dosyalarıyla birlikte SQLite kaydını da kaldırır. Raporu açmak dosyaları değiştirmez.

### Temel komut

Aşağıdaki CLI örnekleri için önce `source .venv/bin/activate` komutuyla sanal ortamı etkinleştirin.

```bash
python -m zirdeli <URL>
```

- **URL** (zorunlu): Hedef alan adının başlangıç URL’i, örn. `https://www.example.com`. Araç yalnızca aynı alan adındaki URL’leri tarar, amplifikasyon analizi yapar, en riskli N URL’i sıralar, stres testi çalıştırır ve HTML, JSON ve PDF rapor üretir.

### Seçenek özeti

| Seçenek | Kısa | Açıklama |
|--------|------|----------|
| `--webgui` | — | Yerel portal sunucusunu başlatır. İsteğe bağlı tek ek seçenek `--config` olur. |
| `--config DOSYA` | `-c` | Belirli bir YAML yapılandırma dosyası kullan |
| `--skip-stress` | — | Yalnızca tarama ve rapor; stres çalıştırma |
| `--fresh` | — | Önbellekteki tarama verisini yoksay, her zaman yeni tarama yap |
| `--stress-mode MOD` | — | `resource_aware` (varsayılan), `max_traffic`, `until_failure`, `ramp_up` |
| `--aggressive` | — | Turbo: yüksek eşzamanlılık, RPS sınırı yok, kill-switch yok (yalnızca yetkili kullanım) |
| `--stress-all-urls` | — | Sadece en üst N değil, keşfedilen tüm URL’lere stres uygula |
| `--force` | `-f` | Zorla mod: until_failure + en zorlu senaryolar, süre sınırı yok; durdurmak için Ctrl+C (yalnızca yetkili) |
| `--accept-responsibility` | — | Yasal onay sorusunu atla (CI / etkileşimsiz ortam); sorumluluğu yine siz kabul ediyorsunuz |
| `--version` | `-v` | Sürümü yazdır ve çık |

---

## Ayrıntılı kullanım örnekleri

### Örnek 1: Tam pipeline (ilk çalıştırma)

Akış: tarama → amplifikasyon → en riskli 100 URL’i sırala → stres (varsayılan 60 sn) → HTML, JSON ve PDF rapor.

```bash
python -m zirdeli https://www.example.com
```

**Ne olur:**

1. **Tarama**: Başlangıç URL’i alınır, aynı alan adındaki bağlantılar (HTML, sitemap, bilinen yollar) keşfedilir; URL başına metrikler (gönderilen/alınan bayt, durum kodları, yanıt süreleri) kaydedilir.
2. **Amplifikasyon**: Her URL için `amplification_ratio = bytes_received / bytes_sent` hesaplanır.
3. **Sıralama**: URL’ler amplifikasyon, yanıt boyutu ve 200 OK kararlılığına göre puanlanır; en üst N (varsayılan 100) tutulur.
4. **Stres**: Varsayılan `duration_sec` (60 sn) boyunca `resource_aware` modda yük testi çalışır (eşzamanlılık CPU/RAM’e göre ayarlanır, RPS sınırı ve kill-switch etkindir).
5. **Rapor**: `reports/report_<hedef>_<YYYYMMDD_HHMMSS>.html`, `.json` ve `.pdf` yazılır.

**Örnek konsol çıktısı:**

```
  zirdeli  –  Resilience & L7 assessment
  Target: https://www.example.com

  Crawl …
  Crawl done: 150 URLs.
  Amplification & rank …
  Ranked: 100 URLs.
  Cache: .zirdeli_data/www_example_com.json
  Stress: 60s, mode=resource_aware …
  Stress  60/60s  ETA 0s  |  Requests  12000  |  RPS  200  |  Errors  0
  Stress done: 12000 requests  |  200 RPS  |  0 errors
  Reports …
  Done: report_www_example_com_20260205_143022.html  |  .json  |  .pdf
```

---

### Örnek 2: Yapılandırma dosyası kullanmak

Varsayılanları bir YAML dosyasıyla geçersiz kılabilirsiniz. Dosya yolu mutlak veya göreli olabilir.

```bash
python -m zirdeli https://www.example.com --config config.yaml
```

**Minimal özel yapılandırma** (`benim_config.yaml`):

```yaml
crawler:
  max_depth: 3
  max_urls_per_domain: 500
stress:
  duration_sec: 30.0
  max_concurrent: 200
reporting:
  top_n_urls: 50
  output_dir: benim_raporlar
```

Çalıştırma:

```bash
python -m zirdeli https://www.example.com -c benim_config.yaml
```

Raporlar `benim_raporlar/` altına yazılır; tarama 500 URL ve derinlik 3 ile sınırlı kalır, stres 30 sn ve en fazla 200 eşzamanlı bağlantı ile çalışır, yalnızca en riskli 50 URL’e stres uygulanır.

---

### Örnek 3: Sadece tarama ve rapor (stres yok)

Yalnızca URL keşfi ve amplifikasyon/sıralama görmek istediğinizde, yük üretmeden kullanabilirsiniz.

```bash
python -m zirdeli https://www.example.com --skip-stress
```

**Kullanım amacı:** Hızlı keşif: Hangi uç noktalar yüksek amplifikasyona sahip, kaç aynı alan adı URL’i var, bağlantı haritası nasıl. Raporda stres metrikleri (RPS, hata, zaman çizelgesi) olmaz.

---

### Örnek 4: Her zaman yeni tarama (önbelleği yoksay)

Varsayılan olarak, bu alan adı için daha önce tarama verisi varsa araç sorar: **Mevcut veriyi kullan? [Y/n]** — varsayılan **Y** (önbelleği kullanıp stres/rapor çalıştır). Yeni tarama yapmak için **n** yazın veya her zaman yeni tarama için `--fresh` kullanın:

```bash
python -m zirdeli https://www.example.com --fresh
```

**Kullanım amacı:** Siteyi güncellediniz ve güncel keşif/metrik istiyorsunuz; veya CI’da çalıştırıyorsunuz ve etkileşimli soru istemiyorsunuz.

---

### Örnek 5: Stres modları

**Varsayılan: resource_aware**

- Eşzamanlılık CPU/RAM’e göre ayarlanır (CPU eşik altındayken artar, RAM eşik üstündeyken azalır).
- RPS sınırı ve kill-switch (yerel RAM çok yükselirse durur) geçerlidir; `--aggressive` kullanılmadıkça.

```bash
python -m zirdeli https://www.example.com
# aynısı:
python -m zirdeli https://www.example.com --stress-mode resource_aware
```

**max_traffic**

- Sabit yüksek eşzamanlılık (`max_concurrent_cap`’e kadar), dinamik ölçekleme yok. İstemciden mümkün olan en yüksek sürekli yükü vermek için kullanın.

```bash
python -m zirdeli https://www.example.com --stress-mode max_traffic
```

**until_failure**

- Hedef hata vermeye başlayana kadar çalışır: hata oranı veya ardışık hatalar yapılandırılan eşiğe ulaştığında durur (örn. `failure_threshold_ratio: 0.5`, `consecutive_failures_to_stop: 10`). “Servis ne zaman bozuluyor?” sorusu için uygundur.

```bash
python -m zirdeli https://www.example.com --stress-mode until_failure
```

**ramp_up**

- RPS’i adım adım artırır (örn. her 30 sn’de +100 RPS) hedef hata vermeye başlayana kadar. Raporda ramp-up son RPS ve kırılma noktası özeti yer alır.

```bash
python -m zirdeli https://www.example.com --stress-mode ramp_up
```

---

### Örnek 6: Agresif mod (yalnızca yetkili kullanım)

Kill-switch ve RPS sınırını kapatır; yüksek eşzamanlılık (örn. 5000+), daha kısa istek zaman aşımı (fail-fast) kullanır. **Yalnızca yetkili hedeflerde kullanın.**

```bash
python -m zirdeli https://www.example.com --aggressive
```

Genelde `--stress-mode max_traffic` veya `until_failure` ile birlikte kullanılır. İsterseniz `config.yaml` içinde `stress:` altında `aggressive: true` da verebilirsiniz.

---

### Örnek 7: Keşfedilen tüm URL’lere stres

Varsayılan olarak yalnızca sıralanan **en üst N** URL’e (örn. 100) stres uygulanır. **Tüm** keşfedilen URL’lere stres uygulamak için:

```bash
python -m zirdeli https://www.example.com --stress-all-urls
```

**Kullanım amacı:** Tüm site üzerinde kapasite testi; sadece “en riskli” N URL değil.

---

### Örnek 8: Seçenekleri birleştirmek

- **Yeni tarama + max_traffic + özel config:**

```bash
python -m zirdeli https://www.example.com --fresh --stress-mode max_traffic --config config.yaml
```

- **Sadece tarama, özel rapor dizini (config ile):**

```yaml
# config.yaml
reporting:
  output_dir: raporlar/production
```

```bash
python -m zirdeli https://www.example.com --skip-stress -c config.yaml
```

- **Sürüm:**

```bash
python -m zirdeli --version
# veya
python -m zirdeli -v
```

- **CI / etkileşimsiz (yasal onay sorusu yok):**

```bash
python -m zirdeli https://www.example.com --accept-responsibility --fresh --skip-stress
```

---

## Tarama önbelleği

- Tarama sonrası veri, alan adı başına `reporting.cache_dir` (varsayılan: `.zirdeli_data`) altında saklanır, örn. `.zirdeli_data/www_example_com.json`.
- Aynı siteyi **`--fresh` olmadan** tekrar çalıştırdığınızda araç sorar: **Mevcut veriyi kullan? [Y/n]** — varsayılan **Y** (önbelleği kullan, stres/rapor çalıştır). Yeni tarama için **n** yazın.
- Soruyu atlayıp her zaman yeni tarama yapmak için `--fresh` kullanın (örn. script’lerde).
- Etkileşimsiz ortamlarda (CI, cron) yasal onay sorusunun çıkmaması için `--accept-responsibility` kullanın; "Kabul? [y/N]" sorulmadan çalışır.

---

## Docker

**Derleme:**

```bash
docker build -t zirdeli .
```

**Temel çalıştırma:**

```bash
docker run --rm zirdeli https://www.example.com
```

**Kaynak sınırları ile çalıştırma (üretimde önerilir):**

```bash
docker run --rm --memory=1g --cpus=1 zirdeli https://www.example.com
```

**Özel config ile çalıştırma (YAML mount):**

```bash
docker run --rm -v "$(pwd)/config.yaml:/app/config.yaml" zirdeli https://www.example.com --config /app/config.yaml
```

**Yeni tarama ve stres atlama:**

```bash
docker run --rm zirdeli https://www.example.com --fresh --skip-stress
```

**Raporların bulunduğunuz dizinde oluşması**

Varsayılan olarak container kendi kullanıcısıyla çalışır; yalnızca `./reports` mount ederseniz yazarken **Permission denied** alabilirsiniz. Raporların bulunduğunuz dizinde oluşması için container'ı **ana makine kullanıcınızla** çalıştırın:

```bash
# Raporların oluşmasını istediğiniz dizinden çalıştırın (örn. ~/projem)
mkdir -p reports .zirdeli_data
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$(pwd)/reports:/app/reports" \
  -v "$(pwd)/.zirdeli_data:/app/.zirdeli_data" \
  zirdeli https://www.example.com --accept-responsibility
```

- `--user "$(id -u):$(id -g)"`: ana makine kullanıcınızla çalıştırır; böylece mount edilen `reports` ve önbellek `.zirdeli_data` yazılabilir olur.
- `-v "$(pwd)/reports:/app/reports"`: uygulama `/app/reports`'a yazar, dosyalar ana makinede `./reports` içinde görünür.
- Çalıştırdıktan sonra `./reports/report_<alan>_<zaman>.html` dosyasını açabilirsiniz.

**Örnek: tek seferde çalıştırma, raporlar bulunduğunuz dizinde**

```bash
mkdir -p reports .zirdeli_data
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$(pwd)/reports:/app/reports" \
  -v "$(pwd)/.zirdeli_data:/app/.zirdeli_data" \
  zirdeli https://www.example.com --accept-responsibility
ls reports/
```

**Özel config ile (config ve raporlar bulunduğunuz dizinde):**

```bash
mkdir -p reports .zirdeli_data
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$(pwd)/config.yaml:/app/config.yaml" \
  -v "$(pwd)/reports:/app/reports" \
  -v "$(pwd)/.zirdeli_data:/app/.zirdeli_data" \
  zirdeli https://www.example.com --config /app/config.yaml --accept-responsibility
```

---

## Makefile

Projede, hızlı kurulum ve raporların bulunduğunuz dizinde oluşacağı Docker çalıştırmaları için bir `Makefile` bulunur.

| Hedef | Açıklama |
|--------|----------|
| `make install` | `.venv` oluşturup paketi yükler (editable) |
| `make install-dev` | Geliştirme bağımlılıklarıyla yükler (pytest, coverage, ruff) |
| `make test` | pytest çalıştırır |
| `make test-cov` | pytest ile kapsam raporu üretir |
| `make docker-build` | Docker imajı `zirdeli` derler |
| `make docker-run` | Docker ile çalıştırır; raporlar bulunduğunuz dizindeki `./reports` içine yazılır |
| `make docker-run-config` | `docker-run` ile aynı; ek olarak `./config.yaml` mount edilir |
| `make clean` | `.venv`, `__pycache__`, `.pytest_cache` siler |

**Makefile ile raporların bulunduğunuz dizinde oluşması:**

```bash
# Raporların oluşmasını istediğiniz dizinden
make docker-build
make docker-run URL=https://www.example.com
# Raporlar ./reports/ içinde oluşur
```

İsteğe bağlı: `make docker-run URL=https://example.com SKIP_STRESS=1` (sadece tarama, stres yok). Bulunduğunuz dizinde `config.yaml` varsa `make docker-run-config` kullanın.

---

## Test

Proje kökünde sanal ortam oluşturup paketi yükleyin: `python -m venv .venv` ve `.venv/bin/pip install -e ".[dev]"`. Ardından:

```bash
# Tüm testler (proje venv: .venv/bin/python -m pytest)
python -m pytest tests/ -v

# Kapsam ile (dev bağımlılıklar: pip install -e ".[dev]")
python -m pytest tests/ -v --cov=src/zirdeli --cov-report=term-missing
```

---

## Yapılandırma

CLI ayarları `config.yaml` veya ortam değişkenleri (`ZIRDELI_CRAWLER_*`, `ZIRDELI_STRESS_*`, `ZIRDELI_REPORT_*`, vb.) ile ayarlanabilir. Varsayılanlar için repodaki `config.yaml` dosyasına bakın.

**Ortam değişkeni örneği:**

```bash
export ZIRDELI_STRESS_DURATION_SEC=120
export ZIRDELI_REPORT_TOP_N_URLS=50
python -m zirdeli https://www.example.com
```

---

## Rapor biçimleri

Her test için `report_synthetic.test_20261217_120000` gibi ortak bir ada sahip üç dosya üretilir. Dosyalar varsayılan olarak `reports/` dizinine yazılır. Başka bir dizin için `--config` ile seçtiğiniz YAML dosyasındaki `reporting.output_dir` değerini değiştirin.

| Biçim | İçerik ve kullanım |
| --- | --- |
| **HTML** | Özetten HTTP sınıflarına, gecikme aralıklarına ve aktarım hızlarına geçebilirsiniz. Zaman verisi varsa **Timeline CSV** ile kayıtlı tüm aralıkları indirebilirsiniz. |
| **PDF** | Vektörel grafikleri yakınlaştırabilir veya yazdırabilirsiniz. Her sayfada ürün logosu ve rapor kimliği bulunur. Eski bir testin yalnızca JSON kaydı varsa PDF indirme sırasında bu kayıttan üretilir. |
| **JSON** | Ayrıntılı istatistikler `breakdown`, portal sayaçları `client_metrics`, özgün zaman aralıkları `stress.request_timeline` alanında bulunur. |

HTML ve PDF raporlarında verisi bulunan her grafik bir kez gösterilir. Zaman çizelgesi tabloları ölçümleri en fazla 36 satırda gruplar. Kapsam yüzdesi, zaman çizelgesine yansıyan isteklerin tüm isteklere oranıdır. Zaman örneği yoksa yalnızca toplamlar gösterilir.

<details>
<summary>Aynı testin HTML özetini ve PDF grafiklerini görüntüle</summary>

![Ürün logosu, yönetici özeti ve Timeline CSV düğmesiyle HTML raporu](docs/screenshots/report-html.png)

![İstek, gecikme, HTTP yanıtları, CPU, RAM ve ağ trafiği grafiklerinin yer aldığı PDF sayfası](docs/screenshots/report-pdf.png)

</details>

---

## Mimari

- **Crawler**: Yalnızca aynı alan adı, URL canonicalization, parametre taşkını ve döngü koruması, isteğe bağlı robots.txt, sitemap ve bilinen yol taraması.
- **Amplifikasyon**: Her URL için `amplification_ratio = bytes_received / bytes_sent`.
- **Skorlama**: Amplifikasyon, yanıt boyutu, kararlı 200 OK ve dinamik içerik potansiyeline göre en üst N URL.
- **Stres**: Birden fazla mod; işçi sayısı URL sayısından bağımsız, maksimum trafik için.
  - **resource_aware** (varsayılan): CPU/RAM’e göre dinamik eşzamanlılık, RPS sınırı, kill-switch, rastgele başlıklar.
  - **max_traffic**: Tam eşzamanlılık (max_concurrent_cap 20k’ya kadar); **aggressive** = turbo (en az 5000 eşzamanlı), RPS sınırı yok, 15 sn fail-fast zaman aşımı.
  - **until_failure**: Hata oranı veya ardışık hatalar eşiğe ulaşana kadar çalışır (hedef düşene kadar).
  - **ramp_up**: Hedef hata vermeye başlayana kadar RPS’i adım adım artırır.
  - Tarama az veya hiç URL bulamazsa stres yine **hedef URL (ana sayfa) üzerinde** çalışır; test atlanmaz.
- **Raporlama** aynı test verilerini HTML, JSON ve PDF biçimlerine aktarır.

---

## Lisans

Bu proje **GNU Genel Kamu Lisansı v3.0 veya sonrası (GPL-3.0-or-later)** ile lisanslanmıştır. Yazılımı GPL koşulları altında kullanabilir, değiştirebilir ve dağıtabilirsiniz. Tam metin için [LICENSE](LICENSE) dosyasına bakın.
