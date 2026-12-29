import pg from "pg";

const { Client } = pg;
const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
};

function json(status, body) {
  return new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });
}

function sameOrigin(request) {
  const origin = request.headers.get("origin");
  return !origin || new URL(origin).origin === new URL(request.url).origin;
}

async function readJson(request, maxBytes) {
  if (!request.headers.get("content-type")?.toLowerCase().includes("application/json")) {
    return { error: json(415, { error: "Submit JSON only." }) };
  }
  const length = Number(request.headers.get("content-length") || 0);
  if (length > maxBytes) return { error: json(413, { error: "Request is too large." }) };
  if (!request.body) return { error: json(400, { error: "A JSON body is required." }) };
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel();
        return { error: json(413, { error: "Request is too large." }) };
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  try {
    return { data: JSON.parse(new TextDecoder().decode(bytes)) };
  } catch {
    return { error: json(400, { error: "Invalid JSON." }) };
  }
}

function validDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(value + "T00:00:00Z");
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function validPrice(value) {
  return typeof value === "number" && Number.isFinite(value) && value > 0 && value < 1e15;
}

async function withClient(env, callback) {
  const connectionString = env.HYPERDRIVE?.connectionString;
  if (!connectionString) throw new Error("HYPERDRIVE binding is not configured");
  const client = new Client({ connectionString, connectionTimeoutMillis: 5000 });
  await client.connect();
  try {
    return await callback(client);
  } finally {
    await client.end();
  }
}

async function hmacToken(secret, value) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const signature = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(value));
  return Array.from(new Uint8Array(signature), byte => byte.toString(16).padStart(2, "0")).join("");
}

async function rateAllowed(client, token, maximum) {
  await client.query("DELETE FROM global_contribution_rate_limits WHERE expires_at < now()");
  const result = await client.query(`INSERT INTO global_contribution_rate_limits(token_hash,window_started_at,request_count,expires_at)
    VALUES($1,now(),1,now()+interval '1 hour')
    ON CONFLICT(token_hash) DO UPDATE SET
      request_count=CASE WHEN global_contribution_rate_limits.window_started_at < now()-interval '1 hour' THEN 1 ELSE global_contribution_rate_limits.request_count+1 END,
      window_started_at=CASE WHEN global_contribution_rate_limits.window_started_at < now()-interval '1 hour' THEN now() ELSE global_contribution_rate_limits.window_started_at END,
      expires_at=now()+interval '1 hour'
    RETURNING request_count`, [token]);
  return result.rows[0].request_count <= maximum;
}

function clientIp(request) {
  return request.headers.get("cf-connecting-ip") || "unknown";
}

async function contribute(request, env) {
  if (request.method !== "POST") return json(405, { error: "POST only." });
  if (!sameOrigin(request)) return json(403, { error: "Cross-origin submissions are not accepted." });
  const parsed = await readJson(request, 8192);
  if (parsed.error) return parsed.error;
  const data = parsed.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return json(400, { error: "A JSON object is required." });
  const allowed = new Set(["symbol","market","currency","forecast_date","horizon","reference_close","predicted_close","range_low","range_high","probabilities","consent"]);
  if (Object.keys(data).some(key => !allowed.has(key))) return json(400, { error: "Unexpected fields are not accepted. Do not submit personal information." });
  const symbol = String(data.symbol || "").trim().toUpperCase();
  const market = String(data.market || "").trim();
  const currency = String(data.currency || "").trim().toUpperCase();
  if (!/^[A-Z0-9^._=-]{1,32}$/.test(symbol) || !/^[A-Za-z0-9 .&'-]{2,48}$/.test(market) || !/^[A-Z]{3}$/.test(currency)) {
    return json(400, { error: "Invalid instrument metadata." });
  }
  if (data.consent !== true || data.horizon !== "next_session" || !validDate(data.forecast_date)) {
    return json(400, { error: "Explicit consent, a valid forecast date and a next-session horizon are required." });
  }
  const day = new Date(data.forecast_date + "T00:00:00Z");
  const now = new Date();
  const delta = (Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()) - day.getTime()) / 86400000;
  if (delta < -1 || delta > 7) return json(400, { error: "Forecast date is outside the accepted submission window." });
  const { reference_close: reference, predicted_close: predicted, range_low: low, range_high: high } = data;
  if (![reference,predicted,low,high].every(validPrice) || low > predicted || predicted > high || high / low > 1.5) {
    return json(400, { error: "Prices and predicted range are invalid." });
  }
  const probabilities = data.probabilities;
  if (!probabilities || typeof probabilities !== "object" || Array.isArray(probabilities) ||
      Object.keys(probabilities).sort().join(",") !== "DOWN,FLAT,UP" ||
      ![probabilities.DOWN,probabilities.FLAT,probabilities.UP].every(value => typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1) ||
      Math.abs(probabilities.DOWN + probabilities.FLAT + probabilities.UP - 1) > 0.02) {
    return json(400, { error: "Provide valid DOWN, FLAT and UP probabilities summing to 1.0." });
  }
  if (!env.CONTRIBUTION_RATE_SECRET) return json(503, { error: "Contribution intake is not configured yet." });
  try {
    const token = await hmacToken(env.CONTRIBUTION_RATE_SECRET, clientIp(request));
    return await withClient(env, async client => {
      if (!await rateAllowed(client, token, 12)) return json(429, { error: "Submission limit reached. Please try again later." });
      await client.query("BEGIN");
      try {
        const instrument = await client.query("SELECT symbol,market,currency FROM global_learning_instruments WHERE symbol=$1 AND active=true", [symbol]);
        if (!instrument.rowCount || instrument.rows[0].market !== market || instrument.rows[0].currency.trim() !== currency) {
          await client.query("ROLLBACK");
          return json(400, { error: "Instrument is not in the supported market universe or its metadata does not match." });
        }
        const total = probabilities.DOWN + probabilities.FLAT + probabilities.UP;
        const normalized = [probabilities.DOWN,probabilities.FLAT,probabilities.UP].map(value => value / total);
        const saved = await client.query(`INSERT INTO global_market_contributions
          (forecast_date,symbol,market,currency,horizon,reference_close,predicted_close,range_low,range_high,probability_down,probability_flat,probability_up,consent_version)
          VALUES($1,$2,$3,$4,'next_session',$5,$6,$7,$8,$9,$10,$11,'global-learning-consent-v1')
          RETURNING contribution_id,created_at`,
          [data.forecast_date,symbol,market,currency,reference,predicted,low,high,...normalized]);
        await client.query("COMMIT");
        return json(201, { accepted: true, contribution_id: saved.rows[0].contribution_id, created_at: saved.rows[0].created_at,
          message: "Contribution received. It will not influence forecasts unless its market outcome is independently verified and the cohort passes validation." });
      } catch (error) {
        await client.query("ROLLBACK");
        throw error;
      }
    });
  } catch (error) {
    console.error(JSON.stringify({ message: "contribution endpoint failed", error: String(error) }));
    return json(503, { error: "Contribution service is temporarily unavailable." });
  }
}

async function experience(request, env) {
  if (request.method !== "POST") return json(405, { error: "POST only." });
  if (!sameOrigin(request)) return json(403, { error: "Cross-origin submissions are not accepted." });
  const parsed = await readJson(request, 4096);
  if (parsed.error) return parsed.error;
  const data = parsed.data;
  const allowed = ["symbol","forecast_date","usefulness","followed_forecast","execution_quality","self_reported_result","slippage_band","consent"];
  if (!data || typeof data !== "object" || Array.isArray(data) || Object.keys(data).some(key => !allowed.includes(key))) {
    return json(400, { error: "Unexpected fields are not accepted. Do not submit personal or account information." });
  }
  const enums = {
    execution_quality: ["not_applicable","good","acceptable","poor","not_executed"],
    self_reported_result: ["not_shared","positive","neutral","negative"],
    slippage_band: ["not_shared","none","low","medium","high"],
  };
  if (data.consent !== true || !Number.isInteger(data.usefulness) || data.usefulness < 1 || data.usefulness > 5 ||
      typeof data.followed_forecast !== "boolean" || !Object.entries(enums).every(([key, values]) => values.includes(data[key]))) {
    return json(400, { error: "Explicit consent and valid experience categories are required." });
  }
  if (!validDate(data.forecast_date)) return json(400, { error: "Forecast date must use YYYY-MM-DD." });
  const age = (Date.now() - new Date(data.forecast_date + "T00:00:00Z").getTime()) / 86400000;
  if (age < -1 || age > 30) return json(400, { error: "Forecast date is outside the accepted 30-day feedback window." });
  const symbol = String(data.symbol || "").trim().toUpperCase();
  if (!/^[A-Z0-9^._=-]{1,32}$/.test(symbol) || !env.CONTRIBUTION_RATE_SECRET) return json(503, { error: "Experience feedback is not configured." });
  try {
    const token = await hmacToken(env.CONTRIBUTION_RATE_SECRET, "experience:" + clientIp(request));
    return await withClient(env, async client => {
      if (!await rateAllowed(client, token, 8)) return json(429, { error: "Feedback limit reached. Please try again later." });
      const saved = await client.query(`INSERT INTO global_trade_experience_feedback
        (forecast_date,symbol,usefulness,followed_forecast,execution_quality,self_reported_result,slippage_band,consent_version)
        SELECT $1,i.symbol,$3,$4,$5,$6,$7,'experience-consent-v1'
        FROM global_learning_instruments i WHERE i.symbol=$2 AND i.active=true
        RETURNING feedback_id,created_at`,
        [data.forecast_date,symbol,data.usefulness,data.followed_forecast,data.execution_quality,data.self_reported_result,data.slippage_band]);
      if (!saved.rowCount) return json(400, { error: "Instrument is not in the supported universe." });
      return json(201, { accepted: true, receipt: saved.rows[0].feedback_id, created_at: saved.rows[0].created_at,
        message: "Anonymous feedback received. Self-reported results are experience signals only, never market ground truth. Keep your receipt private to withdraw it." });
    });
  } catch (error) {
    console.error(JSON.stringify({ message: "experience endpoint failed", error: String(error) }));
    return json(503, { error: "Experience feedback is temporarily unavailable." });
  }
}

function validReceipt(value) {
  return typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}

async function withdraw(request, env) {
  if (request.method !== "POST") return json(405, { error: "POST only." });
  if (!sameOrigin(request)) return json(403, { error: "Cross-origin requests are not accepted." });
  const parsed = await readJson(request, 1024);
  if (parsed.error) return parsed.error;
  const data = parsed.data;
  if (!data || Object.keys(data).length !== 1 || !validReceipt(data.contribution_id)) {
    return json(400, { error: "A valid contribution receipt is required." });
  }
  if (!env.CONTRIBUTION_RATE_SECRET) return json(503, { error: "Withdrawal service is not configured yet." });
  try {
    const token = await hmacToken(env.CONTRIBUTION_RATE_SECRET, "withdraw:" + clientIp(request));
    return await withClient(env, async client => {
      if (!await rateAllowed(client, token, 12)) return json(429, { error: "Request limit reached. Please try later." });
      const result = await client.query("DELETE FROM global_market_contributions WHERE contribution_id=$1 RETURNING contribution_id", [data.contribution_id]);
      if (!result.rowCount) return json(404, { error: "Receipt not found. It may already have been withdrawn." });
      return json(200, { withdrawn: true, message: "Your contribution was deleted and will not be used in future learning cycles. Previously released aggregate models cannot always be untrained." });
    });
  } catch (error) {
    console.error(JSON.stringify({ message: "contribution withdrawal failed", error: String(error) }));
    return json(503, { error: "Withdrawal service is temporarily unavailable." });
  }
}

async function withdrawExperience(request, env) {
  if (request.method !== "POST") return json(405, { error: "POST only." });
  if (!sameOrigin(request)) return json(403, { error: "Cross-origin requests are not accepted." });
  const parsed = await readJson(request, 1024);
  if (parsed.error) return parsed.error;
  const data = parsed.data;
  if (!data || Object.keys(data).some(key => key !== "receipt") || !validReceipt(data.receipt)) {
    return json(400, { error: "A valid feedback receipt is required." });
  }
  if (!env.CONTRIBUTION_RATE_SECRET) return json(503, { error: "Feedback withdrawal is not configured." });
  try {
    const token = await hmacToken(env.CONTRIBUTION_RATE_SECRET, "experience-withdraw:" + clientIp(request));
    return await withClient(env, async client => {
      if (!await rateAllowed(client, token, 12)) return json(429, { error: "Request limit reached. Please try later." });
      const result = await client.query("DELETE FROM global_trade_experience_feedback WHERE feedback_id=$1", [data.receipt]);
      return json(200, { deleted: result.rowCount === 1, message: result.rowCount ? "Feedback deleted from future use." : "No matching feedback was found." });
    });
  } catch (error) {
    console.error(JSON.stringify({ message: "experience withdrawal failed", error: String(error) }));
    return json(503, { error: "Feedback withdrawal is temporarily unavailable." });
  }
}

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (path === "/api/contribute") return contribute(request, env);
    if (path === "/api/withdraw") return withdraw(request, env);
    if (path === "/api/experience") return experience(request, env);
    if (path === "/api/withdraw-experience") return withdrawExperience(request, env);
    return env.ASSETS.fetch(request);
  },
};
