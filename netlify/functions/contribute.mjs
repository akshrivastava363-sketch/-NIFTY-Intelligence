import { createHmac } from "node:crypto";
import pg from "pg";

const { Pool } = pg;
let pool;
function database() {
  if (!process.env.DATABASE_URL) throw new Error("DATABASE_URL is not configured");
  if (!pool) pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 3, idleTimeoutMillis: 10000, connectionTimeoutMillis: 5000 });
  return pool;
}
const json = (statusCode, body) => new Response(JSON.stringify(body), {
  status: statusCode, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" }
});
function validNumber(v) { return typeof v === "number" && Number.isFinite(v) && v > 0 && v < 1e15; }

export default async (request, context) => {
  if (request.method !== "POST") return json(405, { error: "POST only." });
  const origin = request.headers.get("origin");
  if (origin && new URL(origin).host !== new URL(request.url).host) return json(403, { error: "Cross-origin submissions are not accepted." });
  if (!request.headers.get("content-type")?.toLowerCase().includes("application/json")) return json(415, { error: "Submit JSON only." });
  let data;
  try { const raw = await request.text(); if (raw.length > 8192) return json(413, { error: "Submission is too large." }); data = JSON.parse(raw); } catch { return json(400, { error: "Invalid JSON." }); }
  if (!data || typeof data !== "object" || Array.isArray(data)) return json(400, { error: "A JSON object is required." });
  const allowed = new Set(["symbol","market","currency","forecast_date","horizon","reference_close","predicted_close","range_low","range_high","probabilities","consent"]);
  if (Object.keys(data).some(k => !allowed.has(k))) return json(400, { error: "Unexpected fields are not accepted. Do not submit personal information." });
  const symbol = String(data.symbol || "").trim().toUpperCase();
  const market = String(data.market || "").trim();
  const currency = String(data.currency || "").trim().toUpperCase();
  if (!/^[A-Z0-9^._=-]{1,32}$/.test(symbol) || !/^[A-Za-z0-9 .&'-]{2,48}$/.test(market) || !/^[A-Z]{3}$/.test(currency)) return json(400, { error: "Invalid instrument metadata." });
  if (data.consent !== true || data.horizon !== "next_session") return json(400, { error: "Explicit consent and a next-session horizon are required." });
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(data.forecast_date || ""))) return json(400, { error: "Forecast date must use YYYY-MM-DD." });
  const day = new Date(data.forecast_date + "T00:00:00Z");
  if (!Number.isFinite(day.getTime()) || day.toISOString().slice(0,10) !== data.forecast_date) return json(400, { error: "Invalid forecast date." });
  const now = new Date(); const delta = (Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate()) - day.getTime()) / 86400000;
  if (delta < -1 || delta > 7) return json(400, { error: "Forecast date is outside the accepted submission window." });
  const { reference_close: reference, predicted_close: predicted, range_low: low, range_high: high } = data;
  if (![reference,predicted,low,high].every(validNumber) || low > predicted || predicted > high || high / low > 1.5) return json(400, { error: "Prices and predicted range are invalid." });
  const p = data.probabilities;
  if (!p || typeof p !== "object" || Array.isArray(p) || Object.keys(p).sort().join(",") !== "DOWN,FLAT,UP" || ![p.DOWN,p.FLAT,p.UP].every(v => typeof v === "number" && Number.isFinite(v) && v >= 0 && v <= 1) || Math.abs(p.DOWN+p.FLAT+p.UP-1) > 0.02) return json(400, { error: "Provide valid DOWN, FLAT and UP probabilities summing to 1.0." });
  const secret = process.env.CONTRIBUTION_RATE_SECRET;
  if (!secret || !context.ip) return json(503, { error: "Contribution intake is not configured yet." });
  const tokenHash = createHmac("sha256", secret).update(context.ip).digest("hex");
  const client = await database().connect();
  try {
    await client.query("DELETE FROM global_contribution_rate_limits WHERE expires_at < now()");
    const rate = await client.query(`INSERT INTO global_contribution_rate_limits(token_hash,window_started_at,request_count,expires_at)
      VALUES($1,now(),1,now()+interval '1 hour')
      ON CONFLICT(token_hash) DO UPDATE SET
        request_count=CASE WHEN global_contribution_rate_limits.window_started_at < now()-interval '1 hour' THEN 1 ELSE global_contribution_rate_limits.request_count+1 END,
        window_started_at=CASE WHEN global_contribution_rate_limits.window_started_at < now()-interval '1 hour' THEN now() ELSE global_contribution_rate_limits.window_started_at END,
        expires_at=now()+interval '1 hour'
      RETURNING request_count`, [tokenHash]);
    if (rate.rows[0].request_count > 12) return json(429, { error: "Submission limit reached. Please try again later." });
    await client.query("BEGIN");
    const instrument = await client.query("SELECT symbol, market, currency FROM global_learning_instruments WHERE symbol=$1 AND active=true", [symbol]);
    if (!instrument.rowCount || instrument.rows[0].market !== market || instrument.rows[0].currency.trim() !== currency) {
      await client.query("ROLLBACK"); return json(400, { error: "Instrument is not in the supported market universe or its metadata does not match." });
    }
    const normalized = [p.DOWN,p.FLAT,p.UP].map(v => v/(p.DOWN+p.FLAT+p.UP));
    const saved = await client.query(`INSERT INTO global_market_contributions
      (forecast_date,symbol,market,currency,horizon,reference_close,predicted_close,range_low,range_high,probability_down,probability_flat,probability_up,consent_version)
      VALUES($1,$2,$3,$4,'next_session',$5,$6,$7,$8,$9,$10,$11,'global-learning-consent-v1') RETURNING contribution_id,created_at`,
      [data.forecast_date,symbol,market,currency,reference,predicted,low,high,...normalized]);
    await client.query("COMMIT");
    return json(201, { accepted: true, contribution_id: saved.rows[0].contribution_id, created_at: saved.rows[0].created_at, message: "Contribution received. It will not influence forecasts unless its market outcome is independently verified and the cohort passes validation." });
  } catch (error) {
    await client.query("ROLLBACK");
    return json(503, { error: "Contribution service is temporarily unavailable." });
  } finally { client.release(); }
};
