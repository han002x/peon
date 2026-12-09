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
  function detail(title,path,meta,value,card) {
    if(activeCard)activeCard.classList.remove('active-card');activeCard=card||null;if(activeCard)activeCard.classList.add('active-card');
    byId('detail-title').textContent=title;byId('detail-path').textContent=path;byId('detail-meta').textContent=meta;
    byId('detail-data').textContent=JSON.stringify(value,null,2);byId('detail-data').scrollTop=0;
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
      function toggle(){stateControl.value=stateControl.value===key?'':key;highlight();}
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
  function drawEvidence(name) {
    const list=byId('trace-evidence');list.replaceChildren();
    if(!name){list.append(el('p','Choose one task to inspect its evidence observations.','muted'));return;}
    for(const rec of data.tasks[name].evidence) {
      const button=el('button',undefined,'evidence-card '+rec.status);button.type='button';button.dataset.path=rec.path;
      button.append(el('strong',`${rec.stage} · ${rec.kind} · ${rec.status}${rec.coverage?' · '+rec.coverage:''}`));
      if(rec.selected)button.append(el('span','SELECTED','badge'));
      button.append(el('div',rec.path,'path'),el('div',rec.timestamp+' · '+rec.window,'muted'));
      button.addEventListener('click',()=>detail(name,rec.path,'File mtime · '+rec.timestamp+' · '+rec.window,rec,button));list.append(button);
    }
  }
  function render() {
    activeCard=null;const names=currentTasks(),name=taskControl.value;const events=names.reduce((n,t)=>n+data.tasks[t].event_count,0);const edgeCount=(name?data.tasks[name].edges:data.all_edges).reduce((n,e)=>n+e.count,0);
    byId('trace-summary').textContent=`${names.length} task(s) · ${events} recorded log events · ${edgeCount} observed transitions`;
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
    drawEvidence(name);highlight();
  }
  taskControl.addEventListener('change',render);stateControl.addEventListener('change',highlight);query.addEventListener('input',highlight);
  byId('trace-reset').addEventListener('click',()=>{stateControl.value='';query.value='';highlight();});
  render();
})();
