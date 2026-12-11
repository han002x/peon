"""Offline execution trace visualization. Only sanitized transcript prefixes are exported."""
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from collections import Counter
from pathlib import Path
import re
import stat
import os
from urllib.parse import quote

if __package__:
    from . import evidence_timeline as evidence
else:
    import evidence_timeline as evidence

STATES = {'start': 'Task / worker start', 'call': 'Tool call', 'result': 'Tool result (logger OK)',
          'error': 'Tool result (logger error)', 'message': 'Worker message marker',
          'end': 'Worker end', 'other': 'Other recorded marker'}
TOOLS = {'terminal', 'skill_view', 'read_file', 'write_file', 'patch', 'vision_analyze',
         'execute_code', 'search_files', 'web_search', 'web_extract', 'process_manage',
         'skill_manage', 'tool_search', 'tool_describe', 'hermes_tool_search', 'tool_call',
         'browser_exec', 'delegate_task', 'clarify', 'memory'}
LINE = re.compile(r'^(\d\d:\d\d:\d\d)\s+(\w+)\s*\|\s*(.*)$')
START = re.compile(r'^started: (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*$', re.M)


@dataclass(frozen=True)
class TraceEvent:
    task: str
    source: str
    line: int
    timestamp: str
    epoch_s: int
    state: str
    role: str
    tool: str = ''
    outcome: str = ''
    duration_s: float | None = None

    def as_dict(self):
        return asdict(self)


def log_timezone(offset):
    m = re.fullmatch(r'([+-])(\d{2}):(\d{2})', offset)
    if not m or int(m[2]) > 23 or int(m[3]) > 59:
        raise ValueError('Log offset must be explicit ±HH:MM')
    minutes = (int(m[2])*60+int(m[3])) * (1 if m[1]=='+' else -1)
    return timezone(timedelta(minutes=minutes))


def parse_log(text, task, source, offset):
    """Preserve transcript line ordering, including parallel calls and results."""
    header = START.search(text)
    if not header:
        raise ValueError(f'{source}: no start date in transcript')
    tz = log_timezone(offset)
    start = datetime.strptime(header[1], '%Y-%m-%d %H:%M:%S')
    day = start.date()
    prior = start
    events = []
    for number, line in enumerate(text.splitlines(), 1):
        m = LINE.match(line)
        if not m:
            continue
        clock, role, body = m.groups()
        local = datetime.combine(day, datetime.strptime(clock, '%H:%M:%S').time())
        # A midnight rollover is distinguishable from a small backwards clock jump.
        if prior - local > timedelta(hours=12):
            day += timedelta(days=1)
            local += timedelta(days=1)
        prior = local
        utc = local.replace(tzinfo=tz).astimezone(timezone.utc)
        state, tool, outcome, duration = 'other', '', '', None
        if role in ('user', 'start'):
            state = 'start'
        elif role == 'tool':
            state = 'call'
            call = re.match(r'->\s*([A-Za-z_][\w.]*)\b', body)
            if call:
                tool = call[1] if call[1] in TOOLS else 'other tool'
        elif role == 'result':
            result = re.match(r'([A-Za-z_][\w.]*)\s+(ok|ERROR)\s+(-?\d+(?:\.\d+)?)s\s*:', body)
            if result:
                tool = result[1] if result[1] in TOOLS else 'other tool'
                outcome = result[2].lower()
                duration = float(result[3])
                state = 'error' if outcome == 'error' else 'result'
            else:
                outcome = 'unparsed result marker'
        elif role == 'final' and re.match(r'end status=\w+', body):
            state = 'end'
            status = re.match(r'end status=(\w+)', body)
            assert status is not None
            outcome = status[1] if status[1] in {'completed','interrupted','failed','cancelled','error'} else 'other status'
        elif role in ('think','assistant','final'):
            state = 'message'
        else:
            role = 'other'
        events.append(TraceEvent(task, source, number, utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
                                 int(utc.timestamp()), state, role, tool, outcome, duration))
    if not events:
        raise ValueError(f'{source}: no timestamped records')
    return events


def transitions(traces):
    """Directed adjacency counts from each individual trace, never cross-task joins."""
    counts = Counter()
    for events in traces.values():
        counts.update((a.state, b.state) for a, b in zip(events, events[1:]))
    return [{'from': a, 'to': b, 'count': n} for (a,b),n in sorted(counts.items())]


def runs(events):
    groups = []
    for event in events:
        if not groups or groups[-1]['state'] != event.state:
            groups.append({'state':event.state,'events':[]})
        groups[-1]['events'].append(event.as_dict())
    return groups


MAX_LOG_BYTES = 16 * 1024 * 1024
GOAL = re.compile(r'^goal: Second run: independently solve ([a-z0-9-]+)(?=[\s,;:]|$)', re.M)


def load_traces(root, tasks, offset, batches=None):
    root = Path(root)
    if not root.is_dir():
        raise ValueError('Trace directory not found')
    wanted = set(tasks)
    available = {p.name:p for p in root.iterdir() if re.fullmatch(r'deleg_[a-z0-9]+',p.name)
                 and p.is_dir() and not p.is_symlink()}
    chosen = sorted(set(batches) if batches else available)
    if set(chosen)-available.keys():
        raise ValueError('Unknown or unsafe delegation batch')
    found = {}
    for batch in chosen:
        for file in sorted(available[batch].iterdir()):
            if not re.fullmatch(r'task-\d+\.log',file.name) or not stat.S_ISREG(file.lstat().st_mode):
                continue
            if file.stat().st_size > MAX_LOG_BYTES:
                raise ValueError(f'{batch}/{file.name}: transcript exceeds bounded read limit')
            with file.open('rb') as handle:
                raw = handle.read(MAX_LOG_BYTES+1)
            if len(raw)>MAX_LOG_BYTES:
                raise ValueError(f'{batch}/{file.name}: transcript exceeds bounded read limit')
            text = raw.decode('utf-8',errors='replace')
            # Goal header is used only to bind a task; never export the goal text.
            goal=GOAL.search('\n'.join(text.splitlines()[:6]))
            if not goal or goal[1] not in wanted:
                continue
            task=goal[1]
            if task in found:
                raise ValueError(f'Multiple second-run transcripts for {task}; specify --batch')
            found[task]=parse_log(text,task,f'{batch}/{file.name}',offset)
    missing=wanted-found.keys()
    if missing:
        raise ValueError('Missing second-run transcripts: '+', '.join(sorted(missing)))
    return dict(sorted(found.items()))


def evidence_records(root, run, traces):
    all_events=evidence.scan(root, run, list(traces))
    selected=evidence.selected_reports(root,run,all_events)
    output={task:[] for task in traces}
    for event in all_events:
        worker=traces[event.task]
        first=min(x.epoch_s for x in worker)*10**9
        last=(max(x.epoch_s for x in worker)+1)*10**9
        window=('before first recorded worker event' if event.mtime_ns<first else
                'after last recorded worker event' if event.mtime_ns>=last else
                'within recorded worker time window')
        status, count, version=evidence.summarize(root,event)
        output[event.task].append({'source_type':'file mtime','timestamp':evidence.timestamp(event.mtime_ns),
            'path':event.path,'window':window,'stage':evidence.stage_for(event.path),'kind':event.kind,
            'status':status,'coverage':count,'version':version,'selected':(event.task,event.path) in selected,
            'details':evidence.evidence_details(root,event)})
    return output


INPUT_EXTENSIONS = {'.pdf','.xlsx','.xls','.docx','.doc','.csv','.eml','.dxf','.sec','.md',
                    '.txt','.png','.jpg','.jpeg','.xml','.json','.ifc','.ies','.fcstd','.ply',
                    '.idf','.cc','.hh','.zip'}
INPUT_EXCLUDED = {'output','submission','tests','test','oracle','solutions','solution','__pycache__','venv','node_modules'}
SEED_FILES = ('openproject/WorkPackage.csv','openproject/Project.csv','openproject/Version.csv',
              'wiki_js/Page.csv','wiki_js/Comment.csv','nextcloud_browser/Folder.csv','nextcloud_browser/File.csv')


def task_context(root, task, report):
    """Embed only the task brief; inventory source files without reading their contents."""
    root=Path(root).resolve(); folder=root/task
    if folder.parent!=root or folder.resolve()!=folder or not folder.is_dir():
        raise ValueError('Unsafe task directory')
    result={'instruction':{'path':'instruction.md','text':None},'inputs':[]}
    for name in ('instruction.md','instructions.md'):
        p=folder/name
        if p.is_file() and not p.is_symlink():
            result['instruction']['path']=name
            with p.open('rb') as f: raw=f.read(256*1024+1)
            if len(raw)>256*1024:
                result['instruction']['note']='Original brief exceeds preview limit.'
            else:
                result['instruction']['text']=raw.decode('utf-8',errors='replace')
            break
    def add(p):
        if p.resolve()!=p or not p.is_relative_to(folder) or not stat.S_ISREG(p.lstat().st_mode):
            return
        rel=p.relative_to(folder).as_posix()
        result['inputs'].append({'path':rel,'bytes':p.stat().st_size,
                                 'href':quote(os.path.relpath(p,Path(report).resolve().parent),safe='/')})
    for base in (folder/'environment/files',folder/'environment/filesystem'):
        if not base.is_dir() or base.resolve()!=base: continue
        for path,dirs,files in os.walk(base,followlinks=False):
            path=Path(path)
            dirs[:]=[d for d in dirs if not d.startswith('.') and d.lower() not in INPUT_EXCLUDED
                     and not re.search(r'(?i)secret|private|credential|oracle',d) and not (path/d).is_symlink()]
            for name in files:
                if name.startswith('.') or re.search(r'(?i)token|password|credential|secret|api[_-]?key|oracle|solution|answer[_-]?key',name): continue
                if Path(name).suffix.lower() in INPUT_EXTENSIONS or name in ('controlDict','p_rgh','SHA256SUMS'):
                    add(path/name)
    for rel in SEED_FILES:
        p=folder/'environment/tools/.apps_data'/rel
        if p.is_file(): add(p)
    result['inputs'].sort(key=lambda x:x['path'])
    return result


GUIDE_LABELS = {
    'basis':('Establish the requirements basis','The saved register, freeze receipt or manifest establishes the review basis.'),
    'candidate':('Prepare a candidate','A candidate report was saved for an initial or revised attempt.'),
    'verify':('Check the candidate','Saved verification records report coverage, artifact integrity or native checks.'),
    'revise':('Compare attempts','A revision comparison or other revision record was saved. Inspect the recorded differences.'),
    'negative':('Challenge the verifier','A negative-control record belongs to an intentionally altered candidate; failure can be expected.'),
    'publish':('Publish and check the delivery','Publication evidence records the selected or delivered candidate and associated checks.'),
    'parent':('Independent parent review','Parent-review files record an independent recheck or disposition; this is not a reconstructed tool call.'),
    'continue':('Continue after a hold or app action','Continuation or application records document follow-up work.'),
    'other':('Retain other evidence','An auxiliary evidence record was retained.'),
}


def walkthrough(rows):
    """Consecutive stage/step groups in retained mtime order, not a fabricated action trace."""
    steps=[]
    for index,row in enumerate(rows):
        event=evidence.Event('',row['path'],0,row['kind'])
        step=evidence.loop_step(event)
        key=(row['stage'],step)
        if not steps or (steps[-1]['stage'],steps[-1]['step'])!=key:
            title,description=GUIDE_LABELS[step]
            steps.append({'stage':key[0],'step':step,'title':title,'description':description,
                          'source_type':'file mtime','first':row['timestamp'],'last':row['timestamp'],
                          'records':[],'statuses':{},'selected':False})
        group=steps[-1];group['records'].append(index);group['last']=row['timestamp']
        group['statuses'][row['status']]=group['statuses'].get(row['status'],0)+1
        group['selected']|=bool(row.get('selected'))
    return steps


import argparse
import base64
import hashlib
import json
from html import escape


def render_html(traces, observations, offset, contexts=None):
    payload={'states':STATES,'all_edges':transitions(traces),'tasks':{}}
    for task, events in traces.items():
        rows=observations.get(task,[])
        payload['tasks'][task]={'event_count':len(events),'runs':runs(events),
            'edges':transitions({task:events}),'evidence':rows,'walkthrough':walkthrough(rows),
            'context':(contexts or {}).get(task,{'instruction':{'path':'instruction.md','text':None},'inputs':[]}),
            'logger_errors':sum(e.state=='error' for e in events),
            'negative_durations':sum(e.duration_s is not None and e.duration_s<0 for e in events)}
    folder=Path(__file__).resolve().parent
    template=(folder/'agent_trace_flow_template.html').read_text(encoding='utf-8')
    script=(folder/'agent_trace_flow.js').read_text(encoding='utf-8')
    digest=base64.b64encode(hashlib.sha256(script.encode('utf-8')).digest()).decode('ascii')
    return (template.replace('__SCRIPT_HASH__',digest).replace('__OFFSET__',escape(offset))
            .replace('__SCRIPT__',script).replace('__DATA__',escape(json.dumps(payload,ensure_ascii=True,allow_nan=False,separators=(',',':')),quote=True)))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tasks-root',type=Path,default=Path(__file__).resolve().parents[2]/'ple'/'tasks')
    parser.add_argument('--trace-root',type=Path,required=True,help='Hermes delegation live transcript directory (read-only)')
    parser.add_argument('--log-offset',required=True,help='Explicit source log timezone offset, e.g. +08:00')
    parser.add_argument('--batch',action='append',help='Exact delegation batch ID; repeat to restrict run')
    parser.add_argument('--task',action='append',help='Exact task name; repeatable')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        root=args.tasks_root.resolve(); logs=args.trace_root.resolve(); output=args.output.resolve()
        log_timezone(args.log_offset)
        if output.is_relative_to(root) or output.is_relative_to(logs) or args.output.suffix.lower()!='.html':
            raise ValueError('New .html output must be outside tasks and transcript directories')
        if args.output.exists() or args.output.is_symlink():
            raise ValueError('Output already exists; choose a fresh path')
        events=evidence.scan(root,'v2',args.task)
        tasks=sorted({event.task for event in events})
        if not tasks:
            raise ValueError('No retained v2 evidence')
        traces=load_traces(logs,tasks,args.log_offset,args.batch)
        observations=evidence_records(root,'v2',traces)
        contexts={task:task_context(root,task,output) for task in tasks}
        page=render_html(traces,observations,args.log_offset,contexts)
        output.parent.mkdir(parents=True,exist_ok=True)
        with output.open('x',encoding='utf-8') as file:
            file.write(page)
        print(f'Wrote {output}: {len(traces)} tasks; {sum(map(len,traces.values()))} recorded log events; '
              f'{sum(e["count"] for e in transitions(traces))} observed transitions; {sum(map(len,observations.values()))} evidence observations')
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
