"use strict";
const $=id=>document.getElementById(id);
let image=null, box=null, start=null, results=[], catalog=[];
const canvas=$("frame"), ctx=canvas.getContext("2d");
function el(tag,txt,cls){const node=document.createElement(tag);if(txt!==undefined)node.textContent=txt;if(cls)node.className=cls;return node;}
function status(text){$("status").textContent=text}
function profile(){return $("profile").value}
async function api(path,data){const resp=await fetch(path,data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});const j=await resp.json();if(!resp.ok)throw Error(j.error||"Помилка");return j}
function data(){return image.src}
function syncBox(){if(!image||!box)return;$("selection").textContent="Область: "+box.map(Math.round).join(" × ")+" px · "+$("rows").value+" × "+$("cols").value+" карток";}
function draw(){ctx.clearRect(0,0,canvas.width,canvas.height);if(!image){ctx.fillStyle="#22303a";ctx.fillRect(0,0,canvas.width,canvas.height);return}ctx.drawImage(image,0,0);if(box){const [x,y,w,h]=box;ctx.strokeStyle="#9be3ad";ctx.lineWidth=Math.max(2,canvas.width/400);ctx.strokeRect(x,y,w,h);ctx.globalAlpha=.6;for(let i=1;i<+$("cols").value;i++){ctx.beginPath();ctx.moveTo(x+w*i/+$("cols").value,y);ctx.lineTo(x+w*i/+$("cols").value,y+h);ctx.stroke()}for(let i=1;i<+$("rows").value;i++){ctx.beginPath();ctx.moveTo(x,y+h*i/+$("rows").value);ctx.lineTo(x+w,y+h*i/+$("rows").value);ctx.stroke()}ctx.globalAlpha=1}syncBox();}
function clearResults(){results=[];renderResults();}
function setImage(src){return new Promise((resolve,reject)=>{const im=new Image();im.onload=()=>{image=im;canvas.width=im.naturalWidth;canvas.height=im.naturalHeight;box=[0,0,canvas.width,canvas.height];$("dimensions").textContent=canvas.width+" × "+canvas.height+" px";clearResults();draw();resolve()};im.onerror=()=>reject(Error("Не вдалося відкрити зображення"));im.src=src})}
function point(e){const rect=canvas.getBoundingClientRect();return [Math.max(0,Math.min(canvas.width,(e.clientX-rect.left)*canvas.width/rect.width)),Math.max(0,Math.min(canvas.height,(e.clientY-rect.top)*canvas.height/rect.height))]}
canvas.addEventListener("pointerdown",e=>{if(!image)return;start=point(e);canvas.setPointerCapture(e.pointerId)});
canvas.addEventListener("pointermove",e=>{if(!start)return;const p=point(e);box=[Math.min(start[0],p[0]),Math.min(start[1],p[1]),Math.abs(p[0]-start[0]),Math.abs(p[1]-start[1])];draw()});
canvas.addEventListener("pointerup",()=>{if(start){start=null;clearResults()}});
canvas.addEventListener("pointercancel",()=>{start=null});
function safe(fn){return async (...args)=>{try{await fn(...args)}catch(e){status(e.message)}}}
$("file").addEventListener("change",safe(async e=>{const file=e.target.files[0];if(!file)return;if(file.size>20*1024*1024)throw Error("Файл понад 20 МБ");const reader=new FileReader();const src=await new Promise((resolve,reject)=>{reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(file)});await setImage(src);status("Кадр імпортовано.")}));
$("adb").onclick=safe(async()=>{status("Отримую один кадр…");const d=await api("/api/adb",{});await setImage("data:image/png;base64,"+d.image);status("Кадр отримано.")});
async function demo(){ $("profile").value="demo";await refresh();const d=await api("/api/demo");$("rows").value=1;$("cols").value=4;await setImage("data:image/png;base64,"+d.image);status("Демо: натисни «Розпізнати».") }
$("demo").onclick=safe(demo);
$("all").onclick=()=>{if(image){box=[0,0,canvas.width,canvas.height];clearResults();draw()}};
for(const id of ["rows","cols","threshold"]){$(id).onchange=()=>{clearResults();draw()}}
$("profile").onchange=safe(async()=>{image=null;box=null;clearResults();$("dimensions").textContent="Немає зображення";draw();await refresh();status("Профіль змінено. Імпортуй кадр.")});
function preview(b){if(!image)return "";const c=document.createElement("canvas");c.width=120;c.height=100;c.getContext("2d").drawImage(image,...b,0,0,c.width,c.height);return c.toDataURL()}
function renderResults(){const list=$("results");list.replaceChildren();if(!results.length)list.append(el("p","Ще немає аналізу.","muted"));
for(const [i,r] of results.entries()){const card=el("div",undefined,"result"+(r.status==="unknown"?" unknown":""));const im=el("img");im.src=preview(r.box);im.alt="Картка "+(i+1);card.append(im,el("small",r.similarity===null?"Немає зразків":("Схожість "+Math.round(r.similarity*100)+"%"+(r.status==="unknown"?" • невідомий":""))));if(!r.name&&r.candidate)card.append(el("small","Кандидат: "+r.candidate,"muted"));const name=el("input");name.value=r.name;name.placeholder="Невідомий герой";name.maxLength=100;const tier=el("select");for(const t of ["SS","S","A","B","C","?"]){const op=el("option",t);tier.append(op)}tier.value=r.tier;
name.oninput=()=>{r.name=name.value;const found=catalog.find(h=>h.name.toLowerCase()===name.value.trim().toLowerCase());if(found){r.tier=found.tier;tier.value=found.tier}updateSummary()};tier.onchange=()=>{r.tier=tier.value;updateSummary()};card.append(name,tier);list.append(card)}updateSummary()}
function updateSummary(){const known=results.filter(r=>r.name.trim()).length;const top=results.filter(r=>r.name.trim()&&["SS","S"].includes(r.tier)).length;$("summary").textContent=results.length?known+"/"+results.length+" визначено · "+top+" S/SS":"—";$("save").disabled=!results.length}
$("analyze").onclick=safe(async()=>{if(!image||!box)throw Error("Спочатку імпортуй кадр та виділи область");status("Порівнюю з каталогом…");results=await api("/api/analyze",{profile:profile(),image:data(),box,rows:+$("rows").value,cols:+$("cols").value,threshold:+$("threshold").value});renderResults();status("Перевір результати перед збереженням.")});
async function add(withImage){const name=$("name").value.trim();if(!name)throw Error("Вкажи ім'я героя");if(withImage&&(!image||!box))throw Error("Виділи один портрет");await api("/api/hero",{profile:profile(),name,tier:$("tier").value,...(withImage?{image:data(),box}:{})});await refresh();status(withImage?"Зразок додано.":"Каталог оновлено.")}
$("add").onclick=safe(()=>add(true));$("tierOnly").onclick=safe(()=>add(false));
$("save").onclick=safe(async()=>{if(!results.length)return;const r=await api("/api/save",{profile:profile(),results,note:$("note").value});$("note").value="";clearResults();await refresh();status("Збережено спробу №"+r.id)});
async function refresh(){const p=profile();$("profileHint").textContent=p==="demo"?"Окремий тестовий каталог із чотирма вигаданими героями.":"Початковий рейтинг спільноти. Для розпізнавання потрібні власні зразки портретів."; $("export").href="/api/export?profile="+p;
catalog=await api("/api/heroes?profile="+p);const c=$("catalog");c.replaceChildren();c.className="catalog-list";$("count").textContent=catalog.length+" героїв";for(const h of catalog){const row=el("div",undefined,"catalog-row"), label=el("div",h.name+" ");label.append(el("span",h.tier,"tier"));const btn=el("button",h.templates+" зр. / ред.");btn.onclick=()=>{$("name").value=h.name;$("tier").value=h.tier};row.append(label,btn);c.append(row)}
const hist=await api("/api/history?profile="+p);const st=$("stats");st.replaceChildren();for(const [num,label] of [[hist.length,"спроб"],[hist.reduce((n,a)=>n+a.results.length,0),"карток"],[hist.reduce((n,a)=>n+a.results.filter(r=>["SS","S"].includes(r.tier)).length,0),"S / SS"]]){const m=el("div",undefined,"metric");m.append(el("strong",num),el("small",label));st.append(m)}
const h=$("history");h.replaceChildren();h.className="history-list";for(const a of hist){const line=el("div",undefined,"history-row");const left=el("div","#"+a.id+" · "+new Date(a.at).toLocaleString("uk"));left.append(el("div",a.results.map(r=>(r.name||"Невідомий")+" "+r.tier).join(" · "),"muted"));if(a.note)left.append(el("div",a.note,"muted"));line.append(left);h.append(line)}if(!hist.length)h.append(el("p","Історія порожня.","muted"))}
safe(demo)();
