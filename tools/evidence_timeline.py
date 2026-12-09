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
