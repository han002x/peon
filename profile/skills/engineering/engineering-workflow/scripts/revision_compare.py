"""Compare actual gate reports in version order; never certify engineering evidence."""
from __future__ import annotations

import argparse
import json
import sys

from engineering_workflow import read_gate_json, register


def transitions(previous, current):
    old = {key for key, status in previous.items() if status != 'pass'}
    new = {key for key, status in current.items() if status != 'pass'}
    return {'resolved': sorted(old - new), 'remaining': sorted(old & new),
            'newly_failing': sorted(new - old),
            'current_failed': sorted(k for k, v in current.items() if v == 'fail'),
            'current_unresolved': sorted(k for k, v in current.items() if v == 'unresolved')}


def aggregate(statuses):
    return 'fail' if 'fail' in statuses else 'unresolved' if 'unresolved' in statuses else 'pass'


def coverage_statuses(basis, report):
    requirements = {r['id']: r for r in basis['requirements']}
    seen = set()
    groups = {'mandatory': {}, 'optional': {}}
    missing = {'mandatory': [], 'optional': []}
    for row in report['results']:
        rid, status = row['requirement_id'], row['status']
        if rid in seen or rid not in requirements or status not in ('pass', 'fail', 'unresolved'):
            raise ValueError('invalid, duplicate or unknown coverage row')
        seen.add(rid)
        req = requirements[rid]
        expected = {k: req[k] for k in ('kind', 'operator', 'limit', 'unit') if k in req}
        if (row['mandatory'] is not req['mandatory'] or row['source'] != req['source']
                or row['criterion'] != req['criterion'] or row['planned_method'] != req['method']
                or row['expected'] != expected):
            raise ValueError('coverage row differs from frozen requirement: ' + rid)
        group = 'mandatory' if req['mandatory'] else 'optional'
        groups[group][rid] = status
        if row['reason'] == 'missing_check':
            if status != 'unresolved':
                raise ValueError('missing coverage check cannot pass or fail')
            missing[group].append(rid)
    if seen != requirements.keys():
        raise ValueError('incomplete coverage report')
    for group, rows in groups.items():
        summary = report[group]
        if (summary['total'] != len(rows) or summary['checked'] != len(rows) - len(missing[group])
                or summary['passed'] != sum(v == 'pass' for v in rows.values())
                or sorted(summary['failed']) != sorted(k for k, v in rows.items() if v == 'fail')
                or sorted(summary['unresolved']) != sorted(k for k, v in rows.items() if v == 'unresolved')
                or sorted(summary['missing']) != sorted(missing[group])):
            raise ValueError('inconsistent coverage summary: ' + group)
    if report['status'] != aggregate(groups['mandatory'].values()):
        raise ValueError('inconsistent coverage report status')
    return groups


def artifact_paths(manifest):
    paths = set()
    for spec in manifest['files']:
        paths.add(spec['path'])
        paths.update(spec['path'] + '!' + member['path'] for member in spec.get('members', []))
    if not paths:
        raise ValueError('artifact manifest needs file paths')
    return paths


def artifact_statuses(report, paths):
    statuses = {}
    for row in report['results']:
        path, status = row['path'], row['status']
        if path in statuses or path not in paths or status not in ('pass', 'fail', 'unresolved'):
            raise ValueError('invalid, duplicate or unknown artifact report row')
        statuses[path] = status
    if not statuses or aggregate(statuses.values()) != report['status']:
        raise ValueError('inconsistent artifact report status')
    unreported = paths - statuses.keys()
    # A failed/missing ZIP may have no member rows. Never infer member passes.
    statuses.update({path: 'unresolved' for path in unreported})
    return statuses, sorted(unreported)


def compare(basis, receipt, attempts, manifest=None):
    if register(basis) != receipt:
        raise ValueError('basis differs from frozen receipt')
    if len(attempts) < 2:
        raise ValueError('supply at least two attempts in chronological order')
    versions, history, artifacts = [], [], []
    paths = artifact_paths(manifest) if manifest is not None else None
    for req_report, artifact in attempts:
        version = req_report['candidate_version']
        if not isinstance(version, str) or not version or version != version.strip() or version in versions:
            raise ValueError('candidate version must be a unique nonblank string')
        versions.append(version)
        if req_report['basis_sha256'] != receipt['basis_sha256']:
            raise ValueError('coverage report differs from frozen basis')
        history.append(coverage_statuses(basis, req_report))
        if paths is not None:
            artifacts.append(artifact_statuses(artifact, paths))
    previous, current = history[-2:]
    status = aggregate(current['mandatory'].values())
    artifact_delta = None
    if artifacts:
        old, _ = artifacts[-2]
        new, missing = artifacts[-1]
        artifact_delta = transitions(old, new)
        artifact_delta['current_unreported'] = missing
        status = aggregate([status, *new.values()])
    return {'status': status, 'certification': False, 'basis_sha256': receipt['basis_sha256'],
            'versions': versions, 'artifacts': artifact_delta,
            **{group: transitions(previous[group], current[group]) for group in ('mandatory', 'optional')}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('basis')
    parser.add_argument('receipt')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--no-artifacts', action='store_true', help='only for non-file-producing tasks')
    mode.add_argument('--manifest', help='source-derived artifact manifest')
    parser.add_argument('--attempt', action='append', nargs=2, required=True,
                        metavar=('COVERAGE', 'ARTIFACT'), help='repeat in chronological order; ARTIFACT is - for no artifacts')
    args = parser.parse_args(argv)
    try:
        if any((a == '-') != args.no_artifacts for _, a in args.attempt):
            raise ValueError('each attempt needs an artifact report, or - in --no-artifacts mode')
        attempts = [(read_gate_json(c), None if a == '-' else read_gate_json(a)) for c, a in args.attempt]
        manifest = read_gate_json(args.manifest) if args.manifest else None
        result = compare(read_gate_json(args.basis), read_gate_json(args.receipt), attempts, manifest)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
