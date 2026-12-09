"""Structured engineering step journal, independent of engineering gate decisions."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import stat
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

ACTIONS = {'basis', 'candidate', 'verify', 'coverage', 'artifact', 'compare', 'negative', 'publish', 'parent', 'continuation', 'application', 'other'}
GATES = {'pass', 'fail', 'unresolved'}
TOKEN = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z')
PRIVATE = re.compile(r'(?i)(token|password|secret|credential|api[_-]?key|oracle|solution|answer[_-]?key)')


def safe_relative(relative):
    if not isinstance(relative, str) or not relative or len(relative) > 4096 or '\\' in relative or re.match(r'^[A-Za-z]:', relative) or any(ord(c) < 32 or ord(c) == 127 for c in relative):
        raise ValueError('Unsafe evidence reference')
    p = PurePosixPath(relative)
    if p.is_absolute() or p.as_posix() != relative or not p.parts or any(
        x.startswith('.') or PRIVATE.search(x) or x.lower() in {'tests', 'test', 'oracle'} for x in p.parts
    ):
        raise ValueError('Unsafe evidence reference')
    return p


def ref_path(root, relative):
    root = Path(root).resolve()
    f = root.joinpath(*safe_relative(relative).parts)
    with open_ref(root, relative):
        pass
    return f


@contextmanager
def open_ref(root, relative):
    """Walk each component without following links, then read the opened inode."""
    parts = safe_relative(relative).parts
    directory = None
    fd = None
    try:
        directory = os.open(Path(root).resolve(), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('Reference is not an ordinary private file')
        stream = os.fdopen(fd, 'rb')
        fd = None
        with stream:
            yield stream
    except OSError as exc:
        raise ValueError('Reference missing or not an ordinary in-scope file') from exc
    finally:
        if fd is not None:
            os.close(fd)
        if directory is not None:
            os.close(directory)


def refs(root, paths):
    if paths is None:
        return None
    if not isinstance(paths, list) or len(paths) > 100:
        raise ValueError('Expected at most 100 explicit file references')
    out = []
    for p in paths:
        h = hashlib.sha256()
        size = 0
        with open_ref(root, p) as stream:
            for chunk in iter(lambda: stream.read(1024*1024), b''):
                h.update(chunk)
                size += len(chunk)
        out.append({'path': p, 'sha256': h.hexdigest(), 'bytes': size})
    return out


def token(value):
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise ValueError('Invalid identifier')
    return value


def step_ref(value):
    pair = value.split(':') if isinstance(value, str) else []
    if len(pair) != 2:
        raise ValueError('Expected actor:step identifier')
    return ':'.join(map(token, pair))


def validate_ref_list(value):
    if value is None:
        return
    if not isinstance(value, list) or len(value) > 100:
        raise ValueError('Invalid reference list')
    for ref in value:
        if (not isinstance(ref, dict) or set(ref) != {'path', 'sha256', 'bytes'}
                or not isinstance(ref['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', ref['sha256'])
                or type(ref['bytes']) is not int or ref['bytes'] < 0):
            raise ValueError('Invalid file reference')
        safe_relative(ref['path'])


KEYS = {'schema', 'run', 'task', 'actor', 'seq', 'time_utc', 'event', 'step_id', 'attempt', 'action',
        'depends_on', 'inputs', 'outputs', 'status', 'exit_code', 'gate_status', 'duration_ms'}
STATUSES = {'running', 'exited', 'error', 'blocked', 'unknown', 'interrupted', 'recorded'}
MAX_RECORD_BYTES = 18000


def validate_record(row, *, require_seq=True):
    """Validate exact wire schema; unsequenced records exist only before append."""
    if not isinstance(row, dict) or set(row) != (KEYS if require_seq else KEYS - {'seq'}):
        raise ValueError('Invalid journal fields')
    if type(row['schema']) is not int or row['schema'] != 1:
        raise ValueError('Invalid journal schema')
    if require_seq and (type(row['seq']) is not int or row['seq'] < 1):
        raise ValueError('Invalid sequence')
    for key in ('run', 'task', 'actor', 'attempt'):
        token(row[key])
    if (step_ref(row['step_id']).split(':')[0] != row['actor'] or not isinstance(row['action'], str)
            or row['action'] not in ACTIONS or row['event'] not in ('start', 'finish')):
        raise ValueError('Invalid step')
    deps = row['depends_on']
    if not isinstance(deps, list) or len(deps) > 40:
        raise ValueError('Invalid dependencies')
    checked = list(map(step_ref, deps))
    if len(set(checked)) != len(checked) or row['step_id'] in checked:
        raise ValueError('Duplicate or self dependency')
    stamp = row['time_utc']
    if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z', stamp):
        raise ValueError('Invalid UTC timestamp')
    datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    status, gate, code, duration = (row[k] for k in ('status', 'gate_status', 'exit_code', 'duration_ms'))
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError('Invalid execution status')
    if gate is not None and (not isinstance(gate, str) or gate not in GATES):
        raise ValueError('Invalid gate status')
    if code is not None and type(code) is not int:
        raise ValueError('Invalid exit code')
    if duration is not None and (type(duration) is not int or duration < 0):
        raise ValueError('Invalid duration')
    if row['event'] == 'start' and (status != 'running' or any(x is not None for x in (row['outputs'], code, gate, duration))):
        raise ValueError('Start cannot claim outputs/outcome')
    if row['event'] == 'finish' and (status == 'running' or row['inputs'] is not None):
        raise ValueError('Finish cannot claim new inputs')
    validate_ref_list(row['inputs'])
    validate_ref_list(row['outputs'])
    return row


def record(*, run, task, actor, step_id, attempt, action, depends_on, event, inputs=None, outputs=None,
           status=None, exit_code=None, gate_status=None, duration_ms=None):
    row = dict(schema=1, run=run, task=task, actor=actor, step_id=step_id, attempt=attempt, action=action,
               depends_on=depends_on, event=event, inputs=inputs, outputs=outputs,
               status=('running' if event == 'start' else 'unknown') if status is None else status,
               exit_code=exit_code, gate_status=gate_status, duration_ms=duration_ms,
               time_utc=datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'))
    return validate_record(row, require_seq=False)


def encode_record(row):
    line = json.dumps(row, allow_nan=False, separators=(',', ':')) + '\n'
    if len(line.encode('utf-8')) > MAX_RECORD_BYTES:
        raise ValueError('Journal record too large for portable log export')
    return line


def validate_stream(rows, scope):
    """Validate an entire actor stream, allowing incomplete started spans."""
    starts = {}
    finished = set()
    for seq, row in enumerate(rows, 1):
        validate_record(row)
        encode_record(row)
        if (row['run'], row['task'], row['actor'], row['seq']) != (*scope, seq):
            raise ValueError('Journal scope/sequence mismatch')
        ident = row['step_id']
        if row['event'] == 'start':
            if ident in starts:
                raise ValueError('Duplicate start')
            starts[ident] = row
        else:
            if ident not in starts or ident in finished or any(starts[ident][k] != row[k] for k in ('action', 'attempt', 'depends_on')):
                raise ValueError('Finish without matching unique start')
            finished.add(ident)


def append_record(path, row):
    validate_record(row, require_seq=False)
    path = Path(path)
    if path.name != row['actor'] + '.jsonl' or path.parent.absolute().resolve() != path.parent.absolute():
        raise ValueError('Unsafe actor journal path')
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, 'r+', encoding='utf-8') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('Journal must be a private ordinary file')
        fcntl.flock(f, fcntl.LOCK_EX)
        text = f.read()
        if text and not text.endswith('\n'):
            raise ValueError('Incomplete journal line')
        existing = [strict_json(line) for line in text.splitlines()]
        row = {**row, 'seq': len(existing) + 1}
        validate_stream([*existing, row], (row['run'], row['task'], row['actor']))
        line = encode_record(row)
        f.seek(0, os.SEEK_END)
        f.write(line)
        f.flush()
        os.fsync(f.fileno())
    return row


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result

    def reject_constant(_):
        raise ValueError('Non-finite JSON value')

    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def gate_from_report(root, relative, outputs):
    declared = next((ref for ref in outputs or [] if ref['path'] == relative), None)
    if declared is None:
        raise ValueError('Gate report must be a declared output')
    with open_ref(root, relative) as stream:
        raw = stream.read(32 * 1024 * 1024 + 1)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError('Gate report too large')
    if len(raw) != declared['bytes'] or hashlib.sha256(raw).hexdigest() != declared['sha256']:
        raise ValueError('Gate report changed while recording')
    data = strict_json(raw)
    gate = data.get('status') if isinstance(data, dict) else None
    if not isinstance(gate, str) or gate not in GATES:
        raise ValueError('Unknown gate status; omit gate report and record unknown')
    return gate


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'journal'):
        p.add_argument('--'+name, type=Path, required=True)
    for name in ('run', 'task', 'actor', 'step', 'attempt', 'action'):
        p.add_argument('--'+name, required=True)
    p.add_argument('--depends-on', action='append', default=[])
    sub = p.add_subparsers(dest='command', required=True)
    b = sub.add_parser('begin')
    b.add_argument('--files', nargs='*', default=None)
    f = sub.add_parser('finish')
    f.add_argument('--files', nargs='*', default=None)
    f.add_argument('--status', required=True)
    f.add_argument('--exit-code', type=int)
    f.add_argument('--gate-report')
    f.add_argument('--duration-ms', type=int)
    a = p.parse_args(argv)
    try:
        if a.journal.name != token(a.actor)+'.jsonl':
            raise ValueError('Journal filename must match actor')
        files = refs(a.root, a.files)
        base = dict(run=a.run, task=a.task, actor=a.actor, step_id=token(a.actor)+':'+token(a.step),
                    attempt=a.attempt, action=a.action, depends_on=a.depends_on)
        if a.command == 'begin':
            row = record(**base, event='start', inputs=files)
        else:
            gate = gate_from_report(a.root, a.gate_report, files) if a.gate_report is not None else None
            row = record(**base, event='finish', outputs=files, status=a.status,
                         exit_code=a.exit_code, gate_status=gate, duration_ms=a.duration_ms)
        append_record(a.journal, row)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
        # Avoid echoing file contents or arbitrary command payloads in errors.
        p.error('journal record rejected (' + type(exc).__name__ + ')')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
