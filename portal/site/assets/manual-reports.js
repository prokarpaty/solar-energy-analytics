(() => {
 const $=id=>document.getElementById(id);
 const form=$("manualForm"),fields=$("manualFields"),status=$("manualStatus"),history=$("manualHistory"),info=$("manualPeriodInfo");
 const tr=(en,uk)=>document.documentElement.lang.startsWith("uk")?uk:en;
 const labels=[["manualHeading","Manual reports","Ручні звіти"],["manualPeriodLabel","Period","Період"],["manualDateLabel","Report date","Дата звіту"],["manualLanguageLabel","Language","Мова"],["manualEmailLabel","Send by email","Надіслати електронною поштою"],["manualResendLabel","Resend if previously delivered","Повторно надіслати вже доставлений звіт"],["manualRegenerateLabel","Regenerate existing report","Перегенерувати наявний звіт"],["manualSubmit","Generate report","Створити звіт"],["manualRefresh","Refresh history","Оновити історію"]];
 function localize(){$("manualIntro").textContent=tr("Generate, download or resend a completed reporting period.","Створюйте, завантажуйте або повторно надсилайте звіти за завершений період.");for(const [id,en,uk] of labels) $(id).textContent=tr(en,uk);
 [["Daily","Денний"],["Weekly","Тижневий"],["Monthly","Місячний"],["Quarterly","Квартальний"],["Yearly","Річний"]].forEach(([en,uk],i)=>$("manualPeriod").options[i].textContent=tr(en,uk));}
 localize();
 const today=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Kyiv",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());
 const part=t=>today.find(p=>p.type===t).value;
 const d=new Date(part("year")+"-"+part("month")+"-"+part("day")+"T00:00:00Z"); d.setUTCDate(d.getUTCDate()-1);
 $("manualReference").value=$("manualReference").max=d.toISOString().slice(0,10);
 $("manualLanguage").value=tr("en","uk");
 let authorized=false,busy=false,selection=0,periodValid=false;
 const dateFormat=v=>new Intl.DateTimeFormat(document.documentElement.lang.startsWith("uk")?"uk-UA":"en-GB",{dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Kyiv"}).format(new Date(v));
 async function api(method,data,query=""){const r=await fetch("/api/settings/manual-reports"+query,{method,cache:"no-store",credentials:"same-origin",headers:{"Content-Type":"application/json","X-Solar-Admin-Action":"1"},...(data?{body:JSON.stringify(data)}:{})});if(!r.ok){const b=await r.json().catch(()=>({}));throw new Error(b.error==="report_period_incomplete"?tr("Select a completed reporting period","Виберіть завершений звітний період"):"HTTP "+r.status);}return r.json();}
 function controls(){fields.disabled=!authorized||busy;$("manualResend").disabled=!$("manualEmail").checked;if(!$("manualEmail").checked)$("manualResend").checked=false;$("manualSubmit").disabled=!periodValid||busy;}
 async function inspect(){const token=++selection;periodValid=false;controls();info.textContent="";if(!$("manualReference").value)return;try{const q=new URLSearchParams({period:$("manualPeriod").value,date:$("manualReference").value});const p=await api("GET",undefined,"?"+q);if(token!==selection)return;periodValid=true;info.textContent=p.start+" — "+p.end+" | "+(p.previous_acceptance?(tr("Previous SMTP acceptance: ","Попереднє прийняття SMTP: ")+(p.previous_acceptance.accepted_at?dateFormat(p.previous_acceptance.accepted_at):tr("Recorded (time unavailable)","Зафіксовано (час невідомий)"))):tr("No recorded SMTP acceptance","Немає запису прийняття SMTP"));}catch(e){if(token===selection)info.textContent=e.message;}finally{if(token===selection)controls();}}
 const descriptions={smtp_accepted:["SMTP accepted","SMTP прийняв"],smtp_resent:["Resent successfully","Повторно надіслано"],already_sent:["Already sent; resend not selected","Вже надіслано; повторне надсилання не вибрано"],delivery_record_missing:["Delivery unconfirmed","Доставку не підтверджено"],incomplete_data:["Incomplete data","Неповні дані"],delivery_requires_review:["Delivery requires review","Потрібна перевірка доставки"],smtp_password_required:["SMTP password required","Потрібен пароль SMTP"],accepted_or_previously_sent:["Accepted or previously sent (legacy)","Прийнято або вже надіслано (старий статус)"]};
 const states={queued:["Queued","У черзі"],generating:["Generating","Створення"],sending:["Sending","Надсилання"],completed:["Completed","Завершено"],failed:["Failed","Помилка"],unknown:["Unknown","Невідомо"]};
 async function refresh(){
  const data=await api("GET");authorized=true;history.replaceChildren();
  const element=(tag,value,cls)=>{const el=document.createElement(tag);if(value!==undefined)el.textContent=value;if(cls)el.className=cls;return el;};
  history.append(element("h3",tr("Execution history","Історія виконання")));
  if(!data.jobs.length){history.append(element("p",tr("No manual reports yet","Ручних звітів ще немає")));controls();return;}
  const wrap=element("div",undefined,"table-scroll"),table=element("table"),head=element("thead"),header=element("tr"),body=element("tbody");
  for(const label of [tr("Requested (Kyiv)","Запит (Київ)"),tr("Reporting period","Звітний період"),tr("Result","Результат"),tr("Files","Файли")])header.append(element("th",label));
  head.append(header);table.append(head,body);wrap.append(table);history.append(wrap);
  for(const job of data.jobs){
   const row=element("tr"),state=states[job.state],desc=descriptions[job.error];
   const match=job.report?.match(/^solar-(daily|weekly|monthly|quarterly|yearly)-(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})$/);
   row.append(element("td",dateFormat(job.created)));
   const period=element("td",match?(match[2]===match[3]?match[2]:match[2]+" — "+match[3]):job.reference);
   const types={daily:["Daily","Денний"],weekly:["Weekly","Тижневий"],monthly:["Monthly","Місячний"],quarterly:["Quarterly","Квартальний"],yearly:["Yearly","Річний"]};
   period.append(element("small",types[job.period]?tr(...types[job.period]):job.period,"job-detail"));row.append(period);
   const result=element("td"),badge=element("span",state?tr(...state):job.state,"job-state");badge.dataset.state=job.state;result.append(badge);
   if(job.error)result.append(element("small",desc?tr(...desc):job.error,"job-detail"));row.append(result);
   const files=element("td");
   if(match&&job.state==="completed"){const links=element("div",undefined,"report-links");for(const ext of ["html","pdf"]){const a=element("a",ext.toUpperCase());a.href="/report/"+job.period+"/"+job.report+"."+ext;a.target="_blank";a.rel="noopener";links.append(a);}files.append(links);}else files.textContent="—";
   row.append(files);body.append(row);
  }controls();
 }
 function error(e){status.dataset.state="error";status.textContent=tr("Request failed: ","Помилка: ")+e.message;}
 $("manualEmail").onchange=controls;$("manualPeriod").onchange=inspect;$("manualReference").onchange=inspect;
 new MutationObserver(()=>{localize();inspect();refresh().catch(error);}).observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});
 refresh().then(inspect).catch(error);
 $("manualRefresh").onclick=()=>refresh().then(inspect).catch(error);
 form.onsubmit=async e=>{e.preventDefault();if(busy||!periodValid)return;busy=true;controls();try{await api("POST",{period:$("manualPeriod").value,date:$("manualReference").value,language:$("manualLanguage").value,email:$("manualEmail").checked,resend:$("manualResend").checked,regenerate:$("manualRegenerate").checked});$("manualResend").checked=false;$("manualRegenerate").checked=false;status.dataset.state="success";status.textContent=tr("Report queued","Звіт у черзі");await refresh();}catch(e){error(e);}finally{busy=false;controls();}};
 setInterval(()=>{if(!document.hidden&&!busy&&authorized)refresh().then(inspect).catch(error);},15000);
})();
