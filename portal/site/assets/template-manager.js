(()=>{"use strict";
const root=document.documentElement, key="solar-site-template", themeKey="solar-live-theme";
const options=[["classic","Classic","Класичний"],["professional","Professional","Професійний"],["minimal","Minimal","Мінімальний"],["energy-flow","Energy Flow","Потік енергії"],["compact","Compact","Компактний"]];
const read=k=>{try{return localStorage.getItem(k)}catch{return null}};
const save=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};
const valid=v=>options.some(o=>o[0]===v)?v:"classic";
root.dataset.template=valid(read(key));
root.dataset.theme=read(themeKey)==="dark"?"dark":"light";
document.addEventListener("DOMContentLoaded",()=>{
 const bar=document.createElement("section");bar.className="appearance-bar";
 const title=document.createElement("span");bar.append(title);
 const buttons=document.createElement("div");buttons.className="appearance-options";bar.append(buttons);
 const controls=options.map(([id,en,uk])=>{
 const b=document.createElement("button");b.type="button";b.dataset.choice=id;
 b.addEventListener("click",()=>{root.dataset.template=id;save(key,id);sync()});buttons.append(b);return {b,id,en,uk};
 });
 const existing=document.getElementById("themeToggle");
 const theme=existing||document.createElement("button");
 if(!existing){theme.type="button";theme.className="appearance-theme";bar.append(theme);theme.addEventListener("click",()=>{root.dataset.theme=root.dataset.theme==="dark"?"light":"dark";save(themeKey,root.dataset.theme);sync()})}
 function sync(){const uk=root.lang==="uk";title.textContent=uk?"Оформлення":"Appearance";bar.setAttribute("aria-label",title.textContent);
 controls.forEach(({b,id,en,uk:label})=>{b.textContent=uk?label:en;b.setAttribute("aria-pressed",String(root.dataset.template===id))});
 if(!existing){theme.textContent=root.dataset.theme==="dark"?(uk?"☀ Світла":"☀ Light"):(uk?"☾ Темна":"☾ Dark");theme.setAttribute("aria-pressed",String(root.dataset.theme==="dark"))}}
 document.querySelector("header").after(bar);sync();
 new MutationObserver(sync).observe(root,{attributes:true,attributeFilter:["lang","data-theme","data-template"]});
 window.addEventListener("storage",e=>{if(e.key===key)root.dataset.template=valid(e.newValue);if(e.key===themeKey)root.dataset.theme=e.newValue==="dark"?"dark":"light"});
});
})();