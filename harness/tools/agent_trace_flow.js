(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const data = JSON.parse(byId('trace-data').dataset.json);
  const labels = data.states;
  const states = Object.keys(labels);
  const positions = {start:[110,58], call:[380,58], result:[650,58], error:[650,190], message:[380,190], end:[110,190], other:[380,284]};
  const short = {start:'Worker start',call:'Tool call',result:'Result OK',error:'Result error',message:'Message marker',end:'Worker end',other:'Other marker'};
  const ns = 'http://www.w3.org/2000/svg';
  const tasks = Object.keys(data.tasks);
  const taskControl = byId('trace-task');
  const stateControl = byId('trace-state');
  const query = byId('trace-query');
  let activeCard = null;
  let guideIndex = 0;
  const friendly = {recorded:'Saved record',pass:'Passed',fail:'Failed',unresolved:'Needs resolution',unreadable:'Not readable',ok:'OK',error:'Error'};
  const human = key => String(key).replaceAll('_',' ').replace(/^./,s=>s.toUpperCase());
  const displayStatus = value => friendly[value] || value;
  function el(tag, text, cls) {
    const e=document.createElement(tag); if(text!==undefined) e.textContent=text; if(cls)e.className=cls; return e;
  }
  function svgEl(tag, attrs, text) {
    const e=document.createElementNS(ns,tag);
    for(const [k,v] of Object.entries(attrs||{})) e.setAttribute(k,String(v));
    if(text!==undefined)e.textContent=text;return e;
  }
  function addOption(select,value,text) {const o=el('option',text);o.value=value;select.append(o);}
  addOption(taskControl,'','All tasks (aggregate)');
  for(const name of tasks)addOption(taskControl,name,name);
  if(tasks.length)taskControl.value=tasks[0];
  for(const key of states)addOption(stateControl,key,labels[key]);
  function currentTasks() {return taskControl.value ? [taskControl.value] : tasks;}
  function flattened(task) {return data.tasks[task].runs.flatMap(g=>g.events);}
  function metric(parent,label,value,style='') {
    const box=el('div',undefined,'metric '+style);box.append(el('small',label),el('strong',String(value)));parent.append(box);
  }
  function valueText(value) {
    if(value===null||value===undefined)return '—';
    if(typeof value==='boolean')return value?'Yes':'No';
    if(Array.isArray(value))return value.map(valueText).join(', ')||'None';
    if(typeof value==='object')return Object.entries(value).map(([k,v])=>`${human(k)}: ${valueText(v)}`).join('\n');
    return String(value);
  }
  function fields(parent,values) {
    const dl=el('dl');for(const [key,value] of Object.entries(values)){
      if(value===''||value===undefined||value===null)continue;
      dl.append(el('dt',human(key)),el('dd',key==='status'||key==='outcome'?displayStatus(value):valueText(value)));
    }parent.append(dl);
  }
  function resultTable(parent,rows) {
    if(!rows.length){parent.append(el('p','No rows recorded.','muted'));return;}
    const table=el('table',undefined,'detail-table');
    const head=el('thead'),tr=el('tr');for(const heading of ['Requirement / file','Result / observed','Limit / details'])tr.append(el('th',heading));head.append(tr);table.append(head);
    const body=el('tbody');for(const row of rows){const tr=el('tr');
      const id=row.requirement_id||row.id||row.path||'Record';
      const result=[row.status?displayStatus(row.status):'',row.observed!==undefined?`${valueText(row.observed)} ${row.observed_unit||row.unit||''}`:''].filter(Boolean).join('\n');
      const more={...row};for(const k of ['requirement_id','id','path','status','observed','observed_unit'])delete more[k];
      const cell=el('td',result||'—',row.status?'status-'+row.status:'');tr.append(el('td',id),cell,el('td',valueText(more)||'—'));body.append(tr);
    }table.append(body);parent.append(table);
  }
  function readable(value) {
    const panel=byId('detail-readable');panel.replaceChildren();
    if(Array.isArray(value)) {
      for(const record of value){const block=el('div',undefined,'record-block');fields(block,record);panel.append(block);}return;
    }
    if(value.source_type==='file mtime'){
      fields(panel,{Stage:value.stage,Type:value.kind,Result:displayStatus(value.status),Coverage:value.coverage,Version:value.version,Selected:value.selected,Time:value.timestamp,Provenance:value.window});
      const details=value.details||{};
      if(details.mandatory){panel.append(el('h3','Mandatory checks'));fields(panel,details.mandatory);}
      if(details.optional){panel.append(el('h3','Optional checks'));fields(panel,details.optional);}
      const remaining={...details};for(const key of ['mandatory','optional','requirements','checks','results','files'])delete remaining[key];
      if(Object.keys(remaining).length){panel.append(el('h3','Report summary'));fields(panel,remaining);}
      for(const key of ['requirements','checks','results','files'])if(Array.isArray(details[key])){panel.append(el('h3',`${human(key)} (${details[key].length})`));resultTable(panel,details[key]);}
      return;
    }
    if(Array.isArray(value.pairs)){
      fields(panel,{Count:value.count,Displayed:value.displayed});for(const pair of value.pairs){const block=el('div',undefined,'record-block');block.append(el('strong',pair.task));fields(block,{From:`${labels[pair.from.state]} · ${pair.from.timestamp} · line ${pair.from.line}`,To:`${labels[pair.to.state]} · ${pair.to.timestamp} · line ${pair.to.line}`});panel.append(block);}return;
    }
    if(Array.isArray(value.records)&&value.source_type==='file mtime') {fields(panel,value);return;}
    fields(panel,value);
  }
  function detail(title,path,meta,value,card) {
    if(activeCard)activeCard.classList.remove('active-card');activeCard=card||null;if(activeCard)activeCard.classList.add('active-card');
    byId('detail-title').textContent=title;byId('detail-path').textContent=path;byId('detail-meta').textContent=meta;
    byId('detail-data').textContent=JSON.stringify(value,null,2);byId('detail-data').scrollTop=0;
    readable(value);byId('detail-readable').scrollTop=0;
    if(card&&window.matchMedia('(max-width: 750px)').matches)byId('trace-detail').scrollIntoView({block:'start'});
  }
  function edgePairs(names,edge) {
    const matches=[];
    for(const name of names){const events=flattened(name);for(let i=1;i<events.length;i++){
      const a=events[i-1],b=events[i];if(a.state===edge.from&&b.state===edge.to)matches.push({task:name,from:a,to:b});
    }}
    return matches;
  }
  function inspectEdge(names,edge,card) {
    const pairs=edgePairs(names,edge);
    detail(labels[edge.from]+' → '+labels[edge.to], 'Actual adjacent transcript lines', `${pairs.length} recorded transition(s)`, {count:pairs.length, pairs:pairs.slice(0,250), displayed:Math.min(pairs.length,250)},card);
  }
  function borderPoint(a,b) {
    const dx=b[0]-a[0],dy=b[1]-a[1];const t=Math.min(dx?94/Math.abs(dx):Infinity,dy?24/Math.abs(dy):Infinity);
    return [a[0]+dx*t,a[1]+dy*t];
  }
  function drawGraph(names) {
    const graph=byId('trace-graph');graph.replaceChildren();const edgeList=byId('trace-edges');edgeList.replaceChildren();
    const counts=Object.fromEntries(states.map(s=>[s,0]));
    for(const name of names)for(const g of data.tasks[name].runs)counts[g.state]+=g.events.length;
    const edges=taskControl.value?data.tasks[taskControl.value].edges:data.all_edges;
    const defs=svgEl('defs');const marker=svgEl('marker',{id:'trace-arrow',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:5,markerHeight:5,orient:'auto'});marker.append(svgEl('path',{d:'M0 0 L10 5 L0 10 Z',fill:'context-stroke'}));defs.append(marker);graph.append(defs);
    const max=Math.max(1,...edges.map(e=>e.count));
    for(const edge of edges) {
      const a=positions[edge.from],b=positions[edge.to];let path;
      if(edge.from===edge.to) {
        const [x,y]=a;path=`M${x-28} ${y-24} C${x-65} ${y-63} ${x+65} ${y-63} ${x+28} ${y-24}`;
      } else {
        const start=borderPoint(a,b),end=borderPoint(b,a);const dx=end[0]-start[0],dy=end[1]-start[1],len=Math.hypot(dx,dy)||1;
        const reciprocal=edges.some(e=>e.from===edge.to&&e.to===edge.from);const bend=reciprocal?32:15;
        const cx=(start[0]+end[0])/2-dy/len*bend,cy=(start[1]+end[1])/2+dx/len*bend;
        path=`M${start[0]} ${start[1]} Q${cx} ${cy} ${end[0]} ${end[1]}`;
      }
      const cls='edge'+(edge.to==='error'?' error':edge.to==='call'?' revisit':'');
      const line=svgEl('path',{d:path,class:cls,'stroke-width':1.1+3*Math.sqrt(edge.count/max),'marker-end':'url(#trace-arrow)','data-edge-from':edge.from,'data-edge-to':edge.to,'data-count':edge.count});
      line.append(svgEl('title',{},`${labels[edge.from]} → ${labels[edge.to]}: ${edge.count}`));graph.append(line);
      const button=el('button',`${short[edge.from]} → ${short[edge.to]} · ${edge.count}`);button.type='button';button.dataset.edgeFrom=edge.from;button.dataset.edgeTo=edge.to;button.addEventListener('click',()=>inspectEdge(names,edge,button));edgeList.append(button);
    }
    for(const key of states) {
      if(!counts[key])continue;const [x,y]=positions[key];
      const g=svgEl('g',{class:'node '+key,'data-state':key,'data-count':counts[key],role:'button',tabindex:0,'aria-label':`${labels[key]}, ${counts[key]} records`});
      g.append(svgEl('rect',{x:x-94,y:y-24,width:188,height:48,rx:8}),svgEl('text',{x,y:y-3,'text-anchor':'middle',class:'node-label'},short[key]),svgEl('text',{x,y:y+15,'text-anchor':'middle'},`${counts[key]} records`));
      function toggle(){stateControl.value=stateControl.value===key?'':key;byId('trace-sequence').open=true;highlight();}
      g.addEventListener('click',toggle);g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();toggle();}});graph.append(g);
    }
  }
  function highlight() {
    const s=stateControl.value,q=query.value.trim().toLowerCase();let total=0,matched=0;
    for(const card of document.querySelectorAll('.chain-card')) {
      const recs=JSON.parse(card.dataset.records);const passing=recs.filter(e=>(!s||e.state===s)&&(!q||[e.tool,e.role,e.outcome].join(' ').toLowerCase().includes(q))).length;
      total+=recs.length;matched+=passing;card.classList.toggle('dim',!passing);
    }
    for(const node of document.querySelectorAll('#trace-graph .node')) {const selected=node.dataset.state===s;node.classList.toggle('active',selected);node.setAttribute('aria-pressed',String(selected));}
    if(taskControl.value)byId('trace-chain-summary').textContent=`${matched} of ${total} recorded events highlighted; original adjacency retained.`;
  }
  function evidenceButton(name,rec) {
    const button=el('button',undefined,'evidence-card '+rec.status);button.type='button';button.dataset.path=rec.path;
    button.append(el('strong',`${human(rec.kind)} · ${displayStatus(rec.status)}${rec.coverage?' · '+rec.coverage:''}`));
    if(rec.selected)button.append(el('span','SELECTED','badge'));
    button.append(el('div',rec.path,'path'),el('div',rec.timestamp+' · '+rec.stage,'muted'));
    button.addEventListener('click',()=>detail(name,rec.path,'File mtime · '+rec.timestamp+' · '+rec.window,rec,button));return button;
  }
  function drawEvidence(name) {
    const list=byId('trace-evidence');list.replaceChildren();
    if(!name){list.append(el('p','Choose one task to inspect its evidence observations.','muted'));return;}
    for(const rec of data.tasks[name].evidence) list.append(evidenceButton(name,rec));
  }
  function taskOverview(name,names) {
    const overview=byId('task-overview');overview.replaceChildren();
    const total=names.reduce((n,t)=>n+data.tasks[t].event_count,0),errors=names.reduce((n,t)=>n+data.tasks[t].logger_errors,0);
    if(!name){metric(overview,'Tasks in run',names.length);metric(overview,'Recorded events',total);metric(overview,'Logger errors',errors,errors?'warn':'good');metric(overview,'Saved evidence',names.reduce((n,t)=>n+data.tasks[t].evidence.length,0));return;}
    const task=data.tasks[name], final=task.evidence.find(x=>x.selected);
    metric(overview,'Final local coverage',final?.coverage||'Not selected',final?.status==='pass'?'good':final?'warn':'');
    metric(overview,'Recorded events',task.event_count);
    metric(overview,'Logger errors (not gate failures)',task.logger_errors,task.logger_errors?'warn':'good');
    metric(overview,'Evidence steps',task.walkthrough.length);
  }
  function showGuide(name,index,inspect=false) {
    const steps=name?data.tasks[name].walkthrough:[], current=byId('guide-current'), list=byId('guide-steps');
    current.replaceChildren();list.replaceChildren();
    if(!steps.length){byId('guide-position').textContent=name?'No retained evidence steps':'Choose a task';current.append(el('p',name?'No saved evidence to walk through.':'Select an individual task to follow its evidence.','muted'));byId('guide-prev').disabled=true;byId('guide-next').disabled=true;return;}
    guideIndex=Math.max(0,Math.min(index,steps.length-1)); const s=steps[guideIndex];
    byId('guide-position').textContent=`Step ${guideIndex+1} of ${steps.length}`;byId('guide-prev').disabled=guideIndex===0;byId('guide-next').disabled=guideIndex===steps.length-1;
    current.append(el('div',human(s.stage),'eyebrow'),el('h3',s.title),el('p',s.description),el('p',s.first+(s.last!==s.first?' → '+s.last:''),'muted'));
    const status=Object.entries(s.statuses).map(([k,v])=>`${v} ${displayStatus(k).toLowerCase()}`).join(' · ');current.append(el('p',status,'stats'));
    const records=el('div',undefined,'evidence-list');const rows=s.records.map(i=>data.tasks[name].evidence[i]);
    for(const rec of rows)records.append(evidenceButton(name,rec));current.append(records);
    for(const [i,step] of steps.entries()){
      const button=el('button',undefined,'guide-step'+(i===guideIndex?' current':''));button.type='button';button.dataset.stepIndex=i;button.setAttribute('aria-current',i===guideIndex?'step':'false');
      const body=el('div',undefined,'step-body');body.append(el('strong',step.title),el('small',`${human(step.stage)} · ${step.records.length} record(s) · ${Object.entries(step.statuses).map(([k,v])=>`${v} ${displayStatus(k).toLowerCase()}`).join(', ')}`));
      button.append(el('span',String(i+1),'step-number'),body);if(step.selected)button.append(el('span','SELECTED','badge'));
      button.addEventListener('click',()=>showGuide(name,i,true));list.append(button);
    }
    const active=list.querySelector('.current');if(active)list.scrollTop=Math.max(0,active.offsetTop-list.firstElementChild.offsetTop-50);
    if(inspect){const record=rows.find(r=>r.selected)||[...rows].reverse().find(r=>r.kind==='coverage')||rows[0]; if(record)detail(name,record.path,`Step ${guideIndex+1} · file mtime · ${record.window}`,record,null);}
  }
  function formatSize(n){return n<1024?`${n} B`:n<1024*1024?`${(n/1024).toFixed(1)} KB`:`${(n/(1024*1024)).toFixed(1)} MB`;}
  function drawInputs(){
    const ctx=data.tasks[taskControl.value]?.context;if(!ctx)return;
    const q=byId('input-search').value.toLowerCase().trim(), files=ctx.inputs.filter(f=>f.path.toLowerCase().includes(q));const list=byId('input-list');list.replaceChildren();
    byId('input-count').textContent=`${files.length} of ${ctx.inputs.length} input files`;
    for(const f of files){const li=el('li');const a=el('a',f.path);a.href=f.href;a.target='_blank';a.rel='noopener noreferrer';li.append(a,el('small',formatSize(f.bytes)));list.append(li);}
    if(!files.length)list.append(el('li','No matching files.','muted'));
  }
  function openContext(mode){
    const name=taskControl.value,ctx=data.tasks[name]?.context;if(!ctx)return;
    const instructions=mode==='instruction';byId('dialog-title').textContent=instructions?`${name} · original ${ctx.instruction.path}`:`${name} · available input files`;
    byId('dialog-instruction').hidden=!instructions;byId('dialog-inputs').hidden=instructions;
    if(instructions){byId('dialog-note').textContent='Original task brief, shown as plain text without modification.';byId('dialog-instruction').textContent=ctx.instruction.text??ctx.instruction.note??'Original task instruction file unavailable.';}
    else{byId('dialog-note').textContent='Available original source files, not a claim that the worker read every file. Click to open the local original. Generated output, tests and private files are excluded.';byId('input-search').value='';drawInputs();}
    byId('task-dialog').showModal();
  }
  function render() {
    activeCard=null;const names=currentTasks(),name=taskControl.value;const events=names.reduce((n,t)=>n+data.tasks[t].event_count,0);const edgeCount=(name?data.tasks[name].edges:data.all_edges).reduce((n,e)=>n+e.count,0);
    byId('trace-summary').textContent=`${names.length} task(s) · ${events} recorded log events · ${edgeCount} observed transitions`;
    taskOverview(name,names);
    byId('task-instructions-button').disabled=!name;
    byId('task-inputs-button').disabled=!name;
    byId('task-inputs-button').textContent=name?`Input files (${data.tasks[name].context.inputs.length})`:'Input files';
    drawGraph(names);const chain=byId('trace-chain'),taskList=byId('trace-task-list');chain.replaceChildren();taskList.replaceChildren();
    if(!name){byId('trace-chain-summary').textContent='Aggregate view contains no artificial inter-task arrows. Choose a task below for its original sequence.';
      for(const t of names){const b=el('button',`${t} · ${data.tasks[t].event_count} events`, 'task-card');b.type='button';b.addEventListener('click',()=>{taskControl.value=t;render();});taskList.append(b);}
      detail('Aggregate graph','No cross-task edges',`${events} recorded events`,{tasks:names.length,transitions:edgeCount});
    } else {
      const task=data.tasks[name];
      for(const [index,g] of task.runs.entries()) {
        const li=el('li');const first=g.events[0],last=g.events[g.events.length-1];const tools=[...new Set(g.events.map(e=>e.tool).filter(Boolean))];
        const card=el('button',undefined,'chain-card '+g.state);card.type='button';card.dataset.runIndex=index;card.dataset.state=g.state;card.dataset.records=JSON.stringify(g.events);
        card.append(el('strong',`${index+1}. ${labels[g.state]} · ${g.events.length} record(s)`),el('div',first.timestamp+(last.timestamp!==first.timestamp?' → '+last.timestamp:'')+` · lines ${first.line}–${last.line}`,'muted'));
        if(tools.length)card.append(el('div',tools.join(', '),'path'));
        card.addEventListener('click',()=>detail(name,first.source,`Observed log lines ${first.line}–${last.line} · ${labels[g.state]}`,g.events,card));li.append(card);chain.append(li);
      }
      const f=task.runs[0].events[0];detail(name,f.source,`Worker trace · ${task.event_count} log records`,{source:f.source,first_event:f.timestamp,last_event:task.runs.at(-1).events.at(-1).timestamp,logger_errors:task.logger_errors,negative_logged_durations:task.negative_durations,observed_transitions:edgeCount});
    }
    drawEvidence(name);highlight();showGuide(name,0,Boolean(name));
  }
  taskControl.addEventListener('change',render);stateControl.addEventListener('change',highlight);query.addEventListener('input',highlight);
  byId('trace-reset').addEventListener('click',()=>{stateControl.value='';query.value='';highlight();});
  byId('guide-prev').addEventListener('click',()=>showGuide(taskControl.value,guideIndex-1,true));
  byId('guide-next').addEventListener('click',()=>showGuide(taskControl.value,guideIndex+1,true));
  byId('task-instructions-button').addEventListener('click',()=>openContext('instruction'));
  byId('task-inputs-button').addEventListener('click',()=>openContext('inputs'));
  byId('dialog-close').addEventListener('click',()=>byId('task-dialog').close());
  byId('input-search').addEventListener('input',drawInputs);
  render();
})();
