const $ = (id) => document.getElementById(id);
const fmt = (value, digits = 2) => Number.isFinite(Number(value))
  ? Number(value).toLocaleString("en-IN", {minimumFractionDigits: digits, maximumFractionDigits: digits})
  : "—";
const pct = (value) => Number.isFinite(Number(value)) ? (Number(value) * 100).toFixed(1) + "%" : "—";
const set = (id, value) => { const el = $(id); if (el) el.textContent = value ?? "—"; };
async function readJson(path) {
  const response = await fetch(path + "?v=" + Date.now(), {cache:"no-store"});
  if (!response.ok) throw new Error("No published data");
  return response.json();
}
function renderForecast(f) {
  set("system-status", "FORECAST READY");
  $("system-status").className = "status-pill ready";
  set("updated-at", f.generated_at ? new Date(f.generated_at).toLocaleString("en-IN", {timeZone:"Asia/Kolkata"}) : "—");
  const decision = f.decision || "ABSTAIN";
  set("decision", decision);
  set("decision-symbol", decision === "UP" ? "↑" : decision === "DOWN" ? "↓" : "–");
  set("decision-reason", (f.reason || "Model output").replaceAll("_", " "));
  $("decision-orb").className = "decision-orb " + decision.toLowerCase();
  set("confidence", pct(f.confidence));
  set("threshold", pct(f.required_confidence));
  $("confidence-meter").style.width = Math.max(0, Math.min(100, Number(f.confidence) * 100)) + "%";
  const probs = f.probabilities || {};
  [["down","DOWN"],["flat","FLAT"],["up","UP"]].forEach(([key,label]) => {
    set("prob-" + key, pct(probs[label]));
    $("bar-" + key).style.width = Math.max(0,Math.min(100,Number(probs[label]) * 100)) + "%";
  });
  set("predicted-close", fmt(f.predicted_close_median));
  set("range-low", fmt(f.prediction_interval?.lower));
  set("range-high", fmt(f.prediction_interval?.upper));
  set("reference-close", fmt(f.reference_nifty_close));
  set("interval-level", "Empirical interval level: " + pct(f.prediction_interval?.level));
  set("forecast-date", f.forecast_date);
  set("latest-bar", f.source_data?.latest_nifty_bar);
  set("classifier", f.model?.classifier);
  set("regressor", f.model?.regressor);
  set("trained-through", f.model?.trained_through);
  if (f.disclaimer) set("disclaimer", f.disclaimer);
}
function renderEvaluation(e) {
  const selected = e.selected_model;
  const modelMetrics = e.models?.[selected]?.metrics || {};
  const abstention = e.abstention || {};
  const maePoints = e.regression?.walk_forward_mae_points_approx;
  set("metric-balanced", pct(modelMetrics.balanced_accuracy));
  set("metric-selective", pct(abstention.selective_accuracy));
  set("metric-coverage", pct(abstention.coverage));
  set("metric-mae", Number.isFinite(Number(maePoints)) ? fmt(maePoints) + " pts" : "—");
  set("validation-note", selected ? "Selected classifier: " + selected.replaceAll("_", " ") + ". Historical out-of-fold results only; not a forecast of future accuracy." : "Historical out-of-fold results only. They do not predict future accuracy.");
}
async function loadDashboard() {
  $("refresh").disabled = true;
  try {
    const forecast = await readJson("/data/latest.json");
    renderForecast(forecast);
    try { renderEvaluation(await readJson("/data/evaluation.json")); } catch {}
  } catch {
    set("system-status", "AWAITING FIRST RUN");
    $("system-status").className = "status-pill pending";
    set("decision", "No forecast yet");
    set("decision-reason", "The model has not yet completed a live market-data run. The dashboard will update after the first successful scheduled workflow.");
    set("updated-at", "No published forecast");
  } finally {
    $("refresh").disabled = false;
  }
}
$("refresh").addEventListener("click", loadDashboard);
loadDashboard();