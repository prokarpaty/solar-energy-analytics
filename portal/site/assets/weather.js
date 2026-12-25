(()=>{"use strict";
const $=id=>document.getElementById(id);
const root=$("weatherPanel");if(!root)return;
const t=(en,uk)=>document.documentElement.lang==="uk"?uk:en;
let forecast=null,selected=0,fetchFailed=false,coordinates=null,locationState='default',locationError='',requestSerial=0,placeName='',placeCountry='',placeNames={},placeRequestSerial=0,preciseCoordinates=null,locationAccuracy=null;
const num=(value,digits=0)=>typeof value==="number"&&Number.isFinite(value)?value.toLocaleString(document.documentElement.lang==="uk"?"uk-UA":"en-US",{minimumFractionDigits:digits,maximumFractionDigits:digits}):"—";
function icon(code){if(code===null||code===undefined)return "🌤️";if(code===0)return "☀️";if(code<=2)return "🌤️";if(code===3)return "☁️";if(code<=48)return "🌫️";if(code<=67)return "🌧️";if(code<=77)return "❄️";if(code<=82)return "🌦️";if(code<=86)return "🌨️";return "⛈️"}
function description(code){if(code===null||code===undefined)return t("Unknown","Невідомо");if(code===0)return t("Clear sky","Ясно");if(code<=2)return t("Partly cloudy","Мінлива хмарність");if(code===3)return t("Cloudy","Хмарно");if(code<=48)return t("Fog","Туман");if(code<=67)return t("Rain","Дощ");if(code<=77)return t("Snow","Сніг");if(code<=82)return t("Rain showers","Зливи");if(code<=86)return t("Snow showers","Снігопад");return t("Thunderstorms","Грози")}
function element(tag,cls,content){const node=document.createElement(tag);if(cls)node.className=cls;if(content!==undefined)node.textContent=content;return node}

function localClock(){
 const zone=forecast?.timezone||"Europe/Kyiv";
 const parts=new Intl.DateTimeFormat("en-GB",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date());
 const f=Object.fromEntries(parts.map(x=>[x.type,x.value]));
 return {date:f.year+"-"+f.month+"-"+f.day,minutes:Number(f.hour)*60+Number(f.minute)};
}
function solarMinute(value){if(typeof value!=="string"||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value))return null;const hour=Number(value.slice(11,13)),minute=Number(value.slice(14,16));return hour<24&&minute<60?hour*60+minute:null}
function clockString(minutes){if(!Number.isFinite(minutes))return "—";const m=Math.round(minutes);return String(Math.floor(m/60)%24).padStart(2,"0")+":"+String(m%60).padStart(2,"0")}
function durationString(seconds){if(typeof seconds!=="number"||!Number.isFinite(seconds))return "—";const mins=Math.round(seconds/60),h=Math.floor(mins/60),m=mins%60;return h+" "+t("h","год")+" "+String(m).padStart(2,"0")+" "+t(" min"," хв")}
function renderSun(){
 const day=forecast?.days?.[selected];
 if(!day)return;
 const rise=solarMinute(day.sunrise),set=solarMinute(day.sunset),valid=rise!==null&&set!==null&&set>rise;
 const now=localClock(),isToday=day.date===now.date;
 const noon=valid?(rise+set)/2:null;
 $("weatherSunTitle").textContent=t("Sunrise & sunset","Схід і захід сонця");
 $("weatherSunSubtitle").textContent=t("Solar day · local time at forecast location","Сонячний день · місцевий час місця прогнозу");
 $("weatherSunriseLabel").textContent=t("Sunrise","Схід сонця");
 $("weatherNoonLabel").textContent=t("Midday (approx.)","Сонячний полудень (прибл.)");
 $("weatherSunsetLabel").textContent=t("Sunset","Захід сонця");
 $("weatherDaylengthLabel").textContent=t("Daylight duration","Тривалість дня");
 $("weatherSunrise").textContent=clockString(rise);
 $("weatherNoon").textContent=clockString(noon);
 $("weatherSunset").textContent=clockString(set);
 $("weatherDaylength").textContent=durationString(day.daylight_seconds);
 $("weatherDaylightBadge").textContent="☀ "+durationString(day.daylight_seconds);
 $("weatherSunAxisStart").textContent=clockString(rise);
 $("weatherSunAxisNoon").textContent=clockString(noon);
 $("weatherSunAxisEnd").textContent=clockString(set);
 const progress=valid?(isToday?Math.max(0,Math.min(1,(now.minutes-rise)/(set-rise))):.5):0;
 const x=30+440*progress,y=140-440*progress*(1-progress);
 $("weatherSunMarker").setAttribute("transform","translate("+x.toFixed(1)+" "+y.toFixed(1)+")");
 $("weatherSunMarker").style.opacity=valid&&(!isToday||now.minutes>=rise&&now.minutes<=set)?"1":"0";
 $("weatherSunProgress").setAttribute("stroke-dasharray",Math.round(progress*100)+" 100");
 $("weatherSunDiagram").setAttribute("aria-label",t("Sun path from ","Шлях сонця від ")+clockString(rise)+t(" to "," до ")+clockString(set));
 let message;
 if(!valid){message=t("Sun times unavailable for the selected day.","Час сходу та заходу сонця недоступний.");}
 else if(!isToday){message=t("Selected forecast day · sun icon at approximate midday (illustration).","Обраний день прогнозу · сонце показано приблизно опівдні (ілюстрація).");}
 else if(now.minutes<rise){message=t("Before sunrise · sunrise in ","До сходу сонця · залишилося ")+durationString((rise-now.minutes)*60);}
 else if(now.minutes>set){message=t("After sunset · daylight has ended for today.","Після заходу сонця · світловий день завершився.");}
 else{message=t("Daylight progress ","Пройшло світлового дня ")+Math.round(progress*100)+"% · "+t("sunset in ","до заходу ")+durationString((set-now.minutes)*60);}
 $("weatherSunNote").textContent=message+" · "+t("Local time: ","Місцевий час: ")+(forecast?.timezone||"Europe/Kyiv")+t(". Midday is approximate.",". Полудень орієнтовний.");
}

function renderPv(days,values,c){
 const title=$("weatherPvTitle"),settings=$("weatherPvSettings"),config=$("weatherPvConfig"),metrics=$("weatherPvMetrics"),note=$("weatherPvNote");
 title.textContent=t("Solar generation forecast","Прогноз генерації");settings.textContent=t("Configure panels","Налаштувати панелі");metrics.replaceChildren();
 if(!window.solarPV?.valid(c)){config.textContent=t("Enter your panel capacity, tilt and azimuth in Settings to see estimated generation.","Вкажіть потужність, нахил і азимут панелей у Налаштуваннях, щоб отримати прогноз.");note.textContent="";return}
 config.textContent=num(c.kwp,2)+" "+t("kWp","кВт·пік")+" · "+t("Tilt ","Нахил ")+num(c.tilt,1)+"° · "+t("Azimuth ","Азимут ")+num(c.azimuth,1)+"° · "+t("Efficiency ","ККД ")+num(c.efficiency)+"%";
 const available=values.filter(Number.isFinite),complete=values.length===days.length&&available.length===days.length;
 const total=complete?available.reduce((a,b)=>a+b,0):null;
 const best=available.length?values.indexOf(Math.max(...available)):-1;
 const energy=v=>Number.isFinite(v)?num(v,1)+" "+t("kWh","кВт·год"):"—";
 const bestLabel=best>=0?(best===0?t("Today (remaining)","Сьогодні (залишок)"):new Date(days[best].date+"T12:00:00Z").toLocaleDateString(document.documentElement.lang==="uk"?"uk-UA":"en-GB",{weekday:"short",day:"numeric",month:"short",timeZone:"UTC"})):"—";
 for(const [label,value] of [[selected===0?t("Today · remaining","Сьогодні · залишок"):t("Selected day","Обраний день"),energy(values[selected])],[t("8-day total (incl. today remaining)","Сума за 8 днів (із залишком сьогодні)"),energy(total)],[t("Best available day","Найкращий доступний день"),bestLabel+" · "+energy(values[best])]]){
  const block=element("div","weather-pv-metric");block.append(element("span",null,label),element("strong",null,value));metrics.append(block);
 }
 note.textContent=t("Indicative estimate, not measured generation. Today shows remaining energy only. Cloud cover, tilt, azimuth and efficiency are included; shading, snow and inverter limits are not modelled.","Орієнтовний прогноз, не фактичний виробіток. Сьогодні — лише залишок дня. Враховано хмарність, нахил, азимут і ККД; затінення, сніг та обмеження інвертора не моделюються.")+(!complete?t(" Missing weather coverage: —."," Недостатньо погодних даних: —."):"")+(forecast.stale||fetchFailed?t(" Weather data may be stale."," Погодні дані можуть бути застарілими."):"");
}
function render(){
 $("weatherTitle").textContent=t("Weather & solar outlook","Погода та сонячний прогноз");
 $("weatherLocation").textContent=coordinates
  ?("📍 "+(placeNames[document.documentElement.lang]||placeName||t("Detected location","Визначене місце"))+" · "+coordinates[0].toFixed(2)+", "+coordinates[1].toFixed(2)+t(" · 8 days"," · 8 днів"))
  :t("📍 Lviv, Ukraine · today + next 7 days","📍 Львів, Україна · сьогодні + наступні 7 днів");
 $("weatherDetectLocation").textContent=t("◎ Detect my location","◎ Визначити моє місце");
 $("weatherLocationStatus").textContent=locationState==="loading"?t("Locating…","Визначення місця…"):locationState==="detected"?(locationError||t("Location detected","Місце визначено")):locationState==="denied"?t("Permission unavailable · using Lviv","Немає дозволу · використовується Львів"):locationState==="unsupported"?t("Location unavailable · using Lviv","Геолокація недоступна · використовується Львів"):locationError;
 $("weatherDaysTitle").textContent=t("8-day forecast","Прогноз на 8 днів");
 $("weatherInsightTitle").textContent=t("Solar conditions","Сонячні умови");
 $("weatherCredit").textContent=t("Weather: Open-Meteo · radiation is not a kWh production prediction","Погода: Open-Meteo · сонячна радіація не є прогнозом генерації у кВт·год");
 $("weatherPvTitle").textContent=t("Solar generation forecast","Прогноз генерації");$("weatherPvSettings").textContent=t("Configure panels","Налаштувати панелі");
 if(!forecast){$("weatherDays").replaceChildren();$("weatherPvMetrics").replaceChildren();$("weatherPvConfig").textContent="";$("weatherPvNote").textContent="";$("weatherStatus").textContent=t(fetchFailed?"Forecast unavailable — retrying automatically":"Loading forecast…",fetchFailed?"Прогноз недоступний — повторимо спробу автоматично":"Завантаження прогнозу…");return}
 const current=forecast.current||{},days=forecast.days;
 const missingSun=days.some(day=>!day.sunrise||!day.sunset||typeof day.daylight_seconds!=="number");
 $("weatherStatus").textContent=(missingSun?t("Update report-api container to enable sunrise and sunset","Оновіть контейнер report-api для показу сходу й заходу сонця")+" · ":"")+(forecast.stale||fetchFailed?t("Last available forecast","Останній доступний прогноз"):t("Updated","Оновлено"))+" · "+new Date(forecast.updated_at).toLocaleString(document.documentElement.lang==="uk"?"uk-UA":"en-GB",{dateStyle:"short",timeStyle:"short"});
 $("weatherIcon").textContent=icon(current.code);
 $("weatherTemp").textContent=num(current.temperature,1)+"°";
 $("weatherDescription").textContent=description(current.code);
 $("weatherHumidity").textContent=num(current.humidity)+"%";
 $("weatherWind").textContent=num(current.wind,1)+" km/h";
 $("weatherFeels").textContent=num(current.feels_like,1)+"°";
 $("weatherRain").textContent=num(days[0].rain_probability)+"%";
 for(const [id,en,uk] of [["weatherHumidityLabel","Humidity","Вологість"],["weatherWindLabel","Wind","Вітер"],["weatherFeelsLabel","Feels like","Відчувається"],["weatherRainLabel","Rain chance","Імовірність опадів"]])$(id).textContent=t(en,uk);
 const pvConfig=window.solarPV?.read(),pvValues=window.solarPV?.predict(forecast,pvConfig)||[];
 const pvMax=Math.max(0,...pvValues.filter(Number.isFinite));
 const daysTarget=$("weatherDays"),focusedDay=Array.from(daysTarget.children).indexOf(document.activeElement);daysTarget.replaceChildren();
 days.forEach((day,i)=>{
  const date=new Date(day.date+"T12:00:00Z");
  const label=i===0?t("Today","Сьогодні"):date.toLocaleDateString(document.documentElement.lang==="uk"?"uk-UA":"en-GB",{weekday:"short",timeZone:"UTC"});
  const button=element("button","weather-day");button.type="button";button.setAttribute("aria-pressed",String(i===selected));
  button.setAttribute("aria-label",label+" "+description(day.code)+" "+num(day.high)+"°");
  button.append(element("span","weather-day-name",label),element("span","weather-day-icon",icon(day.code)),element("span","weather-day-temp",num(day.high)+"° / "+num(day.low)+"°"));
  if(window.solarPV?.valid(pvConfig)){
   const value=pvValues[i],track=element("span","weather-day-pv-track"),fill=element("i");
   fill.style.width=(Number.isFinite(value)&&pvMax>0?value/pvMax*100:0)+"%";track.append(fill);track.setAttribute("aria-hidden","true");
   const label=Number.isFinite(value)?num(value,1)+" "+t("kWh","кВт·год"):"—";
   button.append(element("span","weather-day-pv",label),track);
   button.setAttribute("aria-label",button.getAttribute("aria-label")+" · "+(i===0?t("Remaining generation ","Залишок генерації "):t("Estimated generation ","Прогноз генерації "))+label);
  }
  button.addEventListener("click",()=>{selected=i;render()});daysTarget.append(button);
 });
 if(focusedDay>=0)daysTarget.children[focusedDay]?.focus({preventScroll:true});
 const day=days[selected],solar=day.solar_radiation_mj;
 $("weatherSelectedDay").textContent=selected===0?t("Today","Сьогодні"):new Date(day.date+"T12:00:00Z").toLocaleDateString(document.documentElement.lang==="uk"?"uk-UA":"en-GB",{weekday:"long",day:"numeric",month:"short",timeZone:"UTC"});
 const levels=days.map(x=>x.solar_radiation_mj).filter(x=>typeof x==="number"&&Number.isFinite(x)&&x>=0);
 const max=Math.max(0,...levels);const percent=typeof solar==="number"&&max>0?Math.max(0,Math.min(100,solar/max*100)):0;
 $("weatherSolarBar").style.width=percent+"%";
 $("weatherSolarBar").parentElement.setAttribute("aria-label",t("Relative incoming solar radiation","Відносна сонячна радіація")+" "+num(percent)+"%");
 $("weatherSolarNote").textContent=t("Relative radiation within these 8 days; not expected inverter output.","Відносна радіація протягом 8 днів; це не прогноз виробітку інвертора.");
 const detail=$("weatherDetail");detail.replaceChildren();
 for(const [name,value] of [
  [t("Sunshine","Сонячне сяйво"),num(day.sunshine_hours,1)+" h"],
  [t("Solar radiation","Сонячна радіація"),num(solar,1)+" MJ/m²"],
  [t("Precipitation","Опади"),num(day.rain_probability)+"%"],
  [t("UV index","УФ-індекс"),num(day.uv_index,1)],
  [t("High","Максимум"),num(day.high,1)+"°"],
  [t("Low","Мінімум"),num(day.low,1)+"°"]
 ]){const block=element("div");block.append(element("span",null,name),element("strong",null,value));detail.append(block)}
 renderPv(days,pvValues,pvConfig);
 renderSun();
}
window.solarWeatherRender=render;
window.addEventListener("solar-language-change",()=>{render();const language=document.documentElement.lang==="uk"?"uk":"en";if(preciseCoordinates&&!placeNames[language])resolvePlaceName(preciseCoordinates,language)});
async function refresh(){
 if(document.hidden)return;
 const serial=++requestSerial;
 try{const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),12000);
  let response;const params=coordinates?"?lat="+encodeURIComponent(coordinates[0])+"&lon="+encodeURIComponent(coordinates[1]):"";
  try{response=await fetch("/api/weather"+params,{cache:"no-store",signal:controller.signal})}finally{clearTimeout(timer)}
  if(!response.ok)throw Error("weather unavailable");
  const data=await response.json();if(!Array.isArray(data.days)||data.days.length!==8)throw Error("invalid forecast");
  if(serial!==requestSerial)return;
  selected=Math.min(selected,data.days.length-1);forecast=data;fetchFailed=false;
 }catch(e){if(serial!==requestSerial)return;fetchFailed=true}render()
}
function districtName(value){
 return /(?:\b(?:district|county|raion|rayon|oblast|province|region|municipality|hromada|community)\b|район|область|громад|повіт|округ)/i.test(value||"");
}
function settlementName(data){
 // The top-level city can actually be a district in rural Ukraine.
 const entries=[...(Array.isArray(data?.localityInfo?.informative)?data.localityInfo.informative:[]),
  ...(Array.isArray(data?.localityInfo?.administrative)?data.localityInfo.administrative:[])];
 const suitable=(name)=>typeof name==="string"&&name.trim()&&!districtName(name);
 const score=e=>{
  const d=String(e.description||"").toLowerCase();
  if(/(?:village|hamlet|settlement|town|city|село|селище|місто|деревн|хутір)/i.test(d))return 100;
  if(/(?:suburb|neighbourhood|neighborhood|locality|населений пункт)/i.test(d))return 60;
  if(/(?:district|county|raion|rayon|oblast|region|район|област|громад)/i.test(d))return -100;
  return 0;
 };
 const candidates=entries.filter(e=>e&&suitable(e.name)).map(e=>({name:e.name.trim(),points:score(e)}))
   .filter(e=>e.points>0).sort((a,b)=>b.points-a.points);
 if(candidates.length)return candidates[0].name;
 // locality is often an actual named settlement even when city is the raion.
 if(suitable(data?.locality))return data.locality.trim();
 if(suitable(data?.city))return data.city.trim();
 return "";
}
async function resolvePlaceName(coords,language){
 // Use unrounded device coordinates ONLY for village lookup, not weather;
 // never persist them, and don't claim district names are villages.
 const serial=++placeRequestSerial;
 const params=new URLSearchParams({latitude:String(coords[0]),longitude:String(coords[1]),localityLanguage:language});
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),8000);
 try{
  const response=await fetch("https://api.bigdatacloud.net/data/reverse-geocode-client?"+params.toString(),{signal:controller.signal,cache:"no-store"});
  if(!response.ok)throw Error("reverse geocoding unavailable");
  const data=await response.json();
  if(serial!==placeRequestSerial||!preciseCoordinates||preciseCoordinates[0]!==coords[0]||preciseCoordinates[1]!==coords[1])return;
  const city=settlementName(data);
  const country=typeof data.countryName==="string"?data.countryName.trim():"";
  const name=[city,country].filter(Boolean).map(x=>x.slice(0,90)).join(", ");
  if(city){placeNames[language]=name;placeName=name;render()}
  else{
   placeNames[language]="";
   locationError=t("Exact settlement not available from map data","Немає точної назви населеного пункту в картографічних даних");
   render();
  }
 }catch(error){locationError=t("Village lookup unavailable","Не вдалося визначити назву села");render()}
 finally{clearTimeout(timeout)}
}
function detectLocation(){
 if(!navigator.geolocation||!window.isSecureContext){locationState="unsupported";render();return;}
 locationState="loading";render();
 navigator.geolocation.getCurrentPosition(
  position=>{
   const lat=position.coords.latitude,lon=position.coords.longitude;
   if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180){locationState="unsupported";render();return;}
   coordinates=[Math.round(lat*100)/100,Math.round(lon*100)/100];
   preciseCoordinates=[lat,lon];locationAccuracy=Number(position.coords.accuracy)||null;locationError="";
   placeName="";placeNames={};placeRequestSerial++;
   locationState="detected";selected=0;forecast=null;render();refresh();resolvePlaceName(preciseCoordinates,document.documentElement.lang==="uk"?"uk":"en");
  },
  error=>{
   locationState=error?.code===1?"denied":"unsupported";
   const hadLocation=coordinates!==null;coordinates=null;preciseCoordinates=null;placeRequestSerial++;if(hadLocation){forecast=null;selected=0;requestSerial++;}render();if(hadLocation)refresh();
  },
  {enableHighAccuracy:true,timeout:12000,maximumAge:300000}
 );
}
$("weatherDetectLocation").addEventListener("click",detectLocation);
render();refresh();detectLocation();setInterval(refresh,1800000);setInterval(()=>{if(!document.hidden&&forecast)render()},60000);
window.addEventListener("storage",e=>{if(e.key===window.solarPV?.KEY)render()});
document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh()});
})();