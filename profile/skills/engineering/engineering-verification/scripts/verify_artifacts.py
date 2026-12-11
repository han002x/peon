"""Read-only artifact integrity checks, not engineering certification."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
from pathlib import Path, PurePosixPath
import sys
import stat
import zipfile
import zlib
import lzma

MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
MAX_MEMBERS = 1000


class Unresolved(Exception):
    pass


def row(path, status, message, data=None):
    result = {'path': path, 'status': status, 'message': message}
    if data is not None:
        result['sha256'] = hashlib.sha256(data).hexdigest()
    return result


def aggregate(results):
    statuses = {r['status'] for r in results}
    status = 'fail' if 'fail' in statuses else 'unresolved' if 'unresolved' in statuses else 'pass'
    return {'status': status, 'results': results}


def suffix(name):
    return PurePosixPath(name).suffix.lower()


def valid_name(name):
    if (not isinstance(name, str) or not name or
            any(c in name for c in ('\\', ':', '!', '\x00')) or
            any(ord(c) < 32 or ord(c) == 127 for c in name) or
            any(part in ('', '.', '..') for part in name.split('/'))):
        raise ValueError('expected an exact relative POSIX file path')
    return name


def schema_validator(schema):
    # The contract allows an inline Draft 2020-12 schema only.
    try:
        from jsonschema import Draft202012Validator
        from jsonschema.exceptions import SchemaError
    except ImportError:
        raise Unresolved('jsonschema dependency not installed') from None
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise ValueError('invalid JSON Schema: ' + exc.message) from None
    return Draft202012Validator(schema)


def validate_schema_contract(schema):
    if not isinstance(schema, (bool, dict)):
        raise ValueError('schema must be an inline object or boolean')
    # Conservative scan: reject URI/reference machinery anywhere, even in annotations.
    pending = [schema]
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            if set(node) & {'$ref', '$dynamicRef', '$recursiveRef', '$id', '$schema'}:
                raise ValueError('external or reference-based schema not supported')
            pending.extend(node.values())
        elif isinstance(node, list):
            pending.extend(node)
    try:
        schema_validator(schema)
    except Unresolved:
        pass  # Inspection will report unresolved, never pass.


def string_list(value, key):
    if (not isinstance(value, list) or not value or
            any(not isinstance(x, str) or not x.strip() for x in value) or
            len(value) != len(set(value))):
        raise ValueError(key + ' requires a nonempty list of unique nonblank strings')
    return value


def validate_csv_contract(spec):
    keys = {'columns', 'rows', 'numeric_columns'} & set(spec)
    if not keys:
        return
    if suffix(spec['path']) != '.csv':
        raise ValueError('CSV options require CSV payload')
    for key in ('columns', 'numeric_columns'):
        if key in spec:
            string_list(spec[key], key)
    if 'rows' in spec and (type(spec['rows']) is not int or spec['rows'] < 0):
        raise ValueError('rows requires a nonnegative integer')
    if 'columns' in spec and not set(spec.get('numeric_columns', [])) <= set(spec['columns']):
        raise ValueError('numeric columns must be declared in columns')


def validate_specs(specs, *, members=False):
    if not isinstance(specs, list) or not specs:
        raise ValueError('files must be a nonempty list')
    names = set()
    for spec in specs:
        if not isinstance(spec, dict) or 'path' not in spec or set(spec) - {'path', 'schema', 'columns', 'rows', 'numeric_columns', 'sha256', 'members'}:
            raise ValueError('unknown or missing file specification fields')
        name = valid_name(spec['path'])
        if 'schema' in spec:
            if suffix(name) != '.json':
                raise ValueError('schema requires JSON payload')
            validate_schema_contract(spec['schema'])
        validate_csv_contract(spec)
        if 'sha256' in spec and (not isinstance(spec['sha256'], str) or
                                 not re.fullmatch('[0-9a-f]{64}', spec['sha256'])):
            raise ValueError('sha256 must be 64 lowercase hex characters')
        if suffix(name) == '.zip' and not members:
            if 'members' not in spec:
                raise ValueError('ZIP requires exact members contract')
            validate_specs(spec['members'], members=True)
        elif 'members' in spec:
            raise ValueError('members requires top-level ZIP payload')
        if name in names:
            raise ValueError('duplicate file path: ' + name)
        names.add(name)
    return specs


def validate_manifest(manifest):
    if not isinstance(manifest, dict) or set(manifest) != {'files'}:
        raise ValueError('manifest must contain only files')
    return validate_specs(manifest['files'])


def read_file(root, name):
    p = root
    for part in name.split('/'):
        if not p.is_dir() or part not in {child.name for child in p.iterdir()}:
            raise ValueError('required exact file path missing')
        p = p / part
        if p.is_symlink():
            raise ValueError('symlinked artifact path is not supported')
    if not p.is_file():
        raise ValueError('required regular file missing')
    if p.stat().st_size > MAX_FILE:
        raise Unresolved('file size exceeds inspection limit')
    with p.open('rb') as stream:
        data = stream.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise Unresolved('file size exceeds inspection limit')
    if not data:
        raise ValueError('empty file')
    return data


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON object key: ' + key)
        result[key] = value
    return result


def reject_constant(token):
    raise ValueError('non-finite JSON number: ' + token)


def finite_float(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError('non-finite JSON float')
    return value


def strict_json(text):
    return json.loads(text, object_pairs_hook=unique_pairs,
                      parse_constant=reject_constant, parse_float=finite_float)


def text_payload(data):
    text = data.decode('utf-8-sig')
    if not text.strip() or '\x00' in text:
        raise ValueError('empty or NUL-containing text')
    return text


def inspect_csv(spec, data):
    reader = csv.reader(io.StringIO(text_payload(data), newline=''), strict=True)
    header = next(reader, [])
    if not header or any(not field.strip() for field in header) or len(header) != len(set(header)):
        raise ValueError('CSV header names must be nonempty and unique')
    if 'columns' in spec and header != spec['columns']:
        raise ValueError('CSV ordered headers mismatch')
    numeric = spec.get('numeric_columns', [])
    if not set(numeric) <= set(header):
        raise ValueError('CSV numeric column missing')
    indices = [header.index(name) for name in numeric]
    count = 0
    for record in reader:
        count += 1
        if len(record) != len(header):
            raise ValueError('CSV row width mismatch at data row ' + str(count))
        for index in indices:
            try:
                finite = math.isfinite(float(record[index]))
            except ValueError:
                finite = False
            if not finite:
                raise ValueError('CSV non-finite or invalid number in ' + header[index] + ' at data row ' + str(count))
    if 'rows' in spec and count != spec['rows']:
        raise ValueError('CSV data row count mismatch: ' + str(count))


def assert_fingerprint(spec, data):
    if 'sha256' in spec and hashlib.sha256(data).hexdigest() != spec['sha256']:
        raise ValueError('SHA-256 differs from expected snapshot')


def inspect_payload(spec, data):
    if not data:
        raise ValueError('empty file')
    assert_fingerprint(spec, data)
    ext = suffix(spec['path'])
    if ext == '.json':
        value = strict_json(text_payload(data))
        if 'schema' in spec:
            error = next(schema_validator(spec['schema']).iter_errors(value), None)
            if error is not None:
                raise ValueError('JSON Schema mismatch: ' + error.message)
    elif ext == '.csv':
        inspect_csv(spec, data)
    elif ext in ('.txt', '.md'):
        text_payload(data)
    else:
        raise Unresolved('native parser required for ' + (ext or '(no suffix)'))


def inspect_bytes(label, spec, data):
    try:
        inspect_payload(spec, data)
        return row(label, 'pass', 'payload readable', data)
    except Unresolved as exc:
        return row(label, 'unresolved', str(exc), data)
    except (ValueError, OSError, RecursionError, csv.Error) as exc:
        return row(label, 'fail', str(exc), data)


def check_zip(spec, data):
    name = spec['path']
    assert_fingerprint(spec, data)
    expected = {member['path']: member for member in spec['members']}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        if len(infos) > MAX_MEMBERS:
            raise Unresolved('ZIP member count exceeds inspection limit')
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise ValueError('duplicate ZIP member name')
        for info in infos:
            valid_name(info.orig_filename)
            if info.orig_filename != info.filename or info.is_dir():
                raise ValueError('invalid ZIP file member name')
            mode = stat.S_IFMT(info.external_attr >> 16)
            if mode not in (0, stat.S_IFREG):
                raise ValueError('ZIP member is not a regular file')
        missing = sorted(set(expected) - set(names))
        extra = sorted(set(names) - set(expected))
        if missing or extra:
            raise ValueError(f'ZIP membership mismatch; missing={missing}; extra={extra}')
        if (any(i.file_size > MAX_FILE for i in infos) or
                sum(i.file_size for i in infos) > MAX_TOTAL):
            raise Unresolved('ZIP uncompressed size exceeds inspection limit')
        if any(i.flag_bits & 1 for i in infos):
            raise Unresolved('encrypted ZIP cannot be inspected')
        results = [row(name, 'pass', 'exact ZIP membership; see member rows for payload and CRC checks', data)]
        for member in spec['members']:
            label = name + '!' + member['path']
            payload = None
            try:
                with z.open(member['path']) as stream:
                    payload = stream.read(MAX_FILE + 1)
                    if len(payload) > MAX_FILE:
                        raise Unresolved('ZIP member size exceeds inspection limit')
                    if stream.read(1):
                        raise Unresolved('ZIP member size exceeds inspection limit')
                results.append(inspect_bytes(label, member, payload))
            except (Unresolved, NotImplementedError) as exc:
                results.append(row(label, 'unresolved', str(exc), payload))
            except (ValueError, OSError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error, lzma.LZMAError) as exc:
                results.append(row(label, 'fail', 'ZIP member read failed: ' + str(exc), payload))
        return results


def check_one(root, spec):
    name = spec['path']
    data = None
    try:
        data = read_file(root, name)
        if suffix(name) == '.zip':
            return check_zip(spec, data)
        return [inspect_bytes(name, spec, data)]
    except (Unresolved, NotImplementedError) as exc:
        return [row(name, 'unresolved', str(exc), data)]
    except (ValueError, OSError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error, lzma.LZMAError) as exc:
        return [row(name, 'fail', 'artifact read failed: ' + str(exc), data)]


def validate(root, manifest):
    files = validate_manifest(manifest)
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('artifact root must be a directory')
    results = []
    for spec in files:
        results.extend(check_one(root, spec))
    return aggregate(results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', help='directory holding actual delivered files')
    parser.add_argument('manifest', help='JSON file contract from task instructions')
    args = parser.parse_args(argv)
    try:
        manifest = strict_json(Path(args.manifest).read_text(encoding='utf-8-sig'))
        report = validate(args.root, manifest)
    except (ValueError, OSError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
