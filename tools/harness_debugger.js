(() => {
'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('payload').dataset.json), picker = $('task-picker'), svg = $('canvas'), graph = $('graph');
const NS = 'http://www.w3.org/2000/svg';
const LABEL = {basis:'Establish requirements',candidate:'Prepare candidate',verify:'Independent verification',coverage:'Coverage gate',artifact:'Artifact gate',compare:'Compare / revise',revise:'Compare / revise',negative:'Negative control',publish:'Publish selected delivery',parent:'Parent review',continuation:'Continuation',continue:'Continuation',application:'Application action',other:'Other evidence'};
const arr = x => Array.isArray(x) ? x : [];
const human = x => String(x ?? 'Unknown').replaceAll('_',' ');
const label = x => LABEL[x] || human(x);
const status = n => n.gate_status || n.status || 'unknown';
const negative = n => /^negative/i.test(n.attempt) || n.action === 'negative';
const gap = n => arr(n.missing).length || n.provenance === 'gap';
const selectedReport = n => task.selected_coverage && arr(n.evidence).some(r => r.path===task.selected_coverage);
const WIDTH = 266, PITCH = 420, HEIGHT = 116, ROW = 150;
let task, steps = [], groups = [], expanded = new Set(), selected = null;
let scale = 1, tx = 25, ty = 90, world = {w:1,h:1}, anchors = new Map();
function html(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
function S(tag,atts={},text){const e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(atts))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;return e;}
function groupsFor(nodes){const out=[];for(const n of nodes){const last=out.at(-1);if(!last||last.attempt!==n.attempt||last.negative!==negative(n))out.push({id:'@group:'+out.length,attempt:n.attempt,negative:negative(n),steps:[]});out.at(-1).steps.push(n);}return out;}
function isOpen(g){return expanded.has(g.id)||g.steps.length===1;}
function shortText(parent,x,y,text,cls,w){const t=S('text',{x,y,class:cls},text);parent.append(t);if(t.getComputedTextLength()>w){const full=text;while(text.length>1&&t.getComputedTextLength()>w){text=text.slice(0,-2);t.textContent=text+'…';}t.append(S('title',{},full));}return t;}
function box(b,title,lines,cls,activate,aria){const g=S('g',{class:cls,tabindex:0,role:'button','aria-label':aria||[title,...lines].join(', '),'data-id':b.id});graph.append(g);g.append(S('rect',{x:b.x,y:b.y,width:b.w,height:b.h,rx:8}));g.append(S('title',{},[title,...lines].join('\n')));shortText(g,b.x+12,b.y+22,title,'node-title',b.w-24);lines.forEach((line,i)=>shortText(g,b.x+12,b.y+42+i*17,line,i===0?'node-status':'node-line',b.w-24));g.addEventListener('click',activate);g.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();activate();}});return g;}
function transform(){graph.setAttribute('transform',`translate(${tx} ${ty}) scale(${scale})`);$('zoom-level').textContent=`${Math.round(scale*100)}%`;}
function view(){const r=svg.getBoundingClientRect(),bar=svg.parentElement.querySelector('.toolbar').getBoundingClientRect();return {w:r.width,h:r.height,top:Math.max(0,bar.bottom-r.top+14)};}
function fit(){const v=view();scale=Math.max(.25,Math.min(1,(v.w-36)/world.w,(v.h-v.top-18)/world.h));tx=18;ty=v.top;transform();}
function layout(){const containers=[],nodes=[];anchors=new Map();let maxHeight=180;
  groups.forEach((g,i)=>{const x=20+i*PITCH,y=g.negative?180:20,open=isOpen(g);const c={id:g.id,g,x,y,w:WIDTH,h:open?62:100,open,col:i};containers.push(c);
    if(open){g.steps.forEach((n,j)=>{const b={id:n.id,x:x+6,y:y+84+j*ROW,w:WIDTH-12,h:HEIGHT,n,col:i};nodes.push(b);anchors.set(n.id,b);maxHeight=Math.max(maxHeight,b.y+b.h);});}
    else g.steps.forEach(n=>anchors.set(n.id,c));maxHeight=Math.max(maxHeight,y+c.h);
  });world={w:Math.max(300,groups.length*PITCH-110),h:maxHeight+40};return {containers,nodes};}
// Project only supplied endpoints. Suppressed internal links remain available in the group inspector.
function projected(){const map=new Map();for(const e of arr(task.edges)){const a=anchors.get(e.from),b=anchors.get(e.to);if(!a||!b||a.id===b.id)continue;const key=JSON.stringify([a.id,b.id,e.kind]);if(!map.has(key))map.set(key,{a,b,kind:e.kind,links:[]});map.get(key).links.push(e);}return [...map.values()];}
const KIND={dependency:'Dependency',order:'Observed order',approximate:'Approx. observation',gap:'Missing link'};
function drawEdges(){const pairs=new Map();let lane=0;const bottom=world.h;
  for(const e of projected()){const {a,b}=e, key=[Math.min(a.col,b.col),Math.max(a.col,b.col)].join(':');const index=pairs.get(key)||0;pairs.set(key,index+1);
    const forward=b.col>=a.col, same=a.col===b.col, fromX=forward?a.x+a.w:a.x, toX=same?b.x+b.w:forward?b.x:b.x+b.w;
    const sy=a.y+a.h/2,ey=b.y+b.h/2;let d,lx,ly;
    if(same){const track=Math.max(fromX,toX)+22+index*15;d=`M${fromX} ${sy} H${track} V${ey} H${toX}`;lx=track+5;ly=(sy+ey)/2-5;}
    else if(Math.abs(a.col-b.col)===1){const track=(fromX+toX)/2+(index%5-2)*9;const offset=(index%5-2)*8;d=`M${fromX} ${sy+offset} H${track} V${ey+offset} H${toX}`;lx=(fromX+toX)/2;ly=(sy+ey)/2-12+index*15;}
    else {const y=bottom+24+lane++*25,dir=forward?1:-1;const start=fromX+dir*(25+index*9),end=toX-dir*(25+index*9);d=`M${fromX} ${sy} H${start} V${y} H${end} V${ey} H${toX}`;lx=(start+end)/2;ly=y-5;}
    const desc=e.links.map(l=>`${l.from} → ${l.to}: ${l.label}`).join('\n');const path=S('path',{d,class:'edge '+e.kind,'marker-end':'url(#arrow)','data-kind':e.kind,'data-from':a.id,'data-to':b.id,'data-endpoints':JSON.stringify(e.links.map(l=>[l.from,l.to]))});path.append(S('title',{},desc));graph.append(path);
    const labels=[...new Set(e.links.map(l=>l.label))];let caption=KIND[e.kind]||human(e.kind);if(labels.length===1&&/^(revise|blocked|unknown)$/i.test(labels[0]))caption+=' · '+labels[0];if(e.links.length>1)caption+=' ×'+e.links.length;
    const text=S('text',{x:lx,y:ly,'text-anchor':same?'start':'middle',class:'edge-label'},caption);text.append(S('title',{},desc));graph.append(text);
  }world.h+=lane?24+lane*25:0;
}
function missingLinks(nodes){for(const b of nodes){const missing=arr(b.n.missing).filter(x=>/dependency (?:not recorded|missing)|missing dependency/i.test(x));if(!missing.length)continue;graph.append(S('path',{d:`M${b.x-15} ${b.y-11} H${b.x+8} V${b.y}`,class:'missing-link'}));const t=S('text',{x:b.x+14,y:b.y-10,class:'gap-label'},'missing dependency'+(missing.length>1?' ×'+missing.length:''));t.append(S('title',{},missing.join('\n')));graph.append(t);}}
function paint(doFit=false){const focused=graph.contains(document.activeElement)?document.activeElement.dataset.id:null;graph.replaceChildren();const {containers,nodes}=layout();
  for(const c of containers)if(c.open)graph.append(S('rect',{class:'cluster-back'+(c.g.negative?' negative':''),x:c.x-5,y:c.y-5,width:c.w+10,height:84+(c.g.steps.length-1)*ROW+HEIGHT+15,rx:9}));
  drawEdges();missingLinks(nodes);
  for(const c of containers){const g=c.g, title=(c.open?'▾ ':'▸ ')+human(g.attempt)+(g.negative?' · control':'');const count=g.steps.filter(gap).length, internal=internalEdges(g).length;
    const lines=[`${g.steps.length} step(s) · ${count} with gaps`],hasSelected=g.steps.some(selectedReport);if(!c.open){lines.push(`${internal} internal link(s) · expand`);lines.push([hasSelected?'SELECTED COVERAGE':'',g.steps.some(blocking)?`${g.steps.filter(blocking).length} blocker(s)`:''].filter(Boolean).join(' · '));}const el=box(c,title,lines,'cluster'+(g.negative?' negative':'')+(!c.open&&g.steps.some(n=>n.id===selected)?' current':'')+(hasSelected&&!c.open?' selected-report':''),()=>{if(g.steps.length>1){if(isOpen(g))expanded.delete(g.id);else expanded.add(g.id);}if(g.steps.some(n=>n.id===selected))inspect(steps.find(n=>n.id===selected));else inspectGroup(g);paint();});el.setAttribute('aria-expanded',String(c.open));}
  for(const b of nodes){const n=b.n,marked=selectedReport(n);
    const out=n.outputs==null?'unknown':arr(n.outputs).length+' files',saved=arr(n.evidence).length, deps=arr(task.edges).filter(e=>e.to===n.id&&e.kind==='dependency').length;
    const counts=[...new Set(arr(n.evidence).map(r=>r.coverage).filter(Boolean))];
    const lines=[`${status(n)} · ${n.provenance}${negative(n)?' · control':''}`,`IN · ${n.inputs==null?'unknown':arr(n.inputs).length+' files'}${deps?' · '+deps+' prior step(s)':''}`,`OUT · ${out}${counts.length?' · '+counts.join(', ')+' checks':saved?' · '+saved+' records':''}`, [marked?'SELECTED COVERAGE':'',gap(n)?`${arr(n.missing).length||1} gap(s)`:'',n.duration_ms!=null?`${n.duration_ms} ms`:''].filter(Boolean).join(' · ')];
    const el=box(b,`${n.order}. ${label(n.action)}`,lines,`step ${status(n)}${negative(n)?' negative':''}${n.provenance==='gap'?' gap':''}${n.id===selected?' current':''}${marked?' selected-report':''}`,()=>select(n.id,false));el.setAttribute('aria-pressed',String(n.id===selected));}
  if(!steps.length)graph.append(S('text',{x:20,y:45,class:'empty-label'},'No recorded steps for this task.'));
  if(doFit)fit();else transform();if(focused)Array.from(graph.querySelectorAll('[data-id]')).find(e=>e.dataset.id===focused)?.focus({preventScroll:true});}
function blocking(n){return !negative(n)&&(['fail','unresolved','blocked','error'].includes(status(n))||['blocked','error'].includes(n.status));}
function internalEdges(g){const ids=new Set(g.steps.map(n=>n.id));return arr(task.edges).filter(e=>ids.has(e.from)&&ids.has(e.to));}
function fields(parent,values){const dl=html('dl');for(const [k,v] of Object.entries(values)){const str=v==null?'Unknown':Array.isArray(v)?v.length?v.join(', '):'None':typeof v==='object'?JSON.stringify(v):String(v);dl.append(html('dt',human(k)),html('dd',str));}parent.append(dl);}
function heading(parent,text){parent.append(html('h3',text));}
function note(parent,text,cls='muted'){parent.append(html('p',text,cls));}
function safeHref(href){if(typeof href!=='string'||!href||/^[a-z][a-z0-9+.-]*:|^\/|[\\\\\u0000-\u001f]/i.test(href))return null;try{const url=new URL(href,document.baseURI);return url.protocol==='file:'&&!url.host?url.href:null;}catch{return null;}}
function fileName(ref){const src=arr(task.context?.inputs).find(f=>f.path===ref.path),url=safeHref(src?.href);if(!url)return html('span',ref.path);const a=html('a',ref.path);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;}
function fileList(parent,refs){if(refs==null){note(parent,'Not recorded — actual file references unknown.');return;}if(!refs.length){note(parent,'Explicitly empty');return;}const list=html('ul',undefined,'files');for(const ref of refs){const li=html('li');li.append(fileName(ref));fields(li,{role:ref.role??'Not recorded',bytes:ref.bytes,SHA256:ref.sha256,availability:ref.current_match===true?'Current bytes match recorded hash':ref.current_match===false?'File changed since recorded':'Current match unknown'});list.append(li);}parent.append(list);}
function checkTable(parent,rows,total,name){if(!rows.length){note(parent,`${human(name)}: no retained structured rows`);return;}parent.append(html('h4',`${human(name)} · ${rows.length}${total!=null&&total!==rows.length?' of '+total:''} rows`));
  const cols=[['ID / file',r=>r.requirement_id??r.id??r.path],['Status',r=>r.status],['Observed',r=>r.observed??r.value],['Unit',r=>r.observed_unit??r.unit],['Operator',r=>r.expected?.operator??r.operator],['Limit',r=>r.expected?.limit??r.limit??r.expected?.value],['Bounds / tolerance',r=>[...['lower','upper','min','max','tolerance'].flatMap(k=>(r.expected?.[k]??r[k])!=null?[`${k}: ${r.expected?.[k]??r[k]}`]:[])].join(', ')||null],['Mandatory',r=>r.mandatory],['SHA256',r=>r.sha256]];
  const active=cols.filter(([,get],i)=>i===0||rows.some(r=>get(r)!=null));const table=html('table'),thead=html('thead'),tr=html('tr');for(const [title] of active)tr.append(html('th',title));thead.append(tr);table.append(thead);const tb=html('tbody');for(const row of rows){const line=html('tr');for(const [,get] of active)line.append(html('td',get(row)??'—'));tb.append(line);}table.append(tb);const wrap=html('div',undefined,'table-wrap');wrap.append(table);parent.append(wrap);}
function evidence(parent,n){heading(parent,'Checks & retained evidence');if(!arr(n.evidence).length){note(parent,'No bound evidence records. Gate status alone is not proof of acceptance.');return;}for(const r of n.evidence){const section=html('details');section.open=true;const marked=task.selected_coverage===r.path;section.append(html('summary',`${human(r.kind)} · ${r.status??'unknown'}${r.coverage?' · '+r.coverage+' local checks':''}${marked?' · SELECTED COVERAGE':''}`));const p=html('p');p.append(fileName(r));section.append(p);fields(section,{source:r.source_type,timestamp:r.timestamp,stage:r.stage,candidate_version:r.version,sha256:r.sha256});
    const d=r.details||{};for(const k of ['mandatory','optional'])if(d[k]){section.append(html('h4',human(k)+' checks'));fields(section,d[k]);}for(const k of ['requirements','checks','results','files'])if(Array.isArray(d[k]))checkTable(section,d[k],d[k+'_total'],k);
    const extra=Object.fromEntries(Object.entries(d).filter(([k])=>!['mandatory','optional','requirements','checks','results','files','requirements_total','checks_total','results_total','files_total','note'].includes(k)));if(Object.keys(extra).length)fields(section,extra);if(d.note)note(section,d.note);parent.append(section);}}
function trace(parent,n){
  heading(parent,'Trace');
  const links=arr(task.edges).filter(e=>e.from===n.id||e.to===n.id);
  if(links.length){for(const e of links){const other=steps.find(s=>s.id===(e.from===n.id?e.to:e.from));parent.append(html('p',`${e.from===n.id?'To':'From'} ${other?.order??''} ${label(other?.action)} · ${KIND[e.kind]||e.kind} · ${e.label}`));}}
  else note(parent,'No explicit graph links retained.');
  const refs=arr(n.log_refs),total=n.log_ref_count??n.log_refs_total??refs.length;
  if(!refs.length){note(parent,'No retained trace references.');return;}
  const block=html('details');block.open=refs.length<=10;block.append(html('summary',`${refs.length}${refs.length!==total?' of '+total:''} retained trace reference(s)`));
  for(const r of refs){fields(block,{source:r.source,line:r.line,timestamp:r.timestamp,role:r.role,tool:r.tool,state:r.state,outcome:r.outcome,duration_s:r.duration_s,association:r.association??'Recorded reference'});}parent.append(block);
}
function raw(record){$('raw-record').open=false;$('inspect-json').textContent=record?JSON.stringify(record,null,2):'';$('raw-record').hidden=!record;}
function inspect(n){$('inspect-title').textContent=label(n.action);const b=$('inspect-body');b.replaceChildren();heading(b,'Overview');if(negative(n))note(b,'Negative control — not a production blocker.','notice');if(n.provenance==='historical-mtime')note(b,'Retained file timestamps are observations, not action times or causal dependencies.','notice');
  fields(b,{step:n.id,order:n.order,attempt:n.attempt,actor:n.actor,provenance:n.provenance,status:n.status,gate_status:n.gate_status,reason:n.reason_code??n.reason,source:n.source,sequence:n.seq,[n.provenance==='historical-mtime'?'First observed':'Start / timestamp']:n.start??n.timestamp,[n.provenance==='historical-mtime'?'Last observed':'Finish']:n.finish,duration_ms:n.duration_ms,exit_code:n.exit_code});heading(b,'Inputs');fileList(b,n.inputs);heading(b,'Outputs');fileList(b,n.outputs);
  if(gap(n)){heading(b,'Gaps / unknowns');if(arr(n.missing).length)for(const m of n.missing)note(b,m,'notice');else note(b,'Gap: required observation not retained.','notice');}evidence(b,n);trace(b,n);raw(n);$('inspector').scrollTop=0;}
function inspectGroup(g){$('inspect-title').textContent=human(g.attempt)+(g.negative?' · negative control':'');const b=$('inspect-body');b.replaceChildren();const links=internalEdges(g);fields(b,{steps:g.steps.length,provenance:[...new Set(g.steps.map(n=>n.provenance))],steps_with_gaps:g.steps.filter(gap).length,internal_links:links.length,production_blockers:g.steps.filter(blocking).length});for(const l of links)note(b,`${l.from} → ${l.to} · ${KIND[l.kind]||l.kind} · ${l.label}`);const list=html('div',undefined,'step-list');for(const n of g.steps){const button=html('button',`${n.order}. ${label(n.action)} · ${status(n)}`);button.onclick=()=>select(n.id,true);list.append(button);for(const m of arr(n.missing))note(list,m);}b.append(list);raw({steps:g.steps,internal_links:links});$('inspector').scrollTop=0;}
function navigation(){const i=steps.findIndex(n=>n.id===selected);$('prev').disabled=i<=0;$('next').disabled=!steps.length||i===steps.length-1;$('blocker').disabled=!steps.some(blocking);$('step-position').textContent=steps.length?(i<0?`Choose step · ${steps.length} total`:`Step ${i+1}/${steps.length}`):'No recorded steps';}
function select(id,center){const n=steps.find(s=>s.id===id);if(!n)return;selected=id;const g=groups.find(g=>g.steps.includes(n));if(g)expanded.add(g.id);inspect(n);navigation();paint();if(center){const b=anchors.get(id),v=view();scale=Math.min(1.5,Math.max(.8,scale));tx=v.w/2-(b.x+b.w/2)*scale;ty=(v.h+v.top)/2-(b.y+b.h/2)*scale;transform();}}
function navigate(delta){const i=steps.findIndex(n=>n.id===selected),n=steps[Math.max(0,Math.min(steps.length-1,i+delta))];if(n)select(n.id,true);}
function taskSwitch(){
  task=data.tasks[picker.value];steps=arr(task.steps).slice().sort((a,b)=>a.order-b.order);groups=groupsFor(steps);expanded.clear();selected=null;$('run-badge').textContent=task.run||data.run;
  const report=steps.flatMap(n=>arr(n.evidence)).find(r=>r.path===task.selected_coverage);
  $('outcome').textContent='Selected coverage: '+(task.selected_coverage?(report?.coverage?report.coverage+' local checks':'see evidence'):'not recorded');$('outcome').title=task.selected_coverage||'No selected report recorded';
  $('counts').textContent=`${steps.length} steps · ${steps.filter(gap).length} with gaps · ${arr(task.edges).filter(e=>e.kind==='approximate').length} approximate links`;
  if(steps.length){selected=steps[0].id;inspect(steps[0]);}else{$('inspect-title').textContent='No recorded steps';$('inspect-body').replaceChildren();raw(null);}
  navigation();paint(true);
  // Start at a legible scale, even in long runs. Fit remains available for the full overview.
  if(scale<.75){scale=.75;transform();}
}
$('prev').onclick=()=>navigate(-1);$('next').onclick=()=>navigate(1);$('blocker').onclick=()=>{const n=steps.find(blocking);if(n)select(n.id,true);};
for(const name of Object.keys(data.tasks)){const opt=html('option',name);opt.value=name;picker.append(opt);}picker.addEventListener('change',taskSwitch);
$('expand').onclick=()=>{expanded=new Set(groups.map(g=>g.id));paint(true);};$('collapse').onclick=()=>{expanded.clear();paint(true);};$('fit').onclick=fit;
function zoom(f,x,y){const old=scale;scale=Math.max(.25,Math.min(3,old*f));tx=x-(x-tx)*scale/old;ty=y-(y-ty)*scale/old;transform();}
function zoomCenter(f){const v=view();zoom(f,v.w/2,(v.h+v.top)/2);}
function showInspector(open){$('inspector').hidden=!open;$('workspace').classList.toggle('closed',!open);$('toggle-inspector').setAttribute('aria-expanded',String(open));}
function files(){const list=$('file-list'),query=$('file-filter').value.toLowerCase(),items=arr(task.context?.inputs);list.replaceChildren();let count=0;for(const f of items){if(!f.path.toLowerCase().includes(query))continue;count++;const li=html('li');li.append(fileName(f),html('div',`${f.bytes} bytes`));list.append(li);}$('file-count').textContent=`${count} of ${items.length} available inputs`;}
function context(brief){const instructions=task.context?.instruction;$('context-title').textContent=brief?'Original instructions':'Available source files';$('context-note').textContent=brief?(instructions?.note||`${instructions?.path||'Original brief'} · plain text`):'Available files are not proof of actual access by a step. Local links open the original file in a new tab.';$('instruction-text').hidden=!brief;$('file-context').hidden=brief;if(brief)$('instruction-text').textContent=instructions?.text??'Original brief unavailable.';else{$('file-filter').value='';files();}$('brief-dialog').showModal();}
$('brief').onclick=()=>context(true);$('inputs').onclick=()=>context(false);$('close-context').onclick=()=>$('brief-dialog').close();$('file-filter').oninput=files;
$('toggle-inspector').onclick=()=>showInspector($('inspector').hidden);$('hide-inspector').onclick=()=>showInspector(false);
$('zoom-in').onclick=()=>zoomCenter(1.25);$('zoom-out').onclick=()=>zoomCenter(.8);
svg.addEventListener('wheel',e=>{e.preventDefault();const r=svg.getBoundingClientRect();zoom(e.deltaY<0?1.12:1/1.12,e.clientX-r.left,e.clientY-r.top);},{passive:false});
let drag=null;svg.addEventListener('pointerdown',e=>{if(e.button!==0||e.target.closest('.step,.cluster'))return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,tx,ty};svg.setPointerCapture(e.pointerId);svg.classList.add('dragging');});svg.addEventListener('pointermove',e=>{if(drag?.id!==e.pointerId)return;tx=drag.tx+e.clientX-drag.x;ty=drag.ty+e.clientY-drag.y;transform();});for(const event of ['pointerup','pointercancel','lostpointercapture'])svg.addEventListener(event,()=>{drag=null;svg.classList.remove('dragging');});
if(picker.options.length)taskSwitch();
})();
