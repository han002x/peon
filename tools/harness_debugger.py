"""One-diagram harness debugger; historical and recorded provenance are distinct."""
from datetime import datetime
from pathlib import Path
from functools import lru_cache
import argparse
import base64
import hashlib
import importlib.util
import json
import os
import re
import stat
from html import escape

if __package__:
    from . import evidence_timeline as ev
    from . import agent_trace_flow as traces
else:
    import evidence_timeline as ev
    import agent_trace_flow as traces


def empty_context():
    return {'instruction': {'path': 'instruction.md', 'text': None}, 'inputs': []}


def selected_report(records):
    selected = [r['path'] for r in records if r.get('selected')]
    return selected[0] if len(selected) == 1 else None


def edge(source, target, kind, label):
    return {'from': source, 'to': target, 'kind': kind, 'label': label}


def log_ref(event, association):
    return {**event.as_dict(), 'association': association}


def historical_graph(task, run, records, log_events):
    """Group retained observations; these are not verified execution spans."""
    steps = []
    edges = []
    log_events = list(log_events)
    associated = set()
    if any(x.task != task for x in log_events):
        raise ValueError('Foreign task log record')
    for i, group in enumerate(traces.walkthrough(records), 1):
        rows = [records[j] for j in group['records']]
        t0 = datetime.fromisoformat(group['first'].replace('Z', '+00:00')).timestamp()
        t1 = datetime.fromisoformat(group['last'].replace('Z', '+00:00')).timestamp()
        indices = [j for j, x in enumerate(log_events) if t0-60 <= x.epoch_s <= t1+60]
        associated.update(indices)
        nearby = [log_ref(log_events[j], 'approximate ±60 s window') for j in indices]
        statuses = [r['status'] for r in rows]
        status = next((s for s in ('fail', 'unresolved', 'unreadable', 'pass') if s in statuses), 'recorded')
        stage = group['stage']
        n = {'id': f'history:{i}', 'attempt': stage if stage not in ('setup', 'other') else 'basis',
             'action': group['step'], 'order': i, 'actor': 'unattributed',
             'timestamp': group['first'], 'finish': group['last'], 'provenance': 'historical-mtime',
             'status': status, 'gate_status': None, 'inputs': None, 'outputs': None,
             'evidence': rows, 'log_refs': nearby, 'log_refs_total': len(nearby),
             'missing': ['Exact input/output boundaries not recorded', 'Causal dependencies not recorded']}
        if not nearby:
            n['missing'].append('No timestamp-near worker log record')
        if steps:
            edges.append(edge(steps[-1]['id'], n['id'], 'approximate', 'Next retained file observation'))
        steps.append(n)
    unassociated = [log_ref(x, 'unassociated retained log record')
                    for j, x in enumerate(log_events) if j not in associated]
    if unassociated:
        steps.append({'id': 'gap:unassociated-logs', 'attempt': 'unlinked', 'action': 'other',
                      'actor': 'unknown', 'order': len(steps)+1, 'timestamp': unassociated[0]['timestamp'],
                      'provenance': 'gap', 'status': 'unknown', 'gate_status': None,
                      'inputs': None, 'outputs': None, 'evidence': [], 'log_refs': unassociated,
                      'log_refs_total': len(unassociated),
                      'missing': ['Retained worker log records outside every approximate evidence window; no step association known']})
    return {'task': task, 'run': run, 'context': empty_context(), 'steps': steps,
            'edges': edges, 'selected_coverage': selected_report(records)}


def journal_graph(task, run, streams):
    """Normalize lifecycle events without inferring inter-stream dependency."""
    nodes = {}
    edges = []
    for actor, rows in sorted(streams.items()):
        last = None
        for seq, row in enumerate(rows, 1):
            validate_row(row)
            if (row['schema'], row['run'], row['task'], row['actor'], row['seq']) != (1, run, task, actor, seq):
                raise ValueError('Journal scope or sequence mismatch')
            ident = row['step_id']
            stamp = row['time_utc']
            source = actor + ' journal stream'
            ref = {'source': source, 'line': seq, 'timestamp': stamp, 'role': row['event'],
                   'tool': '', 'association': 'recorded lifecycle event (stream sequence)'}
            if row['event'] == 'start':
                if ident in nodes:
                    raise ValueError('Duplicate step')
                nodes[ident] = {'id': ident, 'attempt': row['attempt'], 'action': row['action'],
                                'actor': actor, 'timestamp': stamp, 'start': stamp,
                                'provenance': 'recorded', 'status': 'running', 'gate_status': None,
                                'inputs': row['inputs'], 'outputs': None, 'evidence': [], 'log_refs': [ref],
                                'source': source, 'missing': ['Finish not recorded'], 'depends_on': row['depends_on'], 'seq': seq}
                if last is not None:
                    edges.append(edge(last, ident, 'order', 'Observed actor order'))
                last = ident
            elif row['event'] == 'finish':
                n = nodes.get(ident)
                if n is None or 'finish' in n or any(n[k] != row[k] for k in ('actor', 'attempt', 'action', 'depends_on')):
                    raise ValueError('Orphan or mismatched finish')
                n.update(status=row['status'], gate_status=row['gate_status'], outputs=row['outputs'],
                         finish=stamp, finish_seq=seq, exit_code=row['exit_code'],
                         duration_ms=row['duration_ms'], missing=[])
                n['log_refs'].append(ref)
            else:
                raise ValueError('Unknown lifecycle marker')
    for n in nodes.values():
        for dep in n['depends_on']:
            if dep in nodes and dep != n['id']:
                edges.append(edge(dep, n['id'], 'dependency', 'Recorded dependency'))
            else:
                n['missing'].append('Dependency not recorded: ' + dep)
        if n['inputs'] is None:
            n['missing'].append('Input references not recorded')
        if n['outputs'] is None:
            n['missing'].append('Output references not recorded')
    check_dependency_cycles(nodes, edges)
    steps = sorted(nodes.values(), key=lambda n: (datetime.fromisoformat(n['timestamp'].replace('Z', '+00:00')), n['actor'], n['seq']))
    for i, n in enumerate(steps, 1):
        n['order'] = i
    return {'task': task, 'run': run, 'context': empty_context(), 'steps': steps,
            'edges': edges, 'selected_coverage': None}


def check_dependency_cycles(nodes, edges):
    indegree = dict.fromkeys(nodes, 0)
    following = {n: [] for n in nodes}
    for e in edges:
        if e['kind'] == 'dependency':
            following[e['from']].append(e['to'])
            indegree[e['to']] += 1
    ready = [n for n, degree in indegree.items() if degree == 0]
    visited = 0
    while ready:
        n = ready.pop()
        visited += 1
        for target in following[n]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if visited != len(nodes):
        raise ValueError('Recorded dependency cycle; inspect journal')


@lru_cache(maxsize=1)
def shared_journal():
    path = Path(__file__).resolve().parents[1] / 'my-harness' / 'trace_journal.py'
    spec = importlib.util.spec_from_file_location('shared_harness_journal', path)
    if spec is None or spec.loader is None:
        raise ValueError('Shared journal validator unavailable')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_row(row):
    shared_journal().validate_record(row)


def attach_records(graph, records, context, task_root=None):
    """Bind saved report detail only when the explicitly recorded bytes match."""
    graph['context'] = context
    by_path = {r['path']: r for r in records}
    linked = set()
    for n in graph['steps']:
        for field in ('inputs', 'outputs'):
            if n[field] is None:
                continue
            # Do not mutate original lifecycle rows or recorded file-reference dicts.
            n[field] = [dict(ref) for ref in n[field]]
            for ref in n[field]:
                match = None
                if task_root is not None:
                    try:
                        current = shared_journal().refs(task_root, [ref['path']])[0]
                        match = current['sha256'] == ref['sha256'] and current['bytes'] == ref['bytes']
                    except (OSError, ValueError):
                        pass
                ref['current_match'] = match
                if match is True and ref['path'] in by_path:
                    r = by_path[ref['path']]
                    if r not in n['evidence']:
                        n['evidence'].append(r)
                elif match is False:
                    n['missing'].append('File changed since recorded: ' + ref['path'])
                elif match is None:
                    n['missing'].append('Current file unavailable or not verified: ' + ref['path'])
        linked.update(r['path'] for r in n['evidence'])
    leftovers = [r for r in records if r['path'] not in linked]
    if leftovers:
        graph['steps'].append({'id': 'gap:unlinked', 'attempt': 'unlinked', 'action': 'other',
                               'order': len(graph['steps']) + 1, 'actor': 'unknown',
                               'timestamp': leftovers[0]['timestamp'], 'provenance': 'gap',
                               'status': 'unknown', 'gate_status': None, 'inputs': None, 'outputs': None,
                               'evidence': leftovers, 'log_refs': [],
                               'missing': ['No explicit journal reference binds these files to a step']})
    graph['selected_coverage'] = selected_report(records)
    return graph


def read_bounded(path, limit):
    path = Path(path).absolute()
    if path.resolve() != path:
        raise ValueError('Unsafe trace source')
    # Walk directory descriptors without following symlinks, also guarding against
    # path replacement between validation and open. Never block on a named pipe.
    try:
        directory = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for part in path.parts[1:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                os.close(directory)
                directory = child
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        finally:
            os.close(directory)
        with os.fdopen(fd, 'rb') as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
                raise ValueError('Unsafe or oversized trace source')
            data = f.read(limit + 1)
    except OSError as exc:
        raise ValueError('Invalid trace source') from exc
    if len(data) > limit:
        raise ValueError('Trace source exceeds bounded read limit')
    return data.decode('utf-8')


def parse_row(line):
    def unique_pairs(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError('Duplicate journal JSON key')
            result[k] = v
        return result
    if len(line.encode('utf-8')) > 18000:
        raise ValueError('Journal record exceeds size limit')
    row = json.loads(line, object_pairs_hook=unique_pairs)
    validate_row(row)
    return row


def load_direct_log(path, task, run):
    """Import only the existing relay's anchored structured journal messages."""
    prefix = 'harness: HARNESS_STEP_V1 '
    shared_journal().token(task)
    shared_journal().token(run)
    rows = []
    for line in read_bounded(path, 32 * 1024 * 1024).splitlines():
        if not line.startswith(prefix):
            continue
        row = parse_row(line[len(prefix):])
        if (row['run'], row['task'], row['actor'], row['seq']) != ('local', 'task', 'worker', len(rows)+1):
            raise ValueError('Missing, duplicate or foreign Pi trace record')
        rows.append({**row, 'task': task, 'run': run})
    if not rows:
        raise ValueError('No retained Pi workflow journal markers')
    streams = {'worker': rows}
    journal_graph(task, run, streams)  # reject invalid lifecycle before returning imported rows
    return streams


def collect_records(root, run, task):
    try:
        events = ev.scan(root, run, [task])
    except ValueError as exc:
        if str(exc) == f'{task}: no retained {run} evidence observations':
            return []
        raise
    selected = ev.selected_reports(root, run, events)
    rows = []
    for e in events:
        status, count, version = ev.summarize(root, e)
        rows.append({'source_type': 'file mtime', 'timestamp': ev.timestamp(e.mtime_ns),
                     'path': e.path, 'stage': ev.stage_for(e.path), 'kind': e.kind,
                     'status': status, 'coverage': count, 'version': version,
                     'selected': (task, e.path) in selected, 'details': ev.evidence_details(root, e)})
    return rows


def load_journals(root, run, task):
    if not re.fullmatch(r'v[1-9]\d*', run) or Path(task).name != task or task in ('', '.', '..'):
        raise ValueError('Invalid run or task scope')
    folder = Path(root).resolve() / task / (run + '_evidence') / 'events'
    streams = {}
    if folder.resolve() != folder:
        raise ValueError('Unsafe journal directory')
    if not folder.exists():
        return streams
    if not folder.is_dir():
        raise ValueError('Invalid journal directory')
    for p in sorted(folder.glob('*.jsonl')):
        actor = shared_journal().token(p.stem)
        text = read_bounded(p, 16 * 1024 * 1024)
        if text and not text.endswith('\n'):
            raise ValueError('Incomplete journal line')
        streams[actor] = [parse_row(line) for line in text.splitlines()]
        shared_journal().validate_stream(streams[actor], (run, task, actor))
    return streams


def render(graphs, run):
    here = Path(__file__).resolve().parent
    template = (here / 'harness_debugger.html').read_text(encoding='utf-8')
    script = (here / 'harness_debugger.js').read_text(encoding='utf-8')
    digest = base64.b64encode(hashlib.sha256(script.encode('utf-8')).digest()).decode('ascii')
    data = escape(json.dumps({'run': run, 'tasks': graphs}, ensure_ascii=True,
                             allow_nan=False, separators=(',', ':')), quote=True)
    replacements = {'__HASH__': digest, '__SCRIPT__': script, '__DATA__': data}
    return re.sub(r'__HASH__|__SCRIPT__|__DATA__', lambda m: replacements[m.group()], template)


def build_graphs(root, run, tasks, out, trace_root=None, offset='+08:00', direct_log=None):
    """Data-only entry point; same scope and evidence rules used by the CLI."""
    root = Path(root).resolve()
    available = {x.name: x for x in root.iterdir() if x.is_dir() and not x.is_symlink() and not x.name.startswith('.')}
    names = sorted(set(tasks or available))
    if set(names) - available.keys():
        raise ValueError('Unknown task')
    if direct_log and (not tasks or len(tasks) != 1 or trace_root):
        raise ValueError('--direct-log requires exactly one --task and no --trace-root')
    if trace_root and run != 'v2':
        raise ValueError('--trace-root is only for historical v2 worker logs')
    items = {}
    for name in names:
        streams = load_direct_log(direct_log, name, run) if direct_log else load_journals(root, run, name)
        evidence_dir = available[name] / (run + '_evidence')
        if evidence_dir.is_symlink():
            raise ValueError('Unsafe evidence directory')
        observations = collect_records(root, run, name) if evidence_dir.is_dir() else []
        if any(streams.values()) or observations:
            items[name] = (streams, observations)
    if not items or (tasks and set(items) != set(names)):
        raise ValueError('Missing requested run evidence or journal')
    historical = [name for name, (streams, _) in items.items() if not any(streams.values())]
    logs = traces.load_traces(trace_root, historical, offset) if trace_root and historical else {}
    graphs = {}
    for name, (streams, observations) in items.items():
        if any(streams.values()):
            g = journal_graph(name, run, streams)
            for n in g['steps']:
                if direct_log:
                    n['provenance'] = 'recorded-pi-export'
                    n['source'] = 'harness.log (structured markers only)'
                else:
                    n['source'] = f"{run}_evidence/events/{n['actor']}.jsonl"
                for ref in n['log_refs']:
                    ref['source'] = n['source'] if not direct_log else n['source'] + ' — marker sequence, not log line'
        else:
            g = historical_graph(name, run, observations, logs.get(name, []))
        graphs[name] = attach_records(g, observations, traces.task_context(root, name, out), available[name])
    return graphs


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tasks-root', type=Path, default=Path(__file__).resolve().parents[1] / 'ple/tasks')
    p.add_argument('--run', default='v2')
    p.add_argument('--task', action='append')
    p.add_argument('--trace-root', type=Path)
    p.add_argument('--log-offset', default='+08:00')
    p.add_argument('--direct-log', type=Path)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(argv)
    try:
        root = a.tasks_root.resolve()
        out = a.output.resolve()
        if (out.is_relative_to(root) or (a.trace_root and out.is_relative_to(a.trace_root.resolve()))
                or a.output.exists() or a.output.is_symlink() or out != a.output.absolute()
                or out.suffix.lower() != '.html'):
            raise ValueError('Choose new HTML outside task and trace roots')
        if not re.fullmatch(r'v[1-9]\d*', a.run):
            raise ValueError('Invalid run')
        if a.trace_root:
            traces.log_timezone(a.log_offset)
        graphs = build_graphs(root, a.run, a.task, out, a.trace_root, a.log_offset, a.direct_log)
        page = render(graphs, a.run)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('x', encoding='utf-8') as f:
            f.write(page)
        print(f'Wrote {out}: {len(graphs)} tasks; {sum(len(g["steps"]) for g in graphs.values())} steps')
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as e:
        p.error(str(e))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
