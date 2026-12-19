const labels = {
  title: ["Stres testi", "Stress test"],
  intro: ["HTTP veya HTTPS hedefinizin yük altındaki performansını ölçün.", "Measure how your HTTP or HTTPS endpoint performs under load."],
  settings: ["Test ayarları", "Test settings"],
  target: ["Hedef URL", "Target URL"],
  scope: ["Yalnızca test yetkiniz olan bir yerel ağ veya internet adresi girin.", "Only enter a local or public address you have permission to test."],
  requests: ["İstek sayısı", "Request count"],
  custom: ["Özel", "Custom"],
  rate: ["1–10.000 istek. Sıralı ölçümde istekler arasında 1 saniye beklenir.", "1–10,000 requests. Sequential checks pause one second between requests."],
  seconds: ["Süre (saniye)", "Duration (seconds)"],
  secondsHint: ["Varsayılan sınır 60 saniyedir.", "The default limit is 60 seconds."],
  profiles: ["Hazır profil", "Profile"],
  profileNote: ["Profilin belirlediği istek sayısını, süreyi ve yükü değiştirebilirsiniz.", "You can adjust the request count, duration and load set by the profile."],
  profileStart: ["Başlangıç", "Starter"],
  profileStartHint: ["10 istek · 60 sn", "10 requests · 60 s"],
  profileMedium: ["Orta", "Medium"],
  profileMediumHint: ["100 istek · 120 sn", "100 requests · 120 s"],
  profileHigh: ["Yüksek", "High"],
  profileHighHint: ["Aggressive · 180 sn", "Aggressive · 180 s"],
  profileCritical: ["Kritik", "Critical"],
  profileCriticalHint: ["Force · 300 sn", "Force · 300 s"],
  load: ["Yük profili", "Load profile"],
  aggressive: ["Sınırlı eşzamanlı ölçüm", "Bounded concurrent measurement"],
  maxRps: ["Saniyelik istek sınırı", "Request limit per second"],
  limitNote: ["1–5 istek/sn ve en fazla 2 eşzamanlı bağlantı. Sunucudaki daha düşük sınır geçerlidir.", "1–5 requests/s and at most 2 concurrent connections. A lower server limit takes precedence."],
  client: ["İstemci ve ağ", "Client and network"],
  dispatches: ["HTTP gönderimi", "HTTP dispatches"],
  complete: ["Tam yanıt", "Complete replies"],
  capped: ["Sınır", "Limit"],
  processCPU: ["İşlem CPU", "Process CPU"],
  processRAM: ["Bellek (RSS)", "Memory (RSS)"],
  tx: ["Giden trafik", "Outgoing"],
  rx: ["Gelen trafik", "Incoming"],
  drops: ["Düşen paket (gelen / giden)", "Drops (in / out)"],
  telemetryNote: ["Ağ sayaçları bu makinedeki tüm trafiği kapsar. Hedefe özgü paket kaybı ölçülmez. Yönlendirme ve yeniden denemeler HTTP gönderimlerine dahildir.", "Network counters cover all host traffic. Path packet loss is unknown. HTTP dispatches include redirects and retries."],
  peakReadings: ["En yüksek değerler", "Peak readings"],
  stopError: ["Durdurma onaylanamadı. Tekrar deneyin.", "Stop was not confirmed. Please retry."],
  disconnected: ["Bağlantı kesildi", "Disconnected"],
  shutdown: ["Sunucu durduruldu", "Server shut down"],
  failureLabels: [
    {timeout:"Zaman aşımı", dns:"DNS", tls:"TLS", connection_refused:"Bağlantı reddedildi", connection_reset:"Bağlantı sıfırlandı", connection:"Bağlantı hatası", disconnected:"Bağlantı kesildi", body_limit:"Yanıt boyutu sınırı", payload:"Eksik veya bozuk yanıt", other:"Diğer"},
    {timeout:"Timeout", dns:"DNS", tls:"TLS", connection_refused:"Connection refused", connection_reset:"Connection reset", connection:"Connection error", disconnected:"Disconnected", body_limit:"Body size limit", payload:"Incomplete or invalid body", other:"Other"}
  ],
  force: ["Süre ve trafik sınırları uygulanır", "Time and traffic limits apply"],
  measureHint: ["Sıralı ölçüm ilk hatada, istek sayısına ulaşınca veya süre dolunca durur.", "Sequential checks stop on the first error, at the request count or at the time limit."],
  aggressiveHint: ["CLI stres motoru süre dolana kadar çalışır. İstek sayısı uygulanmaz.", "The CLI stress engine runs until the time limit. Request count is ignored."],
  forceHint: ["Aggressive dahildir. İstek sayısı uygulanmaz. Süre dolunca, hedef yanıt vermezse veya Durdur’a basılınca biter.", "Includes Aggressive and ignores request count. Ends at the time limit, on target failure or when you press Stop."],
  clear: ["Ekranı temizle", "Clear screen"],
  clearHint: ["Kayıtlı raporlar korunur. Devam eden testin yeni verileri ekrana gelir.", "Saved reports are kept. New data from a running test will still appear."],
  sequential: ["Sıralı ölçüm", "Sequential check"],
  actions: ["İşlemler", "Actions"],
  previous: ["Önceki", "Previous"],
  next: ["Sonraki", "Next"],
  selectReport: ["Test seçin", "Select a test"],
  filterReports: ["Hedef, tarih veya mod", "Target, date or mode"],
  currentTest: ["Son test", "Latest test"],
  choose: ["Kayıtlı bir rapor seçin", "Choose a saved report"],
  noMatch: ["Aramanızla eşleşen rapor yok.", "No reports match your search."],
  outcome: ["Yanıt dağılımı", "Response breakdown"],
  missing: ["Yanıtsız", "No reply"],
  latencyBands: ["Yanıt süresi dağılımı", "Latency distribution"],
  coverage: ["Zaman çizelgesine giren istekler", "Requests covered by the timeline"],
  resourceStats: ["Testi çalıştıran sistem", "Test host"],
  average: ["Ortalama", "Mean"],
  median: ["Medyan", "Median"],
  samples: ["Örnek", "Samples"],
  share: ["Pay", "Share"],
  first: ["İlk sn", "First s"],
  last: ["Son sn", "Last s"],
  timeout: ["Zaman aşımı", "Timeout"],
  reset: ["Bağlantı sıfırlama", "Reset"],
  noTimeline: ["Zaman serisi kaydedilmedi. Yalnızca toplamlar gösteriliyor.", "No time series was recorded. Only totals are shown."],
  sentEstimate: ["Gönderilen (tahmini)", "Sent (estimated)"],
  loading: ["Raporlar yükleniyor…", "Loading reports…"],
  stop: ["Durdur", "Stop"],
  stopping: ["Durduruluyor", "Stopping"],
  rpsChart: ["RPS", "RPS"],
  stoppedUser: ["Kullanıcı durdurdu", "Stopped by user"],
  stoppedDuration: ["Süre doldu", "Duration reached"],
  stoppedErrors: ["Hata eşiği", "Error threshold"],
  stoppedConsecutive: ["Ardışık hatalar", "Consecutive failures"],
  stoppedRamp: ["Hedef başarısız oldu", "Target failed"],
  legal: ["Bu hedefi test etme yetkim var ve tüm yasal sorumluluğu kabul ediyorum.", "I have permission to test this target and accept full legal responsibility."],
  start: ["Testi başlat", "Start test"],
  running: ["Test sürüyor", "Running"],
  ready: ["Hazır", "Ready"],
  done: ["Tamamlandı", "Completed"],
  failed: ["Hata nedeniyle durdu", "Stopped on error"],
  invalid: ["Geçersiz URL", "Invalid URL"],
  invalidCount: ["İstek sayısı 1 ile 10000 arasında olmalı", "Request count must be from 1 to 10000"],
  invalidSeconds: ["Süre 1 ile 86400 saniye arasında olmalı", "Duration must be from 1 to 86400 seconds"],
  busy: ["Başka bir test sürüyor", "Another test is running"],
  offline: ["Portal hatası", "Portal error"],
  live: ["Canlı sonuçlar", "Live results"],
  sent: ["Deneme", "Attempts"],
  avg: ["Ort. süre", "Avg. time"],
  errors: ["Hata", "Errors"],
  latency: ["Yanıt süresi (ms)", "Response time (ms)"],
  waiting: ["Test başladığında grafik burada görünecek.", "The chart will appear here when the test starts."],
  menuTest: ["Test", "Test"],
  menuLive: ["Canlı", "Live"],
  openLive: ["Canlı sonuçlara git", "Open live results"],
  elapsedLabel: ["Geçen süre", "Elapsed"],
  codesWait: ["Henüz durum kodu alınmadı.", "No status codes received yet."],
  analysis: ["Analiz", "Analysis"],
  reports: ["Raporlar", "Reports"],
  p95: ["p95", "p95"],
  started: ["Başlangıç", "Started"],
  open: ["İncele", "Open"],
  savedReport: ["Kayıtlı rapor. Dosyalar değişmez.", "Saved report. The files stay unchanged."],
  showLive: ["Canlı teste dön", "Back to the live test"],
  analysisWait: ["Test sonuçları ve açtığınız raporlar burada görünür.", "Test results and reports you open will appear here."],
  liveNote: ["Canlı ölçüm. Test tamamlandığında kesin sonuçlar gösterilir.", "Live measurements. Final results appear when the test ends."],
  summary: ["Özet", "Summary"],
  performance: ["Performans", "Performance"],
  traffic: ["Trafik", "Traffic"],
  statuses: ["Durum kodları", "Status codes"],
  errorTypes: ["Hata türleri", "Error types"],
  timeline: ["Zaman çizelgesi", "Timeline"],
  breaking: ["Kırılma noktası", "Breaking point"],
  defense: ["Savunma yanıtı", "Defense response"],
  slowest: ["En yavaş adresler", "Slowest endpoints"],
  failedUrls: ["Başarısız adresler", "Failed endpoints"],
  resources: ["Sistem kaynakları", "System resources"],
  remediation: ["Öneriler", "Remediation"],
  owasp: ["OWASP ve dayanıklılık", "OWASP and resilience"],
  runMeta: ["Test bilgileri", "Test details"],
  responses: ["Yanıt", "Responses"],
  successRate: ["Yanıt oranı", "Response rate"],
  errorRate: ["Hata oranı", "Error rate"],
  duration: ["Süre", "Duration"],
  bytesSent: ["Gönderilen", "Sent"],
  bytesReceived: ["Alınan", "Received"],
  avgBytes: ["Ort. yanıt", "Avg. response"],
  amplification: ["Amplifikasyon", "Amplification"],
  min: ["Min", "Min"],
  max: ["Max", "Max"],
  apdex: ["Apdex", "Apdex"],
  apdexExcellent: ["Mükemmel", "Excellent"],
  apdexGood: ["İyi", "Good"],
  apdexFair: ["Orta", "Fair"],
  apdexPoor: ["Zayıf", "Poor"],
  apdexBad: ["Kabul edilemez", "Unacceptable"],
  mode: ["Mod", "Mode"],
  scenario: ["Senaryo", "Scenario"],
  stopped: ["Durma nedeni", "Stop reason"],
  kill: ["Kill-switch", "Kill-switch"],
  yes: ["Evet", "Yes"],
  no: ["Hayır", "No"],
  ramp: ["Son rampa RPS", "Final ramp RPS"],
  crawl: ["Tarama", "Crawl"],
  pages: ["Sayfa", "Pages"],
  history: ["Rapor geçmişi", "Report history"],
  remove: ["Sil", "Delete"],
  removeError: ["Rapor silinemedi.", "Could not delete the report."],
  refresh: ["Yenile", "Refresh"],
  none: ["Henüz rapor yok. İlk testinizden sonra raporlar burada listelenir.", "No reports yet. Reports will appear here after your first test."],
  noResponse: ["Yanıt alınamadı", "No response"],
  loadError: ["Raporlar yüklenemedi.", "Could not load reports."]
};
const $ = id => document.getElementById(id);
let lang = localStorage.getItem("language") === "en" ? "en" : "tr";
const t = key => labels[key][lang === "tr" ? 0 : 1];
const profiles = {
  start: {count: 10, seconds: 60, aggressive: false, force: false},
  medium: {count: 100, seconds: 120, aggressive: false, force: false},
  high: {count: 10, seconds: 180, aggressive: true, force: false},
  critical: {count: 10, seconds: 300, aggressive: true, force: true}
};
const views = ["test", "live", "analysis", "reports"];
let state = "ready", results = [], runs = [], total = 0, runSeconds = 60, liveMode = "measure", summary = null;
let analysis = null, pinned = null, pinnedName = "", historyNoteKey = "", poll = 0;
let activeMode = "", activeTarget = "", runToken = "", clientMetrics = null;
let page = 0, refreshing = false, opening = 0;
const pageSize = 25;
let view = localStorage.getItem("view");
if (!views.includes(view)) view = "test";
const reasonKey = {
  disconnected: "disconnected", shutdown: "shutdown", user: "stoppedUser", duration: "stoppedDuration", max_duration: "stoppedDuration",
  failure_threshold: "stoppedErrors", consecutive_failures: "stoppedConsecutive", ramp_up_failure: "stoppedRamp"
};
const formats = {
  tr: new Intl.NumberFormat("tr", {maximumFractionDigits: 2}),
  en: new Intl.NumberFormat("en", {maximumFractionDigits: 2})
};
const number = value => formats[lang].format(value);
const isBusy = () => state === "running" || state === "stopping";
let renderedLanguage, renderedView;
function render() {
  const languageChanged = renderedLanguage !== lang;
  const viewChanged = renderedView !== view;
  renderedLanguage = lang;
  renderedView = view;
  if (languageChanged) {
    document.documentElement.lang = lang;
    document.title = "zirdeli · " + t("title");
    document.querySelectorAll("[data-i]").forEach(el => el.textContent = t(el.dataset.i));
    for (const code of ["tr","en"]) $(code).setAttribute("aria-pressed", code === lang);
    for (const id of ["clearLive", "clearAnalysis"]) $(id).title = t("clearHint");
    showHistoryNote();
  }
  if (viewChanged) {
    for (const name of views) {
      $("view-" + name).hidden = view !== name;
      $("nav-" + name).setAttribute("aria-selected", view === name);
      $("nav-" + name).tabIndex = view === name ? 0 : -1;
    }
    if (view !== "analysis" && view !== "reports") opening++;
    if (view === "reports" || view === "analysis") refresh();
    window.scrollTo(0, 0);
  }
  renderForm();
  $("nav-live").classList.toggle("live", isBusy());
  if (view === "live") draw();
  if (view === "analysis") {
    renderPicker();
    renderAnalysis();
  }
  if (view === "reports" && languageChanged && !viewChanged) renderReports();
  updatePolling();
}

function updatePolling() {
  const needed = isBusy() && view === "reports" && !document.hidden;
  if (needed && !poll) poll = setInterval(() => { if (!refreshing) refresh(); }, 1000);
  if (!needed && poll) { clearInterval(poll); poll = 0; }
}

document.addEventListener("visibilitychange", updatePolling);

function renderForm() {
  validateCountField();
  validateSecondsField();
  $("state").textContent = t(state);
  $("state").classList.toggle("warn", !["running","stopping","stoppedUser","done","ready"].includes(state));
  $("action").textContent = t(state === "running" ? "running" : state === "stopping" ? "stopping" : "start");
  const busy = isBusy();
  if ($("force").checked) $("aggressive").checked = true;
  const stress = $("force").checked || $("aggressive").checked;
  $("limitControl").hidden = !stress;
  $("maxRps").disabled = busy || !stress;
  $("modeBadge").textContent = t(stress ? "title" : "sequential");
  $("modeBadge").classList.toggle("stress", stress);
  $("force").disabled = busy;
  $("aggressive").disabled = busy || $("force").checked;
  $("counts").disabled = busy || stress;
  $("seconds").disabled = busy;
  $("profileField").disabled = busy;
  for (const id of ["url", "consent", "start"]) $(id).disabled = busy;
  $("loadHint").textContent = $("force").checked
    ? t("forceHint")
    : $("aggressive").checked
      ? t("aggressiveHint")
      : t("measureHint");
  const selected = matchingProfile();
  for (const input of document.querySelectorAll('input[name="profile"]')) input.checked = input.value === selected;
  $("runningNote").hidden = !busy;
  const problem = ["invalid", "busy", "offline", "invalidCount", "invalidSeconds"].includes(state);
  $("formNote").hidden = !problem;
  if (problem) $("formNote").textContent = t(state);
}

function matchingProfile() {
  const count = Number($("count").value);
  const seconds = Number($("seconds").value);
  const force = $("force").checked;
  const aggressive = $("aggressive").checked || force;
  for (const [name, profile] of Object.entries(profiles)) {
    const sameLoad = profile.force === force && (profile.aggressive || profile.force) === aggressive;
    const sameCount = profile.aggressive || profile.force || profile.count === count;
    if (sameLoad && sameCount && profile.seconds === seconds) return name;
  }
  return "";
}

function applyProfile(name) {
  const profile = profiles[name];
  if (!profile) return;
  $("count").value = profile.count;
  $("seconds").value = profile.seconds;
  $("aggressive").checked = profile.aggressive || profile.force;
  $("force").checked = profile.force;
  const value = String(profile.count);
  for (const input of document.querySelectorAll('input[name="preset"]')) input.checked = input.value === value;
}

// Group dense series by screen column. Keep each peak and every error marker.
function paintBars(svg, values, bad, limit = 250) {
  const count = Math.min(values.length, limit);
  const step = 500 / (count || 1);
  const width = Math.min(step * (step < 4 ? 1 : 0.7), 60);
  const peak = values.reduce((max, value) => Math.max(max, value), 0);
  while (svg.childElementCount > count) svg.lastElementChild.remove();
  for (let i = 0; i < count; i++) {
    const start = Math.floor(i * values.length / count);
    const end = Math.floor((i + 1) * values.length / count);
    let value = 0, warn = false;
    for (let j = start; j < end; j++) {
      value = Math.max(value, values[j]);
      warn ||= bad[j];
    }
    let bar = svg.children[i];
    if (!bar) {
      bar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      svg.append(bar);
    }
    const height = Math.max(2, 130 * value / (peak || 1));
    bar.setAttribute("x", (i + 0.5) * step - width / 2);
    bar.setAttribute("y", 140 - height);
    bar.setAttribute("width", width);
    bar.setAttribute("height", height);
    bar.setAttribute("rx", width < 5 ? 0 : 4);
    bar.setAttribute("class", warn ? "warn" : "");
  }
  return peak;
}

function paintCodes(box, codes) {
  box.replaceChildren();
  const entries = Object.entries(codes || {});
  if (!entries.length) return;
  const peak = Math.max(...entries.map(([, count]) => Number(count) || 0), 1);
  entries.sort((a, b) => Number(a[0]) - Number(b[0])).forEach(([code, count]) => {
    const row = document.createElement("div");
    const name = document.createElement("span");
    name.textContent = code;
    const track = document.createElement("i");
    track.style.width = Math.max(4, 100 * Number(count) / peak) + "%";
    if (Number(code) >= 400 || code === "0") track.className = "warn";
    const totalCount = document.createElement("span");
    totalCount.textContent = number(Number(count));
    row.append(name, track, totalCount);
    box.append(row);
  });
}

function renderClient(parent, stats, peak = false) {
  parent.replaceChildren();
  parent.hidden = !stats;
  if (!stats) return;
  const field = name => stats[(peak ? "peak_" : "") + name];
  const rate = key => field(key) == null ? "—" : formatBytes(field(key)) + "/s";
  const tiles = document.createElement("div");
  tiles.className = "tiles";
  tile(tiles, t("dispatches"), metricText(stats.sent_headers));
  tile(tiles, t("complete"), metricText(stats.completed));
  tile(tiles, t("capped"), metricText(stats.max_rps, " RPS"));
  tile(tiles, t("processCPU"), metricText(field("cpu_percent"), "%") || "—");
  tile(tiles, t("processRAM"), formatBytes(field("rss_bytes")));
  tile(tiles, t("tx"), rate("bytes_sent_per_sec"));
  tile(tiles, t("rx"), rate("bytes_recv_per_sec"));
  tile(tiles, t("drops"), (metricText(stats.dropin) || "—") + " / " + (metricText(stats.dropout) || "—"));
  const note = document.createElement("small");
  note.textContent = (peak ? t("peakReadings") + " · " : "") + t("telemetryNote");
  parent.append(tiles, note);
  if (!peak && Object.keys(stats.failures || {}).length) {
    const errors = document.createElement("p");
    errors.className = "client-errors";
    errors.textContent = Object.entries(stats.failures).map(([key, count]) =>
      (t("failureLabels")[key] || key) + " × " + number(count)).join(" · ");
    parent.append(errors);
  }
}

function draw() {
  renderClient($("monitor"), clientMetrics);
  const stress = liveMode === "stress";
  const last = results[results.length - 1];
  const finished = Boolean(summary);
  const finalStats = summary?.report?.stress;
  const live = last?.live;
  const hasData = Boolean(last) || finished;
  $("clearLive").disabled = !hasData && !clientMetrics && (isBusy() || state === "ready");
  $("liveContext").hidden = !activeTarget || !hasData;
  $("liveContext").textContent = $("liveContext").hidden
    ? "" : (activeMode || t("sequential")) + " · " + activeTarget;
  let errorCount = 0;
  const errorSeries = [];
  const primary = [];
  const extra = [];
  const badPrimary = [];
  results.forEach((sample, index) => {
    if (stress) {
      primary.push(sample.rps || 0);
      errorSeries.push(sample.errors || 0);
      extra.push(sample.requests ? ((sample.errors || 0) / sample.requests) * 100 : 0);
      badPrimary.push(sample.errors > (results[index - 1]?.errors ?? 0));
      errorCount = sample.errors || 0;
      return;
    }
    const failed = !sample.status || sample.status >= 400;
    if (failed) errorCount += 1;
    primary.push(sample.status ? sample.ms : 0);
    errorSeries.push(errorCount);
    extra.push(sample.live ? sample.live.p95 || 0 : 0);
    badPrimary.push(failed);
  });
  const elapsed = finalStats?.duration_sec ?? live?.elapsed ?? last?.elapsed ?? 0;
  const sent = summary?.requests ?? live?.requests ?? last?.requests ?? results.length;
  const errors = summary?.errors ?? live?.errors ?? errorCount;
  const p95 = finalStats?.percentile_p95_ms || live?.p95 || null;
  const apdex = p95 == null ? null : finalStats?.apdex_score ?? live?.apdex;
  $("sent").textContent = hasData ? number(sent) + (stress ? "" : " / " + number(total)) : "—";
  $("avgLabel").textContent = t(stress && !finished ? "rpsChart" : "avg");
  $("avg").textContent = stress && !finished
    ? metricText(last?.rps) || "—"
    : metricText(summary?.avg ?? live?.avg, " ms") || "—";
  $("errors").textContent = hasData ? number(errors) : "—";
  $("errors").classList.toggle("warn", errors > 0);
  $("p95Live").textContent = metricText(p95, " ms") || "—";
  $("apdexLive").textContent = apdex != null ? Number(apdex).toLocaleString(lang, {maximumFractionDigits: 3}) : "—";
  $("elapsedLive").textContent = hasData ? number(elapsed) + " s" : "—";
  const timePct = runSeconds ? Math.min(100, 100 * elapsed / runSeconds) : 0;
  const countPct = !stress && total ? Math.min(100, 100 * sent / total) : 0;
  $("progress").style.width = Math.max(timePct, countPct) + "%";
  $("progressText").textContent = hasData
    ? (stress ? "" : number(sent) + " / " + number(total) + " · ") + number(elapsed) + " s / " + number(runSeconds) + " s"
    : "";
  $("chartLabel").textContent = t(stress ? "rpsChart" : "latency");
  $("extraLabel").textContent = t(stress ? "errorRate" : "p95");
  $("empty").hidden = hasData;
  const primaryPeak = paintBars($("chart"), primary, badPrimary);
  const errorPeak = paintBars($("errorChart"), errorSeries, badPrimary);
  const extraPeak = paintBars($("extraChart"), extra, badPrimary);
  $("peak").textContent = results.length ? "↑ " + number(primaryPeak) + (stress ? "" : " ms") : "";
  $("errorPeak").textContent = results.length ? "↑ " + number(errorPeak) : "";
  $("extraPeak").textContent = results.length ? "↑ " + number(extraPeak) + (stress ? "%" : " ms") : "";
  paintCodes($("codes"), finalStats?.status_code_distribution ?? clientMetrics?.status_codes ?? live?.status_codes);
  $("codesEmpty").hidden = $("codes").childElementCount > 0;
  $("log").replaceChildren();
  results.slice(-24).forEach((sample, index) => {
    const badge = document.createElement("span");
    if (stress) badge.textContent = number(sample.rps) + " rps";
    else badge.textContent = sample.status ? String(sample.status) : t("noResponse");
    if (!stress && (!sample.status || sample.status >= 400)) badge.className = "warn";
    const place = sample.live?.requests ?? (Math.max(0, results.length - 24) + index + 1);
    badge.title = "#" + place;
    $("log").append(badge);
  });
  if (last && stress) {
    const elapsedBadge = document.createElement("span");
    elapsedBadge.textContent = number(elapsed) + " s";
    $("log").append(elapsedBadge);
  }
  if (summary && summary.stopped && reasonKey[summary.stopped]) {
    const badge = document.createElement("span");
    badge.textContent = t(reasonKey[summary.stopped]);
    $("log").append(badge);
  }
}

function apdexLabel(score) {
  if (score >= 0.94) return t("apdexExcellent");
  if (score >= 0.85) return t("apdexGood");
  if (score >= 0.70) return t("apdexFair");
  if (score >= 0.50) return t("apdexPoor");
  return t("apdexBad");
}

function formatBytes(value) {
  if (value == null || Number.isNaN(Number(value))) return "—";
  const units = ["B", "KB", "MB", "GB"];
  let size = Number(value), unit = 0;
  while (size >= 1000 && unit < units.length - 1) { size /= 1000; unit += 1; }
  return (unit ? size.toLocaleString(lang, {maximumFractionDigits: 2}) : number(size)) + " " + units[unit];
}

function stoppedLabel(value) {
  if (!value) return "";
  return reasonKey[value] ? t(reasonKey[value]) : String(value);
}

function viewFromLive(live) {
  const requests = live.requests || 0;
  return {
    partial: true,
    requests,
    responses: live.responses,
    errors: live.errors,
    rps: live.rps,
    duration: live.elapsed,
    bytesReceived: live.bytes_received,
    min: live.min, avg: live.avg, max: live.max,
    p50: live.p50, p95: live.p95, p99: live.p99,
    apdex: live.apdex, apdexT: 500,
    codes: live.status_codes || {},
    success: requests ? (live.responses / requests) * 100 : 0,
    errorRate: requests ? (live.errors / requests) * 100 : 0
  };
}

function viewFromProgress(item) {
  const requests = item.requests || 0;
  return {
    partial: true,
    requests,
    responses: item.responses,
    codes: item.client_metrics?.status_codes,
    errors: item.errors,
    rps: item.rps,
    duration: item.elapsed,
    errorRate: requests ? ((item.errors || 0) / requests) * 100 : 0
  };
}

function viewFromReport(data) {
  const stress = data.stress || {};
  const traffic = data.traffic || {};
  const breaking = data.breaking_point_summary || stress.breaking_point || null;
  return {
    partial: false,
    reportId: data.report_id,
    client: data.client_metrics,
    base: data.base_url,
    start: data.test_start_utc,
    end: data.test_end_utc,
    mode: stress.stress_mode,
    scenario: stress.scenario_type,
    stopped: stress.stopped_reason,
    kill: !!stress.kill_switch_triggered,
    requests: stress.total_requests,
    responses: stress.total_responses,
    errors: stress.error_count,
    success: stress.success_rate_pct,
    errorRate: stress.error_rate_pct,
    rps: stress.actual_rps,
    duration: stress.duration_sec,
    ramp: stress.ramp_up_final_rps,
    bytesSent: traffic.total_bytes_sent,
    bytesReceived: traffic.total_bytes_received,
    avgBytes: stress.avg_bytes_per_response,
    amplification: data.traffic_amplification_ratio,
    min: stress.min_response_time_ms,
    avg: stress.avg_response_time_ms,
    max: stress.max_response_time_ms,
    p50: stress.percentile_p50_ms,
    p95: stress.percentile_p95_ms,
    p99: stress.percentile_p99_ms,
    apdex: stress.apdex_score,
    apdexT: stress.apdex_threshold_ms,
    codes: stress.status_code_distribution || {},
    errorTypes: stress.error_type_distribution || {},
    breakdown: data.breakdown,
    timeline: stress.timeline_source === "aggregate" ? [] : stress.request_timeline || [],
    network: data.network_timeline || [],
    breaking,
    defense: data.defense_summary || null,
    defenseEvents: stress.defense_events || [],
    remediation: data.remediation || [],
    owasp: data.owasp_mapping || [],
    failed: stress.failed_urls || [],
    slowest: stress.slowest_urls || [],
    resources: data.resource_snapshots || [],
    crawl: data.crawl_stats || null
  };
}

function tile(parent, label, text, className = "") {
  if (text == null || text === "") return;
  const box = document.createElement("div");
  box.className = className;
  const name = document.createElement("small");
  name.textContent = label;
  const strong = document.createElement("strong");
  strong.textContent = text;
  box.append(name, strong);
  parent.append(box);
  return strong;
}

function metricText(value, suffix) {
  if (value == null || Number.isNaN(Number(value))) return "";
  return number(Number(value)) + (suffix || "");
}

function addHeading(parent, key) {
  const heading = document.createElement("h3");
  heading.textContent = t(key);
  parent.append(heading);
}

function fillCodes(parent, codes) {
  const entries = Object.entries(codes || {});
  if (!entries.length) return;
  addHeading(parent, "statuses");
  const list = document.createElement("div");
  list.className = "bars";
  paintCodes(list, codes);
  parent.append(list);
}

function fillPairs(parent, title, pairs) {
  const entries = Object.entries(pairs || {}).filter(([, count]) => Number(count));
  if (!entries.length) return;
  addHeading(parent, title);
  const table = document.createElement("table");
  entries.sort((a, b) => Number(b[1]) - Number(a[1])).forEach(([name, count]) => {
    const row = document.createElement("tr");
    const key = document.createElement("td");
    key.textContent = t("failureLabels")[name] || name;
    const value = document.createElement("td");
    value.className = "num";
    value.textContent = number(Number(count));
    row.append(key, value);
    table.append(row);
  });
  parent.append(table);
}

function fillTimeline(parent, buckets, stats) {
  if (!buckets || !buckets.length) return;
  addHeading(parent, "timeline");
  const chart = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  chart.id = "analysisChart";
  chart.setAttribute("viewBox", "0 0 500 140");
  chart.setAttribute("preserveAspectRatio", "none");
  paintBars(chart, buckets.map(b => b.request_count || 0), buckets.map(b => b.error_count), 500);
  parent.append(chart);
  if (stats?.windows.length) {
    const note = document.createElement("p");
    note.className = "note";
    note.textContent = t("coverage") + " · " + number(stats.covered_requests) +
      " (" + metricText(stats.timeline_coverage_pct, "%") + ")";
    parent.append(note);
    detailsTable(parent, [t("first"), t("last"), t("sent"), t("errors"), t("avg") + " (ms)",
      "2xx", "4xx", "5xx", t("timeout"), t("reset")], stats.windows.map(row =>
        [row.start_sec, row.last_sec, row.request_count, row.error_count, row.avg_ms, row.status_2xx,
          row.status_4xx, row.status_5xx, row.timeouts, row.connection_resets].map(value => metricText(value))));
    return;
  }
  const shown = buckets.slice(-8);
  const table = document.createElement("table");
  const head = document.createElement("tr");
  for (const label of ["t", "req", "err", "ms", "2xx", "4xx", "5xx"]) {
    const cell = document.createElement("th");
    cell.className = "num";
    cell.textContent = label;
    head.append(cell);
  }
  table.append(head);
  shown.forEach(bucket => {
    const row = document.createElement("tr");
    const replies = bucket.request_count - (bucket.error_count || 0);
    const avg = replies ? bucket.total_response_time_ms / replies : null;
    for (const value of [
      bucket.timestamp_sec, bucket.request_count, bucket.error_count, avg,
      bucket.status_2xx, bucket.status_4xx, bucket.status_5xx
    ]) {
      const cell = document.createElement("td");
      cell.className = "num";
      cell.textContent = metricText(value);
      row.append(cell);
    }
    table.append(row);
  });
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  wrap.append(table);
  parent.append(wrap);
}

function detailsTable(parent, labels, rows) {
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  const table = document.createElement("table");
  const head = table.createTHead().insertRow();
  for (const label of labels) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = label;
    head.append(cell);
  }
  const body = table.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) row.insertCell().textContent = value || "—";
  }
  wrap.append(table);
  parent.append(wrap);
}

function showBreakdown(body, stats) {
  if (!stats) return;
  if (stats.http_classes.length || stats.without_response) {
    addHeading(body, "outcome");
    const tiles = document.createElement("div");
    tiles.className = "tiles";
    for (const item of stats.http_classes) {
      tile(tiles, item.class, number(item.count) + " · " + metricText(item.pct_requests, "%"));
    }
    tile(tiles, t("missing"), metricText(stats.without_response));
    tile(tiles, "P95 − P50", metricText(stats.p95_minus_p50_ms, " ms"));
    tile(tiles, "P99 / P50", metricText(stats.p99_over_p50, "×"));
    body.append(tiles);
  }
  if (stats.latency_distribution?.length) {
    addHeading(body, "latencyBands");
    detailsTable(body, [t("latency"), t("samples"), t("share")],
      stats.latency_distribution.map(row => [
        number(row.min_ms) + (row.max_exclusive_ms ? " – < " + number(row.max_exclusive_ms) : "+"),
        number(row.count), metricText(row.pct, "%")
      ]));
  }
  const resources = Object.entries(stats.resources);
  if (resources.length) {
    addHeading(body, "resourceStats");
    detailsTable(body, ["%", t("samples"), t("min"), t("average"), t("median"), t("max")],
      resources.map(([name, row]) => [name.split("_")[0].toUpperCase(),
        ...[row.samples, row.min, row.mean, row.median, row.max].map(number)]));
  }
}

function fillList(parent, title, rows) {
  if (!rows.length) return;
  addHeading(parent, title);
  const table = document.createElement("table");
  rows.forEach(cells => {
    const row = document.createElement("tr");
    cells.forEach(text => {
      const cell = document.createElement("td");
      cell.textContent = text;
      row.append(cell);
    });
    table.append(row);
  });
  parent.append(table);
}

function renderAnalysis() {
  $("clearAnalysis").disabled = !pinned && !analysis;
  renderAnalysisView(pinned || analysis);
}

function renderAnalysisView(analysis) {
  const empty = $("analysisEmpty");
  const body = $("analysisBody");
  if (!analysis) {
    empty.hidden = false;
    body.hidden = true;
    body.replaceChildren();
    return;
  }
  empty.hidden = true;
  body.hidden = false;
  body.replaceChildren();
  if (pinned && analysis === pinned) {
    const note = document.createElement("p");
    note.className = "note";
    note.textContent = t("savedReport");
    const back = document.createElement("button");
    back.type = "button";
    back.textContent = t("showLive");
    back.onclick = () => { pinned = null; pinnedName = ""; render(); };
    note.append(document.createTextNode(" "), back);
    body.append(note);
  } else if (analysis.partial) {
    const note = document.createElement("p");
    note.className = "note";
    note.textContent = t("liveNote");
    body.append(note);
  }
  const meta = document.createElement("div");
  meta.className = "tiles meta";
  tile(meta, t("target"), analysis.base || "", "wide");
  tile(meta, t("mode"), analysis.mode || "");
  if (analysis.reportId || pinnedName) {
    const actions = document.createElement("div");
    actions.className = "actions report-downloads";
    actions.append(analysis.reportId || pinnedName);
    addDownloads(actions, analysis.reportId || pinnedName);
    body.append(actions);
  }
  tile(meta, t("scenario"), analysis.scenario || "");
  tile(meta, t("stopped"), analysis.userStop ? t("stoppedUser") : stoppedLabel(analysis.stopped));
  if (typeof analysis.kill === "boolean" && !analysis.partial) tile(meta, t("kill"), analysis.kill ? t("yes") : t("no"));
  if (analysis.start && analysis.end) {
    const time = tile(meta, "UTC", stampText(analysis.start) + " → " + stampText(analysis.end), "wide");
    time.title = analysis.start + " → " + analysis.end;
  }
  if (meta.childNodes.length) {
    addHeading(body, "runMeta");
    body.append(meta);
  }

  const summaryTiles = document.createElement("div");
  summaryTiles.className = "tiles";
  tile(summaryTiles, t("sent"), metricText(analysis.requests));
  tile(summaryTiles, t("responses"), metricText(analysis.responses));
  tile(summaryTiles, t("errors"), metricText(analysis.errors));
  tile(summaryTiles, t("successRate"), metricText(analysis.success, "%"));
  tile(summaryTiles, t("errorRate"), metricText(analysis.errorRate, "%"));
  tile(summaryTiles, t("rpsChart"), metricText(analysis.rps));
  tile(summaryTiles, t("duration"), metricText(analysis.duration, " s"));
  if (analysis.ramp) tile(summaryTiles, t("ramp"), metricText(analysis.ramp));
  if (summaryTiles.childNodes.length) {
    addHeading(body, "summary");
    body.append(summaryTiles);
  }

  if (analysis.client) {
    addHeading(body, "client");
    const box = document.createElement("div");
    box.className = "client-panel";
    renderClient(box, analysis.client, !analysis.partial);
    body.append(box);
  }
  const speed = document.createElement("div");
  speed.className = "tiles";
  tile(speed, t("min"), metricText(analysis.min, " ms"));
  tile(speed, t("avg"), metricText(analysis.avg, " ms"));
  tile(speed, t("max"), metricText(analysis.max, " ms"));
  tile(speed, "P50", metricText(analysis.p50, " ms"));
  tile(speed, "P95", metricText(analysis.p95, " ms"));
  tile(speed, "P99", metricText(analysis.p99, " ms"));
  if (analysis.apdex != null) {
    const threshold = analysis.apdexT != null ? " (T " + number(analysis.apdexT) + " ms)" : "";
    const score = Number(analysis.apdex).toLocaleString(lang, {maximumFractionDigits: 4});
    const detail = document.createElement("small");
    detail.textContent = apdexLabel(analysis.apdex) + threshold;
    tile(speed, t("apdex"), score).append(detail);
  }
  if (speed.childNodes.length && (analysis.avg || analysis.p95 || analysis.max)) {
    addHeading(body, "performance");
    body.append(speed);
  }

  if (analysis.bytesSent != null || analysis.bytesReceived != null) {
    addHeading(body, "traffic");
    const flow = document.createElement("div");
    flow.className = "tiles";
    tile(flow, t("sentEstimate"), analysis.bytesSent == null ? "" : formatBytes(analysis.bytesSent));
    tile(flow, t("bytesReceived"), analysis.bytesReceived == null ? "" : formatBytes(analysis.bytesReceived));
    tile(flow, t("avgBytes"), analysis.avgBytes == null ? "" : formatBytes(analysis.avgBytes));
    tile(flow, t("amplification"), analysis.amplification ? number(analysis.amplification) + "×" : "");
    body.append(flow);
  }
  fillCodes(body, analysis.codes);
  fillPairs(body, "errorTypes", analysis.errorTypes);
  showBreakdown(body, analysis.breakdown);
  fillTimeline(body, analysis.timeline, analysis.breakdown);
  if (analysis.requests && !analysis.partial && !analysis.timeline?.length) {
    const note = document.createElement("p");
    note.textContent = t("noTimeline");
    body.append(note);
  }
  if (analysis.breaking && (analysis.breaking.summary_text || analysis.breaking.unstable_after_rps)) {
    addHeading(body, "breaking");
    const text = document.createElement("p");
    text.textContent = analysis.breaking.summary_text || "";
    body.append(text);
    const points = document.createElement("div");
    points.className = "tiles";
    tile(points, "RPS", metricText(analysis.breaking.unstable_after_rps));
    tile(points, "Latency", metricText(analysis.breaking.first_latency_spike_rps));
    tile(points, "Errors", metricText(analysis.breaking.first_error_burst_rps));
    tile(points, "Timeout", metricText(analysis.breaking.sustained_timeout_rps));
    body.append(points);
  }
  if (analysis.defense && analysis.defense.total_defense_events) {
    addHeading(body, "defense");
    const defenseTiles = document.createElement("div");
    defenseTiles.className = "tiles";
    tile(defenseTiles, t("defense"), number(analysis.defense.total_defense_events));
    tile(defenseTiles, "Retry-After", number(analysis.defense.retry_after_used_count || 0));
    tile(defenseTiles, "429", metricText(analysis.defense.first_429_at_sec, " s"));
    tile(defenseTiles, "503", metricText(analysis.defense.first_503_at_sec, " s"));
    tile(defenseTiles, "403", metricText(analysis.defense.first_403_at_sec, " s"));
    body.append(defenseTiles);
    fillPairs(body, "statuses", analysis.defense.by_status);
  }
  fillList(body, "slowest", (analysis.slowest || []).slice(0, 10).map((item, index) => [
    (index + 1) + ". " + (item.url || ""),
    metricText(item.response_time_ms, " ms")
  ]));
  fillList(body, "failedUrls", (analysis.failed || []).slice(0, 20).map((url, index) => [(index + 1) + ". " + url]));
  if (analysis.resources && analysis.resources.length) {
    addHeading(body, "resources");
    const latest = analysis.resources[analysis.resources.length - 1];
    const peakCpu = analysis.resources.reduce((max, item) => Math.max(max, item.cpu_percent || 0), 0);
    const peakRam = analysis.resources.reduce((max, item) => Math.max(max, item.ram_percent || 0), 0);
    const usage = document.createElement("div");
    usage.className = "tiles";
    tile(usage, "CPU", metricText(latest.cpu_percent, "%"));
    tile(usage, "RAM", metricText(latest.ram_percent, "%"));
    tile(usage, "CPU ↑", metricText(peakCpu, "%"));
    tile(usage, "RAM ↑", metricText(peakRam, "%"));
    body.append(usage);
  }
  const crawl = analysis.crawl;
  if (crawl && (crawl.errors_count || crawl.pages_with_metrics)) {
    addHeading(body, "crawl");
    const crawlTiles = document.createElement("div");
    crawlTiles.className = "tiles";
    tile(crawlTiles, t("errors"), metricText(crawl.errors_count));
    tile(crawlTiles, t("avg"), metricText(crawl.avg_response_time_ms, " ms"));
    tile(crawlTiles, t("pages"), metricText(crawl.pages_with_metrics));
    body.append(crawlTiles);
  }
  fillList(body, "remediation", (analysis.remediation || []).map(item => [
    (item.priority ? item.priority + " · " : "") + (item.title || ""),
    item.description || ""
  ]));
  fillList(body, "owasp", (analysis.owasp || []).map(item => [
    (item.id ? item.id + " · " : "") + (item.name || ""),
    item.relevance || item.description || ""
  ]));
}

const modeLabel = {
  local: labels.sequential,
  measure: labels.sequential,
  until_failure: ["Force", "Force"],
  force: ["Force", "Force"],
  resource_aware: ["Aggressive", "Aggressive"],
  aggressive: ["Aggressive", "Aggressive"]
};

function modeText(value) {
  const pair = modeLabel[value];
  return pair ? pair[lang === "tr" ? 0 : 1] : (value || "—");
}

function stampText(value) {
  if (!value) return "—";
  return String(value).replace("T", " ").replace("+00:00", " UTC").slice(0, 19);
}

function addDownloads(parent, name) {
  for (const ext of ["html", "json", "pdf"]) {
    const link = document.createElement("a");
    const file = name + "." + ext;
    link.href = "/reports/" + encodeURIComponent(file);
    link.download = file;
    link.textContent = ext.toUpperCase();
    parent.append(link);
  }
}

function reportLabel(run) {
  const date = stampText(run.started_at);
  return [run.target || run.name, date, modeText(run.mode)].join(" · ");
}

function renderPicker() {
  const picker = $("reportPicker");
  const current = isBusy() ? t("running") : analysis ? t("currentTest") : t("choose");
  const options = [new Option(current, "")];
  for (const run of runs || []) {
    if (run.status === "running") continue;
    const label = reportLabel(run);
    const option = new Option("#" + (runs.length - options.length + 1) + " · " + label, run.name);
    option.title = label;
    options.push(option);
  }
  picker.replaceChildren(...options);
  picker.value = pinnedName;
  picker.title = picker.selectedOptions[0]?.title || "";
  picker.disabled = options.length === 1 && !pinned;
  $("analysisNote").hidden = Boolean(runs) && (options.length > 1 || Boolean(analysis) || isBusy());
  $("analysisNote").textContent = t(refreshing ? "loading" : runs ? "none" : "loadError");
}

$("reportPicker").onchange = () => {
  const name = $("reportPicker").value;
  if (name) openReport(name, $("reportPicker"));
  else {
    opening++;
    pinned = null;
    pinnedName = "";
    render();
  }
};
$("reloadAnalysis").onclick = () => refresh();
$("reportSearch").oninput = () => { page = 0; renderReports(); };

function renderReports() {
  const list = $("list");
  const empty = $("reportsEmpty");
  const table = $("reportTable");
  const query = $("reportSearch").value.trim().toLocaleLowerCase(lang);
  const filtered = query && runs
    ? runs.filter(run => reportLabel(run).toLocaleLowerCase(lang).includes(query)) : runs;
  $("pagination").hidden = !runs || filtered.length <= pageSize;
  if (!runs || !filtered.length) {
    table.hidden = true;
    empty.hidden = false;
    list.replaceChildren();
    empty.textContent = t(refreshing ? "loading" : !runs ? "loadError" : runs.length ? "noMatch" : "none");
    return;
  }
  table.hidden = false;
  empty.hidden = true;
  page = Math.min(page, Math.floor((filtered.length - 1) / pageSize));
  const start = page * pageSize;
  const end = Math.min(start + pageSize, filtered.length);
  $("previous").disabled = page === 0;
  $("next").disabled = end >= filtered.length;
  $("range").textContent = number(start + 1) + "–" + number(end) + " / " + number(filtered.length);
  const headings = table.querySelectorAll("th");
  const visible = filtered.slice(start, end);
  const rows = visible.map((run, position) => {
    const key = lang + JSON.stringify(run);
    const previous = list.children[position];
    if (previous?.dataset.key === key) return previous;
    const row = document.createElement("tr");
    row.dataset.key = key;
    if (run.status === "running") row.className = "current";
    const cells = [
      run.target || "—",
      modeText(run.mode),
      number(run.requests || 0),
      number(run.errors || 0),
      metricText(run.avg_ms, " ms") || "—",
      metricText(run.p95_ms, " ms") || "—",
      run.status === "running" ? t("running") : stampText(run.started_at)
    ];
    cells.forEach((text, index) => {
      const cell = document.createElement("td");
      cell.dataset.label = headings[index].textContent;
      if (index >= 2 && index <= 5) cell.className = "num";
      cell.textContent = text;
      row.append(cell);
    });
    const cell = document.createElement("td");
    const actions = document.createElement("div");
    actions.className = "actions";
    const open = document.createElement("button");
    open.type = "button";
    open.textContent = t("open");
    if (run.status === "running") {
      open.onclick = () => { pinned = null; pinnedName = ""; navigate("analysis"); };
    } else {
      open.onclick = () => openReport(run.name, open);
      addDownloads(actions, run.name);
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "remove";
      remove.textContent = t("remove");
      remove.onclick = () => deleteReport(run.name + ".json", remove);
      actions.append(remove);
    }
    actions.prepend(open);
    cell.append(actions);
    row.append(cell);
    return row;
  });
  rows.forEach((row, index) => {
    const old = list.children[index];
    if (!old) list.append(row);
    else if (old !== row) old.replaceWith(row);
  });
  while (list.childElementCount > rows.length) list.lastElementChild.remove();
}

async function openReport(name, button) {
  const id = ++opening;
  const source = view;
  historyNoteKey = "";
  showHistoryNote();
  if (source === "reports") button.disabled = true;
  try {
    const response = await fetch("/api/runs/" + encodeURIComponent(name));
    if (!response.ok) throw Error();
    const report = await response.json();
    if (opening !== id || view !== source) return;
    pinned = viewFromReport(report);
    pinnedName = name;
    navigate("analysis");
  } catch {
    if (opening !== id || view !== source) return;
    if (source === "analysis") {
      $("reportPicker").value = pinnedName;
      $("analysisNote").hidden = false;
      $("analysisNote").textContent = t("loadError");
    } else {
      historyNoteKey = "loadError";
      showHistoryNote();
    }
  } finally {
    if (source === "reports") button.disabled = false;
  }
}

function showHistoryNote() {
  const note = $("historyNote");
  note.hidden = !historyNoteKey;
  note.textContent = historyNoteKey ? t(historyNoteKey) : "";
}

async function deleteReport(name, button) {
  historyNoteKey = "";
  showHistoryNote();
  button.disabled = true;
  let response = null;
  try {
    response = await fetch("/reports/delete", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({name})
    });
  } catch { response = null; }
  if (!response || !response.ok) {
    historyNoteKey = response && response.status === 409 ? "busy" : "removeError";
    showHistoryNote();
    button.disabled = false;
    return;
  }
  if (name === pinnedName + ".json") { pinned = null; pinnedName = ""; }
  button.disabled = false;
  refresh();
}

let catalogRequest;
async function refresh() {
  catalogRequest?.abort();
  const request = new AbortController();
  catalogRequest = request;
  refreshing = true;
  $("reload").disabled = $("reloadAnalysis").disabled = true;
  if (view === "reports" && !runs?.length) renderReports();
  try {
    const response = await fetch("/api/runs", {signal: request.signal});
    if (!response.ok) throw Error();
    const data = await response.json();
    if (request.signal.aborted) return;
    runs = data.runs;
    $("version").textContent = "v" + data.version;
  } catch {
    if (request.signal.aborted) return;
    runs = null;
  }
  refreshing = false;
  $("reload").disabled = $("reloadAnalysis").disabled = false;
  if (view === "analysis") renderPicker();
  if (view === "reports") renderReports();
}

function changePage(delta) {
  page += delta;
  renderReports();
  window.scrollTo(0, 0);
}
$("previous").onclick = () => changePage(-1);
$("next").onclick = () => changePage(1);

$("clearLive").onclick = () => {
  results = [];
  clientMetrics = null;
  summary = null;
  if (!isBusy()) {
    state = "ready";
    total = 0;
    activeTarget = "";
    liveMode = "measure";
  }
  render();
};
$("clearAnalysis").onclick = () => {
  opening++;
  analysis = pinned = null;
  pinnedName = "";
  renderPicker();
  renderAnalysis();
};

// A single stream chunk can contain several samples.
let frame = 0;
function scheduleCharts() {
  if (frame || (view !== "live" && view !== "analysis")) return;
  frame = requestAnimationFrame(() => {
    frame = 0;
    if (view === "live") draw();
    if (view === "analysis" && !pinned) renderAnalysis();
  });
}

document.querySelector("form").onsubmit = async event => {
  event.preventDefault();
  if (isBusy()) return;
  const count = Number($("count").value);
  const seconds = Number($("seconds").value);
  if (!Number.isInteger(count) || count < 1 || count > 10000) {
    state = "invalidCount";
    render();
    return;
  }
  if (!Number.isInteger(seconds) || seconds < 1 || seconds > 86400) {
    state = "invalidSeconds";
    render();
    return;
  }
  pinned = null;
  pinnedName = "";
  liveMode = $("force").checked || $("aggressive").checked ? "stress" : "measure";
  activeMode = $("force").checked ? "Force" : $("aggressive").checked ? "Aggressive" : "";
  activeTarget = $("url").value;
  total = count;
  runSeconds = seconds;
  const body = JSON.stringify({
    url: $("url").value,
    count: total,
    max_rps: liveMode === "stress" ? Number($("maxRps").value) : 1,
    seconds,
    consent: $("consent").checked,
    aggressive: $("aggressive").checked,
    force: $("force").checked
  });
  results = [];
  clientMetrics = null;
  summary = null;
  analysis = null;
  state = "running";
  runToken = "";
  $("stopError").hidden = true;
  $("stop").hidden = true;
  $("stop").disabled = false;
  render();
  try {
    const response = await fetch("/run",{method:"POST",headers:{"Content-Type":"application/json"},body});
    if (!response.ok) {
      state = response.status === 409 ? "busy" : response.status === 400 ? "invalid" : "offline";
      view = "test";
      localStorage.setItem("view", view);
      return;
    }
    runToken = response.headers.get("X-Run-Id") || "";
    $("stop").hidden = false;
    view = "live";
    localStorage.setItem("view", view);
    render();
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = "";
    while (true) {
      const {value,done} = await reader.read();
      if (done) throw Error();
      const lines = (pending + value).split("\n");
      pending = lines.pop();
      for (const line of lines) {
        const item = JSON.parse(line);
        if (item.client_metrics) clientMetrics = item.client_metrics;
        if (item.telemetry) {
          if (analysis?.partial) analysis.client = clientMetrics;
          scheduleCharts();
          continue;
        }
        if (item.done) {
          clientMetrics = item.report?.client_metrics ?? clientMetrics;
          summary = item;
          if (item.report) {
            analysis = viewFromReport(item.report);
            analysis.userStop = item.stopped === "user";
          }
          if (liveMode === "stress" && item.requests != null) {
            const last = results[results.length - 1];
            if (!last || last.requests !== item.requests) {
              results.push({requests: item.requests, errors: item.errors || 0, rps: item.rps || 0, elapsed: last ? last.elapsed : 0});
              if (results.length > 60) results.shift();
            }
          }
          state = item.stopped === "user" ? "stoppedUser"
            : liveMode === "measure" && item.errors > 0 ? "failed" : "done";
          return;
        }
        if (liveMode === "stress") {
          results.push(item);
          if (results.length > 60) results.shift();
          analysis = viewFromProgress(item);
        } else {
          results.push(item);
          if (item.live) analysis = viewFromLive(item.live);
        }
        if (analysis?.partial) {
          analysis.client = clientMetrics;
          analysis.errorTypes = clientMetrics?.failures;
        }
        scheduleCharts();
      }
    }
  } catch { state = "offline"; }
  finally {
    $("stop").hidden = true;
    $("stopError").hidden = true;
    runToken = "";
    $("consent").checked = false;
    render();
    if (view === "reports" || view === "analysis") refresh();
  }
};
$("stop").onclick = async () => {
  if ($("stop").disabled) return;
  $("stop").disabled = true;
  state = "stopping";
  render();
  const token = runToken;
  $("stopError").hidden = true;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 4000);
  try {
    const headers = {"Content-Type": "application/json"};
    if (token) headers["X-Run-Id"] = token;
    const response = await fetch("/stop", {method:"POST", headers, body:"{}", signal:controller.signal});
    if (response.ok) return;
  } catch {
    // Keep the stream open so a late completion can still render the report.
  } finally {
    clearTimeout(timeout);
  }
  if (state === "stopping" && token === runToken) {
    state = "running";
    $("stopError").hidden = false;
    $("stop").disabled = false;
    render();
  }
};
$("aggressive").onchange = renderForm;
$("force").onchange = renderForm;
for (const input of document.querySelectorAll('input[name="profile"]')) {
  input.onchange = () => { if (input.checked) { applyProfile(input.value); renderForm(); } };
}
for (const input of document.querySelectorAll('input[name="preset"]')) {
  input.onchange = () => { if (input.checked) { $("count").value = input.value; renderForm(); } };
}
function validateCountField() {
  const count = Number($("count").value);
  const valid = Number.isInteger(count) && count >= 1 && count <= 10000;
  $("count").setCustomValidity(valid ? "" : t("invalidCount"));
}
function validateSecondsField() {
  const seconds = Number($("seconds").value);
  const valid = Number.isInteger(seconds) && seconds >= 1 && seconds <= 86400;
  $("seconds").setCustomValidity(valid ? "" : t("invalidSeconds"));
}
$("count").oninput = () => {
  const value = String(Number($("count").value));
  for (const input of document.querySelectorAll('input[name="preset"]')) input.checked = input.value === value;
  renderForm();
};
$("seconds").oninput = renderForm;
for (const code of ["tr","en"]) $(code).onclick = () => {
  lang = code;
  localStorage.setItem("language",lang);
  render();
};
$("reload").onclick = refresh;
function navigate(name) {
  view = name;
  localStorage.setItem("view", view);
  render();
}

$("openLive").onclick = () => navigate("live");
for (const name of views) $("nav-" + name).onclick = () => navigate(name);
document.querySelector(".menu").onkeydown = event => {
  const index = views.indexOf(view);
  const next = {
    ArrowLeft: (index + views.length - 1) % views.length,
    ArrowRight: (index + 1) % views.length,
    Home: 0, End: views.length - 1
  }[event.key];
  if (next === undefined) return;
  event.preventDefault();
  navigate(views[next]);
  $("nav-" + view).focus();
};
render();
