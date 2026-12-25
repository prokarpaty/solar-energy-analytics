/* Same indicative cloud-adjusted PV geometry model as Wattorix PvForecast.kt.
 * Azimuth is clockwise from geographic north. Energy is not measured production. */
(function(root){
"use strict";
const KEY="solar-pv-forecast-v1",defaults={kwp:null,tilt:30,azimuth:180,efficiency:80};
const valid=c=>c&&Number.isFinite(c.kwp)&&c.kwp>=.1&&c.kwp<=1000&&Number.isFinite(c.tilt)&&c.tilt>=0&&c.tilt<=90&&Number.isFinite(c.azimuth)&&c.azimuth>=0&&c.azimuth<360&&Number.isFinite(c.efficiency)&&c.efficiency>=1&&c.efficiency<=100;
function read(){try{const c=JSON.parse(root.localStorage.getItem(KEY));return valid(c)?c:{...defaults}}catch(e){return {...defaults}}}
function save(c){if(!valid(c))throw Error("Invalid PV configuration");root.localStorage.setItem(KEY,JSON.stringify(c));}
const rad=x=>x*Math.PI/180;
function irradiance(lat,lon,epoch,cloud,c){
 const d=new Date(epoch*1000),y=d.getUTCFullYear(),hour=d.getUTCHours()+d.getUTCMinutes()/60+d.getUTCSeconds()/3600;
 const n=(Date.UTC(y,d.getUTCMonth(),d.getUTCDate())-Date.UTC(y,0,1))/86400000+1;
 const leap=y%4===0&&(y%100!==0||y%400===0);
 const g=2*Math.PI/(leap?366:365)*(n-1+(hour-12)/24);
 const eq=229.18*(.000075+.001868*Math.cos(g)-.032077*Math.sin(g)-.014615*Math.cos(2*g)-.040849*Math.sin(2*g));
 const dec=.006918-.399912*Math.cos(g)+.070257*Math.sin(g)-.006758*Math.cos(2*g)+.000907*Math.sin(2*g)-.002697*Math.cos(3*g)+.00148*Math.sin(3*g);
 const phi=rad(lat),ha=rad(hour*15+lon+eq/4-180),up=Math.sin(phi)*Math.sin(dec)+Math.cos(phi)*Math.cos(dec)*Math.cos(ha);
 if(up<=0)return [0,0];
 const east=-Math.cos(dec)*Math.sin(ha),north=Math.cos(phi)*Math.sin(dec)-Math.sin(phi)*Math.cos(dec)*Math.cos(ha);
 const tilt=rad(c.tilt),az=rad(c.azimuth),inc=Math.max(0,up*Math.cos(tilt)+Math.sin(tilt)*(north*Math.cos(az)+east*Math.sin(az)));
 const clear=1098*up*Math.exp(-.059/up),f=Math.max(0,Math.min(1,cloud/100)),ghi=clear*(1-.75*f**3.4),diffuse=ghi*(.15+.85*f);
 const plane=(ghi-diffuse)/up*inc+diffuse*(1+Math.cos(tilt))/2+ghi*.2*(1-Math.cos(tilt))/2;
 return [clear,Math.max(0,Math.min(c.kwp,c.kwp*plane/1000*c.efficiency/100))];
}
function predict(f,c,now=Math.floor(Date.now()/1000)){
 if(!valid(c)||!f||!Array.isArray(f.days)||!Number.isFinite(f.latitude)||!Number.isFinite(f.longitude))return [];
 const pts=(Array.isArray(f.pv_cloud_points)?f.pv_cloud_points:[]).filter(p=>Array.isArray(p)&&Number.isFinite(p[0])).sort((a,b)=>a[0]-b[0]).filter((p,i,a)=>!i||p[0]!==a[i-1][0]);
 let idx=0;const cloudOk=x=>Number.isFinite(x)&&x>=0&&x<=100;
 return f.days.map(day=>{
  const start=Math.max(now,day.start_epoch),end=day.end_epoch;
  if(!Number.isFinite(start)||!Number.isFinite(end)||end<=now||end<=start)return null;
  let expected=0,covered=0,estimated=0;
  for(let cursor=start;cursor<end;){
   const next=Math.min(end,cursor+900),hours=(next-cursor)/3600,mid=Math.floor((next+cursor)/2);
   while(idx+1<pts.length&&pts[idx+1][0]<=mid)idx++;
   const a=pts[idx],b=pts[idx+1];let cloud=null;
   if(a&&b&&a[0]<=mid&&mid<b[0]&&b[0]-a[0]<=21600&&cloudOk(a[1])&&cloudOk(b[1]))cloud=a[1]+(b[1]-a[1])*(mid-a[0])/(b[0]-a[0]);
   const [clear,power]=irradiance(f.latitude,f.longitude,mid,cloud??0,c);expected+=clear*hours;
   if(cloud!==null){covered+=clear*hours;estimated+=power*hours}cursor=next;
  }
  return expected<.01?0:covered>=expected-.01?estimated:null;
 });
}
const api={KEY,defaults,valid,read,save,irradiance,predict};root.solarPV=api;
if(typeof module!=="undefined")module.exports=api;
if(!root.document)return;
const init=()=>{
 const doc=root.document,form=doc.getElementById("pvSettingsForm");if(!form)return;
 const $=id=>doc.getElementById(id),t=(en,uk)=>doc.documentElement.lang.startsWith("uk")?uk:en;
 const fields=["kwp","tilt","azimuth","efficiency"];
 for(const name of fields) $("pv-"+name).value=read()[name]??"";
 function translate(){
  for(const [id,en,uk] of [
   ["pvSettingsTitle","Solar generation forecast","Прогноз генерації"],
   ["pvSettingsIntro","Configure your solar panels to estimate future energy production. Settings are saved in this browser.","Налаштуйте параметри сонячних панелей для оцінки майбутньої генерації. Налаштування зберігаються в цьому браузері."],
   ["pvKwpLabel","Installed panel capacity (kWp)","Потужність панелей (кВт·пік)"],
   ["pvTiltLabel","Panel tilt (°)","Кут нахилу панелей (°)"],
   ["pvAzimuthLabel","Panel azimuth (°)","Азимут панелей (°)"],
   ["pvEfficiencyLabel","System efficiency (%)","ККД системи (%)"],
   ["pvDirectionHelp","0° North · 90° East · 180° South · 270° West. Tilt: 0° horizontal, 90° vertical.","0° Північ · 90° Схід · 180° Південь · 270° Захід. Нахил: 0° горизонтально, 90° вертикально."],
   ["pvSettingsSave","Save forecast settings","Зберегти параметри прогнозу"],
   ["pvSettingsLive","Open live forecast","Переглянути прогноз"]
  ])$(id).textContent=t(en,uk);
 }
 form.addEventListener("submit",e=>{e.preventDefault();try{save(Object.fromEntries(fields.map(k=>[k,$("pv-"+k).valueAsNumber])));$("pvSettingsStatus").textContent=t("Saved.","Збережено.")}catch(e){$("pvSettingsStatus").textContent=t("Unable to save. Check the values and browser storage.","Не вдалося зберегти. Перевірте значення та сховище браузера.")}});
 translate();new MutationObserver(translate).observe(doc.documentElement,{attributes:true,attributeFilter:["lang"]});
};
if(root.document.readyState==="loading")root.document.addEventListener("DOMContentLoaded",init);else init();
})(typeof window!=="undefined"?window:globalThis);
