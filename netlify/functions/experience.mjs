import { createHmac } from "node:crypto";
import pg from "pg";
const { Pool } = pg;
let pool;
function database() {
  if (!process.env.DATABASE_URL) throw new Error("DATABASE_URL is not configured");
  if (!pool) pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 3, idleTimeoutMillis: 10000, connectionTimeoutMillis: 5000 });
  return pool;
}
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" } });
const enums = {
  execution_quality: ["not_applicable","good","acceptable","poor","not_executed"],
  self_reported_result: ["not_shared","positive","neutral","negative"],
  slippage_band: ["not_shared","none","low","medium","high"]
};
export default async (request, context) => {
  if (request.method !== "POST") return json(405, { error: "POST only." });
  const origin = request.headers.get("origin");
  if (origin && new URL(origin).host !== new URL(request.url).host) return json(403, { error: "Cross-origin submissions are not accepted." });
  if (!request.headers.get("content-type")?.toLowerCase().includes("application/json")) return json(415, { error: "Submit JSON only." });
  let data;
  try { const raw = await request.text(); if (raw.length > 4096) return json(413, { error: "Submission is too large." }); data = JSON.parse(raw); } catch { return json(400, { error: "Invalid JSON." }); }
  const allowed = ["symbol","forecast_date","usefulness","followed_forecast","execution_quality","self_reported_result","slippage_band","consent"];
  if (!data || typeof data !== "object" || Array.isArray(data) || Object.keys(data).some(k => !allowed.includes(k))) return json(400, { error: "Unexpected fields are not accepted. Do not submit personal or account information." });
  if (data.consent !== true || !Number.isInteger(data.usefulness) || data.usefulness < 1 || data.usefulness > 5 || typeof data.followed_forecast !== "boolean") return json(400, { error: "Explicit consent, a 1–5 usefulness rating and a followed-forecast choice are required." });
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(data.forecast_date || ""))) return json(400, { error: "Forecast date must use YYYY-MM-DD." });
  const day = new Date(data.forecast_date + "T00:00:00Z");
  const age = (Date.now() - day.getTime()) / 86400000;
  if (!Number.isFinite(day.getTime()) || day.toISOString().slice(0,10) !== data.forecast_date || age < -1 || age > 30) return json(400, { error: "Forecast date is outside the accepted 30-day feedback window." });
  if (!Object.entries(enums).every(([k, values]) => values.includes(data[k]))) return json(400, { error: "Invalid experience category." });
  const symbol = String(data.symbol || "").trim().toUpperCase();
  const secret = process.env.CONTRIBUTION_RATE_SECRET;
  if (!/^[A-Z0-9^._=-]{1,32}$/.test(symbol) || !secret || !context.ip) return json(503, { error: "Experience feedback is not configured." });
  const token = createHmac("sha256", secret).update("experience:" + context.ip).digest("hex");
  const client = await database().connect();
  try {
    const rate = await client.query(`INSERT INTO global_contribution_rate_limits(token_hash,window_started_at,request_count,expires_at)
      VALUES($1,now(),1,now()+interval '1 hour')
      ON CONFLICT(token_hash) DO UPDATE SET
        request_count=CASE WHEN global_contribution_rate_limits.window_started_at < now()-interval '1 hour' THEN 1 ELSE global_contribution_rate_limits.request_count+1 END,
        window_started_at=CASE WHEN global_contribution_rate_limits.window_started_at < now()-interval '1 hour' THEN now() ELSE global_contribution_rate_limits.window_started_at END,
        expires_at=now()+interval '1 hour' RETURNING request_count`, [token]);
    if (rate.rows[0].request_count > 8) return json(429, { error: "Feedback limit reached. Please try again later." });
    const saved = await client.query(`INSERT INTO global_trade_experience_feedback
      (forecast_date,symbol,usefulness,followed_forecast,execution_quality,self_reported_result,slippage_band,consent_version)
      SELECT $1,i.symbol,$3,$4,$5,$6,$7,'experience-consent-v1'
      FROM global_learning_instruments i WHERE i.symbol=$2 AND i.active=true
      RETURNING feedback_id,created_at`,
      [data.forecast_date,symbol,data.usefulness,data.followed_forecast,data.execution_quality,data.self_reported_result,data.slippage_band]);
    if (!saved.rowCount) return json(400, { error: "Instrument is not in the supported universe." });
    return json(201, { accepted: true, receipt: saved.rows[0].feedback_id, created_at: saved.rows[0].created_at,
      message: "Anonymous feedback received. Self-reported results are experience signals only, never market ground truth. Keep your receipt private to withdraw it." });
  } catch (error) {
    return json(503, { error: "Feedback service is temporarily unavailable." });
  } finally { client.release(); }
};
