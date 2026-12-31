const $=id=>document.getElementById(id);
let allAssets=[];
function localTimeLabel(){
 const now=new Date();const zone=Intl.DateTimeFormat().resolvedOptions().timeZone||"Local timezone";
 const time=new Intl.DateTimeFormat(undefined,{hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:true,timeZoneName:"short"}).format(now);
 const date=new Intl.DateTimeFormat(undefined,{weekday:"short",year:"numeric",month:"short",day:"2-digit"}).format(now);
 $("local-clock").textContent=time+" · "+zone;
 $("local-date").textContent=date;
}

let predictionHistory={records:[],summary:{overall:{},by_symbol:{},pending:0,forecast_records:0}};
let selectedSymbol="";
let historySymbol="";
let selectedMarkets=new Set();
let allMarketsSelected=true;
const marketFlags={"India":"🇮🇳","United States":"🇺🇸","United Kingdom":"🇬🇧","Germany":"🇩🇪","France":"🇫🇷","Eurozone":"🇪🇺","Netherlands":"🇳🇱","Japan":"🇯🇵","Hong Kong":"🇭🇰","China":"🇨🇳","South Korea":"🇰🇷","Australia":"🇦🇺"};
const marketLabel=m=>(marketFlags[m]||"🌐")+" "+m;
const money=(v,c)=>Number.isFinite(Number(v))?new Intl.NumberFormat("en-IN",{style:"currency",currency:c||"USD",maximumFractionDigits:2}).format(Number(v)):"—";
const percent=v=>Number.isFinite(Number(v))?(Number(v)*100).toFixed(1)+"%":"—";
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function addOptions(id,values,format=v=>v){const el=$(id);const current=el.value;el.replaceChildren(new Option(id==="instrument-filter"?"All instruments":id==="sector-filter"?"All sectors":id==="history-instrument-filter"?"All instruments":"All outlooks",""));[...new Set(values.filter(Boolean))].sort().forEach(v=>el.add(new Option(format(v),v)));if([...el.options].some(o=>o.value===current))el.value=current;}
function buildMarkets(){
 const host=$("market-options");host.replaceChildren();
 const markets=[...new Set(allAssets.map(a=>a.market).filter(Boolean))].sort();
 const addChoice=(market,isAll=false)=>{
  const label=document.createElement("label");label.className="market-option";
  const input=document.createElement("input");input.type="checkbox";
  input.checked=isAll?allMarketsSelected:(allMarketsSelected||selectedMarkets.has(market));
  input.addEventListener("change",()=>{
   if(isAll){allMarketsSelected=input.checked;selectedMarkets.clear();}
   else{
    if(allMarketsSelected){allMarketsSelected=false;selectedMarkets=new Set(markets);}
    input.checked?selectedMarkets.add(market):selectedMarkets.delete(market);
    if(selectedMarkets.size===markets.length){allMarketsSelected=true;selectedMarkets.clear();}
   }
   updateMarketSummary();buildMarkets();render();
  });
  if(isAll){const text=document.createElement("span");text.className="market-name";text.textContent="Select all markets";label.append(input,text);}else{const flag=document.createElement("span");flag.className="market-flag";flag.setAttribute("aria-hidden","true");flag.textContent=marketFlags[market]||"🌐";const name=document.createElement("span");name.className="market-name";name.textContent=market;label.append(input,flag,name);}host.append(label);
 };
 addChoice("",true);markets.forEach(m=>addChoice(m));updateMarketSummary();
}
function updateMarketSummary(){
 const count=new Set(allAssets.map(a=>a.market).filter(Boolean)).size;
 $("market-summary").textContent=allMarketsSelected?"All markets":selectedMarkets.size?selectedMarkets.size+" of "+count+" markets":"No markets selected";
}
function matches(a){const q=$("search").value.trim().toLowerCase(),type=$("type-filter").value,sector=$("sector-filter").value,signal=$("signal-filter").value;return(!q||[a.name,a.symbol,a.market,a.exchange,a.sector].join(" ").toLowerCase().includes(q))&&(allMarketsSelected||selectedMarkets.has(a.market))&&(!type||a.category===type)&&(!sector||a.sector===sector)&&(!signal||(signal==="UNAVAILABLE"?a.status!=="ready":a.status==="ready"&&a.decision===signal));}
function render(){const rows=allAssets.filter(matches);$("result-count").textContent=rows.length+" instruments";const body=$("assets");body.replaceChildren();if(!rows.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=7;td.className="empty";td.textContent="No instruments match these filters.";tr.append(td);body.append(tr);}rows.forEach(a=>{const tr=document.createElement("tr");tr.tabIndex=0;tr.className="asset-row"+(a.symbol===selectedSymbol?" selected":"");tr.setAttribute("aria-label","View analysis for "+a.name);const name=document.createElement("td");name.className="instrument";const strong=document.createElement("strong"),small=document.createElement("small");strong.textContent=a.name;small.textContent=a.symbol+" · "+a.exchange;name.append(strong,small);tr.append(name,cell(marketLabel(a.market)+" · "+a.sector),cell(a.status==="ready"?money(a.reference_close,a.currency):"Unavailable","mono"),cell(a.status==="ready"?a.decision:"UNAVAILABLE","signal "+(a.status==="ready"?String(a.decision).toLowerCase():"unavailable")),cell(a.status==="ready"?percent(a.confidence):"—","mono"),cell(a.status==="ready"?money(a.range_low,a.currency)+" – "+money(a.range_high,a.currency):"—","mono"),cell(a.status==="ready"?percent(a.validation?.balanced_accuracy):"—","mono"));tr.title=a.status==="ready"?"Last completed bar: "+a.last_close_date:"Unavailable: "+(a.error||"No data");tr.addEventListener("click",()=>selectAsset(a.symbol));tr.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();selectAsset(a.symbol);}});body.append(tr);});const dropdown=$("instrument-filter"),previous=selectedSymbol;dropdown.replaceChildren(new Option("Choose a stock or index",""));rows.slice().sort((a,b)=>a.name.localeCompare(b.name)).forEach(a=>dropdown.add(new Option(a.name+" · "+marketLabel(a.market)+" · "+a.category,a.symbol)));if(rows.some(a=>a.symbol===previous))dropdown.value=previous;else if(rows.length)selectAsset(rows[0].symbol,false,false);else{selectedSymbol="";renderDetail(null);}if(rows.length)$("result-count").textContent=rows.length+" instruments";}
function cell(value,cls=""){const td=document.createElement("td");td.textContent=value??"—";if(cls)td.className=cls;return td;}
function selectAsset(symbol,updateSelect=true,syncHistory=true){selectedSymbol=symbol;if(syncHistory){historySymbol=symbol;if($("history-instrument-filter"))$("history-instrument-filter").value=symbol;}const a=allAssets.find(x=>x.symbol===symbol);if(updateSelect&&$("instrument-filter").value!==symbol)$("instrument-filter").value=symbol;document.querySelectorAll(".asset-row").forEach(r=>r.classList.toggle("selected",r.querySelector(".instrument small")?.textContent.startsWith(symbol+" · ")));renderDetail(a);renderHistory();loadAssetContext(a);}
function bar(label,value){const n=Math.max(0,Math.min(1,Number(value)||0));return '<div class="prob-row"><div><span>'+esc(label)+'</span><strong>'+percent(n)+'</strong></div><div class="prob-track"><i style="width:'+(n*100)+'%"></i></div></div>';}
let assetHistoryCache={};
let activeHistorySymbol="";
function historyFile(symbol){return symbol.replace(/[^A-Za-z0-9_.-]/g,"_");}
function renderAssetContext(period="weekly_last_2_months"){
 const data=assetHistoryCache[activeHistorySymbol];const body=$("price-history-rows");body.replaceChildren();
 if(!data){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.className="empty";td.textContent="Five-year history is not yet published for this instrument.";tr.append(td);body.append(tr);$("news-count").textContent="Unavailable";$("asset-news").textContent="No news feed published.";return;}
 const rows=period==="daily"?data.daily:data[period]||[];
 const shown=rows.slice(-Math.min(rows.length,period==="daily"?40:80)).reverse();
 if(!shown.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.className="empty";td.textContent="No historical bars are available for this period.";tr.append(td);body.append(tr);}
 shown.forEach(r=>{const tr=document.createElement("tr");[r.date,r.open,r.high,r.low,r.close,r.volume].forEach((v,i)=>{const td=document.createElement("td");td.textContent=i===0?v:(v===undefined?"—":i===5?Number(v).toLocaleString():money(v,data.currency));if(i===0)td.className="mono";tr.append(td);});body.append(tr);});
 const articles=data.news?.articles||[];$("news-count").textContent=articles.length+" headlines";
 const news=$("asset-news");news.replaceChildren();
 if(!articles.length){const p=document.createElement("p");p.className="empty";p.textContent="No matching articles were returned by the news provider.";news.append(p);}
 articles.forEach(item=>{const row=document.createElement("article");row.className="news-item";const link=document.createElement("a");link.href=item.url;link.target="_blank";link.rel="noopener noreferrer";link.textContent=item.title||"Untitled article";const meta=document.createElement("small");meta.textContent=[item.source,item.published,item.country].filter(Boolean).join(" · ");row.append(link,meta);news.append(row);});
 $("context-subtitle").textContent="Source: Yahoo Finance / yfinance · "+(data.daily?.length||0)+" daily bars · "+(data.updated_at||"");
}
async function loadAssetContext(asset){
 if(!asset)return;activeHistorySymbol=asset.symbol;$("context-title").textContent=asset.name+" · five-year price history & news";
 const key=historyFile(asset.symbol);$("price-history-rows").innerHTML='<tr><td colspan="6" class="empty">Loading historical prices…</td></tr>';$("asset-news").textContent="Loading related headlines…";
 if(!assetHistoryCache[asset.symbol]){
  try{const [pr,nr]=await Promise.all([fetch("/data/history/"+key+".json"),fetch("/data/news/"+key+".json")]);
   if(!pr.ok)throw Error("History file not published");const prices=await pr.json();prices.news=nr.ok?await nr.json():{articles:[]};assetHistoryCache[asset.symbol]=prices;
  }catch(error){$("price-history-rows").innerHTML='<tr><td colspan="6" class="empty">Historical data is not available yet. The scheduled publisher must complete successfully.</td></tr>';$("asset-news").textContent="News unavailable.";return;}
 }
 renderAssetContext($("history-period").value);
}
function renderDetail(a){const host=$("analysis");if(!a){host.innerHTML='<div class="analysis-empty">Choose a stock or index to see its individual market analysis.</div>';return;}const ready=a.status==="ready",v=a.validation||{},p=a.probabilities||{};const expected=ready&&Number.isFinite(Number(a.predicted_close))?((Number(a.predicted_close)/Number(a.reference_close))-1):NaN;const closeTime=ready&&a.last_close_date?Date.parse(a.last_close_date+"T12:00:00Z"):NaN;const age=Number.isFinite(closeTime)?Math.max(0,Math.floor((Date.now()-closeTime)/86400000)):null;const freshness=age===null?"Not available":age>5?"Potentially stale":age>2?"Latest published daily bar":"Recent daily bar";host.innerHTML='<div class="analysis-top"><div><p class="eyebrow">INSTRUMENT ANALYSIS</p><h2>'+esc(a.name)+'</h2><p class="analysis-meta">'+esc(a.symbol)+' · '+esc(a.market)+' · '+esc(a.exchange)+' · '+esc(a.category)+' · '+esc(a.sector)+'</p></div><span class="signal '+(ready?String(a.decision).toLowerCase():"unavailable")+'">'+(ready?esc(a.decision):"UNAVAILABLE")+'</span></div>'+(ready?'<div class="analysis-metrics"><div><span>LAST CLOSE</span><strong>'+money(a.reference_close,a.currency)+'</strong><small>'+esc(a.last_close_date||"Date unavailable")+'</small></div><div><span>ESTIMATED NEXT CLOSE</span><strong>'+money(a.predicted_close,a.currency)+'</strong><small>'+percent(expected)+' modelled move</small></div><div><span>ESTIMATED RANGE</span><strong>'+money(a.range_low,a.currency)+' – '+money(a.range_high,a.currency)+'</strong><small>Next available session</small></div><div><span>MODEL CONFIDENCE</span><strong>'+percent(a.confidence)+'</strong><small>'+esc(freshness)+'</small></div></div><div class="analysis-columns"><section><h3>Directional probabilities</h3>'+bar("UP",p.UP)+bar("FLAT",p.FLAT)+bar("DOWN",p.DOWN)+'<p class="analysis-note">Probabilities are model estimates, not guaranteed calibrated probabilities. A directional signal is withheld when the confidence threshold is not met.</p></section><section><h3>Historical holdout validation</h3><div class="validation-list"><div><span>Balanced accuracy</span><strong>'+percent(v.balanced_accuracy)+'</strong></div><div><span>Accuracy</span><strong>'+percent(v.accuracy)+'</strong></div><div><span>Holdout observations</span><strong>'+(v.holdout_rows??"—")+'</strong></div><div><span>Regression error (return MAE)</span><strong>'+percent(v.regression_mae_return)+'</strong></div><div><span>Forecast horizon</span><strong>'+esc(a.forecast_horizon||"Next available session")+'</strong></div><div><span>Data source</span><strong>Yahoo Finance / yfinance</strong></div></div></section></div>':'<div class="unavailable-box"><h3>Analysis unavailable for this instrument</h3><p>'+(a.error==="No daily history returned"?"Yahoo Finance returned no daily OHLC history for "+esc(a.symbol)+". The ticker may have changed, may not be covered by this free feed, or the provider may have temporarily returned no data.":esc(a.error||"The available price history did not meet the model minimum."))+'</p><p>No forecast has been fabricated. Try another instrument or refresh after the next data run.</p></div>')+'<p class="analysis-note">Educational research only. Data may be delayed, incomplete or revised. Verify prices independently; this is not investment advice.</p>';}
function renderHistory(){
 const records=Array.isArray(predictionHistory.records)?predictionHistory.records:[];
 const summary=predictionHistory.summary||{};
 const metric=historySymbol?(summary.by_symbol||{})[historySymbol]||{}:summary.overall||{};
 const evaluated=metric.evaluated||0;
 const pct=v=>v!==null&&v!==undefined&&Number.isFinite(Number(v))?(Number(v)*100).toFixed(1)+"%":"—";
 $("history-count").textContent=(summary.forecast_records||records.length)+" saved forecasts · "+(summary.pending||0)+" pending";
 $("history-subtitle").textContent=historySymbol?"Daily forecast record for "+(allAssets.find(a=>a.symbol===historySymbol)?.name||historySymbol):"All supported stocks and indices · select an instrument to isolate its daily record.";
 const values=[evaluated,pct(metric.directional_accuracy),pct(metric.signal_accuracy),pct(metric.mean_absolute_error_pct),pct(metric.range_hit_rate)];
 const labels=["EVALUATED FORECASTS","DIRECTIONAL ACCURACY","SIGNAL ACCURACY","MEAN ABSOLUTE PRICE ERROR","PREDICTION RANGE HIT RATE"];
 $("history-metrics").innerHTML=values.map((v,i)=>'<div><span>'+labels[i]+'</span><strong>'+v+'</strong></div>').join("");
 const rows=(historySymbol?records.filter(r=>r.symbol===historySymbol):records.slice()).sort((a,b)=>(b.forecast_date||"").localeCompare(a.forecast_date||"")).slice(0,40);
 const body=$("history-rows");body.replaceChildren();
 if(!rows.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.className="empty";td.textContent=historySymbol?"No saved forecast history for this instrument yet. Its first daily forecast will appear after the next successful run.":"No prediction history has been published yet. The ledger starts with the next successful daily forecast run.";tr.append(td);body.append(tr);return;}
 rows.forEach(r=>{
  const tr=document.createElement("tr"),out=r.outcome;
  const status=out?(out.directional_correct?"Correct":"Incorrect"):"Pending";
  const statusClass=out?(out.directional_correct?"history-good":"history-bad"):"history-pending";
  const error=out?pct(out.absolute_error_pct):"Pending";
  const actual=out?money(out.actual_close,r.currency):"Pending";
  const detail=out?("Actual session "+out.actual_date+" · "+out.actual_direction):"Awaiting next completed market session";
  [r.forecast_date,r.name+" · "+r.symbol,money(r.predicted_close,r.currency),actual,error,status].forEach((v,i)=>{
   const td=document.createElement("td");td.textContent=v; if(i===5){td.className=statusClass;td.title=detail;} if(i===1)td.className="instrument";if(i===0)td.className="mono";tr.append(td);
  });
  body.append(tr);
 });
}
async function load(){const button=$("refresh");button.disabled=true;button.textContent="↻ Loading…";$("coverage").textContent="Checking published market data…";try{const r=await fetch("/data/markets.json?v="+Date.now(),{cache:"no-store"});if(!r.ok)throw Error("Market snapshot not published (HTTP "+r.status+")");const data=await r.json();if(!Array.isArray(data.assets))throw Error("Published market file has no assets list");allAssets=data.assets;$("updated").textContent=data.generated_at?new Date(data.generated_at).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"medium"}):"—";$("total").textContent=data.coverage?.configured??allAssets.length;$("ready").textContent=data.coverage?.ready??allAssets.filter(a=>a.status==="ready").length;$("missing").textContent=data.coverage?.unavailable??allAssets.filter(a=>a.status!=="ready").length;$("markets-count").textContent=new Set(allAssets.map(a=>a.market)).size;const generated=Date.parse(data.generated_at||"");const snapshotAge=Number.isFinite(generated)?Math.floor((Date.now()-generated)/86400000):null;$("coverage").textContent=(snapshotAge!==null&&snapshotAge>2?"⚠ Possibly stale · ":"Snapshot timestamp · ")+(data.generated_at?new Date(data.generated_at).toLocaleString():"timestamp unavailable");$("method").textContent=data.method||$("method").textContent;addOptions("sector-filter",allAssets.map(a=>a.sector));addOptions("history-instrument-filter",allAssets.map(a=>a.symbol),s=>{const a=allAssets.find(x=>x.symbol===s);return a?a.name+" · "+a.market:s;});const contributionSelect=$("contribution-instrument");contributionSelect.replaceChildren(new Option("Choose an instrument",""));allAssets.filter(a=>a.status==="ready").sort((a,b)=>a.name.localeCompare(b.name)).forEach(a=>contributionSelect.add(new Option(a.name+" · "+a.market,a.symbol)));$("contribution-date").value=new Date().toISOString().slice(0,10);buildMarkets();render();try{const hr=await fetch("/data/prediction_history.json?v="+Date.now(),{cache:"no-store"});if(hr.ok)predictionHistory=await hr.json();else predictionHistory={records:[],summary:{overall:{},by_symbol:{},pending:0,forecast_records:0}};}catch(historyError){console.warn("Prediction history unavailable",historyError);}renderHistory();}catch(e){$("coverage").textContent="Market data unavailable";$("assets").innerHTML='<tr><td colspan="7" class="empty">'+esc(e.message)+'. The forecast pipeline must publish /data/markets.json before results can appear.</td></tr>';$("analysis").innerHTML='<div class="unavailable-box"><h3>Waiting for published market data</h3><p>'+esc(e.message)+'</p><p>Refresh reloads the latest published snapshot; it does not run the forecasting models in your browser.</p></div>';}finally{button.disabled=false;button.textContent="↻ Refresh";}}
["search","type-filter","sector-filter","signal-filter"].forEach(id=>$(id).addEventListener(id==="search"?"input":"change",render));
$("instrument-filter").addEventListener("change",e=>{if(e.target.value)selectAsset(e.target.value);});
$("history-instrument-filter").addEventListener("change",e=>{historySymbol=e.target.value;renderHistory();});

$("withdraw-submit").addEventListener("click",async()=>{
 const receipt=$("withdraw-receipt").value.trim(),status=$("withdraw-status"),button=$("withdraw-submit");
 if(!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(receipt)){status.textContent="Enter the UUID receipt shown after a successful contribution.";return;}
 if(!confirm("Delete this contribution so it cannot be used in future learning? Previously released aggregate models cannot always be untrained."))return;
 button.disabled=true;status.textContent="Processing withdrawal…";
 try{const response=await fetch("/api/withdraw",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({contribution_id:receipt})});const result=await response.json();if(!response.ok)throw new Error(result.error||"Withdrawal failed.");status.textContent=result.message;$("withdraw-receipt").value="";}
 catch(error){status.textContent=error.message;}
 finally{button.disabled=false;}
});
$("refresh").addEventListener("click",load);

$("contribution-form").addEventListener("submit",async event=>{
 event.preventDefault();
 const status=$("contribution-status"),button=$("contribution-submit"),asset=allAssets.find(a=>a.symbol===$("contribution-instrument").value);
 if(!asset){status.textContent="Choose a supported instrument.";return;}
 const number=id=>Number($(id).value);
 const down=number("contribution-down"),flat=number("contribution-flat"),up=number("contribution-up");
 if(down+flat+up!==100){status.textContent="DOWN, FLAT and UP probabilities must total exactly 100%.";return;}
 const payload={symbol:asset.symbol,market:asset.market,currency:asset.currency,forecast_date:$("contribution-date").value,horizon:"next_session",reference_close:number("contribution-reference"),predicted_close:number("contribution-predicted"),range_low:number("contribution-low"),range_high:number("contribution-high"),probabilities:{DOWN:down/100,FLAT:flat/100,UP:up/100},consent:$("contribution-consent").checked};
 button.disabled=true;status.textContent="Submitting securely…";
 try{const response=await fetch("/api/contribute",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(payload)});const result=await response.json();if(!response.ok)throw new Error(result.error||"Submission failed.");status.textContent=result.message+" Receipt: "+result.contribution_id; $("contribution-form").reset();$("contribution-date").value=new Date().toISOString().slice(0,10);}
 catch(error){status.textContent=error.message+" The service may not yet be configured or deployed.";}
 finally{button.disabled=false;}
});

localTimeLabel();setInterval(localTimeLabel,1000);
load();
// Refresh published snapshots while the dashboard is open; this is not a live market feed.
setInterval(()=>{if(document.visibilityState==="visible")load();},60000);

const experienceSelect=$("experience-instrument");
if(experienceSelect && allAssets.length){experienceSelect.replaceChildren(new Option("Choose an instrument",""));allAssets.filter(a=>a.status==="ready").sort((a,b)=>a.name.localeCompare(b.name)).forEach(a=>experienceSelect.add(new Option(a.name+" · "+a.market,a.symbol)));}
if($("experience-date")) $("experience-date").value=new Date().toISOString().slice(0,10);
$("experience-form")?.addEventListener("submit",async event=>{
 event.preventDefault();
 const status=$("experience-status"),button=$("experience-submit");
 const payload={symbol:$("experience-instrument").value,forecast_date:$("experience-date").value,usefulness:Number($("experience-usefulness").value),followed_forecast:$("experience-followed").value==="true",execution_quality:$("experience-execution").value,self_reported_result:$("experience-result").value,slippage_band:$("experience-slippage").value,consent:$("experience-consent").checked};
 if(!payload.symbol){status.textContent="Choose a supported instrument.";return;}
 button.disabled=true;status.textContent="Submitting anonymous feedback…";
 try{const response=await fetch("/api/experience",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(payload)});const result=await response.json();if(!response.ok)throw new Error(result.error||"Feedback submission failed.");status.textContent=result.message+" Receipt: "+result.receipt;$("experience-form").reset();$("experience-date").value=new Date().toISOString().slice(0,10);}
 catch(error){status.textContent=error.message+" The service may not yet be configured.";}
 finally{button.disabled=false;}
});
$("experience-withdraw")?.addEventListener("click",async()=>{
 const receipt=$("experience-receipt").value.trim(),status=$("experience-withdraw-status"),button=$("experience-withdraw");
 if(!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(receipt)){status.textContent="Enter the feedback receipt UUID.";return;}
 if(!confirm("Delete this feedback from future aggregate use?"))return;
 button.disabled=true;status.textContent="Processing withdrawal…";
 try{const response=await fetch("/api/withdraw-experience",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({receipt})});const result=await response.json();if(!response.ok)throw new Error(result.error||"Withdrawal failed.");status.textContent=result.message;$("experience-receipt").value="";}
 catch(error){status.textContent=error.message;}
 finally{button.disabled=false;}
});
