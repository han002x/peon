"""Exercise the standalone template with synthetic data, independent of graph generation."""
import base64
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def payload():
    def step(id, attempt, action, order, **fields):
        return dict(id=id, attempt=attempt, action=action, order=order, actor='worker',
                    timestamp='2026-01-01T00:00:00Z', provenance='recorded', status='exited',
                    gate_status=None, inputs=[], outputs=None, evidence=[], log_refs=[], missing=[]) | fields
    report: dict = dict(path='v3_evidence/selected.json', kind='coverage', status='pass', coverage='1/1',
                  selected=True, timestamp='2026-01-01T00:00:00Z',
                  details={'mandatory': {'passed': 1, 'total': 1, 'failed': [], 'missing': [], 'unresolved': []},
                           'results': [{'requirement_id': 'REQ-1', 'status': 'pass', 'observed': 0, 'expected': {'limit': 0}}]})
    report['details'].update({'requirements': [dict(id=f'row-{i}', requirement_id=f'other-{i}', kind='numeric', unit='m', observed_unit='cm', observed=2, value=17, path='safe.txt', operator='>=', limit=1, expected={'operator':'<=', 'value':29, 'limit':3, 'unit':'mm', 'kind':'manual', 'lower':-2}, lower=-4) for i in range(405)],
                              'requirements_total': 499, 'files': [], 'files_total': 9})
    ref = {'path': 'v3_evidence/selected.json', 'sha256': 'a'*64, 'bytes': 42, 'current_match': False}
    steps = [step('basis', 'basis', 'basis', 1),
             step('candidate', 'initial', 'candidate', 2),
             step('negative', 'negative1', 'negative', 3, gate_status='fail'),
             step('verify', 'initial', 'verify', 4, gate_status='fail'),
             step('revision', 'revision1', 'candidate', 5, inputs=None, missing=['Dependency not recorded: worker:missing'],
                  information={'inputs': [
                      {'kind': 'instructions', 'label': 'Original instructions', 'provenance': 'available-context', 'description': 'Available, not confirmed read.', 'refs': [{'path': 'instruction.md'}], 'related_steps': []},
                      {'kind': 'verification', 'label': 'Prior verification findings', 'provenance': 'expected-workflow', 'description': 'Possible revision loop input.', 'refs': [{'path': 'v3_evidence/prior.json', 'bytes': 72}], 'related_steps': ['verify', 'missing-id']}],
                      'outputs': [{'kind': 'candidate', 'label': 'Revised candidate', 'provenance': 'observed-evidence', 'description': 'Retained evidence, not confirmed produced.', 'refs': [{'path': 'v3_evidence/revised.json', 'sha256': 'b'*64}], 'related_steps': []}]}),
             step('coverage', 'revision1', 'coverage', 6, gate_status='pass', outputs=[ref], evidence=[report],
                  finish_seq=123, depends_on=['revision'], log_refs_total=15,
                  log_refs=[{'source': 'worker.log', 'line': i, 'timestamp': '2026-01-01T00:00:00Z', 'task': 'demo', 'epoch_s': 1767225600, 'association': 'approximate ±60 s window'} for i in range(5,17)]),
             step('publish', 'publish', 'publish', 7, provenance='historical-mtime', inputs=None,
                  information={'inputs': [
                      {'kind': 'log-observations', 'label': 'Nearby worker log observations', 'provenance': 'observed-evidence', 'description': 'Approximate.', 'refs': [], 'related_steps': []},
                      {'kind': 'instructions', 'label': 'Original task instructions', 'provenance': 'available-context', 'refs': [], 'related_steps': []},
                      {'kind': 'source-files', 'label': 'Available input files', 'provenance': 'available-context', 'refs': [{'path':f'input-{i}.txt', 'bytes':i} for i in range(21)], 'related_steps': []},
                      {'kind': 'check-results', 'label': 'Verification and check results', 'provenance': 'expected-workflow', 'refs': [], 'related_steps': ['revision']}],
                      'outputs': [{'kind': 'selected-coverage', 'label': 'Selected coverage report', 'provenance': 'observed-evidence', 'refs': [], 'related_steps': []}]})]
    def edge(a, b, kind, label):
        return {'from': a, 'to': b, 'kind': kind, 'label': label}
    edges = [edge('basis', 'candidate', 'dependency', 'Recorded dependency'),
             edge('candidate', 'negative', 'dependency', 'Recorded dependency'),
             edge('candidate', 'verify', 'order', 'Observed actor order'),
             edge('verify', 'revision', 'approximate', 'Next retained file observation'),
             edge('revision', 'coverage', 'order', 'Observed actor order'),
             edge('revision', 'publish', 'dependency', 'Recorded dependency'),
             edge('coverage', 'publish', 'dependency', 'Recorded dependency'),
             edge('coverage', 'publish', 'order', 'Observed actor order')]
    context = {'instruction': {'text': 'Synthetic <img src=x onerror=alert(1)> brief'},
               'inputs': [{'path': 'environment/files/test.png', 'href': 'test.png', 'bytes': 42},
                          {'path': 'environment/files/notes.md', 'href': 'notes.md', 'bytes': 9},
                          {'path': 'environment/files/unsafe.md', 'href': 'https://example.invalid/unsafe', 'bytes': 9}]}
    return {'run': 'v3', 'tasks': {'demo': {'task': 'demo', 'run': 'v3', 'steps': steps, 'edges': edges,
                                             'selected_coverage': report['path'], 'context': context},
                                   'empty': {'task': 'empty', 'run': 'v3', 'steps': [], 'edges': [], 'context': context}}}


def render():
    template = (ROOT/'tools/harness_debugger.html').read_text()
    script = (ROOT/'tools/harness_debugger.js').read_text()
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return template.replace('__HASH__', digest).replace('__SCRIPT__', script).replace('__DATA__', escape(json.dumps(payload()), quote=True))


class MarkupTests(unittest.TestCase):
    def test_one_canvas_shell(self):
        class Parser(HTMLParser):
            ids = []
            def handle_starttag(self, tag, attrs):
                if 'id' in dict(attrs): self.ids.append(dict(attrs)['id'])
        self.assertTrue((ROOT/'tools/harness_debugger.html').exists(), 'standalone canvas template missing')
        p = Parser(); p.feed(render())
        for id in ('canvas', 'inspector', 'task-picker', 'zoom-in', 'zoom-out', 'fit', 'expand', 'collapse',
                   'prev', 'next', 'blocker', 'brief-dialog', 'brief', 'inputs'):
            self.assertEqual(p.ids.count(id), 1, id)
        self.assertNotIn('trace-chain', p.ids)
        self.assertEqual(len(p.ids), len(set(p.ids)))


CHROME = next((p for name in ('google-chrome', 'chromium', 'chromium-browser') if (p := shutil.which(name))), None)
try:
    from websockets.sync.client import connect
except ImportError:
    connect = None


@unittest.skipUnless(CHROME and connect, 'local Chrome and websockets.sync required')
class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert CHROME and connect
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(cls.temp.cleanup)
        path = Path(cls.temp.name); page = path/'report.html'; page.write_text(render())
        (path/'test.png').write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aDuoAAAAASUVORK5CYII='))
        cls.image_uri = (path/'test.png').as_uri()
        profile = path/'profile'
        cls.browser = subprocess.Popen([CHROME, '--headless', '--no-sandbox', '--disable-background-networking',
                                        '--disable-gpu', '--no-first-run', '--disable-default-apps',
                                        f'--user-data-dir={profile}', '--remote-debugging-port=0',
                                        '--window-size=1440,1000', page.as_uri()],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.addClassCleanup(cls.stop_browser)
        until = time.monotonic() + 15
        portfile = profile/'DevToolsActivePort'
        while not portfile.exists() and time.monotonic() < until:
            time.sleep(.1)
        port = portfile.read_text().splitlines()[0]; cls.endpoint = f'http://127.0.0.1:{port}'
        while time.monotonic() < until:
            with urlopen(cls.endpoint+'/json/list', timeout=2) as response: tabs = json.load(response)
            target = next((t for t in tabs if t.get('url') == page.as_uri()), None)
            if target: break
            time.sleep(.1)
        else: raise RuntimeError('Chrome did not open test page')
        cls.ws = connect(target['webSocketDebuggerUrl']); cls.addClassCleanup(cls.ws.close)
        cls.seq = 0

    @classmethod
    def stop_browser(cls):
        cls.browser.terminate()
        try: cls.browser.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.browser.kill(); cls.browser.wait()

    @classmethod
    def cdp(cls, method, params=None):
        cls.seq += 1; seq = cls.seq
        cls.ws.send(json.dumps({'id': seq, 'method': method, 'params': params or {}}))
        while True:
            message = json.loads(cls.ws.recv(timeout=10))
            if message.get('id') == seq:
                if 'error' in message: raise AssertionError(message['error'])
                return message['result']

    @classmethod
    def js(cls, expression):
        result = cls.cdp('Runtime.evaluate', {'expression': expression, 'returnByValue': True})
        if 'exceptionDetails' in result: raise AssertionError(result['exceptionDetails'])
        return result['result'].get('value')

    def setUp(self):
        # Reload to isolate each interaction test, including selected task and viewport.
        old = self.js('performance.timeOrigin')
        self.cdp('Page.reload')
        until = time.monotonic() + 5
        while time.monotonic() < until:
            if self.js(f'performance.timeOrigin !== {old} && document.readyState === "complete" && !!document.getElementById("task-picker")'): break
            time.sleep(.05)
        else: self.fail('Test page did not finish reloading')

    def test_script_executes_under_csp_and_groups_are_consecutive(self):
        self.assertEqual(self.js('document.querySelectorAll("#task-picker option").length'), 2)
        self.assertEqual(self.js('document.querySelectorAll("#graph .cluster").length'), 6)
        self.assertEqual(self.js('document.querySelectorAll("#graph .step").length'), 5)
        self.assertIn('1/1', self.js('document.getElementById("outcome").textContent'))
        self.assertIn('SELECTED COVERAGE', self.js('document.querySelector(".cluster.selected-report")?.textContent') or '')
        self.js('document.getElementById("expand").click()')
        self.assertIn('1/1 checks', self.js('document.querySelector(".step.selected-report")?.textContent') or '')
        self.assertEqual(self.js('document.querySelectorAll("#graph .step").length'), 7)
        self.js('document.getElementById("collapse").click()')
        self.assertEqual(self.js('document.querySelectorAll("#graph .step").length'), 5)

    def test_glossary_opens_with_keyboard_and_explains_selected_step(self):
        self.js('document.getElementById("help").focus()')
        self.cdp('Input.dispatchKeyEvent', {'type':'keyDown','key':'Enter','code':'Enter','text':'\r','windowsVirtualKeyCode':13})
        self.cdp('Input.dispatchKeyEvent', {'type':'keyUp','key':'Enter','code':'Enter','windowsVirtualKeyCode':13})
        self.assertTrue(self.js('document.getElementById("help-dialog").open'))
        text = self.js('document.getElementById("help-dialog").innerText').lower()
        sources = self.js("[...document.querySelectorAll('#help-body h3')].find(h=>h.textContent.startsWith('Provenance')).nextElementSibling.querySelectorAll('dt').length")
        self.assertEqual(sources, 3)
        for term in ('basis', 'candidate', 'verification', 'coverage', 'artifact', 'negative control', 'parent',
                     'continuation', 'application', 'publish', 'compare', 'attempt', 'revision', 'initial', 'unlinked',
                     'recorded', 'historical-mtime', 'unknown', 'explicitly empty', 'unreadable',
                     'interrupted', 'exited', 'running', 'blocked', 'unresolved', 'pass', 'fail', 'error', 'gap',
                     'not a dependency', 'not causal', 'not benchmark', 'selected coverage',
                     'fit entire diagram', 'expand all attempts', 'collapse all attempts', 'first production blocker',
                     'original instructions', 'available input files', 'show or hide step details'):
            self.assertIn(term, text)
        self.cdp('Input.dispatchKeyEvent', {'type':'keyDown','key':'Escape','code':'Escape','windowsVirtualKeyCode':27})
        self.assertFalse(self.js('document.getElementById("help-dialog").open'))
        self.assertEqual(self.js('document.activeElement.id'), 'help')
        self.js('document.getElementById("next").click()')
        body = self.js('document.getElementById("inspect-body").innerText').lower()
        self.assertIn('proposed solution', body)
        self.assertIn('first attempt', body)
        self.assertIn('not necessarily', body)
        self.js('document.getElementById("next").click()')
        self.assertIn('not a production blocker', self.js('document.getElementById("inspect-body").innerText'))
        self.js('document.getElementById("blocker").click();document.getElementById("next").click()')
        self.assertIn('revision', self.js('document.getElementById("inspect-body").innerText').lower())
        self.js('document.getElementById("next").click();document.getElementById("next").click()')
        self.assertIn('not action times or causal dependencies', self.js('document.getElementById("inspect-body").innerText'))

    def test_compact_controls_keep_accessible_names_and_actions(self):
        ids = ['zoom-in','zoom-out','fit','expand','collapse','prev','next','blocker','toggle-inspector',
               'hide-inspector','brief','inputs','help','close-context','close-help']
        buttons = self.js(f'{json.dumps(ids)}.map(id=>{{const b=document.getElementById(id);return [id,b.title,b.getAttribute("aria-label"),b.innerText]}})')
        for id, title, name, text in buttons:
            self.assertTrue(title and name, id)
            self.assertFalse(any(c.isascii() and c.isalnum() for c in text), (id,text))
        self.assertEqual(self.js('document.querySelector(".toolbar").getBoundingClientRect().height < 60'), True)
        self.js('document.getElementById("brief").focus()')
        self.cdp('Input.dispatchKeyEvent', {'type':'keyDown','key':'Enter','code':'Enter','text':'\r','windowsVirtualKeyCode':13})
        self.cdp('Input.dispatchKeyEvent', {'type':'keyUp','key':'Enter','code':'Enter','windowsVirtualKeyCode':13})
        self.assertTrue(self.js('document.getElementById("brief-dialog").open'))
        self.js('document.getElementById("close-context").click()')
        self.assertFalse(self.js('document.getElementById("brief-dialog").open'))

    def test_compact_cards_and_link_key_explain_symbols_without_losing_detail(self):
        card = self.js('(()=>{const g=document.querySelector(".step[data-id=basis]");return {w:+g.querySelector("rect").getAttribute("width"),h:+g.querySelector("rect").getAttribute("height"),name:g.getAttribute("aria-label"),lines:Array.from(g.querySelectorAll("text"),t=>t.firstChild?.textContent||"")}})()')
        self.assertLess(card['w'], 245)
        self.assertLess(card['h'], 110)
        self.assertIn('In 0', ' '.join(card['lines']))
        self.assertIn('Out ?', ' '.join(card['lines']))
        self.assertIn('explicitly empty', card['name'].lower())
        self.assertIn('unknown', card['name'].lower())
        self.assertIn('requirements', card['name'].lower())
        self.assertTrue(self.js('Array.from(document.querySelectorAll(".edge-label"),e=>e.firstChild.textContent).every(s=>s.length<=14)'))
        self.assertIn('not causal', self.js('document.querySelector(".edge.approximate title").textContent'))
        self.js('document.getElementById("legend-help").click()')
        self.assertTrue(self.js('document.getElementById("help-dialog").open'))
        self.assertIn('In / Out', self.js('document.getElementById("help-body").innerText'))
        self.js('document.getElementById("close-help").click()')
        self.js('document.querySelector(".cluster.selected-report").dispatchEvent(new MouseEvent("click",{bubbles:true}))')
        self.assertIn('revision',self.js('document.getElementById("inspect-body").innerText').lower())
        self.assertIn('1/1 checks',self.js('document.querySelector(".step.selected-report").textContent'))

    def test_card_information_distinguishes_possible_context_from_recorded_io(self):
        self.js('document.getElementById("expand").click()')
        card = self.js('(()=>{const g=document.querySelector(".step[data-id=revision]");return {title:g.querySelector("title").textContent,lines:Array.from(g.querySelectorAll("text"),t=>t.firstChild.textContent)}})()')
        text = ' '.join(card['lines']).lower()
        for term in ('in', 'instructions', 'ctx', 'out', 'candidate', 'obs', '?'):
            self.assertIn(term, text)
        for term in ('original instructions', 'prior verification findings', 'revised candidate', 'possible', 'not confirmed', 'unknown'):
            self.assertIn(term, card['title'].lower())
        publish = self.js('Array.from(document.querySelectorAll(".step[data-id=publish] text"),t=>t.firstChild.textContent).join(" ")')
        self.assertIn('Checks Poss', publish)
        self.assertIn('Selected coverage Obs', publish)
        self.js('document.getElementById("legend-help").click()')
        body = self.js('document.getElementById("help-body").innerText')
        for term in ('Ctx', 'Obs', 'Poss', 'Ref', 'not confirmed'):
            self.assertIn(term, body)
        self.js('document.getElementById("close-help").click()')

    def test_information_inspector_links_reveal_related_steps_without_inventing_edges(self):
        self.js('document.getElementById("blocker").click();document.getElementById("next").click()')
        body = self.js('document.getElementById("inspect-body").innerText')
        for term in ('Information in', 'Information out', 'Original instructions', 'Prior verification findings', 'Revised candidate', 'Possible revision loop input.', 'v3_evidence/prior.json', '72', 'v3_evidence/revised.json', 'b'*64, 'not confirmed', 'Actual file references', 'missing-id'):
            self.assertIn(term, body)
        self.assertLess(body.index('Information in'), body.index('Checks & retained evidence'))
        self.js('document.getElementById("collapse").click()')
        before = self.js('Array.from(document.querySelectorAll(".edge"),e=>e.dataset.endpoints).flatMap(s=>JSON.parse(s)).length')
        self.js('Array.from(document.querySelectorAll("#inspect-body button")).find(b=>b.textContent.includes("Independent verification")).click()')
        self.assertEqual(self.js('document.querySelector(".step.current").dataset.id'), 'verify')
        self.js('document.getElementById("collapse").click()')
        self.assertEqual(self.js('Array.from(document.querySelectorAll(".edge"),e=>e.dataset.endpoints).flatMap(s=>JSON.parse(s)).length'), before)
        self.js('document.querySelector(".step[data-id=publish]").dispatchEvent(new MouseEvent("click",{bubbles:true}))')
        self.js('Array.from(document.querySelectorAll("#inspect-body summary")).find(s=>s.textContent==="21 references").click()')
        self.assertEqual(self.js('document.querySelectorAll(".info-entry .files li").length'),21)
        self.assertIn('input-20.txt',self.js('document.getElementById("inspect-body").innerText'))

    def test_structured_checks_and_trace_retain_all_safe_fields_and_totals(self):
        self.js('document.getElementById("blocker").click();document.getElementById("next").click();document.getElementById("next").click()')
        body = self.js('document.getElementById("inspect-body").innerText')
        for term in ('405 of 499', '0 of 9', 'row-404', 'other-404', 'numeric', 'safe.txt', 'cm', 'mm', '17', '29', '-4', '-2', '123', '12 of 15'):
            self.assertIn(term, body)
        self.assertEqual(self.js('document.querySelectorAll("#inspect-body tbody tr").length'),406)
        self.js('Array.from(document.querySelectorAll("#inspect-body details")).find(d=>d.querySelector("summary").textContent.includes("retained trace")).open=true')
        body = self.js('document.getElementById("inspect-body").innerText')
        self.assertIn('1767225600', body)
        self.assertEqual(body.count('worker.log'), 12)

    def test_inspector_section_navigation_and_wider_layout(self):
        self.cdp('Emulation.setDeviceMetricsOverride',{'width':1440,'height':900,'deviceScaleFactor':1,'mobile':False})
        self.addCleanup(self.cdp,'Emulation.clearDeviceMetricsOverride')
        self.js('document.getElementById("blocker").click();document.getElementById("next").click();document.getElementById("next").click()')
        initial=self.js('document.getElementById("inspector").getBoundingClientRect().width')
        self.js('document.getElementById("widen-inspector").click()')
        self.assertGreater(self.js('document.getElementById("inspector").getBoundingClientRect().width'), initial+100)
        self.js('(()=>{const s=document.getElementById("inspect-jump");s.value="inspect-trace";s.dispatchEvent(new Event("change"));})()')
        self.assertTrue(self.js('(()=>{const h=document.getElementById("inspect-trace").getBoundingClientRect(), p=document.getElementById("inspector").getBoundingClientRect();return h.top>=p.top&&h.bottom<=p.bottom})()'))
        self.assertTrue(self.js('document.getElementById("inspector").scrollTop>0'))
        self.assertTrue(self.js('document.getElementById("inspect-jump").getBoundingClientRect().top>=document.getElementById("inspector").getBoundingClientRect().top'))
        self.js('document.getElementById("widen-inspector").click()')
        self.assertEqual(self.js('document.getElementById("inspector").getBoundingClientRect().width'),initial)
        for width in (600,390):
            self.cdp('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':False})
            self.assertTrue(self.js('document.documentElement.scrollWidth<=innerWidth'))
            self.js('(()=>{const s=document.getElementById("inspect-jump");s.value="inspect-information-out";s.dispatchEvent(new Event("change"));})()')
            self.assertTrue(self.js('(()=>{const h=document.getElementById("inspect-information-out").getBoundingClientRect();return h.top>=0&&h.bottom<=innerHeight})()'))

    def test_projected_edges_keep_original_endpoints(self):
        edges = self.js('Array.from(document.querySelectorAll(".edge"), e => ({kind:e.dataset.kind, pairs:JSON.parse(e.dataset.endpoints)}))')
        self.assertEqual(len(edges), 6)  # one internal, one aggregated
        self.assertIn({'kind':'dependency','pairs':[['revision','publish'],['coverage','publish']]}, edges)
        self.assertEqual(self.js('document.querySelectorAll(".edge.approximate").length'), 1)
        self.js('document.getElementById("expand").click()')
        self.assertEqual(self.js('document.querySelectorAll(".edge").length'), 8)
        self.assertEqual(self.js('document.querySelectorAll(".missing-link").length'), 1)
        self.assertIn('missing dependency',self.js('document.querySelector(".gap-label").textContent'))
    def test_inspector_navigation_skips_negative_control_blocker(self):
        self.js('document.getElementById("blocker").click()')
        self.assertEqual(self.js('document.querySelector(".step.current")?.dataset.id'), 'verify')
        self.js('document.getElementById("next").click()')
        self.assertEqual(self.js('document.querySelector(".step.current")?.dataset.id'), 'revision')
        self.assertIn('Dependency not recorded', self.js('document.getElementById("inspect-body").innerText'))
        self.js('document.getElementById("next").click()')
        self.js('Array.from(document.querySelectorAll("#inspect-body details")).find(d=>d.querySelector("summary").textContent.includes("retained trace")).open=true')
        body = self.js('document.getElementById("inspect-body").innerText')
        for text in ('Inputs', 'Explicitly empty', 'Outputs', 'Checks', 'Trace', 'SHA256', 'changed since recorded', 'approximate', 'REQ-1'):
            self.assertIn(text, body)
        self.assertEqual(self.js('Array.from(document.querySelectorAll("#inspect-body tbody tr td"),e=>e.textContent).filter(x=>x==="0").length'), 2)
        self.assertFalse(self.js('document.getElementById("raw-record").open'))
        self.js('document.getElementById("collapse").click()')
        self.assertEqual(self.js('document.querySelector(".cluster.current")?.getAttribute("aria-expanded")'), 'false')
        self.js('document.getElementById("next").click()')
        self.assertEqual(self.js('document.querySelector(".step.current")?.dataset.id'), 'publish')
        self.assertTrue(self.js('document.getElementById("next").disabled'))
        self.assertIn('Not recorded',self.js('document.getElementById("inspect-body").innerText'))
        self.js('document.getElementById("task-picker").value="empty";document.getElementById("task-picker").dispatchEvent(new Event("change"))')
        self.assertTrue(self.js('document.getElementById("next").disabled && document.getElementById("prev").disabled'))
        self.assertIn('No recorded steps', self.js('document.querySelector(".empty-label").textContent'))
    def test_context_modals_filter_and_open_local_file_without_markup_injection(self):
        self.js('document.getElementById("brief").click()')
        self.assertTrue(self.js('document.getElementById("brief-dialog").open'))
        self.assertIn('<img src=x onerror=alert(1)>', self.js('document.getElementById("instruction-text").textContent'))
        self.assertEqual(self.js('document.querySelectorAll("#instruction-text img").length'), 0)
        self.js('document.getElementById("close-context").click();document.getElementById("inputs").click()')
        self.assertEqual(self.js('document.querySelectorAll("#file-list a").length'), 2)
        self.js('document.getElementById("file-filter").value=".png";document.getElementById("file-filter").dispatchEvent(new Event("input"))')
        self.assertIn('1 of 3', self.js('document.getElementById("file-count").textContent'))
        center = self.js('(()=>{const r=document.querySelector("#file-list a").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()')
        for event in ('mousePressed','mouseReleased'):
            self.cdp('Input.dispatchMouseEvent', {'type':event, 'button':'left', 'clickCount':1, **center})
        until = time.monotonic()+5
        while time.monotonic()<until:
            with urlopen(self.endpoint+'/json/list',timeout=2) as response: tabs=json.load(response)
            if any(t['url']==self.image_uri for t in tabs): break
            time.sleep(.1)
        else: self.fail('Local PNG did not open in a new tab')
        target=next(t for t in tabs if t['url']==self.image_uri)
        self.cdp('Target.closeTarget',{'targetId':target['id']})
        self.js('document.getElementById("close-context").click()')

    def test_canvas_zoom_pan_keyboard_and_responsive_geometry(self):
        self.cdp('Emulation.setDeviceMetricsOverride', {'width':1440,'height':900,'deviceScaleFactor':1,'mobile':False})
        self.js('document.getElementById("fit").click()')
        before=self.js('document.getElementById("graph").getAttribute("transform")')
        self.js('document.getElementById("zoom-in").click()')
        self.assertNotEqual(before,self.js('document.getElementById("graph").getAttribute("transform")'))
        self.js('document.getElementById("blocker").click()')
        before=self.js('document.getElementById("graph").getAttribute("transform")')
        # Real mouse wheel and background drag, away from toolbar and cards.
        self.cdp('Input.dispatchMouseEvent',{'type':'mouseWheel','x':10,'y':650,'deltaX':0,'deltaY':-120})
        time.sleep(.1)
        self.assertNotEqual(before,self.js('document.getElementById("graph").getAttribute("transform")'))
        before=self.js('document.getElementById("graph").getAttribute("transform")')
        self.cdp('Input.dispatchMouseEvent',{'type':'mousePressed','x':10,'y':680,'button':'left','clickCount':1})
        self.cdp('Input.dispatchMouseEvent',{'type':'mouseMoved','x':65,'y':710,'buttons':1})
        self.cdp('Input.dispatchMouseEvent',{'type':'mouseReleased','x':65,'y':710,'button':'left','clickCount':1})
        self.assertNotEqual(before,self.js('document.getElementById("graph").getAttribute("transform")'))
        self.js('document.querySelector(".step[data-id=negative]").focus()')
        self.cdp('Input.dispatchKeyEvent',{'type':'keyDown','key':'Enter','code':'Enter','windowsVirtualKeyCode':13})
        self.cdp('Input.dispatchKeyEvent',{'type':'keyUp','key':'Enter','code':'Enter','windowsVirtualKeyCode':13})
        self.assertIn('Negative control',self.js('document.getElementById("inspect-body").innerText'))
        self.js('document.getElementById("toggle-inspector").click()')
        self.assertTrue(self.js('document.getElementById("inspector").hidden'))
        self.js('document.getElementById("toggle-inspector").click()')
        for width in (1440,600,390):
            self.cdp('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':False})
            self.js('document.getElementById("blocker").click()')
            self.assertTrue(self.js('document.documentElement.scrollWidth<=innerWidth'))
            self.assertTrue(self.js('Array.from(document.querySelectorAll(".step,.cluster")).every(g=>Array.from(g.querySelectorAll("text")).every(t=>t.getComputedTextLength()<=Number(g.querySelector("rect").getAttribute("width"))-20))'))
            self.assertTrue(self.js('document.getElementById("inspector").getBoundingClientRect().width>0'))
            if folder:=os.environ.get('HARNESS_UI_SCREENSHOTS'):
                png=self.cdp('Page.captureScreenshot',{'format':'png'})['data']
                (Path(folder)/f'harness-ui-{width}.png').write_bytes(base64.b64decode(png))
                self.js('document.getElementById("next").click()')
                if width<721: self.js('document.getElementById("inspector").scrollIntoView({block:"start"})')
                png=self.cdp('Page.captureScreenshot',{'format':'png'})['data']
                (Path(folder)/f'harness-information-{width}.png').write_bytes(base64.b64decode(png))
            self.js('document.getElementById("legend-help").click()')
            self.assertTrue(self.js('document.getElementById("help-dialog").getBoundingClientRect().width<=innerWidth'))
            if folder:=os.environ.get('HARNESS_UI_SCREENSHOTS'):
                png=self.cdp('Page.captureScreenshot',{'format':'png'})['data']
                (Path(folder)/f'harness-help-{width}.png').write_bytes(base64.b64decode(png))
            self.js('document.getElementById("close-help").click()')
        self.cdp('Emulation.clearDeviceMetricsOverride')


if __name__ == '__main__':
    unittest.main()
