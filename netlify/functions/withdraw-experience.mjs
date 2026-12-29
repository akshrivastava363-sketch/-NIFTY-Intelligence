import pg from "pg";
const { Pool } = pg;
let pool;
export default async request => {
  const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" } });
  if (request.method !== "POST") return json(405, { error: "POST only." });
  if (!request.headers.get("content-type")?.toLowerCase().includes("application/json")) return json(415, { error: "Submit JSON only." });
  let data;
  try { const raw = await request.text(); if (raw.length > 1024) return json(413, { error: "Request too large." }); data = JSON.parse(raw); } catch { return json(400, { error: "Invalid JSON." }); }
  if (Object.keys(data || {}).some(k => k !== "receipt") || !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(String(data?.receipt || ""))) return json(400, { error: "A valid feedback receipt is required." });
  if (!process.env.DATABASE_URL) return json(503, { error: "Feedback withdrawal is not configured." });
  if (!pool) pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 2, connectionTimeoutMillis: 5000 });
  const client = await pool.connect();
  try {
    const result = await client.query("DELETE FROM global_trade_experience_feedback WHERE feedback_id=$1", [data.receipt]);
    return json(200, { deleted: result.rowCount === 1, message: result.rowCount ? "Feedback deleted from future use." : "No matching feedback was found." });
  } catch { return json(503, { error: "Withdrawal service is temporarily unavailable." }); }
  finally { client.release(); }
};
