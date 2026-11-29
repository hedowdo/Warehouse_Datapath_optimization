const $ = id => document.getElementById(id);
const state = {layouts: [], layout: null, selected: new Set(), focused: null, plan: null, sameOrder: null, benchmark: null, replay: 0, timer: null};

async function request(url, options) {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail || body));
  return body;
}
const post = (url, value) => request(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(value)});
const num = id => Number($(id).value);
const xml = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const key = node => node.join(',');
const filename = (name, kind) => `warehouse-${name}-${new Date().toISOString().slice(0,10)}.${kind}`;

function download(name, content, type) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([content], {type}));
  link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function setView(name) {
  document.body.classList.toggle('compare-mode', name === 'compare');
  document.querySelectorAll('.nav').forEach(button => button.classList.toggle('active', button.dataset.view === name));
  document.querySelectorAll('.view').forEach(view => view.classList.toggle('active', view.id === `${name}-view`));
}

async function selectLayout(id) {
  try {
    state.layout = await request(`/api/layouts/${id}`);
    state.focused = null; state.plan = null; state.sameOrder = null; state.replay = 0; stopReplay();
    $('route-result').hidden = true; $('route-empty').hidden = false; $('download-plan').disabled = true; $('download-route-csv').disabled = true;
    $('map-title').textContent = state.layout.name;
    updateMapCounts();
    $('layout-cards').querySelectorAll('.layout-card').forEach(card => card.classList.toggle('active', card.dataset.id === id));
    renderItems(); renderMap();
  } catch (error) { $('route-error').textContent = error.message; }
}

function renderLayoutCards() {
  $('layout-cards').innerHTML = state.layouts.map(layout => `<button class="layout-card" data-id="${xml(layout.id)}"><strong>${xml(layout.name)}</strong></button>`).join('');
  $('layout-cards').querySelectorAll('button').forEach(button => button.addEventListener('click', () => selectLayout(button.dataset.id)));
  $('benchmark-layouts').innerHTML = state.layouts.map(layout => `<label><input type="checkbox" value="${xml(layout.id)}" checked>${xml(layout.name)}</label>`).join('');
}

function renderItems() {
  if (!state.layout) return;
  const query = $('item-search').value.trim().toLowerCase();
  const items = state.layout.items.filter(item => `${item.id} ${item.name} ${item.shelf_id}`.toLowerCase().includes(query));
  $('item-list').innerHTML = items.map(item => `<label class="item-row" data-id="${xml(item.id)}"><input type="checkbox" ${state.selected.has(item.id)?'checked':''}><b>${xml(item.name)}</b><small>${xml(item.id)} · ${xml(item.shelf_id)}</small></label>`).join('') || '<div class="empty-state">No matching items.</div>';
  $('item-list').querySelectorAll('.item-row').forEach(row => {
    row.addEventListener('mouseenter', () => { state.focused = row.dataset.id; renderMap(); });
    row.addEventListener('mouseleave', () => { state.focused = null; renderMap(); });
    row.querySelector('input').addEventListener('change', event => {
      if (event.target.checked) state.selected.add(row.dataset.id); else state.selected.delete(row.dataset.id);
      invalidatePlan(); $('selected-count').textContent = `${state.selected.size} selected`; renderMap();
    });
  });
  $('selected-count').textContent = `${state.selected.size} selected`;
}

function invalidatePlan(){state.plan=null;state.sameOrder=null;state.replay=0;stopReplay();$('route-result').hidden=true;$('route-empty').hidden=false;$('download-plan').disabled=true;$('download-route-csv').disabled=true;updateMapCounts();}
function updateMapCounts(){if(!state.layout)return;const total=state.layout.width*state.layout.height,open=state.layout.traversable_node_count;$('map-counts').textContent=`${total} grid nodes · ${open} traversable · ${state.layout.shelf_cells.length} shelf cells`;}
function replayPoints(){if(!state.plan)return[];return $('replay-mode').value==='search'?state.plan.legs.flatMap(leg=>leg.trace):state.plan.path;}

function renderMap() {
  if (!state.layout) return;
  const {width,height,depot,shelf_cells,items} = state.layout;
  const unit=27, pad=35, mapWidth=width*unit+pad*2, mapHeight=height*unit+pad*2;
  const cx = p => pad+unit*(p[0]+.5), cy = p => pad+unit*(p[1]+.5);
  const shelfSet=new Set(shelf_cells.map(key));
  const selected=items.filter(item => state.selected.has(item.id) || item.id === state.focused);
  const selectedShelf=new Map(selected.map(item => [key(item.shelf_cell),item]));
  const stopMap=new Map(); selected.forEach(item => {const k=key(item.stop_node);stopMap.set(k,[...(stopMap.get(k)||[]),item]);});
  let elements=`<rect width="${mapWidth}" height="${mapHeight}" fill="#f9fbfc"/>`;
  for(let y=0;y<height;y++) for(let x=0;x<width;x++) {
    const p=[x,y], cellKey=key(p), item=selectedShelf.get(cellKey);
    if(shelfSet.has(cellKey)) elements+=`<rect x="${cx(p)-12}" y="${cy(p)-12}" width="24" height="24" rx="3" fill="${item?'#ef9a48':'#617487'}"><title>${xml(item?`${item.name} · ${item.id} · shelf ${item.shelf_id}`:'Shelf')}</title></rect>`;
    else elements+=`<circle cx="${cx(p)}" cy="${cy(p)}" r="2.1" fill="#b5c6cf"/>`;
  }
  for(const item of selected) elements+=`<line x1="${cx(item.shelf_cell)}" y1="${cy(item.shelf_cell)}" x2="${cx(item.stop_node)}" y2="${cy(item.stop_node)}" stroke="#d4832c" stroke-width="2" stroke-dasharray="3 2"/>`;
  const path=state.plan?.path||[], mode=$('replay-mode').value;
  if(mode==='route' && path.length>1) {
    elements+=`<polyline points="${path.map(p=>`${cx(p)},${cy(p)}`).join(' ')}" fill="none" stroke="#bcd7f5" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"/>`;
    const visible=path.slice(0,state.replay+1);
    if(visible.length>1) elements+=`<polyline points="${visible.map(p=>`${cx(p)},${cy(p)}`).join(' ')}" fill="none" stroke="#2873d0" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>`;
  }
  if(mode==='search' && state.plan){const trace=replayPoints(),visible=trace.slice(0,state.replay+1);for(const p of visible)elements+=`<circle cx="${cx(p)}" cy="${cy(p)}" r="7" fill="#66b8ee" opacity=".45"/>`;if(visible.length){const p=visible.at(-1);elements+=`<circle cx="${cx(p)}" cy="${cy(p)}" r="6" fill="#1765c0" stroke="white" stroke-width="1.5"><title>Latest expanded node</title></circle>`;}}
  for(const [stopKey,stopItems] of stopMap) {
    const p=stopKey.split(',').map(Number), names=stopItems.map(item=>item.name).join(', ');
    elements+=`<circle cx="${cx(p)}" cy="${cy(p)}" r="9" fill="#ffbe62" stroke="#a96318" stroke-width="1.5"><title>Pickup stop (${p.join(', ')}): ${xml(names)}</title></circle><circle cx="${cx(p)}" cy="${cy(p)}" r="2" fill="#743e14"/>`;
  }
  elements+=`<circle cx="${cx(depot)}" cy="${cy(depot)}" r="11" fill="#183f66" stroke="#fff" stroke-width="2"/><text x="${cx(depot)}" y="${cy(depot)+4}" text-anchor="middle" fill="white" font-size="11" font-weight="800">D</text>`;
  if(mode==='route' && path.length>1){const p=path[Math.min(state.replay,path.length-1)];elements+=`<circle cx="${cx(p)}" cy="${cy(p)}" r="7" fill="#1ec69a" stroke="white" stroke-width="2"><title>Cart position</title></circle>`;}
  for(const [stopKey,stopItems] of stopMap){const p=stopKey.split(',').map(Number);elements+=`<text x="${cx(p)+12}" y="${cy(p)-11}" fill="#945a15" font-size="10" font-weight="800">${xml(stopItems.map(item=>item.id).join('/'))}</text>`;}
  const svg=$('warehouse-map');svg.setAttribute('viewBox',`0 0 ${mapWidth} ${mapHeight}`);svg.innerHTML=elements;
}

async function plan() {
  $('route-error').textContent='';
  const button=$('plan-button');button.disabled=true;button.firstChild.textContent='Comparing… ';
  try {
    const order={layout_id:state.layout.id,item_ids:[...state.selected]};
    state.plan=await post('/api/plan',{...order,algorithm:$('algorithm').value,record_trace:true});
    state.sameOrder=await post('/api/compare-order',{...order,repeats:7});
    state.replay=0;stopReplay();renderPlan();updateMapCounts();renderMap();
  } catch(error) {$('route-error').textContent=error.message;}
  finally {button.disabled=false;button.firstChild.textContent='Plan & compare ';}
}

function renderPlan() {
  const result=state.plan, m=result.metrics;
  $('route-empty').hidden=true;$('route-result').hidden=false;$('download-plan').disabled=false;$('download-route-csv').disabled=false;
  $('metrics').innerHTML=[
    [(m.planning_ns/1e6).toFixed(3)+' ms','Selected algorithm search'],
    [String(m.expanded_nodes),'Nodes explored'],
    [String(m.total_steps),'Route steps'],
    [String(result.ordered_stops.length),'Pickup stops'],
  ].map(([value,label])=>`<div class="metric"><b>${value}</b><span>${label}</span></div>`).join('');
  const itemMap=new Map(state.layout.items.map(item=>[item.id,item]));
  $('sequence').innerHTML='<span>Depot</span>'+result.ordered_stops.map((stop,index)=>`<i>→</i><span class="stop">${result.legs[index].item_ids.map(id=>xml(itemMap.get(id).name)).join(', ')} · (${stop.join(', ')})</span>`).join('')+(result.legs.length?'<i>→</i><span>Depot</span>':'');
  $('leg-list').innerHTML=result.legs.map((leg,index)=>`<span class="leg-chip">${index+1}. ${leg.item_ids.length?leg.item_ids.map(id=>xml(itemMap.get(id).name)).join(', '):'Return to depot'} · ${leg.steps} steps</span>`).join('');
  const rows=[...state.sameOrder.summary].sort((a,b)=>a.median_planning_ms-b.median_planning_ms);
  $('same-order-body').innerHTML=rows.map((row,index)=>`<tr class="same-order-row ${row.algorithm===result.algorithm?'active':''}" data-algorithm="${xml(row.algorithm)}"><td class="algorithm">${xml(row.algorithm)}${index===0&&row.total_steps>0?' · fastest':''}</td><td>${row.median_planning_ms.toFixed(3)} ms</td><td>${row.median_expanded_nodes}</td><td>${row.total_steps}</td></tr>`).join('');
  $('same-order-body').querySelectorAll('tr').forEach(row=>row.addEventListener('click',()=>replayAlgorithm(row.dataset.algorithm)));
  $('reference-note').textContent=result.exact_reference?`Nearest-next order: ${m.total_steps} steps. Exact best stop order: ${result.exact_reference.total_steps} steps (up to 8 distinct stops). Stop ordering took ${(m.ordering_ns/1e6).toFixed(3)} ms and is excluded from algorithm search timings. Click a comparison row to replay it.`:'Search timings exclude stop ordering. Click a comparison row to replay it.';
  $('replay-slider').max=Math.max(0,replayPoints().length-1);updateReplay();
}
async function replayAlgorithm(algorithm){if(!state.plan||algorithm===state.plan.algorithm)return;$('route-error').textContent='';try{$('algorithm').value=algorithm;state.plan=await post('/api/plan',{layout_id:state.layout.id,item_ids:[...state.selected],algorithm,record_trace:true});state.replay=0;stopReplay();renderPlan();renderMap();}catch(error){$('route-error').textContent=error.message;}}
function updateReplay(){if(!state.plan)return;const last=Math.max(0,replayPoints().length-1);state.replay=Math.min(state.replay,last);$('replay-slider').max=last;$('replay-slider').value=state.replay;$('replay-label').textContent=`${state.replay} / ${last}`;$('replay-start').disabled=last===0;$('replay-step').disabled=last===0;renderMap();}
function stopReplay(){if(state.timer){clearInterval(state.timer);state.timer=null;}$('replay-start').textContent='▶';}
function toggleReplay(){const last=replayPoints().length-1;if(last<=0)return;if(state.timer){stopReplay();return;}if(state.replay>=last)state.replay=0;$('replay-start').textContent='Ⅱ';state.timer=setInterval(()=>{state.replay++;updateReplay();if(state.replay>=last)stopReplay();},$('replay-mode').value==='search'?45:115);}

async function benchmark() {
  const chosen=[...$('benchmark-layouts').querySelectorAll('input:checked')].map(input=>input.value);
  const sizes=$('order-sizes').value.split(',').map(value=>Number(value.trim()));
  $('benchmark-error').textContent='';
  if(!chosen.length){$('benchmark-error').textContent='Select at least one layout.';return;}
  const button=$('run-benchmark');button.disabled=true;button.firstChild.textContent='Running benchmark… ';
  try{
    state.benchmark=await post('/api/benchmark',{layout_ids:chosen,order_sizes:sizes,seed:num('seed'),repeats:num('repeats'),config:{orders_per_size:num('orders-per-size')}});
    renderBenchmark();
  }catch(error){$('benchmark-error').textContent=error.message;}
  finally{button.disabled=false;button.firstChild.textContent='Run benchmark ';}
}
function renderBenchmark(){
  const result=state.benchmark,rows=result.summary;
  $('benchmark-empty').hidden=true;$('benchmark-results').hidden=false;$('download-csv').disabled=false;$('download-benchmark').disabled=false;
  $('benchmark-summary').innerHTML=`<span class="summary-chip">${result.runs.length} timed runs</span><span class="summary-chip">${result.config.orders_per_size} matched order set${result.config.orders_per_size===1?'':'s'} per size</span><span class="summary-chip">Compare algorithms within each layout and order size</span>`;
  const groups=new Map();for(const row of rows){const groupKey=`${row.layout_id}|${row.order_size}`;if(!groups.has(groupKey))groups.set(groupKey,[]);groups.get(groupKey).push(row);}
  $('benchmark-chart').innerHTML=[...groups].map(([groupKey,groupRows])=>{const [layoutId,size]=groupKey.split('|'),max=Math.max(...groupRows.map(row=>row.median_planning_ms),.001),best=Math.min(...groupRows.map(row=>row.median_planning_ms));return `<div class="chart-card"><h3>${xml(state.layouts.find(l=>l.id===layoutId)?.name||layoutId)} · ${size} items · search time</h3>${groupRows.map(row=>`<div class="chart-row ${row.median_planning_ms===best?'winner':''}"><span>${xml(row.algorithm)}</span><div class="chart-track"><div class="chart-fill" style="width:${Math.max(2,100*row.median_planning_ms/max)}%"></div></div><span>${row.median_planning_ms.toFixed(3)} ms</span></div>`).join('')}</div>`;}).join('');
  $('benchmark-body').innerHTML=rows.map(row=>`<tr><td>${xml(state.layouts.find(l=>l.id===row.layout_id)?.name||row.layout_id)}</td><td>${row.order_size}</td><td class="algorithm">${xml(row.algorithm)}</td><td>${row.median_steps}</td><td>${row.median_expanded_nodes}</td><td>${row.median_planning_ms.toFixed(3)} ms</td></tr>`).join('');
}
function csvRows(rows){const columns=Object.keys(rows[0]||{});const cell=v=>`"${String(Array.isArray(v)?v.join('|'):v).replaceAll('"','""')}"`;return [columns.join(','),...rows.map(row=>columns.map(column=>cell(row[column])).join(','))].join('\r\n');}
function routeCsv(){return csvRows(state.sameOrder.summary);}

async function init(){
  try{state.layouts=await request('/api/layouts');renderLayoutCards();await selectLayout(state.layouts[0].id);}catch(error){$('route-error').textContent=error.message;}
  document.querySelectorAll('.nav').forEach(button=>button.addEventListener('click',()=>setView(button.dataset.view)));
  $('item-search').addEventListener('input',renderItems);
  $('sample-order').addEventListener('click',()=>{state.selected=new Set(['I01','I08','I13','I23']);invalidatePlan();renderItems();renderMap();});
  $('clear-order').addEventListener('click',()=>{state.selected.clear();invalidatePlan();renderItems();renderMap();});
  $('plan-button').addEventListener('click',plan);
  $('algorithm').addEventListener('change',event=>replayAlgorithm(event.target.value));
  $('reset-view').addEventListener('click',()=>{state.replay=0;stopReplay();updateReplay();renderMap();});
  $('replay-start').addEventListener('click',toggleReplay);
  $('replay-step').addEventListener('click',()=>{if(state.plan){stopReplay();state.replay=Math.min(replayPoints().length-1,state.replay+1);updateReplay();}});
  $('replay-mode').addEventListener('change',()=>{stopReplay();state.replay=0;updateReplay();});
  $('replay-slider').addEventListener('input',event=>{stopReplay();state.replay=Number(event.target.value);updateReplay();});
  $('download-plan').addEventListener('click',()=>download(filename('order','json'),JSON.stringify({plan:state.plan,comparison:state.sameOrder},null,2),'application/json'));
  $('download-route-csv').addEventListener('click',()=>download(filename('order','csv'),routeCsv(),'text/csv'));
  $('run-benchmark').addEventListener('click',benchmark);
  $('download-benchmark').addEventListener('click',()=>download(filename('comparison','json'),JSON.stringify(state.benchmark,null,2),'application/json'));
  $('download-csv').addEventListener('click',()=>download(filename('comparison','csv'),csvRows(state.benchmark.runs),'text/csv'));
}
init();
