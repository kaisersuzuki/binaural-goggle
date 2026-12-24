#pragma once
static const char PAGE[] = R"HTML(<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Goggles</title><style>
:root{color-scheme:dark;--bg:#14110f;--card:#1f1a17;--line:#3a312b;--ink:#efe6dc;--dim:#a89a8c;--hot:#e8a04c}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 system-ui,sans-serif}
main{max-width:560px;margin:0 auto;padding:16px}h1{font-size:1.3rem;margin:0}h2{font-size:1rem;margin:0 0 10px}
section,details{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin:12px 0}
summary{cursor:pointer;font-weight:600}button,select,input[type=text],input[type=password],input[type=number]{font:inherit;
color:var(--ink);background:#2a231e;border:1px solid var(--line);border-radius:9px;padding:10px 12px;min-height:44px}
button.go{background:var(--hot);color:#1b1206;font-weight:700;flex:2}.row{display:flex;gap:10px;flex-wrap:wrap}.row>*{flex:1}
label{display:grid;grid-template-columns:7.5em 1fr 4.2em;gap:10px;align-items:center;min-height:44px}
label output{text-align:right;color:var(--dim);font-variant-numeric:tabular-nums}input[type=range]{width:100%;accent-color:var(--hot)}
input[type=color]{width:100%;height:36px;background:none;border:0}#warn{color:#ffb39a;margin:8px 0 0}#sub,small{color:var(--dim)}
#list{display:grid;grid-template-columns:1fr 1fr;gap:8px}#list button{text-align:left}#list .on{border-color:var(--hot)}
:focus-visible{outline:2px solid var(--hot);outline-offset:2px}#msg{position:sticky;bottom:0;background:var(--bg);color:var(--hot);padding:4px 0;min-height:1.4em}label,.row{margin:4px 0}</style></head><body><main>
<h1 id="name">Goggles</h1><div id="sub">connecting</div><div id="warn" role="status"></div>
<section><div class="row"><button class="go" id="go">Start</button><button id="stop">Stop</button></div>
<label>Volume<input type="range" id="volume" max="100"><output></output></label>
<label>Brightness<input type="range" id="bright" max="100"><output></output></label></section>
<section><h2>Sessions</h2><div id="list"></div></section>
<details id="tune" open><summary>Adjust</summary><div id="sl"></div>
<label>Light<select data-k="wave"><option value="0">Pulse</option><option value="1">Sine</option><option value="2">Steady</option></select></label>
<label>Noise type<select data-k="noiseType"><option value="0">Pink</option><option value="1">Brown</option><option value="2">Ocean</option></select></label>
<label>Left eye<input type="color" data-k="left"></label><label>Right eye<input type="color" data-k="right"></label></details>
<details><summary>Save as a session</summary><p><small>Keeps the settings above. The rhythm glides from the first to the middle to the last value.</small></p>
<div class="row"><input type="text" id="sname" maxlength="23" placeholder="Name" aria-label="Name"></div>
<label>Length, min<input type="number" id="minutes" min="0" max="120"><small>0 = endless</small></label>
<label>Start, Hz<input type="number" id="f0" min="0.5" max="40" step="0.1"></label>
<label>End, Hz<input type="number" id="f2" min="0.5" max="40" step="0.1"></label>
<div class="row"><button id="save">Save</button><button id="del">Delete this one</button></div></details>
<details><summary>Box settings</summary>
<label>Light limit<input type="number" id="eyeWatts" min="0.05" max="1" step="0.05"><small>W per eye</small></label>
<label>Strong charger<select id="trust"><option value="0">No</option><option value="1">Yes, 2 A+</option></select></label>
<div class="row"><button id="setsave">Save settings</button></div>
<p><small>Home WiFi. Leave the name empty to use the box's own network.</small></p>
<div class="row"><input type="text" id="ssid" placeholder="Network name" aria-label="Network name"><input type="password" id="pass" placeholder="Password" aria-label="Password"></div>
<div class="row"><button id="wifi">Save and restart</button></div>
<p><small>Voltage check: measure pad TP4 with a multimeter.</small></p>
<div class="row"><input type="number" id="volts" step="0.001" placeholder="Volts" aria-label="Volts"><button id="cal">Calibrate</button></div>
<p><small>New firmware (login: goggle, box password)</small></p>
<div class="row"><input type="file" id="fw" accept=".bin" aria-label="Firmware file"><input type="password" id="fwpass" placeholder="Box password" aria-label="Box password"><button id="up">Update</button></div>
<p><small id="info"></small></p></details><div id="msg" role="status"></div></main><script>
const $=i=>document.getElementById(i),S=[["freq","Rhythm",.5,40,.1,"Hz"],["duty","Light on-time",10,90,1,"%"],["soft","Soft edges",0,100,1,"%"],
["phase","Right eye shift",0,360,5,"°"],["jitter","Irregular",0,100,1,"%"],["carrier","Tone",60,800,1,"Hz"],["binaural","Binaural",0,100,1,"%"],
["monaural","Monaural",0,100,1,"%"],["iso","Tone pulses",0,100,1,"%"],["noise","Noise",0,100,1,"%"]];
for(const[k,n,a,b,s,u]of S){const l=document.createElement("label");l.append(n);const i=document.createElement("input");
Object.assign(i,{type:"range",min:a,max:b,step:s});i.dataset.k=k;i.dataset.u=u;l.append(i,document.createElement("output"));$("sl").append(l)}
let held=0,cur="",timer={},listed="";const say=t=>{$("msg").textContent=t;clearTimeout(timer.m);timer.m=setTimeout(()=>$("msg").textContent="",5000)};
async function post(u,o,quiet){try{const r=await fetch(u,{method:"POST",headers:{"X-Goggle":"1"},body:new URLSearchParams(o)});
const t=await r.text();if(!r.ok||!quiet)say(t);return r.ok}catch(e){say("no answer from the box")}}
const cmd=(a,v)=>post("/api/cmd",{a,v:v??""},1);
const lazy=(k,f)=>{held=Date.now();clearTimeout(timer[k]);timer[k]=setTimeout(f,80)};
const show=i=>{const o=i.parentNode.querySelector("output");if(o)o.textContent=(+i.value)+(i.dataset.u?" "+i.dataset.u:"")};
for(const k of["volume","bright"])$(k).oninput=e=>{show(e.target);lazy(k,()=>cmd(k,e.target.value))};
document.querySelectorAll("[data-k]").forEach(i=>i.oninput=()=>{show(i);lazy(i.dataset.k,()=>
post("/api/cmd",{a:"live",[i.dataset.k]:i.type=="color"?i.value.slice(1):i.value},1))});
$("go").onclick=()=>cmd("toggle").then(poll);$("stop").onclick=()=>cmd("stop").then(poll);
const E=new Set();for(const k of["minutes","f0","f2"])$(k).oninput=()=>E.add(k);
$("save").onclick=async()=>{const o={name:$("sname").value};for(const k of E)o[k]=$(k).value;if(await post("/api/save",o)){E.clear();list()}};
$("del").onclick=async()=>{if(await post("/api/delete",{name:cur}))list()};
$("setsave").onclick=()=>post("/api/settings",{eyeWatts:$("eyeWatts").value,trust:$("trust").value});
$("wifi").onclick=()=>post("/api/settings",{ssid:$("ssid").value,pass:$("pass").value});
$("cal").onclick=()=>post("/api/settings",{volts:$("volts").value});
$("up").onclick=async()=>{const f=$("fw").files[0];if(!f)return say("choose a file");if(!$("fwpass").value)return say("type the box password");say("updating, keep the power on");const d=new FormData();d.append("f",f);
try{const p=$("fwpass").value;const r=await fetch("/update",{method:"POST",headers:{"X-Goggle":"1",Authorization:"Basic "+btoa("goggle:"+p)},body:d});say(await r.text())}catch(e){say("update connection lost")}};
async function list(){const l=await(await fetch("/api/presets")).json();$("list").replaceChildren(...l.map((p,i)=>{const b=document.createElement("button");
b.textContent=p.name+(p.minutes?" · "+p.minutes+" min":"");b.dataset.n=p.name;b.onclick=()=>{held=0;cmd("load",i).then(poll)};return b}));mark()}
const mark=()=>document.querySelectorAll("#list button").forEach(b=>b.classList.toggle("on",b.dataset.n==cur));
async function poll(){try{const s=await(await fetch("/api/status")).json(),t=n=>Math.floor(n/60)+":"+String(n%60).padStart(2,"0");
$("name").textContent=s.name;$("sub").textContent=s.state+(s.state=="idle"?"":" · "+t(s.elapsed)+(s.minutes?" of "+s.minutes+":00":"")+" · "+s.now.toFixed(1)+" Hz");
$("warn").textContent=s.lightOk?"":s.light;$("go").textContent=s.state=="running"?"Pause":s.state=="paused"?"Resume":"Start";
$("info").textContent="Supply "+s.rail.toFixed(2)+" V, "+s.source+". Light "+s.wl+" / "+s.wr+" W"+(s.limiting?" (limited)":"")+". Plug "+s.plug+" mV.";
if(Date.now()-held>1500){for(const k of["volume","bright"]){$(k).value=s[k];show($(k))}
document.querySelectorAll("[data-k]").forEach(i=>{const v=s.p[i.dataset.k];i.value=i.type=="color"?"#"+v:v;show(i)})}
if(cur!=s.name)E.clear();for(const k of["minutes","f0","f2"])if(!E.has(k))$(k).value=s[k];
if(cur!=s.name){cur=s.name;mark();$("sname").value=s.name;$("eyeWatts").value=s.eyeWatts;$("trust").value=s.trust?1:0}
}catch(e){$("sub").textContent="no connection to the box"}}
list();poll();setInterval(poll,1000);</script></body></html>)HTML";
