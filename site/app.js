const $=id=>document.getElementById(id);
let allAssets=[];
const money=(v,c)=>Number.isFinite(Number(v))?new Intl.NumberFormat("en-IN",{style:"currency",currency:c||"USD",maximumFractionDigits:2}).format(Number(v)):"—";
const percent=v=>Number.isFinite(Number(v))?(Number(v)*100).toFixed(1)+"%":"—";
function addOptions(id,values){const el=$(id);[...new Set(values.filter(Boolean))].sort().forEach(v=>{const o=document.createElement("option");o.value=v;o.textContent=v;el.append(o);});}
function cell(text,cls=""){const td=document.createElement("td");td.textContent=text??"—";if(cls)td.className=cls;return td;}
function render(){
 const q=$("search").value.trim().toLowerCase(),market=$("market-filter").value,type=$("type-filter").value,sector=$("sector-filter").value,signal=$("signal-filter").value;
 const rows=allAssets.filter(a=>(!q||[a.name,a.symbol,a.market,a.exchange,a.sector].join(" ").toLowerCase().includes(q))&&(!market||a.market===market)&&(!type||a.category===type)&&(!sector||a.sector===sector)&&(!signal||(signal==="UNAVAILABLE"?a.status!=="ready":a.status==="ready"&&a.decision===signal)));
 $("result-count").textContent=rows.length+" instruments";
 const body=$("assets");body.replaceChildren();
 if(!rows.length){const tr=document.createElement("tr");const td=cell("No instruments match these filters.","empty");td.colSpan=7;tr.append(td);body.append(tr);return;}
 rows.forEach(a=>{const tr=document.createElement("tr");const name=document.createElement("td");name.className="instrument";const strong=document.createElement("strong");strong.textContent=a.name;const small=document.createElement("small");small.textContent=a.symbol+" · "+a.exchange;name.append(strong,small);tr.append(name);
 tr.append(cell(a.market+" · "+a.sector));
 tr.append(cell(a.status==="ready"?money(a.reference_close,a.currency):"Unavailable","mono"));
 const signalCell=cell(a.status==="ready"?a.decision:"UNAVAILABLE","signal "+(a.status==="ready"?a.decision.toLowerCase():"unavailable"));tr.append(signalCell);
 tr.append(cell(a.status==="ready"?percent(a.confidence):"—","mono"));
 tr.append(cell(a.status==="ready"?money(a.range_low,a.currency)+" – "+money(a.range_high,a.currency):"—","mono"));
 tr.append(cell(a.status==="ready"?percent(a.validation?.balanced_accuracy):"—","mono"));
 tr.title=a.status==="ready"?"Last completed bar: "+a.last_close_date+" | "+a.forecast_horizon:"Data feed unavailable: "+(a.error||"Unknown reason");
 body.append(tr);
 });
}
async function load(){
 $("refresh").disabled=true;
 try{
 const r=await fetch("/data/markets.json?v="+Date.now(),{cache:"no-store"});if(!r.ok)throw Error("not published");const data=await r.json();allAssets=data.assets||[];
 $("updated").textContent=data.generated_at?new Date(data.generated_at).toLocaleString():"—";
 $("total").textContent=data.coverage?.configured??allAssets.length;$("ready").textContent=data.coverage?.ready??0;$("missing").textContent=data.coverage?.unavailable??0;
 $("markets-count").textContent=new Set(allAssets.map(a=>a.market)).size;
 $("coverage").textContent="Last generated snapshot · UTC";
 $("method").textContent=data.method||$("method").textContent;
 addOptions("market-filter",allAssets.map(a=>a.market));addOptions("sector-filter",allAssets.map(a=>a.sector));render();
 }catch(e){$("coverage").textContent="Awaiting first multi-market run";$("assets").innerHTML='<tr><td colspan="7" class="empty">No published multi-market forecast yet. The dashboard will populate after GitHub Actions completes its first successful run.</td></tr>';}
 finally{$("refresh").disabled=false;}
}
["search","market-filter","type-filter","sector-filter","signal-filter"].forEach(id=>$(id).addEventListener(id==="search"?"input":"change",render));
$("refresh").addEventListener("click",load);load();