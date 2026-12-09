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

CSS = '''
:root { color-scheme: light dark; font: 15px system-ui, sans-serif; }
body { max-width: 1050px; margin: 2rem auto; padding: 0 1.2rem; line-height: 1.45; }
header { border-bottom: 1px solid #888; margin-bottom: 1.5rem; }
.legend, .muted { opacity: .85; }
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
'''


def timestamp(ns):
    sec, frac = divmod(ns, 1_000_000_000)
    return datetime.fromtimestamp(sec, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%S') + f'.{frac:09d}Z'


def render_html(root, run, events, selected):
    events = sorted(events, key=lambda e: (e.mtime_ns, e.task, e.path))
    origin = events[0].mtime_ns if events else 0
    cards = []
    for e in events:
        status, count, version = summarize(root, e)
        marked = (e.task, e.path) in selected
        stage = stage_for(e.path)
        stamp = timestamp(e.mtime_ns)
        elapsed = (e.mtime_ns - origin) / 1_000_000_000
        labels = ' · '.join(x for x in (stage, e.kind, status, count, version) if x)
        cards.append(
            f'<li class="event {escape(status)}{" selected" if marked else ""}">'
            f'<div class="time"><time datetime="{escape(stamp, quote=True)}">{escape(stamp)}</time>'
            f' · +{elapsed:.3f} s</div><strong>{escape(e.task)}</strong>'
            + ('<span class="badge">SELECTED</span>' if marked else '')
            + f'<div>{escape(labels)}</div><div class="path">{escape(e.path)}</div></li>'
        )
    title = 'Engineering evidence chronology — ' + run
    meta = f'{len(events)} observations · {len({e.task for e in events})} tasks · {len(selected)} selected reports'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            f'<title>{escape(title)}</title><style>{CSS}</style></head><body>'
            f'<header><h1>{escape(title)}</h1><p>{escape(meta)}</p>'
            '<p>Time basis: filesystem mtime (UTC), not verified execution time. Copies, edits and restored '
            'files can shift this order; equal timestamps use task and path as tie-breakers. '
            'Every row is a saved observation, not necessarily a distinct action.</p>'
            '<p class="legend">Status is the saved gate result. Green: pass; red: fail; amber: unresolved '
            'or unreadable; gray: recorded metadata only. Coverage is local mandatory checks, not a benchmark score. '
            'SELECTED is the matching batch-summary pointer, not necessarily the latest observation. '
            'Negative controls intentionally test bad candidates. Native-format artifact limitations remain separate.</p></header>'
            '<ol class="timeline">' + ''.join(cards) + '</ol></body></html>')


import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tasks-root', type=Path,
                        default=Path(__file__).resolve().parents[1] / 'ple' / 'tasks')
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
