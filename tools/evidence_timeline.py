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


import json

MAX_BYTES = 32 * 1024 * 1024
GATE_KINDS = {'freeze', 'coverage', 'artifact', 'comparison'}
GATE_STATES = {'pass', 'fail', 'unresolved'}


def summarize(root, event, max_bytes=MAX_BYTES):
    if event.kind not in GATE_KINDS:
        return 'recorded', '', ''
    root = Path(root).resolve()
    path = root / event.task / event.path
    try:
        # Reject a swapped-out symlink (including an ancestor nested under root).
        if path.resolve() != path or not regular(path) or path.stat().st_size > max_bytes:
            return 'unreadable', '', ''
        with path.open('rb') as f:
            raw = f.read(max_bytes + 1)
        if len(raw) > max_bytes:
            return 'unreadable', '', ''
        data = json.loads(raw)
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
            if not all(isinstance(b, list) for b in buckets) or passed + sum(map(len, buckets)) != total:
                return 'unreadable', '', ''
            count = f'{passed}/{total}'
            v = data.get('candidate_version')
            if isinstance(v, str) and re.fullmatch(r'[\w. -]{1,80}', v):
                version = v
        return result, count, version
    except (OSError, ValueError, TypeError, RecursionError):
        return 'unreadable', '', ''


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
