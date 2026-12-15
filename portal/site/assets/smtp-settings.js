(() => {
 const form = document.getElementById("smtpForm");
 const fields = document.getElementById("smtpFields");
 const status = document.getElementById("smtpStatus");
 const labels = [
 ["SMTP_ENABLED","Enable scheduled email","Увімкнути надсилання","checkbox"],
 ["SMTP_HOST","SMTP host","SMTP сервер","text"],["SMTP_PORT","Port","Порт","number"],
 ["SMTP_ENCRYPTION","Encryption","Шифрування","select"],
 ["SMTP_USERNAME","Username","Користувач","text"],["password","Password (blank keeps existing)","Пароль (порожній — без змін)","password"],
 ["SMTP_FROM","From","Від","email"],["SMTP_TO","To (comma separated)","Кому (через кому)","text"],["SMTP_CC","CC","Копія","text"]];
 const inputs = {};
 const uk = () => document.documentElement.lang.startsWith("uk");
 const tr = (en, ua) => uk() ? ua : en;
 for (const [name,en,ua,type] of labels) {
  const label = document.createElement("label");
  const span = document.createElement("span");
  span.textContent = tr(en,ua); label.append(span);
  const input = document.createElement(type === "select" ? "select" : "input");
  if(type === "select") for(const value of ["starttls","ssl"]) { const o=document.createElement("option"); o.value=value; o.textContent=value.toUpperCase(); input.append(o); }
  else input.type=type;
  if(type==="password") input.autocomplete="new-password";
  if(type==="checkbox") label.classList.add("smtp-toggle");
  inputs[name]=input; label.append(input); document.getElementById("smtpInputs").append(label);
 }
 function localize() {
  document.getElementById("smtpIntro").textContent=tr("Configure email delivery for scheduled and manual reports.","Налаштуйте надсилання планових і ручних звітів.");
  document.getElementById("smtpHeading").textContent=tr("SMTP settings","Налаштування SMTP");
  document.getElementById("smtpSave").textContent=tr("Save SMTP","Зберегти SMTP");
  document.getElementById("smtpTest").textContent=tr("Send test email","Надіслати тестовий лист");
  labels.forEach(([n,en,ua])=>inputs[n].previousSibling.textContent=tr(en,ua));
 }
 new MutationObserver(localize).observe(document.documentElement,{attributes:true,attributeFilter:["lang"]}); localize();
 async function api(method,path="",data) {
  const r=await fetch("/api/settings/smtp"+path,{method,cache:"no-store",credentials:"same-origin",headers:{"Content-Type":"application/json","X-Solar-Admin-Action":"1"},...(data===undefined?{}:{body:JSON.stringify(data)})});
  if(!r.ok) {
   const body=await r.json().catch(()=>({}));
   const messages={
    smtp_password_required:["Enter an SMTP app password and save first","Введіть пароль застосунку SMTP та збережіть"],
    smtp_host_not_allowed:["SMTP host is not on the server allowlist","SMTP сервер не дозволено"],
    smtp_port_invalid:["Unsupported SMTP port","Непідтримуваний порт SMTP"],
    smtp_unavailable:["SMTP connection or authentication failed; check server logs and credentials","Помилка підключення або автентифікації SMTP"],
    invalid_smtp_configuration:["Invalid SMTP settings; check all fields","Перевірте налаштування SMTP"]
   };
   const m=messages[body.error]; throw new Error(m?tr(...m):"HTTP "+r.status);
  }
  return r.json();
 }
 function fill(c) { for(const [k,input] of Object.entries(inputs)) {
  if(k==="password") { input.value=""; input.placeholder=c.password_configured?tr("Saved password","Пароль збережено"):tr("Password not configured","Пароль не налаштовано"); } else if(input.type==="checkbox") input.checked=c[k]==="true"; else input.value=c[k]||"";
 } }
 async function run(action) { fields.disabled=true; try{await action();status.dataset.state="success";}catch(e){status.dataset.state="error";status.textContent=tr("Request failed: ","Помилка: ")+e.message;}finally{fields.disabled=false;} }
 api("GET").then(c=>{fill(c); fields.disabled=false;}).catch(e=>{status.dataset.state="error";status.textContent=tr("SMTP settings unavailable: ","Налаштування SMTP недоступні: ")+e.message;});
 form.addEventListener("submit",e=>{e.preventDefault();run(async()=>{const data={}; for(const [k,input] of Object.entries(inputs)) data[k]=input.type==="checkbox"?String(input.checked):input.value; fill(await api("PUT","",data));status.textContent=tr("Saved","Збережено");});});
 document.getElementById("smtpTest").addEventListener("click",()=>run(async()=>{await api("POST","/test",{});status.textContent=tr("SMTP server accepted test email","SMTP сервер прийняв тестовий лист");}));
})();
