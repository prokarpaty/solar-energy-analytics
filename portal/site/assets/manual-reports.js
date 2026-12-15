(() => {
 const $=id=>document.getElementById(id);
 const form=$("manualForm"), fields=$("manualFields"), status=$("manualStatus"), history=$("manualHistory");
 const tr=(en,uk)=>document.documentElement.lang.startsWith("uk")?uk:en;
 function localize(){
  for(const [id,en,uk] of [["manualHeading","Manual reports","Ручні звіти"],["manualPeriodLabel","Period","Період"],["manualDateLabel","Reference date (previous completed period)","Дата відліку (попередній завершений період)"],["manualLanguageLabel","Language","Мова"],["manualEmailLabel","Send by email","Надіслати електронною поштою"],["manualSubmit","Generate report","Створити звіт"],["manualRefresh","Refresh history","Оновити історію"]]) $(id).textContent=tr(en,uk);
  [["Daily","Денний"],["Weekly","Тижневий"],["Monthly","Місячний"],["Quarterly","Квартальний"],["Yearly","Річний"]].forEach(([en,uk],i)=>$("manualPeriod").options[i].textContent=tr(en,uk));
 }
 localize();new MutationObserver(localize).observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});
 const today=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Kyiv",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());
 const part=t=>today.find(p=>p.type===t).value;
 $("manualReference").value=$("manualReference").max=part("year")+"-"+part("month")+"-"+part("day");
 $("manualLanguage").value=tr("en","uk");
 async function api(method,data){const response=await fetch("/api/settings/manual-reports",{method,cache:"no-store",credentials:"same-origin",headers:{"Content-Type":"application/json","X-Solar-Admin-Action":"1"},...(data?{body:JSON.stringify(data)}:{})});if(!response.ok)throw new Error("HTTP "+response.status);return response.json();}
 async function refresh(){const data=await api("GET");history.replaceChildren();for(const job of data.jobs){const row=document.createElement("p");row.textContent=job.created+" | "+job.period+" | "+job.reference+" | "+job.state+(job.error?" | "+job.error:"");if(job.report&&job.state==="completed"&&/^solar-(daily|weekly|monthly|quarterly|yearly)-\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}$/.test(job.report)){for(const ext of ["html","pdf"]){const a=document.createElement("a");a.href="/report/"+job.period+"/"+job.report+"."+ext;a.target="_blank";a.rel="noopener";a.textContent=" "+ext.toUpperCase();row.append(a);}}history.append(row);}fields.disabled=false;}
 function error(e){status.textContent=tr("Request failed: ","Помилка: ")+e.message;}
 refresh().catch(error);
 $("manualRefresh").onclick=()=>refresh().catch(error);
 form.onsubmit=async e=>{e.preventDefault();fields.disabled=true;try{await api("POST",{period:$("manualPeriod").value,reference:$("manualReference").value,language:$("manualLanguage").value,email:$("manualEmail").checked});status.textContent=tr("Report queued","Звіт у черзі");await refresh();}catch(e){error(e);}finally{fields.disabled=false;}};
 setInterval(()=>{if(!document.hidden&&!fields.disabled)refresh().catch(error);},15000);
})();
