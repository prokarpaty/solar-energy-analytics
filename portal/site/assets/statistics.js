(()=>{"use strict";
const $=id=>document.getElementById(id);
const NS="http://www.w3.org/2000/svg";
const series=[
 {key:"production",en:"PV generation",uk:"Генерація СЕС",color:"#20b873"},
 {key:"consumption",en:"Consumption",uk:"Споживання",color:"#f2ae2e"},
 {key:"grid_import",en:"Grid import",uk:"Імпорт мережі",color:"#6679df"},
 {key:"grid_export",en:"Grid export",uk:"Експорт мережі",color:"#ef7c72"},
 {key:"battery_charge",en:"Battery charge",uk:"Заряд АКБ",color:"#21a4cc"},
 {key:"battery_discharge",en:"Battery discharge",uk:"Розряд АКБ",color:"#9164df"}
];
const socSeries={key:"soc",en:"Battery SOC",uk:"Заряд АКБ (%)",color:"#3ba9c5"};
const enabled=new Set([...series.map(s=>s.key),"soc"]);
const format=(value,digits=1)=>value==null?"—":Number(value).toLocaleString(document.documentElement.lang==="uk"?"uk-UA":"en-US",{maximumFractionDigits:digits,minimumFractionDigits:digits});
const lang=()=>document.documentElement.lang==="uk"?"uk":"en";
const label=s=>s[lang()];
const t=(en,uk)=>lang()==="uk"?uk:en;
const svgElement=(tag,attrs={},text="")=>{let e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));if(text)e.textContent=text;return e;};
function textNode(svg,x,y,value,extra={}){const e=svgElement("text",{x,y,class:"chart-label",...extra},String(value));svg.append(e);return e}
const dateNow=()=>{const parts=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Kyiv",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());return Object.fromEntries(parts.map(p=>[p.type,p.value]))};
const now=dateNow();let period="month",periodValue=now.year+"-"+now.month, payload=null,revision=0,lastMonth=periodValue;
function applyLanguage(){
 const l=lang();
 document.querySelectorAll("[data-en][data-uk]").forEach(el=>{el.textContent=el.dataset[l]});
 document.querySelectorAll("[data-lang]").forEach(el=>{el.classList.toggle("selected",el.dataset.lang===l);el.setAttribute("aria-pressed",String(el.dataset.lang===l))});
 document.title="HomeLab Energy · "+t("Statistics","Статистика");
 ["profileLegend","historyLegend"].forEach(id=>renderLegend($(id)));
 if(payload)render(payload);
}
function renderLegend(node){node.replaceChildren();for(const s of node.id==="profileLegend"?[...series,socSeries]:series){let b=document.createElement("button");b.type="button";b.className="legend-item"+(enabled.has(s.key)?"":" disabled");b.setAttribute("aria-pressed",String(enabled.has(s.key)));let dot=document.createElement("span");dot.className="legend-dot";dot.style.background=s.color;let name=document.createElement("span");name.textContent=label(s);b.append(dot,name);b.onclick=()=>{if(enabled.has(s.key))enabled.delete(s.key);else enabled.add(s.key);renderLegend($("profileLegend"));renderLegend($("historyLegend"));if(payload)render(payload)};node.append(b)}}
function tooltip(node,e,rect,content){
 const tip=$(node);tip.textContent=content;tip.hidden=false;
 const parent=tip.parentElement.getBoundingClientRect();const left=Math.min(Math.max(e.clientX-parent.left+14,5),parent.width-240);const top=Math.max(e.clientY-parent.top-15,4);tip.style.left=left+"px";tip.style.top=top+"px";
}
function hideTooltips(){$("profileTooltip").hidden=true;$("historyTooltip").hidden=true}
function drawEmpty(svg,message){svg.replaceChildren();textNode(svg,550,172,message,{"text-anchor":"middle","font-size":18})}
function drawFrame(svg,w,h,l,r,top,bottom,max,steps=4){
 for(let i=0;i<=steps;i++){const y=top+(h-top-bottom)*i/steps;svg.append(svgElement("line",{x1:l,x2:w-r,y1:y,y2:y,class:"chart-grid"}));textNode(svg,l-11,y+4,format(max*(steps-i)/steps,1),{"text-anchor":"end"})}
}
function drawProfile(data){
 const svg=$("profileChart");svg.replaceChildren();
 const list=(data.profile||[]).filter(x=>x&&typeof x.time==="string");
 const active=[...series,socSeries].filter(s=>enabled.has(s.key));
 const values=list.flatMap(r=>active.filter(s=>s.key!=="soc").map(s=>Number.isFinite(r[s.key])?r[s.key]:null).filter(v=>v!==null));
 const socValues=list.filter(r=>Number.isFinite(r.soc)).length;
 $("profileCoverage").textContent=t("Available hourly points: ","Наявних погодинних значень: ")+new Set(list.filter(r=>active.some(s=>r[s.key]!==null)).map(r=>r.time)).size+"/24";
 if(!values.length&&(!enabled.has("soc")||!socValues)){drawEmpty(svg,t("No validated hourly measurements for this day","Немає перевірених погодинних вимірювань за день"));return}
 const W=1100,H=345,L=58,R=45,T=21,B=45,plotH=H-T-B,plotW=W-L-R,max=Math.max(1,...values)*1.12;
 drawFrame(svg,W,H,L,R,T,B,max);
 if(enabled.has("soc")){for(let i=0;i<=4;i++)textNode(svg,W-R+9,T+plotH*i/4+4,String(100-25*i)+"%",{});}
 for(let h=0;h<=24;h+=3){let x=L+h/24*plotW;textNode(svg,x,H-18,String(h).padStart(2,"0")+":00",{"text-anchor":"middle"})}
 const xAt=i=>L+(i+.5)/24*plotW,yAt=v=>T+plotH*(1-v/max),ySoc=v=>T+plotH*(1-v/100);
 const defs=svgElement("defs");
 for(const s of active){const grad=svgElement("linearGradient",{id:"g-"+s.key,x1:"0",x2:"0",y1:"0",y2:"1"});grad.append(svgElement("stop",{offset:"0%","stop-color":s.color,"stop-opacity":".16"}),svgElement("stop",{offset:"100%","stop-color":s.color,"stop-opacity":"0"}));defs.append(grad)}
 svg.append(defs);
 for(const s of active){const points=list.map((row,i)=>({i,v:row[s.key]})).filter(p=>Number.isFinite(p.v)&&p.v>=0);
 if(!points.length)continue;
 let segments=[],current=[],last=-2;
 for(const p of points){if(p.i!==last+1&&current.length){segments.push(current);current=[]}current.push(p);last=p.i}
 if(current.length)segments.push(current);
 for(const segment of segments){let path=segment.map((p,j)=>(j?"L":"M")+xAt(p.i).toFixed(2)+","+(s.key==="soc"?ySoc(p.v):yAt(p.v)).toFixed(2)).join(" ");
 if(s.key==="production"||s.key==="consumption"){let first=segment[0],last=segment[segment.length-1];let area=path+" L"+xAt(last.i)+","+yAt(0)+" L"+xAt(first.i)+","+yAt(0)+" Z";svg.append(svgElement("path",{d:area,fill:"url(#g-"+s.key+")"}))}
 svg.append(svgElement("path",{d:path,class:"chart-line",stroke:s.color,...(s.key==="soc"?{"stroke-dasharray":"7 5"}:{})}))}
 }
 let guide=svgElement("line",{x1:0,x2:0,y1:T,y2:H-B,stroke:"#8eaabb","stroke-width":1,"stroke-dasharray":"4 5",visibility:"hidden"});svg.append(guide);
 const overlay=svgElement("rect",{x:L,y:T,width:plotW,height:plotH,class:"chart-overlay"});svg.append(overlay);
 overlay.addEventListener("mousemove",e=>{const r=svg.getBoundingClientRect();let px=(e.clientX-r.left)*W/r.width;let i=Math.min(23,Math.max(0,Math.round((px-L)/plotW*24-.5)));const item=list[i];if(!item)return;const x=xAt(i);guide.setAttribute("x1",x);guide.setAttribute("x2",x);guide.setAttribute("visibility","visible");tooltip("profileTooltip",e,r,item.time+"\n"+active.map(s=>label(s)+": "+format(item[s.key],2)+(s.key==="soc"?" %":" kW")).join("\n"))});
 overlay.addEventListener("mouseleave",()=>{guide.setAttribute("visibility","hidden");hideTooltips()});
}
function drawHistory(data){
 const svg=$("historyChart");svg.replaceChildren();const rows=data.history||[];const active=series.filter(s=>enabled.has(s.key));
 const vals=rows.flatMap(r=>active.map(s=>r[s.key]).filter(x=>Number.isFinite(x)&&x>=0));
 if(!rows.length||!vals.length){drawEmpty(svg,t("No complete report values in the selected period","У вибраному періоді немає повних звітних значень"));return}
 const W=1100,H=365,L=58,R=35,T=21,B=55,pW=W-L-R,pH=H-T-B,max=Math.max(1,...vals)*1.13;
 drawFrame(svg,W,H,L,R,T,B,max);
 const count=rows.length,slot=pW/count,barW=Math.max(2,Math.min(23,(slot-5)/Math.max(active.length,1)));
 for(let i=0;i<count;i++){const item=rows[i],center=L+(i+.5)*slot;if(i%(count>18?Math.ceil(count/13):1)===0)textNode(svg,center,H-20,period==="month"?item.date.slice(-2):item.date.slice(5),{"text-anchor":"middle"});
 active.forEach((s,j)=>{let v=item[s.key];if(!Number.isFinite(v)||v<0)return;let height=Math.max(v===0?1:2,pH*v/max);const x=center-(active.length*barW)/2+j*barW;svg.append(svgElement("rect",{x,y:T+pH-height,width:Math.max(barW-1,1),height,fill:s.color,rx:3,class:"chart-bar"}))});
 const area=svgElement("rect",{x:L+i*slot,y:T,width:slot,height:pH,class:"chart-overlay"});svg.append(area);area.addEventListener("mousemove",e=>tooltip("historyTooltip",e,svg.getBoundingClientRect(),item.date+(item.partial?" †":"")+"\n"+active.map(s=>label(s)+": "+format(item[s.key],2)+" kWh").join("\n")));area.addEventListener("mouseleave",hideTooltips);
 if(period==="month")area.addEventListener("click",()=>{$("profileDay").value=item.date;loadProfileForDay(item.date)})}
}
function renderTable(data){
 const body=$("energyRows");body.replaceChildren();
 for(const row of data.history||[]){const tr=document.createElement("tr");const head=document.createElement("td");head.textContent=row.date+(row.partial?" †":"");tr.append(head);
 for(const s of series){const cell=document.createElement("td");cell.textContent=format(row[s.key],2);if(row[s.key]==null)cell.classList.add("missing");tr.append(cell)}body.append(tr)}
 if(!body.children.length){const row=document.createElement("tr"),cell=document.createElement("td");cell.colSpan=7;cell.textContent=t("No daily reports for this period","Немає щоденних звітів за цей період");row.append(cell);body.append(row)}
}
function render(data){
 drawProfile(data);drawHistory(data);renderTable(data);
 $("historyCoverage").textContent=t("Available days: ","Доступних днів: ")+data.days_with_reports;
 const select=$("profileDay"),preserve=select.value;select.replaceChildren();
 for(const day of data.available_days||[]){let opt=document.createElement("option");opt.value=day;opt.textContent=day;select.append(opt)}
 if(select.options.length){select.value=data.profile_day;select.disabled=false}else{let opt=document.createElement("option");opt.value="";opt.textContent=t("No available days","Немає доступних днів");select.append(opt);select.disabled=true}
}
async function loadProfileForDay(day){
 if(!/^20\d{2}-\d{2}-\d{2}$/.test(day))return;
 return load(day);
}
let aborter;
async function load(day){
 const seq=++revision;if(aborter)aborter.abort();aborter=new AbortController();
 $("statsError").hidden=true;
 try{const query=new URLSearchParams({period,date:periodValue,...(day?{day}:{})});const response=await fetch("/api/statistics?"+query,{signal:aborter.signal,credentials:"same-origin",cache:"no-store"});if(!response.ok)throw Error("HTTP "+response.status);const data=await response.json();if(seq!==revision)return;payload=data;render(data)}catch(err){if(err.name==="AbortError"||seq!==revision)return;payload=null;drawEmpty($("profileChart"),t("Data temporarily unavailable","Дані тимчасово недоступні"));drawEmpty($("historyChart"),t("Data temporarily unavailable","Дані тимчасово недоступні"));$("statsError").hidden=false;$("statsError").textContent=t("Statistics could not be loaded: ","Не вдалося завантажити статистику: ")+err.message}}
function setPeriod(p){period=p;$("periodMonth").classList.toggle("selected",p==="month");$("periodYear").classList.toggle("selected",p==="year");if(p==="month"){const d=dateNow();periodValue=periodValue+"-"+lastMonth.slice(5,7);if(periodValue>d.year+"-"+d.month)periodValue=d.year+"-"+d.month;$("periodValue").type="month";$("periodValue").value=periodValue}else{lastMonth=periodValue;periodValue=periodValue.slice(0,4);$("periodValue").type="number";$("periodValue").min="2022";$("periodValue").max=now.year;$("periodValue").value=periodValue}load()}
function shiftPeriod(n){if(period==="year")periodValue=String(Math.min(Number(now.year),Math.max(2022,Number(periodValue)+n)));else{const [y,m]=periodValue.split("-").map(Number);const d=new Date(Date.UTC(y,m-1+n,1));periodValue=d.toISOString().slice(0,7);if(periodValue>now.year+"-"+now.month)periodValue=now.year+"-"+now.month}$("periodValue").value=periodValue;load()}
$("periodMonth").onclick=()=>{if(period!=="month")setPeriod("month")};$("periodYear").onclick=()=>{if(period!=="year")setPeriod("year")};$("prevPeriod").onclick=()=>shiftPeriod(-1);$("nextPeriod").onclick=()=>shiftPeriod(1);
$("periodValue").addEventListener("change",()=>{let value=$("periodValue").value;if(period==="month"&&!/^20\d{2}-(0[1-9]|1[0-2])$/.test(value))return;if(period==="year"&&!/^20\d{2}$/.test(value))return;periodValue=value;load()});
$("profileDay").addEventListener("change",e=>loadProfileForDay(e.target.value));
document.querySelectorAll("[data-lang]").forEach(el=>el.addEventListener("click",()=>{document.documentElement.lang=el.dataset.lang;window.solarSaveAppearance?.("solar-site-language",el.dataset.lang);window.dispatchEvent(new CustomEvent("solar-language-change",{detail:el.dataset.lang}));applyLanguage()}));
$("downloadCsv").onclick=()=>{if(!payload||!payload.history?.length)return;const lines=[["period","partial",...series.map(s=>s.key)].join(",")];for(const row of payload.history){lines.push([row.date,row.partial?"true":"false",...series.map(s=>row[s.key]==null?"":String(row[s.key]))].join(","))}const blob=new Blob(["\ufeff"+lines.join("\r\n")],{type:"text/csv;charset=utf-8"});const url=URL.createObjectURL(blob);let a=document.createElement("a");a.href=url;a.download="solar-statistics-"+periodValue+".csv";a.click();URL.revokeObjectURL(url)};
new MutationObserver(()=>applyLanguage()).observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});
window.addEventListener("solar-language-change",e=>{if(e.detail==="uk"||e.detail==="en"){document.documentElement.lang=e.detail;applyLanguage()}});
async function initializeLanguage(){
 let preferred=window.solarLanguagePreference?.();
 if(!preferred){try{const response=await fetch("/api/config",{cache:"no-store",credentials:"same-origin"});if(response.ok){const config=await response.json();preferred=config.language==="uk"?"uk":"en"}}catch(e){}}
 document.documentElement.lang=window.solarLanguagePreference?.()||preferred||document.documentElement.lang;
 applyLanguage();
}
$("periodValue").value=periodValue;initializeLanguage().then(()=>load());
setInterval(()=>{const d=dateNow();if(!document.hidden && payload?.period===period && payload?.date===periodValue && (periodValue===d.year+"-"+d.month||periodValue===d.year))load(payload.profile_day)},60000);
})();