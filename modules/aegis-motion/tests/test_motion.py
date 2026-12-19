"""Independent synthetic expectations, real CLI and negative trust boundaries."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import motion


class MotionEndToEnd(unittest.TestCase):
    def test_typed_event_attributes_preserve_false_zero_absence_and_utc(self):
        data = json.loads((ROOT/'fixtures/synthetic.json').read_text())
        fields = {'reviewed': ('boolean', False), 'count': ('integer', 0), 'rate': ('float', 1.25),
                  'stage': ('string', 'Préparation & <test>'), 'due': ('time', '2026-11-28T10:00:00Z')}
        data['events'][1]['attributes'] = {key:{'type':typ,'value':value} for key,(typ,value) in fields.items()}
        events,_ = motion.prepare(data)
        ocel, xes = motion.exports(events)
        row = next(t for t in ocel['eventTypes'] if t['name']=='observation')
        types = {a['name']:a['type'] for a in row['attributes']}
        first,second = [e for e in ocel['events'] if e['type']=='observation'][:2]
        values = {a['name']:a['value'] for a in first['attributes']}
        xml = ET.fromstring(xes).findall('.//event')[1]
        for key,(typ,value) in fields.items():
            self.assertEqual(types['detail_'+key], typ)
            self.assertIs(type(values['detail_'+key]), type(value))
            self.assertEqual(values['detail_'+key], value)
            self.assertNotIn('detail_'+key, {a['name'] for a in second['attributes']})
            node=xml.find(f"./*[@key='aegis:detail_{key}']")
            self.assertEqual(node.tag, {'time':'date','integer':'int'}.get(typ,typ))
            self.assertEqual(node.get('value'), 'false' if typ=='boolean' else str(value))

    def object_fixture(self):
        doc = json.loads((ROOT/'fixtures/synthetic.json').read_bytes())
        for event, count in zip(doc['events'][:3], (0, 0, 99)):
            event['objects'] = [{'type':'request', 'id':'r1', 'qualifier':'input',
                'attributes':{'count':{'type':'integer', 'value':count}}}]
        replacement = doc['corrections'][0]['replacement']
        replacement['objects'] = copy.deepcopy(doc['events'][2]['objects'])
        replacement['objects'][0]['attributes']['count']['value'] = 2
        return doc

    def test_object_relationships_preserve_direction_and_effective_declarations(self):
        doc = self.object_fixture()
        edge = {'objectId':'batch:b1','qualifier':'part-of'}
        other = dict(edge, qualifier='billed-to')
        for event in doc['events'][:2]:
            event['objects'][0]['relationships'] = [edge]
        doc['events'][2]['objects'][0]['relationships'] = [dict(edge, qualifier='superseded')]
        doc['corrections'][0]['replacement']['objects'][0]['relationships'] = [other]
        late = dict(doc['events'][1], id='late', at='2026-11-28T09:03:00Z',
                    objects=[{'type':'batch','id':'b1','qualifier':'input'}])
        doc['late_observations'] = [late]
        events, audit = motion.prepare(doc)
        self.assertEqual(audit[0]['before']['objects'][0]['relationships'][0]['qualifier'],'superseded')
        log, xes = motion.exports(events)
        links = {o['id']:o['relationships'] for o in log['objects']}
        self.assertEqual(links['request:r1'], [edge, other])
        self.assertEqual(links['batch:b1'], [])
        self.assertEqual([e['id'] for e in log['events']
                          if any(r['objectId']=='batch:b1' for r in e['relationships'])], ['late'])
        original = [json.loads(n.get('value')) for n in ET.fromstring(xes).iter('string')
                    if n.get('key')=='aegis:objects']
        self.assertEqual(original, [e['objects'] for e in events if e.get('objects')])
        doc['corrections'].append({'event_id':'late','replacement':None,'reviewer':'r','reason':'withdrawn'})
        with self.assertRaisesRegex(ValueError, 'unknown object'):
            motion.prepare(doc)

    def test_object_relationships_reject_malformed_or_hidden_declarations(self):
        doc = self.object_fixture()
        doc['events'][0]['objects'].append({'type':'batch','id':'b1','qualifier':'input'})
        edge = {'objectId':'batch:b1','qualifier':'part-of'}
        for bad in (None, {}, [None], [edge,edge], [dict(edge, extra=True)], [{'objectId':'batch:b1'}],
                    [dict(edge, qualifier='')], [dict(edge, objectId=[])], [dict(edge, objectId='request:r1')],
                    [dict(edge, objectId='batch:missing')], [dict(edge, objectId='case:'+doc['events'][0]['case'])]):
            doc['events'][2]['objects'][0]['relationships'] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                motion.prepare(doc)
        doc['events'][2]['objects'][0].pop('relationships')
        doc['events'][0]['objects'][0]['relationships'] = [dict(edge, qualifier=f'q{i}') for i in range(32)]
        motion.prepare(doc)
        doc['corrections'][0]['replacement']['objects'][0]['relationships'] = [edge]
        with self.assertRaisesRegex(ValueError, 'too many object relationships'):
            motion.prepare(doc)

    def test_object_history_keeps_links_and_exports_only_reviewed_values(self):
        doc = self.object_fixture()
        late = copy.deepcopy(doc['events'][1])
        late.update(id='late', at='2026-11-28T09:03:00Z')
        late['objects'][0]['attributes'] = {'flag':{'type':'boolean','value':False}}
        doc['late_observations'] = [late]
        events, audit = motion.prepare(doc)
        self.assertEqual(audit[0]['before']['objects'][0]['attributes']['count']['value'],99)
        log, xes = motion.exports(events)
        schema = next(t for t in log['objectTypes'] if t['name']=='request')
        self.assertEqual(schema['attributes'],[{'name':'detail_count','type':'integer'},
                                               {'name':'detail_flag','type':'boolean'}])
        obj, = [o for o in log['objects'] if o['id']=='request:r1']
        self.assertEqual(obj['attributes'],[
            {'name':'detail_count','time':'2026-11-28T09:00:00Z','value':0},
            {'name':'detail_flag','time':late['at'],'value':False},
            {'name':'detail_count','time':'2026-11-28T09:05:00Z','value':2}])
        self.assertIs(obj['attributes'][1]['value'],False)
        self.assertEqual(sum(r['objectId']=='request:r1' for e in log['events'] for r in e['relationships']),4)
        projected = [json.loads(n.get('value')) for n in ET.fromstring(xes).iter('string')
                     if n.get('key')=='aegis:objects']
        self.assertEqual(projected,[e['objects'] for e in events if e.get('objects')])

    def test_object_values_require_unambiguous_time_and_per_type_schema(self):
        for typ,value in [('integer',1),('integer',False),('string','0'),('time','yesterday')]:
            doc = self.object_fixture()
            doc['events'][1]['at'] = '2026-11-28T09:00:00.000Z'
            doc['events'][1]['objects'][0]['attributes']['count'] = {'type':typ,'value':value}
            with self.subTest(typ=typ,value=value),self.assertRaises(ValueError):
                motion.prepare(doc)
        for bad in ({'count':{'type':'string','value':'hidden'}},None,
                    {f'a{i}':{'type':'integer','value':i} for i in range(32)}):
            doc = self.object_fixture()
            doc['events'][2]['objects'][0].update(id='different',attributes=bad)
            with self.subTest(attributes=bad),self.assertRaises(ValueError):
                motion.prepare(doc)
        doc = self.object_fixture()
        doc['corrections'][0]['replacement']['objects'][0]['attributes']['count']={'type':'boolean','value':True}
        with self.assertRaises(ValueError):
            motion.prepare(doc)

    def test_equivalent_object_times_coalesce_without_changing_source_literals(self):
        doc = self.object_fixture()
        times = ['2026-11-29T01:02:03Z','2026-11-29T01:02:03.000Z']
        for event, value in zip(doc['events'],times):
            event['objects'][0]['attributes']['due'] = {'type':'time','value':value}
        events,_ = motion.prepare(doc)
        log, xes = motion.exports(events)
        obj, = [o for o in log['objects'] if o['id']=='request:r1']
        self.assertEqual([a['value'] for a in obj['attributes'] if a['name']=='detail_due'],times[:1])
        links = [json.loads(n.get('value'))[0] for n in ET.fromstring(xes).iter('string')
                 if n.get('key')=='aegis:objects']
        self.assertEqual([link['attributes']['due']['value'] for link in links[:2]],times)
        doc['events'][1]['objects'][0]['attributes']['due']['value'] = '2026-11-29T01:02:03.000001Z'
        with self.assertRaisesRegex(ValueError,'conflicting object values'):
            motion.prepare(doc)

    def test_object_history_cli_binds_event_metadata_and_refuses_conflicting_zero(self):
        doc = self.object_fixture()
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp)/'objects.json'
            cmd = [sys.executable,'-I','-B',str(ROOT/'motion.py'),'analyse',str(src),
                   '--data-root',temp,'--run-id','history']
            output = Path(temp)/'motion/history'
            for event, weight in zip(doc['events'],(-0.0,0.0)):
                event['objects'][0]['attributes']['weight'] = {'type':'float','value':weight}
            src.write_text(json.dumps(doc))
            failed = subprocess.run(cmd,capture_output=True)
            self.assertEqual(failed.returncode,2)
            self.assertIn(b'conflicting object values',failed.stderr)
            self.assertFalse(output.exists())
            doc['events'][0]['objects'][0]['attributes']['weight']['value'] = 0.0
            src.write_text(json.dumps(doc))
            receipt = json.loads(subprocess.check_output(cmd))
            for name in ('events.ocel.json','events.xes'):
                self.assertEqual(hashlib.sha256((output/name).read_bytes()).hexdigest(),receipt['sha256'][name])
            log = json.loads((output/'events.ocel.json').read_bytes())
            obj, = [o for o in log['objects'] if o['id']=='request:r1']
            self.assertEqual([a['value'] for a in obj['attributes'] if a['name']=='detail_count'],[0,2])

    def test_unsupported_or_conflicting_attributes_stop_before_export(self):
        data = json.loads((ROOT/'fixtures/synthetic.json').read_text())
        for name,typ,value in [('bad:name','string','a'),('bad','string','\x00'),('bad','time','yesterday'),
                ('bad','list',[]),('bad','integer',False),('bad','integer',2**63),('bad','boolean',1),
                ('bad','float',float('inf')),('bad','float',1),('bad','string',None)]:
            data['events'][1]['attributes'] = {name:{'type':typ,'value':value}}
            with self.subTest(name=name,typ=typ,value=value), self.assertRaises(ValueError):
                motion.prepare(data)
        data['events'][1]['attributes'] = {'stage':{'type':'integer','value':2}}
        data['events'][2]['attributes'] = {'stage':{'type':'string','value':'same kind'}}
        with self.assertRaises(ValueError):
            motion.prepare(data)
        del data['events'][2]['attributes']
        data['corrections'][0]['replacement']['attributes'] = {'stage':{'type':'string','value':'corrected'}}
        with self.assertRaises(ValueError):
            motion.prepare(data)
        data['corrections'] = []
        data['events'][1]['attributes'] = {f'f{i}':{'type':'integer','value':i} for i in range(32)}
        data['events'][2]['attributes'] = {'f32':{'type':'integer','value':32}}
        with self.assertRaises(ValueError):
            motion.prepare(data)

    def test_cli_interval_conservation_corrections_and_exchange(self):
        with tempfile.TemporaryDirectory() as temp:
            command = [sys.executable, str(ROOT / "motion.py"), "analyse", str(ROOT / "fixtures/synthetic.json"), "--data-root", temp, "--run-id", "synthetic"]
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            output = Path(temp) / "motion/synthetic"
            receipt = json.loads(run.stdout)
            for name, expected in receipt["sha256"].items():
                self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), expected)
            report = json.loads((output / "report.json").read_text())
            first = report["tasks"][0]
            self.assertEqual({k: first[k] for k in ("elapsed_seconds", "active_seconds", "waiting_seconds", "idle_seconds", "unknown_seconds")},
                             {"elapsed_seconds": 1200, "active_seconds": 840, "waiting_seconds": 120, "idle_seconds": 0, "unknown_seconds": 240})
            self.assertEqual(report["global_active_seconds"], 900)
            self.assertEqual(report["variants"], [{"activities": ["Review request", "File result"], "cases": 1}])
            self.assertEqual(report["handoffs"][0]["to"], "bob")
            self.assertFalse(report["hypotheses"][0]["causal_proof"])
            self.assertEqual(report["corrections"][0]["before"]["until"], "2026-11-28T09:14:00Z")
            self.assertEqual(report["corrections"][0]["replacement"]["until"], "2026-11-28T09:15:00Z")
            ocel = json.loads((output / "events.ocel.json").read_text())
            self.assertEqual(len(ocel["events"]), 11)
            objects = {o["id"] for o in ocel["objects"]}
            declared = {t["name"]: {a["name"] for a in t["attributes"]} for t in ocel["eventTypes"]}
            for event in ocel["events"]:
                self.assertTrue({a["name"] for a in event["attributes"]} <= declared[event["type"]])
                self.assertTrue(event["relationships"])
                self.assertTrue({r["objectId"] for r in event["relationships"]} <= objects)
            log = ET.parse(output / "events.xes")
            self.assertEqual(len(log.findall("trace/event")), 11)
            self.assertEqual(len(log.findall("trace/event/date[@key='aegis:until']")), 6)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_negative_lifecycle_unknown_and_activitywatch(self):
        document = json.loads((ROOT / "fixtures/synthetic.json").read_text())
        for change in (lambda d: d["events"].pop(0),
                       lambda d: d["events"][0].update(at="2026-11-28T09:00:00+10:00"),
                       lambda d: d["events"][1].update(task="unstarted"),
                       lambda d: d["events"][1].update(task=None),
                       lambda d: d["events"][1].update(body="unpermitted content"),
                       lambda d: d["events"][-1].update(kind="task_resume")):
            bad = copy.deepcopy(document)
            change(bad)
            with self.assertRaises(ValueError):
                motion.analyse(motion.prepare(bad)[0])
        events, _ = motion.prepare(document)
        no_observations = [e for e in events if e["kind"] != "observation"]
        self.assertEqual(motion.analyse(no_observations)["global_active_seconds"], 0)
        paused = copy.deepcopy(document)
        base = paused["events"][-1]
        paused["events"][-1:-1] = [
            {**base, "id": "pause", "kind": "task_pause", "at": "2026-11-28T09:21:10Z"},
            {**base, "id": "resume", "kind": "task_resume", "at": "2026-11-28T09:21:50Z"}]
        paused_report = motion.analyse(motion.prepare(paused)[0])
        self.assertEqual(paused_report["tasks"][1]["paused_seconds"], 40)
        self.assertEqual(paused_report["tasks"][1]["active_seconds"], 20)
        aw = {"type": "currentwindow", "events": [{"timestamp": "2026-11-28T09:00:00+10:00", "duration": 10, "data": {"title": "DO NOT RETAIN", "app": "private-app", "url": "https://private.invalid"}}]}
        normalized = motion.activitywatch(aw, "alice", "operator-v1")
        self.assertNotIn("DO NOT RETAIN", json.dumps(normalized))
        self.assertNotIn("private-app", json.dumps(normalized))
        self.assertEqual(normalized["events"][0]["state"], "focus")
        self.assertEqual(motion.analyse(motion.prepare(normalized)[0])["tasks"], [])
        afk = {"timestamp": "2026-11-28T09:00:00Z", "duration": 10, "data": {"status": "not-afk"}}
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "activitywatch.json"
            data_root = Path(temp) / "output"
            for event in ({**afk, "data": None}, {**afk, "timestamp": 1}, None):
                with self.subTest(activitywatch_event=event):
                    source.write_text(json.dumps({"type": "afkstatus", "events": [event]}))
                    run = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "motion.py"),
                                          "import-activitywatch", str(source), "--provider-version", "v1",
                                          "--data-root", str(data_root)], capture_output=True, text=True)
                    self.assertEqual(run.returncode, 2, run.stderr)
                    error = json.loads(run.stderr)
                    self.assertEqual((error["status"], error["error"]), ("error", "ValueError"))
                    self.assertEqual(run.stdout, "")
                    self.assertFalse(data_root.exists())
        spans = [(motion.instant("2026-11-28T09:00:00Z"), motion.instant("2026-11-28T09:02:00Z"))] * 3
        self.assertEqual(motion.seconds(spans), 120)

    def test_explicit_snapshot_preserves_open_tasks_and_excludes_partial_variants(self):
        document = json.loads((ROOT / "fixtures/synthetic.json").read_text())
        # The first case has one completed activity and another still open.
        document["events"].pop()
        document["snapshot_at"] = "2026-11-28T09:23:00Z"
        base = document["events"][-2]
        document["events"].extend([
            {**base, "id": "other-start", "task": "other", "case": "other-case", "at": "2026-11-28T09:22:00Z"},
            {**base, "id": "other-pause", "kind": "task_pause", "task": "other", "case": "other-case", "at": "2026-11-28T09:22:30Z"},
        ])
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "snapshot.json"
            source.write_text(json.dumps(document))
            run = subprocess.run([sys.executable, str(ROOT / "motion.py"), "analyse", str(source),
                                  "--data-root", temp, "--run-id", "snapshot"], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            output = Path(temp) / "motion/snapshot"
            report = json.loads((output / "report.json").read_text())
            rows = {row["task"]: row for row in report["tasks"]}
            self.assertEqual(rows["review-1"]["status"], "complete")
            self.assertEqual(rows["file-1"]["status"], "right_censored")
            self.assertEqual(rows["file-1"]["state_at_cutoff"], "active")
            self.assertEqual(rows["file-1"]["elapsed_seconds"], 120)
            self.assertEqual(rows["file-1"]["active_seconds"], 60)
            self.assertEqual(rows["file-1"]["unknown_seconds"], 60)
            self.assertEqual(rows["other"]["state_at_cutoff"], "paused")
            self.assertEqual(rows["other"]["unknown_seconds"], 30)
            self.assertEqual(rows["other"]["paused_seconds"], 30)
            self.assertEqual(report["variants"], [])
            self.assertEqual(report["censored_cases"], ["other-case", "request-1"])
            self.assertEqual(report["snapshot_at"], document["snapshot_at"])
            saved = json.loads((output / "events.json").read_text())
            self.assertEqual(saved["snapshot_at"], document["snapshot_at"])
            self.assertEqual(len(saved["events"]), len(document["events"]))
            self.assertEqual(len(ET.parse(output / "events.xes").findall(".//string[@key='lifecycle:transition'][@value='complete']")), 1)
            self.assertEqual(sum(e["type"] == "task_complete" for e in json.loads((output / "events.ocel.json").read_text())["events"]), 1)
            self.assertEqual(motion.analyse(motion.prepare(saved)[0], saved["snapshot_at"])["tasks"], report["tasks"])
        events, _ = motion.prepare(document)
        with self.assertRaises(ValueError):
            motion.analyse(events)  # No implicit completion or clock-based horizon.
        with self.assertRaises(ValueError):
            motion.analyse(events, "2026-11-28T09:21:30Z")  # Observation extends past horizon.
        with self.assertRaises(ValueError):
            motion.analyse(events[:2], "2026-11-28T09:05:00Z")  # Start is in range, interval end is not.
        with self.assertRaises(ValueError):
            motion.prepare({**document, "snapshot_at": None})
        closed = [e for e in events if e.get("task") == "review-1"]
        self.assertEqual(motion.analyse(closed, document["snapshot_at"])["variants"],
                         [{"activities": ["Review request"], "cases": 1}])

    @unittest.skipIf(sys.platform == "win32", "synthetic POSIX executable transport test; native Windows provider remains unqualified")
    def test_configured_mailweft_transport_and_digest_gate(self):
        # This deliberately fake provider tests only transport, never native Mailweft acceptance.
        with tempfile.TemporaryDirectory() as temp:
            from test_provider_receiving import mail_fixture, fake
            raw, envelope, valid = mail_fixture(Path(temp))
            exe, expected = fake(Path(temp), valid)
            self.assertEqual(motion.mailweft(exe, expected, raw, envelope)['result'], valid)
            with self.assertRaises(ValueError):
                motion.mailweft(exe, "0" * 64, "missing", "missing")
            for payload in ({"conversion": None, "receipt": {}},
                            {"conversion": {"log": {}}, "receipt": None},
                            {"conversion": {"log": None}, "receipt": {}},
                            {"conversion": [], "receipt": {}},
                            {"conversion": {"log": {}}, "receipt": []}):
                with self.assertRaises(ValueError):
                    motion.mailweft(*fake(Path(temp), payload), raw, envelope)



if __name__ == "__main__":
    unittest.main()
