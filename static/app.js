"use strict";
const $=id=>document.getElementById(id);
const create=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=String(text);return e};
let config, current, result;
function notice(message,error=false){$("notice").textContent=message;$("notice").className="notice"+(error?" error":"");}
function clone(x){return JSON.parse(JSON.stringify(x));}
function fmt(x){return x===null?"—":typeof x==="number"?Number(x.toFixed(5)).toLocaleString("en-US",{maximumFractionDigits:5}):typeof x==="object"?JSON.stringify(x):String(x);}
function invalidate(){if(result){result=null;$("download").disabled=true;$("status").textContent="Previous run";$("status").className="status warn";}}
function writeInput(){invalidate(); $("input").value=JSON.stringify(current,null,2);$("inputCount").textContent=$("input").value.length.toLocaleString()+" characters"; }
function renderControls(){
 $("controls").replaceChildren();
 for(const c of config.controls){
 const wrap=create("div","control"), label=create("label","",c.label);label.htmlFor="ctrl_"+c.key;wrap.append(label);
 let field=create(c.options?"select":"input");field.id=label.htmlFor;
 if(c.options){for(const val of c.options){let o=create("option","",val);o.value=val;field.append(o);}}
 else{field.type="number";field.min=c.min;field.max=c.max;field.step=c.step||1;}
 field.value=current[c.key]??"";
 field.addEventListener("change",()=>{const v=c.options?field.value:Number(field.value);if(!c.options&&(!field.value||!field.checkValidity()||!Number.isFinite(v))){notice("Invalid "+c.label,true);return;}current[c.key]=v;writeInput();});
 wrap.append(field);$("controls").append(wrap);
 }
}
function setCase(data){if(!data||typeof data!=="object"||Array.isArray(data))throw new Error("Expected an input JSON object.");current=clone(data);renderControls();writeInput();}
async function jsonFetch(url,opts){const r=await fetch(url,opts);const d=await r.json();if(!r.ok)throw new Error(d.error||"Request failed");return d;}
function download(value,name){const blob=new Blob([JSON.stringify(value,null,2)],{type:"application/json"});const u=URL.createObjectURL(blob);const a=create("a");a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);}
function renderResult(data){
 result=data;$("summary").textContent=data.summary;$("status").textContent=data.status;$("status").className="status "+(["Verified","Validated","Decision ready"].includes(data.status)?"good":"warn");
 $("metrics").replaceChildren();for(const [k,v] of Object.entries(data.metrics)){const e=create("div","metric");e.append(create("span","",k),create("strong","",fmt(v)));$("metrics").append(e);}
 $("chartTitle").textContent=data.chart.title;$("chart").replaceChildren();const max=Math.max(1e-12,...data.chart.values.map(v=>Math.abs(v)));
 data.chart.labels.forEach((l,i)=>{const v=data.chart.values[i],row=create("div","chart-row"),track=create("div","track"),bar=create("div","bar"+(v<0?" negative":""));bar.style.width=Math.min(100,Math.abs(v)/max*100)+"%";track.append(bar);row.append(create("span","",l),track,create("span","number",fmt(v)));$("chart").append(row);});
 $("tables").replaceChildren();for(const [name,rows] of Object.entries(data.tables)){let p=create("section","panel");p.append(create("h3","",name));let wrap=create("div","table-scroll");if(rows.length){const cols=[...new Set(rows.flatMap(row=>Object.keys(row)))];const table=create("table"),head=create("thead"),tr=create("tr");cols.forEach(c=>tr.append(create("th","",c)));head.append(tr);table.append(head);const body=create("tbody");for(const row of rows.slice(0,200)){const tr=create("tr");cols.forEach(c=>tr.append(create("td","",fmt(row[c]??null))));body.append(tr);}table.append(body);wrap.append(table);if(rows.length>200)p.append(create("p","","Showing 200 rows; export for full data."));}else wrap.append(create("p","","No rows."));p.append(wrap);$("tables").append(p);}
 $("traceList").replaceChildren();for(const step of data.trace){let li=create("li");li.append(create("strong","",step.tool.replaceAll("_"," ")),create("p","",step.reason));$("traceList").append(li);}
 $("limits").replaceChildren();data.limitations.forEach(s=>$("limits").append(create("li","",s)));
 $("download").disabled=false;
}
async function execute(){try{
 const parsed=JSON.parse($("input").value);setCase(parsed);
 $("run").disabled=true;notice("Running the bounded agent workflow…");
 const data=await jsonFetch("/api/run",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(current)});
 renderResult(data);notice("Experiment finished. The evidence and execution log are ready.");
 }catch(e){notice(e.message,true);}finally{$("run").disabled=false;}
}
async function init(){try{
 config=await jsonFetch("/config.json");document.title=config.title;$("brand").textContent=config.title;$("title").textContent=config.heading;$("category").textContent=config.category;$("subtitle").textContent=config.subtitle;$("instructions").textContent=config.instructions;$("run").textContent=config.action;document.documentElement.style.setProperty("--accent",config.accent);document.documentElement.style.setProperty("--side",config.side);document.documentElement.style.setProperty("--accent2",config.tint);$("brand").parentElement.previousElementSibling.textContent=config.mark;
 setCase(await jsonFetch("/api/demo"));notice("Demonstration loaded. Adjust the settings or upload a compatible JSON input.");
 $("reset").addEventListener("click",async()=>{try{setCase(await jsonFetch("/api/demo"));notice("Demo configuration restored. Run to refresh results.");}catch(e){notice(e.message,true);}});
 $("apply").addEventListener("click",()=>{try{setCase(JSON.parse($("input").value));notice("JSON configuration applied.");}catch(e){notice(e.message,true);}});
 $("upload").addEventListener("change",async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>4*1024*1024)throw new Error("Input exceeds 4 MiB.");setCase(JSON.parse(await f.text()));notice("Input loaded. Run to validate and analyze.");}catch(e){notice(e.message,true);}finally{e.target.value="";}});
 $("input").addEventListener("input",invalidate);$("run").addEventListener("click",execute);$("download").addEventListener("click",()=>result&&download(result,config.slug+"-result.json"));$("downloadInput").addEventListener("click",()=>{try{download(JSON.parse($("input").value),config.slug+"-input.json");}catch(e){notice(e.message,true);}});
 await execute();
 }catch(e){notice(e.message,true);}}
init();
