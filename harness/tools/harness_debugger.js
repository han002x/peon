(() => {
'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('payload').dataset.json), picker = $('task-picker'), svg = $('canvas'), graph = $('graph');
const NS = 'http://www.w3.org/2000/svg';
const LABEL = {basis:'Establish requirements',candidate:'Prepare candidate',verify:'Independent verification',coverage:'Coverage gate',artifact:'Artifact gate',compare:'Compare / revise',revise:'Compare / revise',negative:'Negative control',publish:'Publish selected delivery',parent:'Parent review',continuation:'Continuation',continue:'Continuation',application:'Application action',other:'Other evidence'};
const ACTION_HELP = {
  basis:'Establish the requirements, limits and assumptions against which the work should be checked.',
  candidate:'Prepare a proposed solution (a candidate), not necessarily an accepted or final answer.',
  verify:'Independently check whether the proposed solution meets the requirements.',
  coverage:'Check which requirements have supporting results and which are failed, unresolved or missing.',
  artifact:'Check the deliverable files themselves: required files, format or other file checks.',
  compare:'Compare results or versions and decide what needs changing; this does not by itself demonstrate improvement.',
  negative:'Deliberately test a bad case to see whether the checks catch it. An expected failure is not a production blocker.',
  publish:'Deliver the selected version or files; publishing is not proof that every check passed.',
  parent:'A supervising agent reviews the work and evidence; this is not necessarily independent verification.',
  continuation:'Continue work after an earlier stage or decision; the label alone does not establish approval.',
  application:'Apply or carry out a task-specific action.',
  other:'Other retained evidence that does not fit a more specific action.'
};
const ATTEMPT_HELP = {
  basis:'Requirements and setup, before a proposed solution is assessed.',
  initial:'First attempt at the solution.',
  revision:'A later revision or rework of a solution; the number identifies the attempt, not its quality.',
  negative:'A deliberate negative control, separate from the production attempt.',
  publish:'Publication or delivery stage.',
  parent:'Review by the supervising agent.',
  continuation:'Further work after an earlier stage or decision.',
  application:'Task-specific application work.',
  unlinked:'Retained information with no established association to a particular step.',
  other:'Other stage or attempt.'
};
const STATUS_HELP = {
  running:'A start was recorded; no finish is retained.', exited:'The action exited; this is not necessarily a successful check.',
  interrupted:'The action was interrupted before normal completion.', error:'An execution error was reported.',
  blocked:'Work was prevented from proceeding.', unknown:'The result was not established by retained information.',
  recorded:'An observation exists; it does not necessarily establish a result.',
  pass:'The local check reports success, not a benchmark grade.', fail:'The local check reports a failure.',
  unresolved:'The check could not reach a definite answer.', unreadable:'The saved evidence could not be read or interpreted.'
};
const SOURCE_HELP = {
  recorded:'Explicit lifecycle information from the structured action journal.',
  'historical-mtime':'Retained file modification times are observations, not action times or causal dependencies.',
  gap:'An association or observation is missing; it must not be guessed.'
};
const LINK_HELP = {
  dependency:'An explicit recorded dependency between the named steps.',
  order:'Observed sequence in one actor’s journal; not a dependency.',
  approximate:'Approximate relationship between retained observations; not causal.',
  gap:'A missing link or dependency reference; no connecting step is inferred.'
};
const arr = x => Array.isArray(x) ? x : [];
const human = x => String(x ?? 'Unknown').replaceAll('_',' ');
const label = x => LABEL[x] || human(x);
const status = n => n.gate_status || n.status || 'unknown';
const negative = n => /^negative/i.test(n.attempt) || n.action === 'negative';
const gap = n => arr(n.missing).length || n.provenance === 'gap';
const selectedReport = n => task.selected_coverage && arr(n.evidence).some(r => r.path===task.selected_coverage);
const WIDTH = 234, PITCH = 340, HEIGHT = 108, ROW = 138, GROUP_HEADER = 70;
const COMPACT = {basis:'Requirements',candidate:'Proposed solution',verify:'Independent check',coverage:'Requirements check',artifact:'File check',compare:'Compare / revise',revise:'Compare / revise',negative:'Negative control',publish:'Deliver selected files',parent:'Parent review',continuation:'Continue work',continue:'Continue work',application:'Application action',other:'Other evidence'};
const SOURCE_SHORT = {recorded:'journal','historical-mtime':'file times',gap:'gap'};
const fileCount = refs=>refs==null?'?':String(arr(refs).length);
const fileMeaning = refs=>refs==null?'unknown — not recorded':arr(refs).length?`${refs.length} file${refs.length===1?'':'s'}`:'explicitly empty — 0 files';
const INFO_SOURCE = {'recorded-reference':['Ref','Explicit recorded reference'], 'available-context':['Ctx','Available context — not confirmed read'], 'observed-evidence':['Obs','Observed evidence — association, not confirmed produced'], 'expected-workflow':['Poss','Possible workflow input/output — not confirmed']};
const INFO_KIND = {instruction:'Instructions',instructions:'Instructions','task-instructions':'Instructions','source-files':'Files','available-files':'Files','file-reference':'Files',file:'Files',files:'Files',basis:'Requirements',requirements:'Requirements','requirements-basis':'Basis',candidate:'Candidate','solution-version':'Candidate',verification:'Verify',verify:'Verify','check-results':'Checks',coverage:'Coverage','selected-coverage':'Selected coverage',artifact:'Artifacts','delivery-files':'Delivery files',comparison:'Comparison','comparison-decision':'Decision',revision:'Revision','trace':'Trace','log-observations':'Logs','application-observation':'App observations','other-evidence':'Evidence',observations:'Observations',observation:'Observations',decision:'Decision',delivery:'Delivery'};
const INFO_PRIORITY = {'recorded-reference':0,'expected-workflow':1,'available-context':2,'observed-evidence':3};
const infoKind = item=>INFO_KIND[item.kind]||human(item.kind).replaceAll('-',' ');
const infoSource = item=>INFO_SOURCE[item.provenance]||['Unknown','Provenance unknown'];
function informationText(n,key){const entries=arr(n.information?.[key]);return `${fileMeaning(n[key])}${entries.length?'\n'+entries.map(item=>`${item.label||infoKind(item)} (${infoSource(item)[1]})`).join('; '):''}`;}
function informationLine(n,key,prefix){const entries=arr(n.information?.[key]);if(!entries.length)return `${prefix} ${fileCount(n[key])}`;const ordered=entries.slice().sort((a,b)=>(INFO_PRIORITY[a.provenance]??4)-(INFO_PRIORITY[b.provenance]??4));const categories=[...new Set(ordered.map(item=>`${infoKind(item)} ${infoSource(item)[0]}`))];return {prefix:`${prefix} ${fileCount(n[key])} `,categories};}
let task, steps = [], groups = [], expanded = new Set(), selected = null;
let scale = 1, tx = 25, ty = 90, world = {w:1,h:1}, anchors = new Map();
function html(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
function S(tag,atts={},text){const e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(atts))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;return e;}
function groupsFor(nodes){const out=[];for(const n of nodes){const last=out.at(-1);if(!last||last.attempt!==n.attempt||last.negative!==negative(n))out.push({id:'@group:'+out.length,attempt:n.attempt,negative:negative(n),steps:[]});out.at(-1).steps.push(n);}return out;}
function isOpen(g){return expanded.has(g.id)||g.steps.length===1;}
function shortText(parent,x,y,text,cls,w){const full=typeof text==='object'?text.prefix+text.categories.join(' · '):text;const t=S('text',{x,y,class:cls},full);parent.append(t);if(t.getComputedTextLength()>w){if(typeof text==='object'){for(let keep=text.categories.length-1;keep>=1;keep--){t.textContent=text.prefix+text.categories.slice(0,keep).join(' · ')+' +'+(text.categories.length-keep);if(t.getComputedTextLength()<=w)break;}}if(t.getComputedTextLength()>w){let s=t.textContent;while(s.length>1&&t.getComputedTextLength()>w){s=s.slice(0,-1);t.textContent=s+'…';}}t.append(S('title',{},full));}return t;}
function box(b,title,lines,cls,activate,aria){const description=aria||[title,...lines].join(', ');const g=S('g',{class:cls,tabindex:0,role:'button','aria-label':description,'data-id':b.id});graph.append(g);g.append(S('rect',{x:b.x,y:b.y,width:b.w,height:b.h,rx:7}));g.append(S('title',{},description));shortText(g,b.x+12,b.y+20,title,'node-title',b.w-24);lines.filter(Boolean).forEach((line,i)=>shortText(g,b.x+12,b.y+38+i*16,line,i===0?'node-status':typeof line==='object'?'node-info':'node-line',b.w-24));g.addEventListener('click',activate);g.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();activate();}});return g;}
function transform(){graph.setAttribute('transform',`translate(${tx} ${ty}) scale(${scale})`);$('zoom-level').textContent=`${Math.round(scale*100)}%`;}
function view(){const r=svg.getBoundingClientRect(),bar=svg.parentElement.querySelector('.toolbar').getBoundingClientRect();return {w:r.width,h:r.height,top:Math.max(0,bar.bottom-r.top+14)};}
function fit(){const v=view();scale=Math.max(.25,Math.min(1,(v.w-36)/world.w,(v.h-v.top-18)/world.h));tx=18;ty=v.top;transform();}
function layout(){const containers=[],nodes=[];anchors=new Map();let maxHeight=180;
  groups.forEach((g,i)=>{const x=20+i*PITCH,y=g.negative?150:20,open=isOpen(g);const c={id:g.id,g,x,y,w:WIDTH,h:open?50:86,open,col:i};containers.push(c);
    if(open){g.steps.forEach((n,j)=>{const b={id:n.id,x:x+6,y:y+GROUP_HEADER+j*ROW,w:WIDTH-12,h:HEIGHT,n,col:i};nodes.push(b);anchors.set(n.id,b);maxHeight=Math.max(maxHeight,b.y+b.h);});}
    else g.steps.forEach(n=>anchors.set(n.id,c));maxHeight=Math.max(maxHeight,y+c.h);
  });world={w:Math.max(300,(groups.length-1)*PITCH+WIDTH+40),h:maxHeight+40};return {containers,nodes};}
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
    const desc=(LINK_HELP[e.kind]||human(e.kind))+'\n'+e.links.map(l=>`${l.from} → ${l.to}: ${l.label}`).join('\n');const path=S('path',{d,class:'edge '+e.kind,'marker-end':'url(#arrow)','data-kind':e.kind,'data-from':a.id,'data-to':b.id,'data-endpoints':JSON.stringify(e.links.map(l=>[l.from,l.to]))});path.append(S('title',{},desc));graph.append(path);
    const labels=[...new Set(e.links.map(l=>l.label))];let caption=({dependency:'Dep.',order:'Order',approximate:'Approx.',gap:'Gap'})[e.kind]||human(e.kind);if(labels.length===1&&/^(revise|blocked|unknown)$/i.test(labels[0]))caption+=' · '+labels[0];if(e.links.length>1)caption+=' ×'+e.links.length;
    const text=S('text',{x:lx,y:ly,'text-anchor':same?'start':'middle',class:'edge-label'},caption);text.append(S('title',{},desc));graph.append(text);
  }world.h+=lane?24+lane*25:0;
}
function missingLinks(nodes){for(const b of nodes){const missing=arr(b.n.missing).filter(x=>/dependency (?:not recorded|missing)|missing dependency/i.test(x));if(!missing.length)continue;graph.append(S('path',{d:`M${b.x-15} ${b.y-11} H${b.x+8} V${b.y}`,class:'missing-link'}));const t=S('text',{x:b.x+14,y:b.y-10,class:'gap-label'},'missing dependency'+(missing.length>1?' ×'+missing.length:''));t.append(S('title',{},missing.join('\n')));graph.append(t);}}
function paint(doFit=false){const focused=graph.contains(document.activeElement)?document.activeElement.dataset.id:null;graph.replaceChildren();const {containers,nodes}=layout();
  for(const c of containers)if(c.open)graph.append(S('rect',{class:'cluster-back'+(c.g.negative?' negative':''),x:c.x-5,y:c.y-5,width:c.w+10,height:GROUP_HEADER+(c.g.steps.length-1)*ROW+HEIGHT+15,rx:9}));
  drawEdges();missingLinks(nodes);
  for(const c of containers){const g=c.g, title=(g.steps.length>1?(c.open?'▾ ':'▸ '):'')+human(g.attempt)+(g.negative&&!/^negative/i.test(g.attempt)?' · control':'');const count=g.steps.filter(gap).length, internal=internalEdges(g).length;
    const lines=[`${g.steps.length} step${g.steps.length===1?'':'s'} · ${count} with gaps`],hasSelected=g.steps.some(selectedReport),blockers=g.steps.filter(blocking).length;
    if(!c.open){lines.push(`${internal} link${internal===1?'':'s'} · ${blockers} blocker${blockers===1?'':'s'}`);if(hasSelected)lines.push('★ Selected coverage');}const aria=[title,attemptHelp(g.attempt),`${g.steps.length} steps, ${count} steps with gaps, ${internal} internal links, ${blockers} production blockers`,hasSelected?'SELECTED COVERAGE':'',g.steps.length>1?(c.open?'Collapse attempt':'Expand attempt'):'Inspect attempt'].filter(Boolean).join('\n');const el=box(c,title,lines,'cluster'+(g.negative?' negative':'')+(!c.open&&g.steps.some(n=>n.id===selected)?' current':'')+(hasSelected&&!c.open?' selected-report':''),()=>{if(g.steps.length>1){if(isOpen(g))expanded.delete(g.id);else expanded.add(g.id);}if(g.steps.some(n=>n.id===selected))inspect(steps.find(n=>n.id===selected));else inspectGroup(g);paint();},aria);el.setAttribute('aria-expanded',String(c.open));}
  for(const b of nodes){const n=b.n,marked=selectedReport(n);
    const saved=arr(n.evidence).length, deps=arr(task.edges).filter(e=>e.to===n.id&&e.kind==='dependency').length;
    const counts=[...new Set(arr(n.evidence).map(r=>r.coverage).filter(Boolean))];
    const checks=counts.length?counts.join(', ')+' checks':saved?`${saved} records`:'';
    const lines=[`${status(n)} · ${SOURCE_SHORT[n.provenance]||human(n.provenance)}${negative(n)?' · control':''}`,informationLine(n,'inputs','In'),informationLine(n,'outputs','Out'), [checks,marked?'★ Selected':'',gap(n)?`⚠ ${arr(n.missing).length||1}`:'',deps?`${deps} dep.`:'',n.duration_ms!=null?`${n.duration_ms} ms`:''].filter(Boolean).join(' · ')];
    const aria=[`${n.order}. ${label(n.action)}`,actionHelp(n.action),`Attempt: ${human(n.attempt)}. ${attemptHelp(n.attempt)}`,`Execution: ${human(n.status)}. Check: ${human(n.gate_status)}`,`Source: ${human(n.provenance)}. ${SOURCE_HELP[n.provenance]||''}`,`Inputs: ${informationText(n,'inputs')}\nOutputs: ${informationText(n,'outputs')}\n${deps} recorded dependencies`,checks,marked?'SELECTED COVERAGE':'',negative(n)?'Negative control, not a production blocker':'',gap(n)?`${arr(n.missing).length||1} gaps`:'',n.duration_ms!=null?`${n.duration_ms} ms`:''].filter(Boolean).join('\n');
    const el=box(b,`${n.order}. ${COMPACT[n.action]||label(n.action)}`,lines,`step ${status(n)}${negative(n)?' negative':''}${n.provenance==='gap'?' gap':''}${n.id===selected?' current':''}${marked?' selected-report':''}`,()=>select(n.id,false),aria);el.setAttribute('aria-pressed',String(n.id===selected));}
  if(!steps.length)graph.append(S('text',{x:20,y:45,class:'empty-label'},'No recorded steps for this task.'));
  if(doFit)fit();else transform();if(focused)Array.from(graph.querySelectorAll('[data-id]')).find(e=>e.dataset.id===focused)?.focus({preventScroll:true});}
function blocking(n){return !negative(n)&&(['fail','unresolved','blocked','error'].includes(status(n))||['blocked','error'].includes(n.status));}
function internalEdges(g){const ids=new Set(g.steps.map(n=>n.id));return arr(task.edges).filter(e=>ids.has(e.from)&&ids.has(e.to));}
function fields(parent,values){const dl=html('dl');for(const [k,v] of Object.entries(values)){const str=v==null?'Unknown':Array.isArray(v)?v.length?v.join(', '):'None':typeof v==='object'?JSON.stringify(v):String(v);dl.append(html('dt',human(k)),html('dd',str));}parent.append(dl);}
function heading(parent,text){parent.append(html('h3',text));}
function note(parent,text,cls='muted'){parent.append(html('p',text,cls));}
function safeHref(href){if(typeof href!=='string'||!href||/^[a-z][a-z0-9+.-]*:|^\/|[\\\\\u0000-\u001f]/i.test(href))return null;try{const url=new URL(href,document.baseURI);return url.protocol==='file:'&&!url.host?url.href:null;}catch{return null;}}
function fileName(ref){const src=arr(task.context?.inputs).find(f=>f.path===ref.path),url=safeHref(src?.href);if(!url)return html('span',ref.path);const a=html('a',ref.path);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;}
function fileList(parent,refs,compact=false){if(refs==null){note(parent,'Not recorded — actual file references unknown.');return;}if(!refs.length){note(parent,'Explicitly empty');return;}const list=html('ul',undefined,'files');for(const ref of refs){const li=html('li');li.append(fileName(ref));const metadata={role:ref.role??'Not recorded',bytes:ref.bytes,SHA256:ref.sha256,availability:ref.current_match===true?'Current bytes match recorded hash':ref.current_match===false?'File changed since recorded':'Current match unknown'};if(compact){if(!ref.role)delete metadata.role;if(ref.current_match==null)delete metadata.availability;for(const key of Object.keys(metadata))if(metadata[key]==null)delete metadata[key];}if(Object.keys(metadata).length)fields(li,metadata);list.append(li);}parent.append(list);}
function relatedStep(parent,id){const other=steps.find(n=>n.id===id);if(!other){note(parent,`${id} — related step not retained`);return;}const button=html('button',`${other.order}. ${label(other.action)} · ${human(other.attempt)}`,'related-step');button.title=`Inspect related step ${id}`;button.onclick=()=>{select(id,true);if(matchMedia('(max-width:720px)').matches)$('inspector').scrollIntoView({block:'start'});$('inspect-title').focus({preventScroll:true});};parent.append(button);}
function information(parent,n){note(parent,'Information categories distinguish recorded references from available context, retained evidence and possible exchanges. Exact reads, production and causality are not established by context or observations.');
  for(const [key,title] of [['inputs','Information in'],['outputs','Information out']]){
    heading(parent,title);note(parent,`Actual file references: ${fileMeaning(n[key])}.`);const entries=arr(n.information?.[key]);
    if(!entries.length){note(parent,'No typed information retained. See recorded files below.');continue;}
    const grouped=new Map();for(const item of entries){if(!grouped.has(item.provenance))grouped.set(item.provenance,[]);grouped.get(item.provenance).push(item);}
    for(const items of [...grouped.values()].sort((a,b)=>(INFO_PRIORITY[a[0].provenance]??4)-(INFO_PRIORITY[b[0].provenance]??4))){
      const group=html('section',undefined,'info-group');group.append(html('h4',infoSource(items[0])[1]));
      for(const item of items){const entry=html('div',undefined,'info-entry');entry.append(html('strong',item.label||infoKind(item)));if(item.description)note(entry,item.description);
        if(item.kind==='instructions'&&task.context?.instruction){const button=html('button','Read original brief');button.onclick=()=>context(true);entry.append(button);}
        if(arr(item.refs).length){const block=html('details');block.open=item.refs.length<=5;block.append(html('summary',`${item.refs.length} reference${item.refs.length===1?'':'s'}`));fileList(block,item.refs,true);entry.append(block);}
        if(arr(item.related_steps).length){note(entry,'Related steps (not necessarily dependencies):');for(const id of item.related_steps)relatedStep(entry,id);}group.append(entry);
      }parent.append(group);
    }
  }
}
const CHECK_FIELDS=['requirement_id','id','path','status','kind','observed','value','observed_unit','unit','operator','limit','lower','upper','min','max','tolerance','mandatory','sha256'];
function checkTable(parent,rows,total,name){parent.append(html('h4',`${human(name)} · ${rows.length}${total!=null&&total!==rows.length?' of '+total:''} rows retained`));if(total!=null&&total>rows.length)note(parent,'Some original rows were omitted by the evidence export (limit or unsupported fields).');if(!rows.length){note(parent,'No retained structured rows.');return;}
  const cols=[...CHECK_FIELDS.map(k=>[human(k),r=>r[k]]),...CHECK_FIELDS.map(k=>['Expected '+human(k),r=>r.expected?.[k]])];
  const active=cols.filter(([,get])=>rows.some(r=>get(r)!=null));const table=html('table'),thead=html('thead'),tr=html('tr');for(const [title] of active){const cell=html('th',title);cell.scope='col';tr.append(cell);}thead.append(tr);table.append(thead);const tb=html('tbody');for(const row of rows){const line=html('tr');for(const [,get] of active)line.append(html('td',get(row)??'—'));tb.append(line);}table.append(tb);const wrap=html('div',undefined,'table-wrap');wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label',`${human(name)} table — scroll for all rows and columns`);wrap.append(table);parent.append(wrap);}
function evidence(parent,n){heading(parent,'Checks & retained evidence');if(!arr(n.evidence).length){note(parent,'No bound evidence records. Gate status alone is not proof of acceptance.');return;}note(parent,'All retained structured data is shown; source reports can contain additional information. The export bounds and filters structured lists (up to 400 source entries per list before filtering); where supplied, original totals are shown.');for(const r of n.evidence){const section=html('details');section.open=true;const marked=task.selected_coverage===r.path;section.append(html('summary',`${human(r.kind)} · ${r.status??'unknown'}${r.coverage?' · '+r.coverage+' local checks':''}${marked?' · SELECTED COVERAGE':''}`));const p=html('p');p.append(fileName(r));section.append(p);fields(section,{source:r.source_type,timestamp:r.timestamp,stage:r.stage,candidate_version:r.version,sha256:r.sha256,selected:r.selected});
    const d=r.details||{};for(const k of ['mandatory','optional'])if(d[k]){section.append(html('h4',human(k)+' checks'));fields(section,d[k]);}for(const k of ['requirements','checks','results','files'])if(Array.isArray(d[k]))checkTable(section,d[k],d[k+'_total'],k);
    const extra=Object.fromEntries(Object.entries(d).filter(([k])=>!['mandatory','optional','requirements','checks','results','files','requirements_total','checks_total','results_total','files_total','note'].includes(k)));if(Object.keys(extra).length)fields(section,extra);if(d.note)note(section,d.note);parent.append(section);}}
function trace(parent,n){
  heading(parent,'Trace');
  const links=arr(task.edges).filter(e=>e.from===n.id||e.to===n.id);
  if(links.length){for(const e of links){const other=steps.find(s=>s.id===(e.from===n.id?e.to:e.from));parent.append(html('p',`${e.from===n.id?'To':'From'} ${other?.order??''} ${label(other?.action)} · ${KIND[e.kind]||e.kind} · ${e.label}`));}}
  else note(parent,'No explicit graph links retained.');
  const refs=arr(n.log_refs),total=n.log_ref_count??n.log_refs_total??refs.length;
  if(!refs.length){note(parent,`No retained trace references${total?` (0 of ${total})`:''}.`);return;}
  const block=html('details');block.open=refs.length<=10;block.append(html('summary',`${refs.length}${refs.length!==total?' of '+total:''} retained trace reference(s)`));if(total>refs.length)note(block,'Some original trace references are not retained in this export.');
  for(const r of refs){fields(block,{source:r.source,line:r.line,timestamp:r.timestamp,task:r.task,epoch_s:r.epoch_s,role:r.role,tool:r.tool,state:r.state,outcome:r.outcome,duration_s:r.duration_s,association:r.association??'Recorded reference'});}parent.append(block);
}
function raw(record){$('raw-record').open=false;$('inspect-json').textContent=record?JSON.stringify(record,null,2):'';$('raw-record').hidden=!record;const jump=$('inspect-jump');jump.replaceChildren();const headings=[...$('inspect-body').querySelectorAll(':scope > h3')];for(const h of headings){h.id='inspect-'+h.textContent.toLowerCase().replace(/[^a-z0-9]+/g,'-');h.tabIndex=-1;const opt=html('option',h.textContent);opt.value=h.id;jump.append(opt);}if(record){const opt=html('option','Sanitized structured record');opt.value='raw-record';jump.append(opt);}jump.disabled=!jump.options.length;}
$('inspect-jump').onchange=()=>{const target=$($('inspect-jump').value);if(!target)return;if(target.id==='raw-record')target.open=true;target.scrollIntoView({block:'start'});};
$('widen-inspector').onclick=()=>{const wide=$('workspace').classList.toggle('wide');const button=$('widen-inspector');button.textContent=wide?'Narrow':'Widen';button.setAttribute('aria-pressed',String(wide));button.title=wide?'Narrow details panel':'Widen details panel';button.setAttribute('aria-label',button.title);if(selected)centerOn(selected);else fit();};
function attemptHelp(value){const a=String(value??'').toLowerCase();const key=Object.keys(ATTEMPT_HELP).find(k=>a.startsWith(k))||({setup:'basis',publication:'publish','approved continuation':'continuation'}[a]);return ATTEMPT_HELP[key]||'This is the recorded attempt label; its meaning is not further specified.';}
function actionHelp(value){return ACTION_HELP[({revise:'compare',continue:'continuation'})[value]||value]||'This action label was retained; its purpose is not further specified.';}
function explain(parent,n){note(parent,actionHelp(n.action));note(parent,`Attempt (${human(n.attempt)}): ${attemptHelp(n.attempt)}`);note(parent,`Execution (${human(n.status)}): ${STATUS_HELP[n.status]||STATUS_HELP.unknown}`);if(n.gate_status!=null)note(parent,`Check (${human(n.gate_status)}): ${STATUS_HELP[n.gate_status]||STATUS_HELP.unknown}`);note(parent,`Source (${human(n.provenance)}): ${SOURCE_HELP[n.provenance]||'Source meaning not specified.'}`);}
function controlGuide(parent){heading(parent,'Toolbar and context buttons');const dl=html('dl',undefined,'control-guide');const meanings={'brief':'Read the original task instructions.','inputs':'Browse source files available to the task (not proof they were used).','zoom-out':'Make the diagram smaller.','zoom-in':'Make the diagram larger.','fit':'Show as much of the entire diagram as fits.','expand':'Open all groups of consecutive steps.','collapse':'Fold groups into summary cards.','prev':'Inspect the preceding step.','next':'Inspect the following step.','blocker':'Jump to the first failed, unresolved, blocked or errored production step; skip negative controls.','toggle-inspector':'Show or hide the details panel.'};for(const [id,meaning] of Object.entries(meanings)){const btn=$(id),term=html('dt'),symbol=html('span',undefined,'icon guide-icon');symbol.setAttribute('aria-hidden','true');for(const child of btn.childNodes)symbol.append(child.cloneNode(true));term.append(symbol,html('span',btn.title));dl.append(term,html('dd',meaning));}parent.append(dl);}
function glossary(){const b=$('help-body');b.replaceChildren();note(b,'Choose a card to read its details; select an attempt header to expand or collapse its steps. Drag the background to move around, scroll to zoom, or use the toolbar. Tab to a control and press Enter or Space.');controlGuide(b);
  const sections=[['Actions — what a step is for',Object.fromEntries(Object.entries(ACTION_HELP).map(([k,v])=>[`${label(k)} (${k})`,v]))],['Attempts — groups of consecutive steps',ATTEMPT_HELP],['Status — reported result, not inferred success',STATUS_HELP],['Provenance — where the information comes from',SOURCE_HELP],['Links — what arrows actually mean',LINK_HELP],['Reading the evidence',{'In / Out':'Typed information categories plus recorded file counts. ? means exact references unknown (not recorded); 0 means explicitly empty. +N means additional categories in the inspector and card title.','Ref':'Explicit journal reference, not independent proof of access or production.','Ctx':'Available context such as instructions or source files, not confirmed read.','Obs':'Observed retained evidence or logs, not confirmed produced by the step.','Poss':'Possible information exchange in the workflow, not confirmed use or causal dependency.','Jump to / Widen':'Jump to a section of the selected step’s detail panel; widen it on desktop to read tables. Related step buttons navigate without adding graph links.','Dep.':'Count of recorded incoming dependencies; on an arrow, Dep. identifies the dependency link.','★ Selected':'Designated coverage report; not a claim of success.','⚠':'Missing information; the number is a count of gaps (or one if no individual gaps are listed).','Journal / file times':'Short source labels for recorded and historical-mtime respectively.','Selected coverage':'The designated requirements-check report; its numbers are local checks, not benchmark grades.','Gate':'A check intended to decide whether work can proceed. A gate status alone does not prove acceptance.','Artifact':'A deliverable or saved file.','Evidence':'Retained records or references that support a reported check, not proof beyond what they contain.','Gap':'Missing or unavailable information; it does not prove an action never happened.','Blocker':'A failed, blocked, unresolved or errored production step, excluding negative controls.','Actor / trace':'The recorded performer and the retained journal or log references.','SHA256':'A file fingerprint used to check whether its bytes match the recorded version.'}]];
  for(const [title,terms] of sections){heading(b,title);fields(b,terms);}$('help-dialog').showModal();}
function inspect(n){$('inspect-title').textContent=label(n.action);const b=$('inspect-body');b.replaceChildren();heading(b,'Overview');if(negative(n))note(b,'Negative control — not a production blocker.','notice');if(n.provenance==='historical-mtime')note(b,'Retained file timestamps are observations, not action times or causal dependencies.','notice');explain(b,n);
  information(b,n);heading(b,'Recorded file references');heading(b,'Inputs');fileList(b,n.inputs);heading(b,'Outputs');fileList(b,n.outputs);heading(b,'Step metadata');fields(b,{step:n.id,order:n.order,attempt:n.attempt,actor:n.actor,provenance:n.provenance,status:n.status,gate_status:n.gate_status,reason:n.reason_code??n.reason,source:n.source,sequence:n.seq,finish_seq:n.finish_seq,depends_on:n.depends_on,[n.provenance==='historical-mtime'?'First observed':'Start / timestamp']:n.start??n.timestamp,[n.provenance==='historical-mtime'?'Last observed':'Finish']:n.finish,duration_ms:n.duration_ms,exit_code:n.exit_code});
  if(gap(n)){heading(b,'Gaps / unknowns');if(arr(n.missing).length)for(const m of n.missing)note(b,m,'notice');else note(b,'Gap: required observation not retained.','notice');}evidence(b,n);trace(b,n);raw(n);$('inspector').scrollTop=0;}
function inspectGroup(g){$('inspect-title').textContent=human(g.attempt)+(g.negative?' · negative control':'');const b=$('inspect-body');b.replaceChildren();const links=internalEdges(g);note(b,attemptHelp(g.attempt));fields(b,{steps:g.steps.length,provenance:[...new Set(g.steps.map(n=>n.provenance))],steps_with_gaps:g.steps.filter(gap).length,internal_links:links.length,production_blockers:g.steps.filter(blocking).length});for(const l of links)note(b,`${l.from} → ${l.to} · ${KIND[l.kind]||l.kind} · ${l.label}`);const list=html('div',undefined,'step-list');for(const n of g.steps){const button=html('button',`${n.order}. ${label(n.action)} · ${status(n)}`);button.onclick=()=>select(n.id,true);list.append(button);for(const m of arr(n.missing))note(list,m);}b.append(list);raw({steps:g.steps,internal_links:links});$('inspector').scrollTop=0;}
function navigation(){const i=steps.findIndex(n=>n.id===selected);$('prev').disabled=i<=0;$('next').disabled=!steps.length||i===steps.length-1;$('blocker').disabled=!steps.some(blocking);$('step-position').textContent=steps.length?(i<0?`Choose step · ${steps.length} total`:`Step ${i+1}/${steps.length}`):'No recorded steps';}
function centerOn(id){const b=anchors.get(id);if(!b)return;const v=view();scale=Math.min(1.5,Math.max(.8,scale));tx=v.w/2-(b.x+b.w/2)*scale;ty=(v.h+v.top)/2-(b.y+b.h/2)*scale;transform();}
function select(id,center){const n=steps.find(s=>s.id===id);if(!n)return;selected=id;const g=groups.find(g=>g.steps.includes(n));if(g)expanded.add(g.id);inspect(n);navigation();paint();if(center)centerOn(id);}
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
$('help').onclick=glossary;$('legend-help').onclick=glossary;$('close-help').onclick=()=>$('help-dialog').close();
$('brief').onclick=()=>context(true);$('inputs').onclick=()=>context(false);$('close-context').onclick=()=>$('brief-dialog').close();$('file-filter').oninput=files;
$('toggle-inspector').onclick=()=>showInspector($('inspector').hidden);$('hide-inspector').onclick=()=>showInspector(false);
$('zoom-in').onclick=()=>zoomCenter(1.25);$('zoom-out').onclick=()=>zoomCenter(.8);
svg.addEventListener('wheel',e=>{e.preventDefault();const r=svg.getBoundingClientRect();zoom(e.deltaY<0?1.12:1/1.12,e.clientX-r.left,e.clientY-r.top);},{passive:false});
let drag=null;svg.addEventListener('pointerdown',e=>{if(e.button!==0||e.target.closest('.step,.cluster'))return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,tx,ty};svg.setPointerCapture(e.pointerId);svg.classList.add('dragging');});svg.addEventListener('pointermove',e=>{if(drag?.id!==e.pointerId)return;tx=drag.tx+e.clientX-drag.x;ty=drag.ty+e.clientY-drag.y;transform();});for(const event of ['pointerup','pointercancel','lostpointercapture'])svg.addEventListener(event,()=>{drag=null;svg.classList.remove('dragging');});
if(picker.options.length)taskSwitch();
})();
