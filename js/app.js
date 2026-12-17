async function checkServer(){const el=document.getElementById("server-status");if(!el)return;try{const r=await fetch("https://git-forge.areturns13.workers.dev/health");const d=await r.json();el.textContent="Server: "+(d.ok?"live":"down")+" — "+d.service}catch(e){el.textContent="Server: checking…"}}
document.addEventListener("DOMContentLoaded",checkServer);
