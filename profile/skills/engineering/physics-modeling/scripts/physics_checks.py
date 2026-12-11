"""Arithmetic physical consistency checks for ordinary civilian models.

Read one JSON case from stdin. No simulation, unit conversion or validation of
physical assumptions is performed. See references/physics-checks.md.
"""
import json
import math
import sys


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError('expected a finite number')
    return float(value)


def nonnegative(value):
    value = number(value)
    if value < 0:
        raise ValueError('expected a nonnegative number')
    return value


def flows(values):
    if not isinstance(values, list):
        raise ValueError('expected a list of flow magnitudes')
    return [nonnegative(value) for value in values]


def balance(terms, atol, rtol):
    if rtol >= 1:
        raise ValueError('relative tolerance must be less than one')
    terms = [number(term) for term in terms]
    positive = math.fsum(term for term in terms if term > 0)
    negative = -math.fsum(term for term in terms if term < 0)
    scale = max(positive, negative)
    residual = math.fsum(terms)
    limit = number(atol + rtol * scale)
    return {'status': 'PASS' if abs(residual) <= limit else 'FAIL',
            'residual': residual, 'scale': scale, 'limit': limit}


def require_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('expected nonempty text')
    return value


def fields(obj, keys):
    if not isinstance(obj, dict) or set(obj) != set(keys.split()):
        raise ValueError('expected exactly these fields: ' + keys)


def mass_balance(case):
    fields(case, 'kind case evidence unit inflows outflows storage_rate atol rtol')
    if case['unit'] != 'kg/s':
        raise ValueError('mass rates must be in kg/s')
    incoming = flows(case['inflows'])
    outgoing = flows(case['outflows'])
    terms = incoming + [-v for v in outgoing] + [-number(case['storage_rate'])]
    return balance(terms, nonnegative(case['atol']), nonnegative(case['rtol']))


def energy_balance(case):
    keys = 'kind case evidence unit stream_in stream_out heat_in work_in storage_rate atol rtol'
    fields(case, keys)
    if case['unit'] != 'W':
        raise ValueError('energy rates must be in W')
    # Stream energies can be signed relative to a consistent enthalpy datum.
    incoming, outgoing = case['stream_in'], case['stream_out']
    if not isinstance(incoming, list) or not isinstance(outgoing, list):
        raise ValueError('stream energy rates must be lists')
    terms = [number(v) for v in incoming] + [-number(v) for v in outgoing]
    terms += [number(case['heat_in']), number(case['work_in']), -number(case['storage_rate'])]
    return balance(terms, nonnegative(case['atol']), nonnegative(case['rtol']))


def vector(values):
    if not isinstance(values, list) or len(values) != 3:
        raise ValueError('expected three vector components')
    return [number(v) for v in values]


def cross(r, f):
    return [r[1]*f[2] - r[2]*f[1], r[2]*f[0] - r[0]*f[2], r[0]*f[1] - r[1]*f[0]]


def aggregate(checks):
    return {'status': 'PASS' if all(c['status'] == 'PASS' for c in checks.values()) else 'FAIL',
            'checks': checks}


def static_equilibrium(case):
    fields(case, 'kind case evidence origin force_unit position_unit moment_unit forces couples force_atol moment_atol rtol')
    require_text(case['origin'])
    if (case['force_unit'], case['position_unit'], case['moment_unit']) != ('N', 'm', 'N*m'):
        raise ValueError('expected N, m and N*m')
    if not isinstance(case['forces'], list) or not isinstance(case['couples'], list):
        raise ValueError('expected lists of forces and couples')
    f_atol, m_atol, rtol = (nonnegative(case[k]) for k in ('force_atol', 'moment_atol', 'rtol'))
    forces, moments = [], [vector(v) for v in case['couples']]
    for item in case['forces']:
        fields(item, 'position force')
        r, f = vector(item['position']), vector(item['force'])
        forces.append(f)
        moments.append(cross(r, f))
    checks = {}
    for i, axis in enumerate('xyz'):
        checks['force_' + axis] = {'unit': 'N', **balance([f[i] for f in forces], f_atol, rtol)}
        checks['moment_' + axis] = {'unit': 'N*m', **balance([m[i] for m in moments], m_atol, rtol)}
    return aggregate(checks)


def dc_network(case):
    fields(case, 'kind case evidence nodes branches voltage_unit current_unit power_unit voltage_atol current_atol power_atol rtol')
    if (case['voltage_unit'], case['current_unit'], case['power_unit']) != ('V', 'A', 'W'):
        raise ValueError('expected V, A and W')
    nodes, branches = case['nodes'], case['branches']
    if not isinstance(nodes, dict) or not nodes or not isinstance(branches, list) or not branches:
        raise ValueError('expected nonempty node map and branch list')
    node_volts = {require_text(k): number(v) for k, v in nodes.items()}
    va, ia, pa, rtol = (nonnegative(case[k]) for k in ('voltage_atol', 'current_atol', 'power_atol', 'rtol'))
    currents = {k: [] for k in nodes}
    checks, powers, seen = {}, [], set()
    for branch in branches:
        fields(branch, 'id from to current voltage')
        bid, a, b = (require_text(branch[k]) for k in ('id', 'from', 'to'))
        if bid in seen or a == b or a not in nodes or b not in nodes:
            raise ValueError('duplicate branch ID or invalid endpoints')
        seen.add(bid)
        current, voltage = number(branch['current']), number(branch['voltage'])
        currents[a].append(-current)
        currents[b].append(current)
        powers.append(voltage * current)
        checks['voltage:' + bid] = {'unit': 'V', **balance([voltage, -(node_volts[a] - node_volts[b])], va, rtol)}
    for node, terms in currents.items():
        if not terms:
            raise ValueError('unused node: ' + node)
        checks['current:' + node] = {'unit': 'A', **balance(terms, ia, rtol)}
    checks['power'] = {'unit': 'W', **balance(powers, pa, rtol)}
    return aggregate(checks)


CHECKS = {'mass_balance': mass_balance, 'energy_balance': energy_balance,
          'static_equilibrium': static_equilibrium, 'dc_network': dc_network}


def evaluate(case):
    if not isinstance(case, dict):
        raise ValueError('expected one JSON case object')
    kind = require_text(case['kind'])
    label = require_text(case['case'])
    evidence = require_text(case['evidence'])
    if kind not in CHECKS:
        raise ValueError('unknown check kind: ' + kind)
    return {'kind': kind, 'case': label, 'evidence': evidence,
            **({'unit': case['unit']} if 'unit' in case else {}),
            **CHECKS[kind](case)}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result


def main():
    if sys.argv[1:] == ['--help']:
        print(__doc__)
        print('Kinds: ' + ', '.join(CHECKS))
        return 0
    try:
        if sys.argv[1:]:
            raise ValueError('provide a JSON case on stdin')
        result = evaluate(json.load(sys.stdin, object_pairs_hook=unique_object))
        print(json.dumps(result, allow_nan=False))
        return 0 if result['status'] == 'PASS' else 1
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        print(json.dumps({'status': 'UNRESOLVED', 'error': str(exc)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
