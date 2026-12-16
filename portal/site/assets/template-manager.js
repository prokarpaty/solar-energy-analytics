(()=>{"use strict";
const root=document.documentElement, key="solar-site-template", themeKey="solar-live-theme";
const options=[["classic","Classic","Класичний"],["professional","Professional","Професійний"],["minimal","Minimal","Мінімальний"],["energy-flow","Energy Flow","Потік енергії"],["compact","Compact","Компактний"],["glass","Glass","Скляний"],["industrial","Industrial","Промисловий"],["premium","Premium","Преміальний"],["eco","Eco","Екологічний"],["cyber","Cyber","Кібер"],["bento","Bento","Модульний"],["nordic","Nordic","Скандинавський"],["material","Material","Матеріальний"],["ocean","Ocean","Океан"],["sunset","Sunset","Захід сонця"],["monochrome","Monochrome","Монохромний"],["retro","Retro","Ретро"],["terminal","Terminal","Термінал"],["editorial","Editorial","Редакційний"],["high-contrast","High Contrast","Високий контраст"],["deye-original","Deye Original","Оригінальний Deye"]];
const read=k=>{
 try{const v=localStorage.getItem(k);if(v!==null)return v}catch{}
 try{const prefix=encodeURIComponent(k)+"=";const item=document.cookie.split(";").map(s=>s.trim()).find(s=>s.startsWith(prefix));return item?decodeURIComponent(item.slice(prefix.length)):null}catch{return null}
};
const save=(k,v)=>{
 try{localStorage.setItem(k,v)}catch{}
 try{document.cookie=encodeURIComponent(k)+"="+encodeURIComponent(v)+"; Path=/; Max-Age=31536000; SameSite=Lax"+(location.protocol==="https:"?"; Secure":"")}catch{}
};
window.solarSaveAppearance=save;
window.solarReadAppearance=read;
const languageKey="solar-site-language";
window.solarLanguagePreference=()=>{const v=read(languageKey);return v==="uk"||v==="en"?v:null};
const valid=v=>options.some(o=>o[0]===v)?v:"classic";
root.dataset.template=valid(read(key));
root.dataset.theme=read(themeKey)==="dark"?"dark":"light";
const preferredLanguage=window.solarLanguagePreference();if(preferredLanguage)root.lang=preferredLanguage;
for(const k of [key,themeKey,languageKey]){const v=read(k);if(v!==null)save(k,v)}
document.addEventListener("DOMContentLoaded",()=>{
 const statisticsNav=document.querySelector("header nav");
 if(statisticsNav&&!document.getElementById("navStatistics")){
  const stats=document.createElement("a");
  stats.id="navStatistics";
  stats.href="/statistics.html";
  const scheduler=document.getElementById("navScheduler");
  if(scheduler)statisticsNav.insertBefore(stats,scheduler);else statisticsNav.append(stats);
  if(location.pathname==="/statistics.html"){
   stats.classList.add("active");stats.setAttribute("aria-current","page");
  }
  const syncStatistics=()=>{stats.textContent=root.lang==="uk"?"Статистика":"Statistics"};
  syncStatistics();
  new MutationObserver(syncStatistics).observe(root,{attributes:true,attributeFilter:["lang"]});
 }

 const schedulerNav=document.getElementById("navScheduler");
 if(schedulerNav){
  const syncScheduler=()=>{schedulerNav.textContent=root.lang==="uk"?"Планувальник":"Scheduler"};
  syncScheduler();
  new MutationObserver(syncScheduler).observe(root,{attributes:true,attributeFilter:["lang"]});
 }

 const account=document.createElement("div");account.className="solar-account";
 const accountButton=document.createElement("button");accountButton.type="button";accountButton.setAttribute("aria-expanded","false");
 const accountPanel=document.createElement("div");accountPanel.className="solar-account-panel";accountPanel.hidden=true;
 const identity=document.createElement("span");identity.className="solar-account-identity";
 const logout=document.createElement("a");logout.href="/cdn-cgi/access/logout";
 const sessionInfo=document.createElement("span");sessionInfo.className="solar-session-info";sessionInfo.setAttribute("aria-live","off");
 accountPanel.append(identity,sessionInfo,logout);account.append(accountButton,accountPanel);
 const header=document.querySelector("header");const nav=header.querySelector("nav");const headerInner=header.querySelector(".header-inner, .top");(nav||headerInner||header).append(account);
 let email="";
 function syncAccount(){const uk=root.lang==="uk";accountButton.textContent="👤 "+(uk?"Обліковий запис":"Account");identity.textContent=email||(uk?"Cloudflare Access":"Cloudflare Access");logout.textContent=uk?"Вийти":"Log out";}
 accountButton.addEventListener("click",()=>{accountPanel.hidden=!accountPanel.hidden;accountButton.setAttribute("aria-expanded",String(!accountPanel.hidden))});
 document.addEventListener("click",e=>{if(!account.contains(e.target)){accountPanel.hidden=true;accountButton.setAttribute("aria-expanded","false")}});
 account.addEventListener("keydown",e=>{if(e.key==="Escape"){accountPanel.hidden=true;accountButton.setAttribute("aria-expanded","false");accountButton.focus()}});
 let sessionExpires=0;
 function renderSessionStatus(){
  const uk=root.lang==="uk";
  if(sessionExpires>0){
   const remaining=Math.max(0,sessionExpires-Math.floor(Date.now()/1000));
   sessionInfo.textContent=(uk?"Термін дії токена: ":"Token expires in: ")+Math.floor(remaining/60)+":"+String(remaining%60).padStart(2,"0");
   if(remaining===0){sessionExpires=0;refreshIdentity()}
  }else{
   sessionInfo.textContent=uk?"Cloudflare Access · Активно":"Cloudflare Access · Active";
  }
 }
 async function refreshIdentity(){
  try{
   const response=await fetch("/cdn-cgi/access/get-identity",{credentials:"same-origin",cache:"no-store",redirect:"manual",headers:{"X-Requested-With":"XMLHttpRequest"}});
   if(!response.ok||response.type==="opaqueredirect"){email="";sessionExpires=0;renderSessionStatus();return}
   const data=await response.json();
   if(typeof data?.email==="string")email=data.email.slice(0,254);
   // Only show a countdown when Cloudflare actually supplies an expiry.
   // Identity metadata alone is not proof of application-token expiration.
   // The identity endpoint confirms who is signed in. The separately
   // protected portal endpoint provides an app-token expiry hint only.
   let expiry=0;
   try{
    const tokenResponse=await fetch("/api/session",{credentials:"same-origin",cache:"no-store",redirect:"manual"});
    if(tokenResponse.ok){
     const tokenInfo=await tokenResponse.json();
     if(Number.isSafeInteger(tokenInfo?.expires_at))expiry=tokenInfo.expires_at;
    }
   }catch{}
   sessionExpires=expiry>Math.floor(Date.now()/1000)?expiry:0;
   syncAccount();renderSessionStatus();
  }catch{renderSessionStatus()}
 }
 if(location.protocol==="https:"){refreshIdentity();setInterval(refreshIdentity,60000);setInterval(renderSessionStatus,1000);document.addEventListener("visibilitychange",()=>{if(!document.hidden)refreshIdentity()})}
 const appearanceSlot=document.querySelector("[data-appearance-slot]")||document.getElementById("liveAppearanceSlot");
 const bar=document.createElement("section");bar.className="appearance-bar";
 const title=document.createElement("span");title.hidden=Boolean(appearanceSlot);bar.append(title);
 const buttons=document.createElement("div");buttons.className="appearance-options";bar.append(buttons);
 const toggle=document.createElement("button");toggle.type="button";toggle.className="appearance-gallery-toggle";bar.insertBefore(toggle,buttons);buttons.hidden=true;toggle.setAttribute("aria-expanded","false");toggle.addEventListener("click",()=>{buttons.hidden=!buttons.hidden;toggle.setAttribute("aria-expanded",String(!buttons.hidden))});
 const controls=options.map(([id,en,uk])=>{
 const b=document.createElement("button");b.type="button";b.dataset.choice=id;const preview=document.createElement("span");preview.className="appearance-preview";preview.setAttribute("aria-hidden","true");const label=document.createElement("span");b.append(preview,label);
 b.addEventListener("click",()=>{root.dataset.template=id;save(key,id);sync()});buttons.append(b);return {b,id,en,uk,label};
 });
 const languages=document.createElement("div");languages.className="appearance-languages";languages.setAttribute("role","group");
 const languageButtons=["uk","en"].map(code=>{const b=document.createElement("button");b.type="button";b.textContent=code==="uk"?"UA":"EN";b.lang=code;b.addEventListener("click",()=>{save(languageKey,code);window.dispatchEvent(new CustomEvent("solar-language-change",{detail:code}));});languages.append(b);return [code,b]});bar.insertBefore(languages,buttons);
 const existing=document.getElementById("themeToggle");
 const theme=existing||document.createElement("button");
 if(existing){bar.append(theme);theme.classList.add("appearance-theme")}
 if(!existing){theme.type="button";theme.className="appearance-theme";bar.append(theme);theme.addEventListener("click",()=>{root.dataset.theme=root.dataset.theme==="dark"?"light":"dark";save(themeKey,root.dataset.theme);sync()})}
 function sync(){syncAccount();renderSessionStatus();const uk=root.lang==="uk";languages.setAttribute("aria-label",uk?"Мова сайту":"Website language");for(const [code,b] of languageButtons){b.setAttribute("aria-pressed",String(root.lang===code));b.setAttribute("aria-label",code==="uk"?"Українська":"English");}title.textContent=uk?"Оформлення":"Appearance";const selected=options.find(o=>o[0]===root.dataset.template)||options[0];toggle.textContent=(uk?"Обрати дизайн: ":"Choose design: ")+selected[uk?2:1];bar.setAttribute("aria-label",title.textContent);
 controls.forEach(({b,id,en,uk:translation,label})=>{label.textContent=uk?translation:en;b.setAttribute("aria-pressed",String(root.dataset.template===id))});
 if(!existing){theme.textContent=root.dataset.theme==="dark"?(uk?"☀ Світла":"☀ Light"):(uk?"☾ Темна":"☾ Dark");theme.setAttribute("aria-pressed",String(root.dataset.theme==="dark"))}}
 if(appearanceSlot)appearanceSlot.append(bar);else document.querySelector("header").after(bar);sync();
 new MutationObserver(sync).observe(root,{attributes:true,attributeFilter:["lang","data-theme","data-template"]});
 window.addEventListener("storage",e=>{if(e.key===languageKey&&(e.newValue==="uk"||e.newValue==="en"))window.dispatchEvent(new CustomEvent("solar-language-change",{detail:e.newValue}));if(e.key===key)root.dataset.template=valid(e.newValue);if(e.key===themeKey)root.dataset.theme=e.newValue==="dark"?"dark":"light"});
});
})();
