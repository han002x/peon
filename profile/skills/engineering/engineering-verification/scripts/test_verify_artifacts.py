import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

CLI = Path(__file__).resolve().with_name('verify_artifacts.py')


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / 'output'
        self.root.mkdir()

    def put(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
        return p

    def invoke(self, files):
        manifest = self.base / 'manifest.json'
        manifest.write_text(json.dumps({'files': files}), encoding='utf-8')
        return subprocess.run([sys.executable, '-B', str(CLI), str(self.root),
                               str(manifest)], capture_output=True, text=True)

    def report(self, files, rc):
        result = self.invoke(files)
        self.assertEqual(result.returncode, rc, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_required_file(self):
        self.put('report.md', '# Results')
        report = self.report([{'path': 'report.md'}], 0)
        self.assertEqual(report['status'], 'pass')
        self.assertEqual(report['results'][0]['path'], 'report.md')
        report = self.report([{'path': 'missing.md'}], 1)
        self.assertEqual(report['status'], 'fail')
        self.assertEqual(report['results'][0]['path'], 'missing.md')

    def test_invalid_manifest(self):
        for files in ([], [{'path': 'x.txt', 'typo': True}],
                      [{'path': '../other.txt'}], [{'path': '/root.txt'}],
                      [{'path': 'a//b.txt'}], [{'path': 'a/./b.txt'}],
                      [{'path': 'C:/a.txt'}], [{'path': 'a\\b.txt'}],
                      [{'path': 'a!b.txt'}], [{'path': 'a.txt'}, {'path': 'a.txt'}]):
            with self.subTest(files=files):
                self.assertEqual(self.invoke(files).returncode, 2)

    def test_file_boundary(self):
        target = self.base / 'outside.txt'
        target.write_text('external', encoding='utf-8')
        (self.root / 'link.txt').symlink_to(target)
        (self.root / 'linked-dir').symlink_to(self.base, target_is_directory=True)
        self.put('Case.txt', 'valid')
        for name in ('link.txt', 'linked-dir/outside.txt', 'case.txt'):
            with self.subTest(name=name):
                self.assertEqual(self.report([{'path': name}], 1)['status'], 'fail')
        (self.root / 'folder.txt').mkdir()
        self.assertEqual(self.report([{'path': 'folder.txt'}], 1)['status'], 'fail')
        self.put('empty.txt', b'')
        self.assertEqual(self.report([{'path': 'empty.txt'}], 1)['status'], 'fail')

    def test_payload_formats(self):
        self.put('data.json', '{"x": 1}')
        self.assertEqual(self.report([{'path': 'data.json'}], 0)['status'], 'pass')
        for body in ('{', '{"x": 1, "x": 2}', '{"x": NaN}', '[Infinity]', '[1e999]'):
            with self.subTest(body=body):
                self.put('data.json', body)
                self.assertEqual(self.report([{'path': 'data.json'}], 1)['status'], 'fail')
        for body in (b'\xff', b' \n\t', b'abc\x00def'):
            self.put('report.md', body)
            self.assertEqual(self.report([{'path': 'report.md'}], 1)['status'], 'fail')
        self.put('drawing.pdf', b'%PDF-1.7 without a parser')
        self.assertEqual(self.report([{'path': 'drawing.pdf'}], 1)['status'], 'unresolved')

    def test_json_schema(self):
        import importlib.util
        self.put('data.json', '{"revision": "A"}')
        spec = {'path': 'data.json', 'schema': {'type': 'object', 'required': ['revision']}}
        if importlib.util.find_spec('jsonschema') is None:
            self.assertEqual(self.report([spec], 1)['status'], 'unresolved')
        else:
            self.assertEqual(self.report([spec], 0)['status'], 'pass')
            self.put('data.json', '{}')
            self.assertEqual(self.report([spec], 1)['status'], 'fail')
            invalid = {'path': 'data.json', 'schema': {'type': 'not-a-type'}}
            self.assertEqual(self.invoke([invalid]).returncode, 2)
        for schema in ({'$ref': 'other.json'}, {'properties': {'x': {'$id': 'urn:x'}}}):
            self.assertEqual(self.invoke([{'path': 'data.json', 'schema': schema}]).returncode, 2)

    def test_csv_structure(self):
        self.put('data.csv', 'case,value\na,1\nb,2\n')
        self.assertEqual(self.report([{'path': 'data.csv'}], 0)['status'], 'pass')
        for body in ('case,case\na,1\n', 'case,\na,1\n', 'case,value\na\n',
                     'case,value\na,1,2\n', 'case,value\n"unterminated,1'):
            with self.subTest(body=body):
                self.put('data.csv', body)
                self.assertEqual(self.report([{'path': 'data.csv'}], 1)['status'], 'fail')

    def test_csv_contract(self):
        spec = {'path': 'data.csv', 'columns': ['case', 'value'], 'rows': 2,
                'numeric_columns': ['value']}
        self.put('data.csv', 'case,value\na,1\nb,2\n')
        self.assertEqual(self.report([spec], 0)['status'], 'pass')
        for body in ('value,case\n1,a\n2,b\n', 'case,value\na,1\n',
                     'case,value\na,NaN\nb,2\n', 'case,value\na,inf\nb,2\n',
                     'case,value\na,TODO\nb,2\n'):
            self.put('data.csv', body)
            self.assertEqual(self.report([spec], 1)['status'], 'fail')
        self.assertEqual(self.invoke([dict(spec, rows=True)]).returncode, 2)
        self.assertEqual(self.invoke([dict(spec, numeric_columns=['absent'])]).returncode, 2)

    def test_fingerprints(self):
        import hashlib
        self.put('report.md', 'candidate A')
        digest = hashlib.sha256(b'candidate A').hexdigest()
        spec = {'path': 'report.md', 'sha256': digest}
        report = self.report([spec], 0)
        self.assertEqual(report['results'][0]['sha256'], digest)
        self.put('report.md', 'candidate B')
        report = self.report([spec], 1)
        self.assertEqual(report['status'], 'fail')
        self.assertNotEqual(report['results'][0]['sha256'], digest)
        self.assertEqual(self.invoke([dict(spec, sha256='not a digest')]).returncode, 2)

    def archive(self, pairs):
        with zipfile.ZipFile(self.root / 'submission.zip', 'w') as archive:
            for name, data in pairs:
                archive.writestr(name, data)

    def test_zip_members(self):
        spec = {'path': 'submission.zip', 'members': [{'path': 'output/report.md'}]}
        self.archive([('output/report.md', 'result')])
        self.assertEqual(self.report([spec], 0)['status'], 'pass')
        for pairs in ([('report.md', 'wrong location')],
                      [('output/report.md', 'a'), ('extra.txt', 'unexpected')],
                      [('output/report.md', 'a'), ('output/report.md', 'b')]):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                self.archive(pairs)
            self.assertEqual(self.report([spec], 1)['status'], 'fail')
        self.put('submission.zip', 'not a ZIP file')
        self.assertEqual(self.report([spec], 1)['status'], 'fail')
        self.assertEqual(self.invoke([{'path': 'submission.zip'}]).returncode, 2)

    def test_zip_payloads(self):
        spec = {'path': 'submission.zip', 'members': [
            {'path': 'results.csv', 'columns': ['case', 'value'], 'numeric_columns': ['value']},
            {'path': 'model.json'}]}
        self.archive([('results.csv', 'case,value\na,3\n'), ('model.json', '{}')])
        report = self.report([spec], 0)
        self.assertEqual([r['path'] for r in report['results']],
                         ['submission.zip', 'submission.zip!results.csv', 'submission.zip!model.json'])
        self.put('model.json', '{}')  # A correct loose copy must not conceal a broken member.
        self.archive([('results.csv', 'case,value\na,3\n'), ('model.json', '{')])
        report = self.report([spec], 1)
        self.assertEqual(report['results'][-1]['status'], 'fail')
        self.archive([('drawing.pdf', '%PDF-1.7')])
        report = self.report([{'path': 'submission.zip', 'members': [{'path': 'drawing.pdf'}]}], 1)
        self.assertEqual(report['status'], 'unresolved')

    def test_crc_corruption(self):
        body = b'UNIQUE PAYLOAD CONTENT'
        self.archive([('report.md', body)])
        p = self.root / 'submission.zip'
        raw = p.read_bytes()
        self.assertIn(body, raw)  # archive fixture uses ZIP_STORED
        p.write_bytes(raw.replace(body, b'X' + body[1:], 1))
        report = self.report([{'path': 'submission.zip', 'members': [{'path': 'report.md'}]}], 1)
        self.assertEqual(report['results'][-1]['status'], 'fail')
        self.assertIn('CRC', report['results'][-1]['message'])

    def test_limits(self):
        import verify_artifacts as v
        from unittest.mock import patch
        self.put('large.txt', b'12345')
        self.archive([('one.txt', 'a'), ('two.txt', 'b')])
        with patch.object(v, 'MAX_FILE', 4):
            self.assertEqual(v.validate(self.root, {'files': [{'path': 'large.txt'}]})['status'], 'unresolved')
        spec = {'path': 'submission.zip', 'members': [{'path': 'one.txt'}, {'path': 'two.txt'}]}
        with patch.object(v, 'MAX_MEMBERS', 1):
            self.assertEqual(v.validate(self.root, {'files': [spec]})['status'], 'unresolved')
        with patch.object(v, 'MAX_TOTAL', 1):
            self.assertEqual(v.validate(self.root, {'files': [spec]})['status'], 'unresolved')

    def test_aggregate_and_read_only(self):
        self.put('report.md', 'result')
        self.put('drawing.pdf', '%PDF-1.7')
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        report = self.report([{'path': 'drawing.pdf'}, {'path': 'report.md'}, {'path': 'missing.txt'}], 1)
        self.assertEqual(report['status'], 'fail')
        self.assertEqual([r['status'] for r in report['results']], ['unresolved', 'pass', 'fail'])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_deflate_corruption(self):
        p = self.root / 'submission.zip'
        with zipfile.ZipFile(p, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('report.md', 'repeat ' * 100)
        raw = bytearray(p.read_bytes())
        name_len = int.from_bytes(raw[26:28], 'little')
        extra_len = int.from_bytes(raw[28:30], 'little')
        start = 30 + name_len + extra_len
        raw[start] = (raw[start] & 0xf8) | 7  # invalid DEFLATE block type
        p.write_bytes(raw)
        report = self.report([{'path': 'submission.zip', 'members': [{'path': 'report.md'}]}], 1)
        self.assertEqual(report['status'], 'fail')
