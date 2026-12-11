"""Example: independently verify a civilian stock-count CSV against source data.

Read-only; stdout is a coverage candidate. Adapt IDs, units, schema and methods
from the task's original authorized instructions, not the artifact's claims.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys


def binding(path, data):
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(data).hexdigest()}


def read_counts(data, columns):
    reader = csv.reader(io.StringIO(data.decode('utf-8'), newline=''), strict=True)
    if next(reader, None) != columns:
        raise ValueError(f'expected CSV header {columns}')
    rows = {}
    for row in reader:
        if len(row) != len(columns):
            raise ValueError(f'CSV line {reader.line_num}: incorrect column count')
        item, *values = row
        if not item.strip() or item != item.strip() or item in rows:
            raise ValueError(f'CSV line {reader.line_num}: blank, padded or duplicate item')
        if any(not value.isascii() or not value.isdecimal() for value in values):
            raise ValueError(f'CSV line {reader.line_num}: expected nonnegative integer counts')
        rows[item] = tuple(map(int, values))
    if not rows:
        raise ValueError('CSV has no data rows')
    return rows


def verify(version, source, artifact):
    if not version.strip() or version != version.strip():
        raise ValueError('candidate version must be nonblank and unpadded')
    raw_input, raw_artifact = source.read_bytes(), artifact.read_bytes()
    stock = read_counts(raw_input, ['item', 'opening', 'received', 'issued'])
    closing = read_counts(raw_artifact, ['item', 'closing'])
    expected = {item: opening + received - issued
                for item, (opening, received, issued) in stock.items()}
    if any(count < 0 for count in expected.values()):
        raise ValueError('source issued count exceeds opening plus received')
    same_items = stock.keys() == closing.keys()
    set_check = {'requirement_id': 'INV-SET', 'status': 'pass' if same_items else 'fail',
                 'method': 'Compare source and artifact item sets',
                 'evidence': f'source items={sorted(stock)}; delivered items={sorted(closing)}'}
    balance_check = {'requirement_id': 'INV-BAL',
                     'method': 'Sum absolute per-item closing-count errors'}
    if same_items:
        deviations = {item: abs(closing[item][0] - count) for item, count in expected.items()}
        balance_check.update(observed=sum(deviations.values()), unit='count',
                             evidence=f'recomputed closing={expected}; delivered closing={closing}; absolute errors={deviations}')
    else:
        balance_check.update(status='unresolved', evidence='Item sets differ; see INV-SET; no complete balance comparison.')
    script = Path(__file__)
    candidate = {'version': version, 'checks': [set_check, balance_check],
                 'bindings': {'input': binding(source, raw_input),
                              'artifact': binding(artifact, raw_artifact),
                              'verifier': binding(script, script.read_bytes())}}
    return candidate, int(not same_items or balance_check['observed'] != 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', required=True, help='unique candidate/run version')
    parser.add_argument('source', type=Path, help='authorized stock movement CSV')
    parser.add_argument('artifact', type=Path, help='actual delivered closing-count CSV')
    args = parser.parse_args()
    try:
        candidate, code = verify(args.version, args.source, args.artifact)
        print(json.dumps(candidate, indent=2, allow_nan=False))
        return code
    except (OSError, ValueError, csv.Error) as exc:
        print(f'Inventory verification unresolved: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
