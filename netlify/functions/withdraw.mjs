import { createHmac } from "node:crypto";
import pg from "pg";
const { Pool } = pg;
let pool;
const json = (statusCode, body) => new Response(JSON.stringify(body), {status:statusCode,headers:{"content-type":"application/json; charset=utf-8","cache-control":"no-store","x-content-type-options":"nosniff"}});
export default async (request, context) => {
  if (request.method !== "POST") return json(405,{error:"POST only."});
  const origin=request.headers.get("origin");
  if (origin && new URL(origin).host!==new URL(request.url).host) return json(403,{error:"Cross-origin requests are not accepted."});
  if (!request.headers.get("content-type")?.toLowerCase().includes("application/json")) return json(415,{error:"Submit JSON only."});
  let data; try {const raw=await request.text();if(raw.length>1024)return json(413,{error:"Request is too large."});data=JSON.parse(raw);} catch {return json(400,{error:"Invalid JSON."});}
  if (!data || Object.keys(data).length!==1 || typeof data.contribution_id!=="string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(data.contribution_id)) return json(400,{error:"A valid contribution receipt is required."});
  if (!process.env.DATABASE_URL || !process.env.CONTRIBUTION_RATE_SECRET || !context.ip) return json(503,{error:"Withdrawal service is not configured yet."});
  if (!pool) pool=new Pool({connectionString:process.env.DATABASE_URL,max:2,connectionTimeoutMillis:5000});
  const client=await pool.connect();
  try {
    const token=createHmac("sha256",process.env.CONTRIBUTION_RATE_SECRET).update(context.ip).digest("hex");
    await client.query("DELETE FROM global_contribution_rate_limits WHERE expires_at < now()");
    const rate=await client.query(`INSERT INTO global_contribution_rate_limits(token_hash,window_started_at,request_count,expires_at)
      VALUES($1,now(),1,now()+interval '1 hour') ON CONFLICT(token_hash) DO UPDATE SET
      request_count=CASE WHEN global_contribution_rate_limits.window_started_at<now()-interval '1 hour' THEN 1 ELSE global_contribution_rate_limits.request_count+1 END,
      window_started_at=CASE WHEN global_contribution_rate_limits.window_started_at<now()-interval '1 hour' THEN now() ELSE global_contribution_rate_limits.window_started_at END,
      expires_at=now()+interval '1 hour' RETURNING request_count`,[token]);
    if(rate.rows[0].request_count>12)return json(429,{error:"Request limit reached. Please try later."});
    const result=await client.query("DELETE FROM global_market_contributions WHERE contribution_id=$1 RETURNING contribution_id",[data.contribution_id]);
    if(!result.rowCount)return json(404,{error:"Receipt not found. It may already have been withdrawn."});
    return json(200,{withdrawn:true,message:"Your contribution was deleted and will not be used in future learning cycles. Previously released aggregate models cannot always be untrained."});
  } catch {return json(503,{error:"Withdrawal service is temporarily unavailable."});}
  finally {client.release();}
};
