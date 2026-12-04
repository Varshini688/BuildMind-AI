(function(){
 const form=document.getElementById('plannerForm'); if(!form)return;
 const results=document.getElementById('results'), output=document.getElementById('planOutput'), toast=document.getElementById('plannerToast');
 const saveBtn=document.getElementById('saveProjectBtn'), pdfBtn=document.getElementById('downloadReportBtn'), generateBtn=document.getElementById('generateBtn');
 let currentPlan=null,currentPayload=null,savedId=form.dataset.projectId||null;
 function notify(msg){toast.textContent=msg;toast.classList.remove('hidden');setTimeout(()=>toast.classList.add('hidden'),3500)}
 function money(v){return '₹ '+Number(v||0).toLocaleString('en-IN',{maximumFractionDigits:0})}
 function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
 function card(title,body,wide=false){return `<article class="result-card ${wide?'wide':''}"><h3>${title}</h3>${body}</article>`}
 function render(plan,payload){
  const mats=Object.entries(plan.materials||{}).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join('');
  const budgets=Object.entries(plan.budget||{}).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${money(v)}</td></tr>`).join('');
  const phases=(plan.timeline||[]).map((x,i)=>`<tr><td>${i+1}. ${esc(x.name)}</td><td>${esc(x.duration_days)} days</td></tr>`).join('');
  const list=(arr)=>`<ul>${(arr||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`;
  output.innerHTML=card('Project overview',`<p>${esc(plan.summary)}</p><p><b>Project:</b> ${esc(payload.project_name)} &nbsp; <b>Location:</b> ${esc(payload.location)}</p><p><b>Built-up area:</b> ${esc(payload.built_area)} sq ft &nbsp; <b>Floors:</b> ${esc(payload.floors)}</p>`,true)+card('Illustrative material allowances',`<table>${mats}</table><p>Quantities are broad early-stage indicators only.</p>`)+card('Preliminary budget allocation',`<table>${budgets}<tr><td class="total-line">Total project budget</td><td class="total-line">${money(plan.total_budget||payload.budget)}</td></tr></table>`)+card('Indicative construction timeline',`<table>${phases}</table>`)+card('Labour & coordination',`<p>${esc(plan.labour||'Coordinate skilled trades and general workers with the appointed site team.')}</p>`)+card('Risk watchlist',list(plan.risks),true)+card('Planning recommendations',list(plan.recommendations),true)+card('Assumptions & limitations',list(plan.assumptions),true);
  document.getElementById('modePill').textContent=plan.mode||'PRELIMINARY PLAN';
  results.classList.remove('hidden');pdfBtn.disabled=!savedId;
 }
 function formPayload(){const data=new FormData(form);const obj={};for(const [k,v] of data.entries()){if(k==='options'){obj.options=obj.options||[];obj.options.push(v)}else if(k!=='_csrf')obj[k]=v}return obj}
 const saved=document.getElementById('savedPlanData'); if(saved){try{const d=JSON.parse(saved.textContent);currentPlan=d.plan;currentPayload=d.payload;savedId=d.id;render(currentPlan,currentPayload);pdfBtn.disabled=false;}catch(e){}}
 form.addEventListener('submit',async e=>{e.preventDefault();if(!form.reportValidity())return;const dates=form.elements.start_date.value, end=form.elements.end_date.value;if(end<dates){notify('Completion date must be after the start date.');return}generateBtn.disabled=true;generateBtn.innerHTML='Preparing your plan… <span class="spinner">◌</span>';
  try{const res=await fetch('/generate-plan',{method:'POST',body:new FormData(form),headers:{'X-CSRF-Token':window.BUILDMIND_CSRF}});const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.error||'Unable to generate plan.');currentPlan=data.plan;currentPayload=data.payload;savedId=null;pdfBtn.disabled=true;render(currentPlan,currentPayload);results.scrollIntoView({behavior:'smooth',block:'start'});notify(data.mode==='Demo estimate'?'Demo planning estimate generated.':'AI planning outline generated.');}catch(err){notify(err.message)}finally{generateBtn.disabled=false;generateBtn.innerHTML='Generate construction plan <span>✦</span>'}
 });
 saveBtn.addEventListener('click',async()=>{if(!currentPlan){notify('Generate a plan first.');return}saveBtn.disabled=true;const body=new URLSearchParams({_csrf:window.BUILDMIND_CSRF,payload:JSON.stringify(currentPayload),plan:JSON.stringify(currentPlan)});if(savedId)body.set('project_id',savedId);try{const r=await fetch('/save-project',{method:'POST',body,headers:{'X-CSRF-Token':window.BUILDMIND_CSRF}});const d=await r.json();if(!r.ok||!d.ok)throw new Error(d.error||'Could not save project.');savedId=d.id;pdfBtn.disabled=false;notify(d.message); }catch(e){notify(e.message)}finally{saveBtn.disabled=false}});
 pdfBtn.addEventListener('click',()=>{if(savedId)window.location.href=`/project/${savedId}/report`;else notify('Save this project before downloading its report.')});
})();

