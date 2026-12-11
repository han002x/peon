"""Read-only visualization of saved engineering evidence milestones."""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import stat


@dataclass(frozen=True)
class Event:
    task: str
    path: str
    mtime_ns: int
    kind: str


# Filenames are explicit, never a generic *.json / *.log crawl.
KINDS = {
    'basis.json': 'basis', 'register-receipt.json': 'freeze',
    'artifact_manifest.json': 'manifest',
    'candidate.json': 'candidate', 'candidate-parent-disposition.json': 'candidate',
    'coverage.json': 'coverage', 'coverage-report.json': 'coverage',
    'coverage.stdout': 'coverage', 'coverage-parent-disposition.json': 'coverage',
    'artifact.json': 'artifact', 'artifacts.json': 'artifact',
    'artifact-report.json': 'artifact', 'artifacts-report.json': 'artifact',
    'artifact.stdout': 'artifact', 'artifacts.stdout': 'artifact',
    'comparison.json': 'comparison', 'comparison-corrected-checker.json': 'comparison',
    'native.json': 'native', 'native-validation.json': 'native',
    'native-validate.json': 'native', 'native-xlsx.json': 'native',
    'native-disposition.json': 'native', 'native-parser-disposition.json': 'native',
    'native-artifact-disposition.json': 'native', 'native-artifact-review.json': 'native',
    'live_app.json': 'app-readback', 'app_comparison.json': 'app-readback',
    'live_exact.json': 'app-readback', 'filing.json': 'app-readback',
    'app_before.json': 'app-readback', 'summary.json': 'summary',
    'approved_continuation.md': 'continuation',
}
SKIP_DIRS = {'venv', '__pycache__', 'node_modules', 'extracted', 'render',
             'delivery', 'source_text', 'rebuild', 'input', 'source', 'environment', 'tests'}


def kind_for(name):
    if re.fullmatch(r'comparison_revision[1-9]\d*\.json', name):
        return 'comparison'
    return KINDS.get(name)


def regular(path):
    return stat.S_ISREG(path.lstat().st_mode)


def scan(root, run='v2', tasks=None):
    root = Path(root)
    if not root.is_dir() or not re.fullmatch(r'v[1-9]\d*', run):
        raise ValueError('Expected existing tasks root and run vN (e.g. v2)')
    available = {p.name: p for p in root.iterdir()
                 if p.is_dir() and not p.is_symlink() and not p.name.startswith('.')}
    names = sorted(set(tasks) if tasks else available)
    unknown = set(names) - available.keys()
    if unknown:
        raise ValueError('Unknown task: ' + ', '.join(sorted(unknown)))
    events = []
    for name in names:
        start = len(events)
        evidence = available[name] / (run + '_evidence')
        if not evidence.is_dir() or evidence.is_symlink():
            if tasks:
                raise ValueError(f'{name}: no retained {run}_evidence directory')
            continue
        for base, dirs, files in os.walk(evidence, followlinks=False):
            base = Path(base)
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS
                             and not d.startswith('.') and not (base / d).is_symlink())
            for filename in files:
                kind = kind_for(filename)
                if kind is None:
                    continue
                path = base / filename
                try:
                    st = path.lstat()
                except FileNotFoundError:
                    continue  # running task may have moved the record
                if not stat.S_ISREG(st.st_mode):
                    continue
                events.append(Event(name, path.relative_to(available[name]).as_posix(),
                                    st.st_mtime_ns, kind))
        if tasks and len(events) == start:
            raise ValueError(f'{name}: no retained {run} evidence observations')
    return sorted(events, key=lambda e: (e.mtime_ns, e.task, e.path))



def stage_for(path):
    parts = [p.lower().replace('-', '_') for p in Path(path).parts[1:]]
    if any(re.search(r'(^|_)negative(?:_|\d|$)', p) for p in parts):
        return 'negative control'
    if any(p.startswith('approved_') for p in parts):
        return 'approved continuation'
    if any(p.startswith('parent_') or p == 'parent' for p in parts):
        return 'parent review'
    if any(p in ('app_before', 'app_applied', 'live_app') for p in parts):
        return 'application'
    if any('publish' in p or p == 'publication' for p in parts):
        return 'publication'
    for p in parts:
        m = re.search(r'(?:^|_)revision_?(\d+)(?:_|\.|$)', p)
        if m:
            return 'revision ' + m.group(1)
    if any(re.search(r'(?:^|_)initial(?:_|$)', p) for p in parts):
        return 'initial'
    if len(parts) == 1 and parts[0] in ('basis.json', 'register_receipt.json',
                                        'artifact_manifest.json'):
        return 'setup'
    return 'other'


FLOW_STEPS = {
    'basis': ('Basis & freeze', 12, 18),
    'candidate': ('Candidate', 280, 18),
    'verify': ('Verify & gates', 548, 18),
    'negative': ('Negative control', 12, 146),
    'revise': ('Compare / revise', 280, 146),
    'publish': ('Publish candidate', 548, 146),
    'other': ('Other records', 12, 274),
    'continue': ('Continuation / app', 280, 274),
    'parent': ('Parent review', 548, 274),
}


def loop_step(event):
    """Assign each observation to one conceptual workflow step, not a causal trace."""
    stage = stage_for(event.path)
    by_stage = {'negative control': 'negative', 'approved continuation': 'continue',
                'application': 'continue', 'parent review': 'parent', 'publication': 'publish'}
    if stage in by_stage:
        return by_stage[stage]
    if event.kind in ('basis', 'freeze', 'manifest'):
        return 'basis'
    if event.kind == 'candidate':
        return 'candidate'
    if event.kind in ('coverage', 'artifact', 'native'):
        return 'verify'
    if event.kind == 'comparison' or stage.startswith('revision '):
        return 'revise'
    if event.kind in ('app-readback', 'continuation'):
        return 'continue'
    return 'other'


import json
import math

MAX_BYTES = 32 * 1024 * 1024
GATE_KINDS = {'freeze', 'coverage', 'artifact', 'comparison'}
GATE_STATES = {'pass', 'fail', 'unresolved'}


def read_evidence_json(root, event, max_bytes=MAX_BYTES):
    root = Path(root).resolve()
    path = root / event.task / event.path
    try:
        # Reject a swapped-out symlink (including an ancestor nested under root).
        if not path.is_relative_to(root) or path.resolve() != path or not regular(path) or path.stat().st_size > max_bytes:
            return None
        with path.open('rb') as f:
            raw = f.read(max_bytes + 1)
        if len(raw) > max_bytes:
            return None
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, TypeError, RecursionError):
        return None


def summarize(root, event, max_bytes=MAX_BYTES):
    if event.kind not in GATE_KINDS:
        return 'recorded', '', ''
    try:
        data = read_evidence_json(root, event, max_bytes)
        if not isinstance(data, dict) or data.get('status') not in GATE_STATES:
            return 'unreadable', '', ''
        result = data['status']
        count = version = ''
        if event.kind == 'coverage':
            m = data.get('mandatory', {})
            if not isinstance(m, dict):
                return 'unreadable', '', ''
            passed, total = m.get('passed'), m.get('total')
            if type(passed) is not int or type(total) is not int or not 0 <= passed <= total:
                return 'unreadable', '', ''
            buckets = [m.get(k) for k in ('failed', 'unresolved', 'missing')]
            if not all(isinstance(b, list) for b in buckets):
                return 'unreadable', '', ''
            if passed + sum(len(b) for b in buckets if isinstance(b, list)) != total:
                return 'unreadable', '', ''
            count = f'{passed}/{total}'
            v = data.get('candidate_version')
            if isinstance(v, str) and re.fullmatch(r'[\w. -]{1,80}', v):
                version = v
        return result, count, version
    except (OSError, ValueError, TypeError, RecursionError):
        return 'unreadable', '', ''


DETAIL_LIMIT = 400
DETAIL_KINDS = GATE_KINDS | {'basis', 'candidate', 'manifest', 'native', 'summary'}


def safe_label(value):
    return value if isinstance(value, str) and re.fullmatch(r'[\w. /%+*^(),:°²³-]{1,160}', value) else None


def numeric(value):
    return type(value) in (bool, int) or (type(value) is float and math.isfinite(value))


def slim_row(row):
    """Structured fields only: exclude free-form source, evidence and bindings."""
    if not isinstance(row, dict):
        return {}
    result = {}
    for key in ('id', 'requirement_id', 'kind', 'unit', 'observed_unit'):
        if (value := safe_label(row.get(key))) is not None:
            result[key] = value
    if isinstance(row.get('status'), str) and row['status'] in GATE_STATES | {'missing', 'numeric', 'manual'}:
        result['status'] = row['status']
    if row.get('operator') in ('<', '<=', '>', '>=', '==', '!=', 'eq', 'le', 'ge', 'lt', 'gt'):
        result['operator'] = row['operator']
    for key in ('mandatory', 'observed', 'limit', 'lower', 'upper', 'min', 'max', 'tolerance', 'value'):
        if numeric(row.get(key)):
            result[key] = row[key]
    if isinstance(row.get('expected'), dict):
        result['expected'] = slim_row({k: v for k, v in row['expected'].items() if k != 'expected'})
    path = row.get('path')
    if (isinstance(path, str) and safe_label(path) and not Path(path).is_absolute()
            and '..' not in Path(path).parts and ':' not in path):
        result['path'] = path
    if isinstance(row.get('sha256'), str) and re.fullmatch(r'[0-9a-f]{64}', row['sha256']):
        result['sha256'] = row['sha256']
    return result


def evidence_details(root, event):
    if event.kind not in DETAIL_KINDS:
        return {'note': 'Metadata only: application records and narratives are not embedded.'}
    data = read_evidence_json(root, event)
    if data is None:
        return {'note': 'Report unavailable, invalid or too large.'}
    details = {}
    for key in ('version', 'candidate_version', 'status'):
        if (value := safe_label(data.get(key))) is not None:
            details[key] = value
    if isinstance(data.get('basis_sha256'), str) and re.fullmatch(r'[0-9a-f]{64}', data['basis_sha256']):
        details['basis_sha256'] = data['basis_sha256']
    for key in ('mandatory', 'optional'):
        if isinstance(data.get(key), dict):
            block = data[key]
            subset = {k: block[k] for k in ('total', 'checked', 'passed') if type(block.get(k)) is int}
            for field in ('failed', 'unresolved', 'missing', 'resolved', 'remaining', 'newly_failing', 'current_failed', 'current_unresolved'):
                if isinstance(block.get(field), list):
                    subset[field] = [v for x in block[field][:DETAIL_LIMIT] if (v := safe_label(x)) is not None]
            details[key] = subset
    if event.kind in {'freeze', 'comparison'}:
        for key in ('mandatory_ids', 'optional_ids', 'versions'):
            if isinstance(data.get(key), list):
                details[key] = [v for x in data[key][:DETAIL_LIMIT] if (v := safe_label(x)) is not None]
    for key in ('requirements', 'checks', 'results', 'files'):
        if isinstance(data.get(key), list):
            rows = data[key]
            details[key] = [result for row in rows[:DETAIL_LIMIT] if (result := slim_row(row))]
            details[key + '_total'] = len(rows)
    for key in ('ok', 'valid', 'render_ok', 'page_count', 'verifier_exit', 'coverage_exit', 'artifact_exit', 'native_exit', 'render_exit'):
        if numeric(data.get(key)):
            details[key] = data[key]
    return details or {'note': 'No supported structured fields; use the saved evidence file for further detail.'}


import csv
import io


def selected_reports(root, run, events):
    if not re.fullmatch(r'v[1-9]\d*', run):
        raise ValueError('Invalid run')
    matches = {(e.task, e.path) for e in events if e.kind == 'coverage'
               and e.path.startswith(run + '_evidence/')}
    path = Path(root).parent / (run + '_run_summary.csv')
    try:
        if not regular(path) or path.stat().st_size > MAX_BYTES:
            return set()
        with path.open('rb') as f:
            raw = f.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return set()
        rows = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        if not {'task', 'coverage_report'}.issubset(rows.fieldnames or []):
            return set()
        # Ignore summary totals, notes, and hashes; only the exact observed path is meaningful here.
        seen = {}
        duplicates = set()
        for row in rows:
            task, report = row.get('task'), row.get('coverage_report')
            if task in seen:
                duplicates.add(task)
            seen[task] = report
        return {(t, p) for t, p in seen.items() if t not in duplicates and (t, p) in matches}
    except (OSError, UnicodeError, csv.Error):
        return set()


from datetime import datetime, timezone
from html import escape
import base64
import hashlib

CSS = '''
:root { color-scheme: light dark; font: 15px system-ui, sans-serif; }
body { max-width: 1600px; margin: 1.5rem auto; padding: 0 1.2rem; line-height: 1.45; }
header { border-bottom: 1px solid #888; margin-bottom: 1.5rem; }
.legend, .muted { opacity: .85; }
.task-timeline { margin: 1.5rem 0 2rem; }
.task-timeline h2 { font-size: 1.25rem; overflow-wrap: anywhere; }
.timeline { list-style: none; margin: 0; padding: 0 0 0 1.2rem; border-left: 3px solid #888; }
.event { position: relative; border: 1px solid #888; border-left: 5px solid #888;
         border-radius: .5rem; margin: 0 0 .8rem; padding: .8rem 1rem; }
.event::before { content: ''; position: absolute; left: -1.65rem; top: 1.3rem;
                 width: .65rem; height: .65rem; border-radius: 50%; background: #888; }
.pass { border-left-color: #269b63; } .fail { border-left-color: #d04343; }
.unresolved, .unreadable { border-left-color: #d18b23; }
.selected { outline: 2px solid #4f8ee1; }
.badge { font-weight: 700; font-size: .85rem; border: 1px solid currentColor;
         border-radius: .25rem; padding: .1rem .35rem; margin-left: .4rem; }
.path { overflow-wrap: anywhere; font-family: ui-monospace, monospace; font-size: .9rem; }
.time { font-variant-numeric: tabular-nums; font-size: .95rem; }
.filters { display: flex; flex-wrap: wrap; align-items: end; gap: .65rem; margin: 1rem 0; }
.filters label { display: flex; flex-direction: column; font-size: .85rem; font-weight: 600; }
.filters select, .filters input, .filters button { font: inherit; padding: .35rem .5rem; max-width: 100%; }
.filters .checkbox { flex-direction: row; align-items: center; gap: .25rem; }
.layout { display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(290px, 1fr); gap: 1.4rem; align-items: start; }
.timeline-list { min-width: 0; }
.flow-card { border: 1px solid #888; border-radius: .65rem; padding: .85rem; margin: .5rem 0 1.5rem; }
.flow-card h2 { margin: 0 0 .2rem; font-size: 1.2rem; }
.flow-card p { margin: .35rem 0; font-size: .9rem; }
.flow-svg { width: 100%; height: auto; display: block; margin: .5rem 0; font-family: system-ui, sans-serif; }
.flow-node { cursor: pointer; }
.flow-node rect { fill: color-mix(in srgb, currentColor 5%, transparent); stroke: currentColor; stroke-opacity: .55; stroke-width: 1.5; }
.flow-node.active rect { stroke: #4f8ee1; stroke-opacity: 1; stroke-width: 3; fill: color-mix(in srgb, #4f8ee1 16%, transparent); }
.flow-node:focus { outline: none; }
.flow-node:focus rect { stroke: #4f8ee1; stroke-width: 3; }
.flow-node.empty { opacity: .48; }
.flow-title { font-size: 15px; font-weight: 650; fill: currentColor; pointer-events: none; }
.flow-count { font-size: 13px; fill: currentColor; pointer-events: none; }
.flow-edge { fill: none; stroke: currentColor; stroke-opacity: .65; stroke-width: 1.8; }
.flow-edge.optional { stroke-dasharray: 5 4; }
.edge-label { font-size: 11px; fill: currentColor; }
.event { cursor: pointer; }
.event button { font: inherit; border: 1px solid #888; border-radius: .25rem; padding: .25rem .5rem; margin-top: .4rem; cursor: pointer; }
.event.active { background: color-mix(in srgb, #4f8ee1 13%, transparent); box-shadow: inset 0 0 0 1px #4f8ee1; }
.evidence-panel { position: sticky; top: 1rem; min-width: 0; border: 1px solid #888; border-radius: .6rem; padding: 1rem; }
.evidence-panel h2 { margin: 0 0 .5rem; font-size: 1.15rem; }
.evidence-panel pre { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 65vh; overflow-y: auto; border-top: 1px solid #888; padding-top: .6rem; margin-bottom: 0; font-size: .85rem; tab-size: 2; }
@media (max-width: 700px) { .layout { grid-template-columns: minmax(0, 1fr); } .evidence-panel { position: static; grid-row: 1; } .evidence-panel pre { max-height: 45vh; } }
[hidden] { display: none !important; }
'''


SCRIPT = '''
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const form = byId('filters');
  const groups = Array.from(document.querySelectorAll('.task-timeline'));
  const rows = Array.from(document.querySelectorAll('.event'));
  const fields = ['task', 'stage', 'kind', 'status'];
  const flowNodes = Array.from(document.querySelectorAll('[data-flow-node]'));
  let active = null;
  function select(row) {
    if (active) {
      active.classList.remove('active');
      active.querySelector('button').setAttribute('aria-pressed', 'false');
    }
    active = row;
    if (!row) {
      byId('evidence-title').textContent = 'Choose an observation';
      byId('evidence-path').textContent = '';
      byId('evidence-meta').textContent = '';
      byId('evidence-data').textContent = 'No matching evidence.';
      return;
    }
    row.classList.add('active');
    row.querySelector('button').setAttribute('aria-pressed', 'true');
    const data = JSON.parse(row.dataset.evidence);
    byId('evidence-title').textContent = data.task;
    byId('evidence-path').textContent = data.path;
    byId('evidence-meta').textContent = [data.timestamp, data.stage, data.kind, data.status, data.coverage, data.selected ? 'SELECTED' : ''].filter(Boolean).join(' · ');
    byId('evidence-data').textContent = JSON.stringify(data.details, null, 2);
    byId('evidence-data').scrollTop = 0;
  }
  function filter() {
    const query = byId('filter-query').value.trim().toLowerCase();
    const onlySelected = byId('filter-selected').checked;
    const loop = byId('filter-loop').value;
    const counts = Object.fromEntries(flowNodes.map(node => [node.dataset.flowNode, 0]));
    let visible = 0;
    for (const row of rows) {
      const matches = fields.every(field => {
        const value = byId('filter-' + field).value;
        return !value || row.dataset[field] === value;
      });
      const context = matches && (!onlySelected || row.dataset.selected === 'true') &&
                     (!query || row.textContent.toLowerCase().includes(query));
      if (context) counts[row.dataset.loop]++;
      row.hidden = !(context && (!loop || row.dataset.loop === loop));
      if (!row.hidden) visible++;
    }
    let taskCount = 0;
    for (const group of groups) {
      const n = group.querySelectorAll('.event:not([hidden])').length;
      group.hidden = n === 0;
      group.querySelector('.group-count').textContent = `${n} visible`;
      if (n) taskCount++;
    }
    byId('filter-count').textContent = `${visible} of ${rows.length} observations · ${taskCount} tasks`;
    byId('no-results').hidden = visible !== 0;
    for (const node of flowNodes) {
      const key = node.dataset.flowNode;
      node.dataset.count = String(counts[key]);
      node.querySelector('.flow-count').textContent = `${counts[key]} observations`;
      node.classList.toggle('active', loop === key);
      node.classList.toggle('empty', counts[key] === 0);
      node.setAttribute('aria-pressed', String(loop === key));
    }
    if (!active || active.hidden) {
      select(rows.find(row => !row.hidden && row.dataset.selected === 'true') || rows.find(row => !row.hidden) || null);
    }
  }
  form.addEventListener('submit', e => e.preventDefault());
  form.addEventListener('input', filter);
  form.addEventListener('change', filter);
  byId('filter-reset').addEventListener('click', () => { form.reset(); filter(); });
  for (const node of flowNodes) {
    function toggle() {
      const control = byId('filter-loop');
      control.value = control.value === node.dataset.flowNode ? '' : node.dataset.flowNode;
      filter();
    }
    node.addEventListener('click', toggle);
    node.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); }
    });
  }
  for (const row of rows) row.addEventListener('click', () => {
    select(row);
    if (window.matchMedia('(max-width: 700px)').matches) byId('evidence-panel').scrollIntoView({block: 'start'});
  });
  filter();
})();
'''


def render_filters(options):
    controls = []
    for key in ('task', 'stage', 'kind', 'status'):
        opts = ''.join(f'<option value="{escape(v, quote=True)}">{escape(v)}</option>'
                       for v in sorted(options[key]))
        controls.append(f'<label for="filter-{key}">{key.title()}'
                        f'<select id="filter-{key}"><option value="">All</option>{opts}</select></label>')
    loop_opts = ''.join(f'<option value="{key}">{escape(label)}</option>'
                        for key, (label, _, _) in FLOW_STEPS.items())
    controls.append('<label for="filter-loop">Loop step<select id="filter-loop"><option value="">All</option>'
                    + loop_opts + '</select></label>')
    return ('<form id="filters" class="filters" aria-label="Timeline filters">' + ''.join(controls) +
            '<label for="filter-query">Search<input type="search" id="filter-query" placeholder="Task or evidence path"></label>'
            '<label class="checkbox"><input type="checkbox" id="filter-selected"> Selected reports only</label>'
            '<button type="button" id="filter-reset">Reset</button></form>'
            '<p id="filter-count" role="status" aria-live="polite"></p><p id="no-results" hidden>No matching evidence.</p>')


def render_flowchart(counts):
    # Schematic edges describe the workflow, not inferred transitions between saved files.
    edges = (
        ('basis-candidate', 'M212 52 H280', False),
        ('candidate-verify', 'M480 52 H548', False),
        ('verify-revise', 'M590 86 V112 H445 V146', False),
        ('revise-candidate', 'M326 146 V86', False),
        ('candidate-negative', 'M294 86 V120 H112 V146', True),
        ('verify-publish', 'M650 86 V146', False),
        ('publish-parent', 'M648 214 V274', False),
        ('parent-continue', 'M548 308 H480', True),
    )
    paths = ''.join(f'<path class="flow-edge{" optional" if optional else ""}" data-flow-edge="{name}" d="{d}" marker-end="url(#flow-arrow)"/>'
                    for name, d, optional in edges)
    nodes = []
    for key, (label, x, y) in FLOW_STEPS.items():
        count = counts.get(key, 0)
        nodes.append(f'<g class="flow-node{" empty" if not count else ""}" data-flow-node="{key}" data-count="{count}" '
                     f'role="button" tabindex="0" aria-label="Filter {escape(label, quote=True)}" aria-pressed="false">'
                     f'<rect x="{x}" y="{y}" width="200" height="68" rx="9"/>'
                     f'<text class="flow-title" x="{x+100}" y="{y+27}" text-anchor="middle">{escape(label)}</text>'
                     f'<text class="flow-count" x="{x+100}" y="{y+49}" text-anchor="middle">{count} observations</text></g>')
    return ('<section class="flow-card" id="agent-loop" aria-label="Agent loop flowchart">'
            '<h2>Agent loop flowchart</h2><p>Choose a task in the filter, then click a step to inspect its evidence. '
            'Counts reflect the current filters except the loop-step filter. Click the same step again to clear it.</p>'
            '<svg class="flow-svg" viewBox="0 0 760 354" aria-label="Basis, candidate, verification, revision feedback and publication workflow">'
            '<defs><marker id="flow-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            '<path d="M0 0 L10 5 L0 10 Z" fill="currentColor"/></marker></defs>' + paths +
            '<text class="edge-label" x="484" y="105">targeted revision</text>'
            '<text class="edge-label" x="333" y="134">recheck</text>'
            '<text class="edge-label" x="655" y="123">select best</text>'
            '<text class="edge-label" x="120" y="115">challenge copy</text>' + ''.join(nodes) + '</svg>'
            '<p class="muted">Schematic agent workflow, not a reconstructed causal trace. Every saved observation is assigned to exactly one step. '
            'Revision counts are comparison/other revision records; candidates and gates remain in their respective steps. '
            'Publication may contain a partial candidate; a missing record does not prove a step was skipped.</p></section>')


def timestamp(ns):
    sec, frac = divmod(ns, 1_000_000_000)
    return datetime.fromtimestamp(sec, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%S') + f'.{frac:09d}Z'


def render_html(root, run, events, selected):
    events = sorted(events, key=lambda e: (e.mtime_ns, e.task, e.path))
    groups = {}
    origins = {}
    options = {key: set() for key in ('task', 'stage', 'kind', 'status')}
    flow_counts = {key: 0 for key in FLOW_STEPS}
    for e in events:
        cards = groups.setdefault(e.task, [])
        origin = origins.setdefault(e.task, e.mtime_ns)
        status, count, version = summarize(root, e)
        marked = (e.task, e.path) in selected
        stage = stage_for(e.path)
        loop = loop_step(e)
        flow_counts[loop] += 1
        values = {'task': e.task, 'stage': stage, 'kind': e.kind, 'status': status}
        for key, value in values.items():
            options[key].add(value)
        attributes = ' '.join(f'data-{key}="{escape(value, quote=True)}"' for key, value in values.items())
        stamp = timestamp(e.mtime_ns)
        elapsed = (e.mtime_ns - origin) / 1_000_000_000
        labels = ' · '.join(x for x in (stage, e.kind, status, count, version) if x)
        payload = {**values, 'loop': loop, 'path': e.path, 'timestamp': stamp, 'coverage': count,
                   'selected': marked, 'details': evidence_details(root, e)}
        evidence = escape(json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(',', ':')), quote=True)
        cards.append(
            f'<li class="event {escape(status)}{" selected" if marked else ""}" {attributes} data-loop="{loop}" data-selected="{str(marked).lower()}" data-evidence="{evidence}">'
            f'<div class="time"><time datetime="{escape(stamp, quote=True)}">{escape(stamp)}</time>'
            f' · +{elapsed:.3f} s</div><strong>{escape(e.task)}</strong>'
            + ('<span class="badge">SELECTED</span>' if marked else '')
            + f'<div>{escape(labels)}</div><div class="path">{escape(e.path)}</div>'
            '<button type="button" aria-pressed="false">View evidence</button></li>'
        )
    title = 'Engineering evidence chronology — ' + run
    meta = f'{len(events)} observations · {len({e.task for e in events})} tasks · {len(selected)} selected reports'
    timelines = ''.join(
        f'<section class="task-timeline" data-task="{escape(task, quote=True)}">'
        f'<h2>{escape(task)} <span class="muted group-count">· {len(cards)} observations</span></h2>'
        '<ol class="timeline">' + ''.join(cards) + '</ol></section>'
        for task, cards in groups.items()
    )
    script_hash = base64.b64encode(hashlib.sha256(SCRIPT.encode('utf-8')).digest()).decode('ascii')
    panel = ('<aside class="evidence-panel" id="evidence-panel" aria-label="Selected evidence data">'
             '<h2>Evidence details</h2><strong id="evidence-title">Choose an observation</strong>'
             '<div class="path" id="evidence-path"></div><p class="muted" id="evidence-meta"></p>'
             '<p class="muted">Structured report fields (up to 400 rows); raw narratives, private payloads and bindings are omitted.</p>'
             '<pre id="evidence-data" tabindex="0" aria-label="Selected evidence JSON">Select a card to view data.</pre></aside>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'sha256-{script_hash}\'">'
            f'<title>{escape(title)}</title><style>{CSS}</style></head><body>'
            f'<header><h1>{escape(title)}</h1><p>{escape(meta)}</p>'
            '<p>Time basis: filesystem mtime (UTC), not verified execution time. Copies, edits and restored '
            'files can shift this order; equal timestamps use task and path as tie-breakers. '
            'Each task has its own timeline and elapsed-time origin. Every row is a saved observation, not necessarily a distinct action.</p>'
            '<p class="legend">Status is the saved gate result. Green: pass; red: fail; amber: unresolved '
            'or unreadable; gray: recorded metadata only. Coverage is local mandatory checks, not a benchmark score. '
            'SELECTED is the matching batch-summary pointer, not necessarily the latest observation. '
            'Negative controls intentionally test bad candidates. Native-format artifact limitations remain separate.</p></header>'
            + render_filters(options) + '<main class="layout"><div class="timeline-list">' + render_flowchart(flow_counts) + timelines + '</div>' + panel + '</main><script>' + SCRIPT + '</script></body></html>')


import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tasks-root', type=Path,
                        default=Path(__file__).resolve().parents[2] / 'ple' / 'tasks')
    parser.add_argument('--run', default='v2')
    parser.add_argument('--task', action='append', help='exact direct child task name; repeatable')
    parser.add_argument('--output', type=Path, required=True, help='new HTML file outside task tree')
    args = parser.parse_args(argv)
    try:
        root, out = args.tasks_root.resolve(), args.output.resolve()
        if out.is_relative_to(root):
            raise ValueError('Report may not be written inside task tree')
        if args.output.suffix.lower() != '.html':
            raise ValueError('Output must have .html extension')
        if args.output.exists() or args.output.is_symlink():
            raise ValueError('Output already exists; choose a fresh path')
        events = scan(root, args.run, args.task)
        if not events:
            raise ValueError(f'No retained evidence observations for {args.run}')
        selected = selected_reports(root, args.run, events)
        page = render_html(root, args.run, events, selected)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('x', encoding='utf-8') as f:
            f.write(page)
        print(f'Wrote {out}: {len(events)} observations across {len({e.task for e in events})} tasks; '
              f'{len(selected)} selected reports')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
