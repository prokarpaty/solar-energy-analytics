"use strict";
const $ = id => document.getElementById(id);
const root = document.documentElement;
const TYPES = ["daily","weekly","monthly","quarterly","yearly"];
const FIELDS = ["check_interval_seconds","statistics_delay_minutes","retry_interval_minutes","max_attempts","catch_up_days"];
const WORDS = {
 live:["Жива енергія","Live energy"],library:["Архів звітів","Report library"],scheduler:["Планувальник","Scheduler"],
 title:["Планувальник звітів","Report Scheduler"],
 settingsPageTitle:["Налаштування","Settings"],settingsPageDescription:["Розклад звітів, електронна пошта, ручні звіти та TV-пристрої.","Manage report schedules, email, manual reports and TV devices."],
 description:["Налаштовуйте формування звітів без перезапуску сервісів.","Configure automatic report generation without restarting services."],
 enabledSchedules:["Активні звіти","Enabled reports"],interval:["Інтервал перевірки (сек)","Check interval (seconds)"],
 timezone:["Часовий пояс","Timezone"],storage:["Сховище","Storage"],schedules:["Розклад звітів","Report schedules"],
 report:["Звіт","Report"],enabled:["Увімкнено","Enabled"],time:["Час","Time"],next:["Наступний запуск","Next scheduled run"],
 advanced:["Додаткові налаштування","Advanced settings"],language:["Мова звітів","Report language"],
 delay:["Затримка статистики (хв)","Statistics delay (minutes)"],retry:["Інтервал повтору (хв)","Retry interval (minutes)"],
 attempts:["Максимум спроб","Maximum attempts"],catchUpDays:["Відновлення (днів)","Catch-up days"],
 catchUp:["Відновлювати пропущені звіти","Recover missed reports"],reload:["Оновити / Скасувати зміни","Reload / Discard changes"],
 save:["Зберегти налаштування","Save settings"],audit:["Історія змін","Configuration history"],
 daily:["Щоденний","Daily"],weekly:["Щотижневий","Weekly"],monthly:["Щомісячний","Monthly"],
 quarterly:["Квартальний","Quarterly"],yearly:["Річний","Yearly"],
 loading:["Завантаження…","Loading…"],connected:["Налаштування завантажено","Settings loaded"],
 saved:["Збережено. Планувальник застосує зміни автоматично.","Saved. Scheduler will apply changes automatically."],
 error:["Не вдалося отримати дані.","Could not load or save settings."],
 conflict:["Налаштування змінено в іншій вкладці. Оновіть сторінку.","Settings changed elsewhere. Reload the page."],
 unsaved:["Є незбережені зміни","Unsaved changes"],disabled:["Вимкнено","Disabled"],
 empty:["Поки немає змін","No changes yet"],saving:["Збереження…","Saving…"]
};
let config = null, audit = [], dirty = false, busy = false, state = "loading", stateType = "";
const tr = key => (WORDS[key] || [key,key])[root.lang === "uk" ? 0 : 1];
function setStatus(key,type=""){state=key;stateType=type;$("status").textContent=tr(key);$("status").dataset.state=type}
function date(value){if(!value)return "—";return new Intl.DateTimeFormat(root.lang==="uk"?"uk-UA":"en-GB",{dateStyle:"medium",timeStyle:"short",timeZone:config?.timezone||"Europe/Kyiv"}).format(new Date(value))}
function elem(tag,text){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;return el}
async function request(path,opts={}){const r=await fetch(path,{credentials:"same-origin",cache:"no-store",...opts});if(!r.ok){const e=new Error("HTTP "+r.status);e.status=r.status;throw e}return r.json()}
function localize(){
 document.querySelectorAll("[data-i18n]").forEach(el=>el.textContent=tr(el.dataset.i18n));
 setStatus(state,stateType);
 for(const kind of TYPES){
  if($("name_"+kind))$("name_"+kind).textContent=tr(kind);
  if($("next_"+kind)&&config)$("next_"+kind).textContent=config.reports[kind].enabled?date(config.next_execution[kind]):tr("disabled");
 }
 renderAudit();
}
function renderAudit(){
 const target=$("auditRows");target.replaceChildren();
 if(!audit.length){target.textContent=tr("empty");return}
 for(const record of audit){
  const row=elem("div");row.className="audit-item";
  row.append(elem("strong",date(record.changed_at)));
  const old=record.old_values||{},next=record.new_values||{};
  for(const kind of TYPES)if(JSON.stringify(old.reports?.[kind])!==JSON.stringify(next.reports?.[kind]))
   row.append(elem("div",tr(kind)+": "+(old.reports?.[kind]?.send_time||"—")+" → "+(next.reports?.[kind]?.send_time||"—")));
  for(const key of FIELDS)if(old.scheduler?.[key]!==next.scheduler?.[key])
   row.append(elem("div",key+": "+old.scheduler?.[key]+" → "+next.scheduler?.[key]));
  target.append(row);
 }
}
function render(){
 const rows=$("reportRows");rows.replaceChildren();
 for(const kind of TYPES){
  const report=config.reports[kind];const row=elem("tr");
  const label=elem("td",tr(kind));label.id="name_"+kind;
  const checkbox=elem("input");checkbox.type="checkbox";checkbox.checked=report.enabled;checkbox.id="enabled_"+kind;checkbox.setAttribute("aria-label",kind+" enabled");
  const time=elem("input");time.type="time";time.value=report.send_time;time.required=true;time.id="time_"+kind;time.setAttribute("aria-label",kind+" scheduled time");
  const enabled=elem("td");enabled.append(checkbox);const timeCell=elem("td");timeCell.append(time);
  const next=elem("td");next.id="next_"+kind;row.append(label,enabled,timeCell,next);rows.append(row);
 }
 $("language").value=config.language;$("catch_up").checked=config.scheduler.catch_up;
 for(const key of FIELDS)$(key).value=config.scheduler[key];
 $("enabledCount").textContent=Object.values(config.reports).filter(r=>r.enabled).length+" / 5";
 $("intervalValue").textContent=config.scheduler.check_interval_seconds+" s";
 $("timezoneValue").textContent=config.timezone;
 dirty=false;localize();
}
async function refreshAudit(){try{audit=(await request("/api/scheduler/audit")).audit;renderAudit()}catch{$("auditRows").textContent=tr("error")}}
async function load(){
 if(busy)return;busy=true;$("settings").disabled=true;setStatus("loading");
 try{config=await request("/api/scheduler");render();setStatus("connected","success");$("settings").disabled=false;await refreshAudit()}
 catch{setStatus("error","error")}
 finally{busy=false}
}
$("schedulerForm").addEventListener("input",()=>{dirty=true;setStatus("unsaved")});
$("schedulerForm").addEventListener("submit",async event=>{
 event.preventDefault();if(busy||!config)return;
 const payload={revision:config.revision,timezone:config.timezone,language:$("language").value,scheduler:{catch_up:$("catch_up").checked},reports:{}};
 for(const key of FIELDS)payload.scheduler[key]=Number($(key).value);
 for(const kind of TYPES)payload.reports[kind]={enabled:$("enabled_"+kind).checked,send_time:$("time_"+kind).value};
 busy=true;$("settings").disabled=true;setStatus("saving");
 try{
  config=await request("/api/scheduler",{method:"PUT",headers:{"Content-Type":"application/json","X-Scheduler-Request":"1"},body:JSON.stringify(payload)});
  render();setStatus("saved","success");await refreshAudit();
 }catch(error){setStatus(error.status===409?"conflict":"error","error")}
 finally{busy=false;$("settings").disabled=false}
});
$("reload").addEventListener("click",load);
window.addEventListener("solar-language-change",event=>{root.lang=event.detail==="uk"?"uk":"en";localize()});
window.addEventListener("beforeunload",event=>{if(dirty){event.preventDefault();event.returnValue=""}});
localize();load();
