"""Task-agnostic engineering evidence, check, and candidate ledger.

The agent supplies the engineering requirements and independently measured
results. This module compares explicit limits; it is not an engineering solver.
"""
from __future__ import annotations

import argparse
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
    args = parser.parse_args()
    if args.command == 'package':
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
