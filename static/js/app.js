let current = null;
const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const money = n => new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2}).format(Number(n||0));
$("brief").addEventListener("input",()=> $("charCount").textContent = `${$("brief").value.length} characters`);
$("sampleSelect").addEventListener("change",e=>{if(e.target.value){$("brief").value=e.target.value;$("charCount").textContent=`${e.target.value.length} characters`;}});
function list(id, values){$(id).innerHTML=(values||[]).map(x=>`<li>${esc(x)}</li>`).join("")||"<li>To be confirmed</li>";}
$("analyzeBtn").addEventListener("click", async()=>{
 const brief=$("brief").value.trim(); if(brief.length<15){showError("Please enter a client brief with at least 15 characters.");return;}
 $("analyzeBtn").disabled=true;$("analyzeSpinner").classList.remove("d-none");$("analyzeBtn").querySelector(".btn-label").textContent="Analyzing...";hideError();
 try{const res=await fetch("/api/analyze",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({brief})});const data=await res.json();if(!res.ok)throw new Error(data.error||"Analysis failed");current=data;render();}
 catch(e){showError(e.message);}finally{$("analyzeBtn").disabled=false;$("analyzeSpinner").classList.add("d-none");$("analyzeBtn").querySelector(".btn-label").textContent="Analyze requirement";}
});
function showError(msg){$("errorBox").textContent=msg;$("errorBox").classList.remove("d-none");}
function hideError(){$("errorBox").classList.add("d-none");}
function render(){
 $("emptyState").classList.add("d-none");$("result").classList.remove("d-none");
 $("modeBadge").textContent=current.source_mode==="Gemini AI"?"GEMINI AI":"LOCAL FALLBACK";
 $("projectTitle").textContent=current.project_title||"Project proposal";$("projectMeta").textContent=`${current.project_type||"Other"} · ${current.language_detected||"Language not detected"}`;
 $("summary").textContent=current.client_summary||"";
 list("questions",current.clarification_questions);list("deliverables",current.deliverables);
 const facts=$("commercialFacts");
 if(current.budget_amount!==null && current.budget_amount!==undefined){
   facts.classList.remove("d-none");
   $("clientBudget").textContent=money(current.budget_amount);
   $("clientDeadline").textContent=current.deadline_text||"Not specified";
   updateBudgetComparison();
 } else if(current.deadline_text){facts.classList.remove("d-none");$("clientBudget").textContent="Not specified";$("clientDeadline").textContent=current.deadline_text;updateBudgetComparison();}
 else {facts.classList.add("d-none");}
 list("features",current.features);list("outOfScope",current.out_of_scope);list("assumptions",current.assumptions);
 $("milestones").innerHTML=(current.milestones||[]).map(m=>`<div class="milestone"><span class="milestone-dot"></span><div><strong>${esc(m.name)} · ${esc(m.duration)}</strong><p>${esc(m.description)}</p></div></div>`).join("");
 $("timeline").textContent=current.timeline||"To be confirmed";$("whatsapp").textContent=current.whatsapp_summary||"";
 $("taxNote").textContent=current.quote.tax_note||"Taxes excluded.";
 renderQuote();
}
function renderQuote(){
 $("quoteRows").innerHTML=(current.quote.lines||[]).map((l,i)=>`<tr><td>${esc(l.service)}<div class="muted">${esc(l.service_id)}</div></td><td><input class="form-control qty-input" type="number" min="0" max="10000" step="1" value="${l.quantity}" data-index="${i}"></td><td>${money(l.rate)}</td><td class="amount">${money(l.amount)}</td><td><button class="remove-line" data-remove="${i}" title="Remove">×</button></td></tr>`).join("")||'<tr><td colspan="5" class="muted">No rate-card items selected.</td></tr>';
 $("quoteTotal").textContent=money(current.quote.total); updateBudgetComparison();
 document.querySelectorAll(".qty-input").forEach(input=>input.addEventListener("change",async e=>{const idx=Number(e.target.dataset.index);current.line_items[idx].quantity=Number(e.target.value);await reprice();}));
 document.querySelectorAll("[data-remove]").forEach(btn=>btn.addEventListener("click",async e=>{current.line_items.splice(Number(e.target.dataset.remove),1);await reprice();}));
}
async function reprice(){
 const res=await fetch("/api/reprice",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({line_items:current.line_items})});
 const data=await res.json();if(!res.ok){showError(data.error);return;}current.quote=data;hideError();renderQuote();
}
$("copyBtn").addEventListener("click",async()=>{try{await navigator.clipboard.writeText($("whatsapp").textContent);$("copyBtn").textContent="Copied!";setTimeout(()=>$("copyBtn").textContent="Copy summary",1600);}catch(e){showError("Clipboard access unavailable. Select and copy the summary manually.");}});
$("pdfBtn").addEventListener("click",async()=>{
 const res=await fetch("/api/proposal",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(current)});
 if(!res.ok){const d=await res.json();showError(d.error||"PDF generation failed");return;}
 const blob=await res.blob(),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="proposal.pdf";a.click();URL.revokeObjectURL(url);
});

// Persistent local proposal history (SQLite on the Flask server).
async function refreshHistory(){
 try{const r=await fetch('/api/proposals');const items=await r.json();$('historySelect').innerHTML='<option value="">Choose a saved proposal</option>'+items.map(x=>`<option value="${esc(x.id)}">${esc(x.title)} · ${new Date(x.created_at).toLocaleString()}</option>`).join('');}catch(e){/* history remains optional if storage is unavailable */}
}
$('saveBtn').addEventListener('click',async()=>{
 if(!current)return;
 try{const r=await fetch('/api/proposals/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(current)});const d=await r.json();if(!r.ok)throw new Error(d.error||'Could not save proposal');$('saveBtn').textContent='Saved!';await refreshHistory();setTimeout(()=>$('saveBtn').textContent='Save current proposal',1500);}catch(e){showError(e.message);}
});
$('loadHistoryBtn').addEventListener('click',async()=>{
 const id=$('historySelect').value;if(!id){showError('Choose a saved proposal first.');return;}
 try{const r=await fetch(`/api/proposals/${encodeURIComponent(id)}`);const d=await r.json();if(!r.ok)throw new Error(d.error||'Could not load proposal');current=d;render();hideError();}catch(e){showError(e.message);}
});
const originalRender=render;
render=function(){originalRender();$('saveBtn').disabled=false;$('aiStatus').textContent=current.ai_status||'';};
refreshHistory();

function updateBudgetComparison(){
 if(!current)return;
 const budget=Number(current.budget_amount);
 $("budgetQuote").textContent=money(current.quote?.total||0);
 if(Number.isFinite(budget) && current.budget_amount!==null && current.budget_amount!==undefined){
   const diff=budget-Number(current.quote?.total||0);
   $("budgetBalance").textContent=money(Math.abs(diff))+(diff>=0?" under budget":" over budget");
 }else{$("budgetBalance").textContent="Budget not provided";}
}
