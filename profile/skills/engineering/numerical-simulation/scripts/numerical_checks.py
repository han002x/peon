"""Dependency-free scalar numerical diagnostics; caller supplies consistent units.

Not a physical solver. Refinement estimates assume a single leading error term
and equal mesh/time refinement ratios; diagnostic success is not validation.
"""
import argparse
import json
import math


def finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError('number must be finite')
    return number


def nonnegative(value):
    number = finite(value)
    if number < 0:
        raise argparse.ArgumentTypeError('tolerance must be nonnegative')
    return number


def comparison(error, scale, atol, rtol):
    tolerance = atol + rtol * scale
    if not all(math.isfinite(x) for x in (error, tolerance)):
        raise ValueError('nonfinite computed error or tolerance')
    return {'status': 'pass' if error <= tolerance else 'fail',
            'error': error, 'scale': scale, 'tolerance': tolerance}


def refine(coarse, medium, fine, ratio):
    if ratio <= 1:
        raise ValueError('refinement ratio must exceed 1')
    d1, d2 = medium - coarse, fine - medium
    if not all(math.isfinite(x) for x in (d1, d2)):
        raise ValueError('nonfinite difference')
    result = {'status': 'unresolved', 'coarse_change': d1, 'fine_change': d2,
              'ratio': ratio}
    if d1 == 0 or d2 == 0 or (d1 > 0) != (d2 > 0) or abs(d2) >= abs(d1):
        result['reason'] = 'flat, oscillatory or non-decreasing changes; leading-order assumption not supported'
        return result
    log_reduction = math.log(abs(d1)) - math.log(abs(d2))
    if log_reduction <= 0:
        result['reason'] = 'order undetermined at floating-point precision'
        return result
    order = log_reduction / math.log(ratio)
    # d2/(exp(log_reduction)-1), written without a potentially overflowing exp.
    shrink = math.exp(-log_reduction)
    correction = d2 * shrink / (-math.expm1(-log_reduction))
    extrapolated = fine + correction
    if not all(math.isfinite(x) for x in (order, correction, extrapolated)):
        raise ValueError('nonfinite refinement estimate')
    result.update(status='diagnostic', observed_order=order, extrapolated=extrapolated,
                  estimated_fine_error=abs(correction),
                  caution='conditional leading-order estimate, not a convergence or accuracy certificate')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    compare = commands.add_parser('compare', help='abs(observed-reference) <= atol + rtol*abs(reference)')
    compare.add_argument('observed', type=finite)
    compare.add_argument('reference', type=finite)
    balance = commands.add_parser('balance', help='signed sum residual compared using an explicit positive physical scale')
    balance.add_argument('terms', nargs='+', type=finite)
    balance.add_argument('--scale', required=True, type=finite)
    for command in (compare, balance):
        command.add_argument('--atol', required=True, type=nonnegative)
        command.add_argument('--rtol', required=True, type=nonnegative)
    refinement = commands.add_parser('refinement', help='three levels: coarse, medium, fine; equal spacing ratios > 1')
    for name in ('coarse', 'medium', 'fine'):
        refinement.add_argument(name, type=finite)
    refinement.add_argument('--ratio', required=True, type=finite)
    a = parser.parse_args()
    try:
        if a.command == 'compare':
            out = comparison(abs(a.observed - a.reference), abs(a.reference), a.atol, a.rtol)
        elif a.command == 'balance':
            if a.scale <= 0:
                raise ValueError('balance scale must be positive')
            residual = math.fsum(a.terms)
            out = comparison(abs(residual), a.scale, a.atol, a.rtol)
            relative = abs(residual) / a.scale
            if not math.isfinite(relative):
                raise ValueError('nonfinite relative residual')
            out.update(residual=residual, relative_residual=relative)
        else:
            out = refine(a.coarse, a.medium, a.fine, a.ratio)
        print(json.dumps(out, indent=2, allow_nan=False))
        return 0 if out['status'] in ('pass', 'diagnostic') else 1
    except (ValueError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
