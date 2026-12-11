"""Task-agnostic engineering evidence, check, and candidate ledger.

The agent supplies the engineering requirements and independently measured
results. This module compares explicit limits; it is not an engineering solver.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import operator
from pathlib import Path
import shutil
import sys
import zipfile

OPS = {'<=': operator.le, '>=': operator.ge, '<': operator.lt,
       '>': operator.gt, '==': operator.eq}


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def read_gate_json(path):
    """Reject ambiguous keys and non-finite JSON values for strict gates."""
    def object_pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f'duplicate JSON key: {key}')
            obj[key] = value
        return obj

    def reject_constant(value):
        raise ValueError(f'non-finite JSON constant: {value}')

    def parse_float(value):
        number = float(value)
        if not math.isfinite(number):
            reject_constant(value)
        return number

    with open(path, encoding='utf-8') as f:
        return json.load(f, object_pairs_hook=object_pairs, parse_constant=reject_constant,
                         parse_float=parse_float)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temp.replace(path)


def validate_basis(basis):
    if not isinstance(basis, dict) or not isinstance(basis.get('requirements'), list):
        raise ValueError('basis must contain a requirements list')
    ids = []
    for req in basis['requirements']:
        if not isinstance(req, dict) or not isinstance(req.get('id'), str) or not req['id'].strip():
            raise ValueError('each requirement needs an id')
        if not isinstance(req.get('mandatory'), bool):
            raise ValueError('each requirement needs a boolean mandatory field')
        ids.append(req['id'])
    if len(ids) != len(set(ids)):
        raise ValueError('requirement ids must be unique')
    return basis


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def finite_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def register(basis):
    """Validate and fingerprint a source-reviewed requirements baseline."""
    validate_basis(basis)
    requirements = basis['requirements']
    if not any(r['mandatory'] for r in requirements):
        raise ValueError('register needs at least one mandatory requirement')
    for req in requirements:
        rid = req['id']
        if rid != rid.strip():
            raise ValueError(f'{rid!r}: requirement IDs cannot have surrounding whitespace')
        for field in ('source', 'criterion', 'method'):
            if not nonblank(req.get(field)):
                raise ValueError(f'{rid}: missing {field}')
        kind = req.get('kind')
        if kind == 'numeric':
            if (not isinstance(req.get('operator'), str) or req['operator'] not in OPS
                    or not finite_number(req.get('limit')) or not nonblank(req.get('unit'))):
                raise ValueError(f'{rid}: numeric requirement needs a valid operator, finite limit and unit')
        elif kind in ('manual', 'unresolved'):
            if any(field in req for field in ('operator', 'limit', 'unit')):
                raise ValueError(f'{rid}: use a numeric requirement for a numeric threshold')
        else:
            raise ValueError(f'{rid}: kind must be numeric, manual or unresolved')
    canonical = json.dumps(basis, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return {'status': 'pass', 'schema_version': 1,
            'basis_sha256': hashlib.sha256(canonical.encode('utf-8')).hexdigest(),
            'mandatory_ids': [r['id'] for r in requirements if r['mandatory']],
            'optional_ids': [r['id'] for r in requirements if not r['mandatory']]}


def coverage(basis, candidate, receipt):
    """Check every frozen requirement against candidate observations."""
    baseline = register(basis)
    if receipt != baseline:
        raise ValueError('register differs from frozen receipt; review source changes before refreezing')
    if not isinstance(candidate, dict) or not isinstance(candidate.get('checks'), list):
        raise ValueError('candidate must contain a checks list')
    by_id = {}
    known = set(baseline['mandatory_ids'] + baseline['optional_ids'])
    for check in candidate['checks']:
        if not isinstance(check, dict) or not nonblank(check.get('requirement_id')):
            raise ValueError('each check needs a requirement_id')
        rid = check['requirement_id']
        if rid in by_id or rid not in known:
            raise ValueError(f'duplicate or unknown check ID: {rid}')
        by_id[rid] = check
    results = []
    for req in basis['requirements']:
        rid = req['id']
        check = by_id.get(rid)
        status, reason = 'unresolved', 'missing_check'
        if check is not None:
            if not nonblank(check.get('method')) or not nonblank(check.get('evidence')):
                reason = 'missing_method_or_evidence'
            elif req['kind'] == 'unresolved':
                reason = 'unresolved_requirement'
            elif req['kind'] == 'numeric':
                if check.get('unit') != req['unit'] or not finite_number(check.get('observed')):
                    reason = 'invalid_observation_or_unit'
                else:
                    status = 'pass' if OPS[req['operator']](check['observed'], req['limit']) else 'fail'
                    reason = 'numeric_comparison'
                    if status == 'pass' and check.get('status', 'pass') != 'pass':
                        status, reason = 'unresolved', 'conflicting_check_status'
            elif check.get('status') in ('pass', 'fail'):
                status, reason = check['status'], 'manual_finding'
            else:
                reason = 'missing_manual_disposition'
        results.append({'requirement_id': rid, 'mandatory': req['mandatory'],
                        'source': req['source'], 'criterion': req['criterion'],
                        'planned_method': req['method'], 'expected': {k: req[k] for k in ('kind', 'operator', 'limit', 'unit') if k in req},
                        'observed': (check or {}).get('observed'), 'observed_unit': (check or {}).get('unit'),
                        'method': (check or {}).get('method'), 'evidence': (check or {}).get('evidence'),
                        'status': status, 'reason': reason})

    def summarize(mandatory):
        rows = [r for r in results if r['mandatory'] is mandatory]
        return {'total': len(rows), 'checked': sum(r['reason'] != 'missing_check' for r in rows),
                'passed': sum(r['status'] == 'pass' for r in rows),
                'failed': [r['requirement_id'] for r in rows if r['status'] == 'fail'],
                'unresolved': [r['requirement_id'] for r in rows if r['status'] == 'unresolved'],
                'missing': [r['requirement_id'] for r in rows if r['reason'] == 'missing_check']}

    hard = summarize(True)
    status = 'fail' if hard['failed'] else 'unresolved' if hard['unresolved'] else 'pass'
    return {'status': status, 'basis_sha256': baseline['basis_sha256'],
            'candidate_version': candidate.get('version'), 'mandatory': hard,
            'optional': summarize(False), 'results': results}


def evaluate(basis, candidate):
    validate_basis(basis)
    if not isinstance(candidate, dict) or not isinstance(candidate.get('checks'), list):
        raise ValueError('candidate must contain a checks list')
    by_id = {}
    for check in candidate['checks']:
        rid = check.get('requirement_id')
        if not rid or rid in by_id:
            raise ValueError('checks need unique requirement_id values')
        by_id[rid] = check
    known = {r['id'] for r in basis['requirements']}
    if set(by_id) - known:
        raise ValueError('check refers to an unknown requirement')
    results = []
    for req in basis['requirements']:
        check = by_id.get(req['id'], {})
        status = 'unresolved'
        observed, limit, op = check.get('observed'), req.get('limit'), req.get('operator')
        source = req.get('source')
        evidence = check.get('evidence')
        same_units = ('unit' in check and 'unit' in req and check['unit'] == req['unit'])
        numbers = all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
                      for x in (observed, limit))
        if source and evidence and same_units and numbers and op in OPS:
            status = 'pass' if OPS[op](observed, limit) else 'fail'
        # Non-numeric checks are explicit evidence-backed findings, never inferred.
        elif source and evidence and req.get('kind') == 'manual' and check.get('status') in ('pass', 'fail'):
            status = check['status']
        results.append({'requirement_id': req['id'], 'mandatory': req['mandatory'],
                        'status': status, 'failure_type': check.get('failure_type'),
                        'observed': observed, 'limit': limit, 'unit': req.get('unit'),
                        'source': source, 'evidence': evidence})
    hard = [r for r in results if r['mandatory']]
    feasibility = ('fail' if any(r['status'] == 'fail' for r in hard)
                   else 'unresolved' if not hard or any(r['status'] == 'unresolved' for r in hard)
                   else 'pass')
    routing = {'input': 'assumptions', 'assumption': 'assumptions',
               'model': 'model', 'physics': 'model', 'design': 'design',
               'deliverable': 'deliverables'}
    next_stage = 'review_unresolved' if feasibility == 'unresolved' else 'finish_or_optimize'
    if feasibility == 'fail':
        failed = [r for r in hard if r['status'] == 'fail']
        next_stage = next((routing[r['failure_type']] for r in failed
                           if r['failure_type'] in routing), 'review_failures')
    return {'feasibility': feasibility, 'next_stage': next_stage, 'results': results}


def package_check(archive, required):
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
        bad = z.testzip()
    missing = [name for name in required if name not in names and 'output/' + name not in names]
    return {'status': 'pass' if not missing and not bad else 'fail', 'missing': missing, 'corrupt': bad}


def promote(ledger, basis):
    """Choose among complete snapshots, preferring feasibility before objective."""
    eligible = [c for c in ledger['candidates'] if c.get('snapshot') and c.get('basis') == basis]
    if not eligible:
        return None
    feasible = [c for c in eligible if c['evaluation']['feasibility'] == 'pass']
    if feasible:
        direction = basis.get('objective_direction')
        valid = [c for c in feasible if isinstance(c['candidate'].get('objective'), (int, float))
                 and not isinstance(c['candidate']['objective'], bool)
                 and math.isfinite(c['candidate']['objective'])]
        if direction in ('minimize', 'maximize') and len(valid) == len(feasible):
            chosen = (min if direction == 'minimize' else max)(valid, key=lambda c: c['candidate']['objective'])
        else:
            chosen = feasible[0]
    else:
        def unresolved_count(c):
            return sum(r['status'] != 'pass' for r in c['evaluation']['results'] if r['mandatory'])
        chosen = min(eligible, key=unresolved_count)
    return chosen['version']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    p = subs.add_parser('evaluate'); p.add_argument('basis'); p.add_argument('candidate'); p.add_argument('ledger')
    p = subs.add_parser('package'); p.add_argument('archive'); p.add_argument('required', nargs='+')
    p = subs.add_parser('register', help='validate and freeze a requirements baseline'); p.add_argument('basis')
    p = subs.add_parser('coverage', help='check every frozen mandatory requirement'); p.add_argument('basis'); p.add_argument('candidate'); p.add_argument('receipt')
    args = parser.parse_args()
    if args.command == 'register':
        result = register(read_gate_json(args.basis))
    elif args.command == 'coverage':
        result = coverage(read_gate_json(args.basis), read_gate_json(args.candidate), read_gate_json(args.receipt))
    elif args.command == 'package':
        result = package_check(args.archive, args.required)
    else:
        basis, candidate = read_json(args.basis), read_json(args.candidate)
        result = evaluate(basis, candidate)
        ledger_path = Path(args.ledger)
        ledger = read_json(ledger_path) if ledger_path.exists() else {'candidates': []}
        version = candidate.get('version')
        if version is None or any(c['version'] == version for c in ledger['candidates']):
            raise ValueError('candidate needs a unique version')
        artifacts = candidate.get('artifacts', [])
        if not isinstance(artifacts, list) or not all(isinstance(p, str) for p in artifacts):
            raise ValueError('artifacts must be a list of file paths')
        snapshot = []
        if candidate.get('complete') is True and artifacts:
            paths = [Path(p) for p in artifacts]
            if not all(p.is_file() for p in paths) or len({p.name for p in paths}) != len(paths):
                raise ValueError('complete artifacts must be existing files with unique names')
            folder = ledger_path.parent / 'snapshots' / str(len(ledger['candidates']) + 1)
            folder.mkdir(parents=True, exist_ok=False)
            for path in paths:
                target = folder / path.name
                shutil.copy2(path, target)
                snapshot.append(str(target))
        ledger['candidates'].append({'version': version, 'basis': basis, 'candidate': candidate, 'evaluation': result,
                                     'snapshot': snapshot})
        ledger['best_version'] = promote(ledger, basis)
        result['best_version'] = ledger['best_version']
        write_json(ledger_path, ledger)
    print(json.dumps(result, indent=2))
    return 0 if result.get('status', result.get('feasibility')) == 'pass' else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
