"""Synthetic coverage for late arrivals and selected continuous observation."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import motion


def item(identifier,at,until,state='active'):
    return {'id':identifier,'at':at,'until':until,'kind':'observation','actor':'analyst',
            'case':'case1','label':'Observed signal','state':state,'source':'fixture','task':'task1'}


class LateAndContinuous(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()

    def test_late_observations_are_revisioned_without_rewriting_originals(self):
        start={'id':'start','at':'2026-01-01T09:00:00Z','kind':'task_start','actor':'analyst',
               'case':'case1','task':'task1','label':'Review','source':'manual'}
        early=item('observed','2026-01-01T09:10:00Z','2026-01-01T09:11:00Z')
        first={'schema_version':motion.SCHEMA,'events':[start,early],'snapshot_at':'2026-01-01T09:15:00Z'}
        one=motion.record(self.root,'study','none',first)
        late=item('late','2026-01-01T09:05:00Z','2026-01-01T09:06:00Z')
        second={**first,'late_observations':[late],'snapshot_at':'2026-01-01T09:20:00Z'}
        two=motion.record(self.root,'study',one['revision'],second)
        self.assertEqual(motion.load_session(self.root,'study',one['revision']),first)
        effective,_=motion.prepare(motion.load_session(self.root,'study',two['revision']))
        self.assertEqual([e['id'] for e in effective],['start','late','observed'])
        report=motion.analyse(effective,second['snapshot_at'])
        self.assertEqual(report['tasks'][0]['active_seconds'],120)
        self.assertEqual(report['tasks'][0]['status'],'right_censored')
        removed={**second,'late_observations':[],'snapshot_at':'2026-01-01T09:21:00Z'}
        with self.assertRaisesRegex(ValueError,'late observations are append-only'):
            motion.record(self.root,'study',two['revision'],removed)
        changed=copy.deepcopy(second);changed['late_observations'][0]['until']='2026-01-01T09:07:00Z'
        with self.assertRaisesRegex(ValueError,'late observations are append-only'):
            motion.record(self.root,'study',two['revision'],changed)
        duplicate={**second,'late_observations':[late,{**late,'state':'idle'}]}
        with self.assertRaises(ValueError):motion.prepare(duplicate)
        invalid={**second,'late_observations':[{**late,'kind':'task_complete'}]}
        with self.assertRaises(ValueError):motion.prepare(invalid)
        self.assertEqual(motion.session_health(self.root,'study')['head'],two['revision'])
        corrected={**second,'snapshot_at':'2026-01-01T09:21:00Z',
                   'corrections':[{'event_id':'late','reviewer':'analyst','reason':'reviewed correction',
                                   'replacement':{**late,'until':'2026-01-01T09:05:30Z'}}]}
        three=motion.record(self.root,'study',two['revision'],corrected)
        effective,audit=motion.prepare(motion.load_session(self.root,'study',three['revision']))
        self.assertEqual(motion.analyse(effective,corrected['snapshot_at'])['tasks'][0]['active_seconds'],90)
        self.assertEqual(audit[0]['before'],late)
        with self.assertRaisesRegex(ValueError,'corrections cannot silently disappear'):
            motion.record(self.root,'study',three['revision'],{**corrected,'corrections':[]})

    def test_cutoff_prevents_backdated_primary_events(self):
        start={'id':'s','at':'2026-01-01T09:00:00Z','kind':'task_start','actor':'analyst',
               'case':'case1','task':'task1','label':'Review','source':'manual'}
        first={'schema_version':motion.SCHEMA,'events':[start],'snapshot_at':'2026-01-01T09:00:30Z'}
        head=motion.record(self.root,'study','none',first)['revision']
        finish={**start,'id':'f','kind':'task_complete','at':'2026-01-01T09:00:05Z'}
        late=item('late','2026-01-01T09:00:05Z','2026-01-01T09:00:10Z')
        for event in (finish,late):
            with self.subTest(kind=event['kind']), self.assertRaisesRegex(ValueError,'prior cutoff'):
                motion.record(self.root,'study',head,{**first,'events':[start,event]})
        self.assertEqual(motion.session_health(self.root,'study')['head'],head)
        final={**first,'events':[start,{**finish,'at':first['snapshot_at']}],'late_observations':[late]}
        self.assertFalse(motion.record(self.root,'study',head,final)['replayed'])

    def test_selected_polling_deduplicates_and_preserves_late_data_and_conflicts(self):
        calls=[];current={'poll':1,'changed':False,'duration':6}
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                calls.append(self.path);path=urlsplit(self.path).path
                if path=='/api/0/buckets/demo':payload={'id':'demo','type':'afkstatus'}
                elif path=='/api/0/buckets/demo/events':
                    payload=[{'id':1,'timestamp':current.get('at','2026-01-01T09:00:02Z'),'duration':current['duration'],
                              'data':{'status':'afk' if current['changed'] else 'not-afk','title':'PRIVATE SENTINEL'}}]
                    if current['poll']>=2:payload += [
                        {'id':2,'timestamp':'2026-01-01T09:00:04Z','duration':2,'data':{'status':'afk'}},
                        {'id':3,'timestamp':'2026-01-01T09:00:12Z','duration':3,'data':{'status':'not-afk'}}]
                    current['poll']+=1
                else:self.send_error(404);return
                raw=json.dumps(payload).encode();self.send_response(200);self.end_headers();self.wfile.write(raw)
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                selection={'buckets':['demo'],'start':'2026-01-01T09:00:00Z','end':'2026-01-01T09:01:00Z'}
                ticks=iter(datetime.fromisoformat(x.replace('Z','+00:00')) for x in ['2026-01-01T09:00:10Z','2026-01-01T09:00:20Z'])
                result=motion.observe_activitywatch(self.root,'study','none',selection,'analyst','test',server.server_port,
                                                   poll_seconds=1,max_polls=2,lookback_seconds=20,clock=lambda:next(ticks),sleep=lambda _:None)
                self.assertEqual(result['polls_succeeded'],2);self.assertTrue(result['revision'])
                doc=motion.load_session(self.root,'study',result['revision'])
                self.assertEqual(len(doc['events'])+len(doc['late_observations']),3)
                self.assertEqual(len(doc['late_observations']),1)
                self.assertNotIn('PRIVATE SENTINEL',json.dumps(doc))
                self.assertEqual(set(result),{'status','session','revision','polls_succeeded','new_events','coverage'})
                self.assertNotIn('PRIVATE SENTINEL',json.dumps(result))
                sources=doc['provenance']['stream']['source_events']
                self.assertEqual(len(sources),3)
                for interval in sources.values():
                    self.assertEqual(set(interval),{'at','until','state'})
                before=len(calls)
                with self.assertRaisesRegex(ValueError,'stale session revision'):
                    motion.observe_activitywatch(self.root,'study','none',selection,'analyst','test',server.server_port,
                                                 poll_seconds=1,max_polls=1,lookback_seconds=20,clock=lambda:datetime(2026,1,1,9,0,30,tzinfo=timezone.utc),sleep=lambda _:None)
                self.assertEqual(len(calls),before)
                for duration,at in [(0,'2026-01-01T09:00:02Z'),(6,'2026-01-01T09:00:40Z')]:
                    current.update(duration=duration,at=at)
                    with self.subTest(duration=duration,at=at),self.assertRaisesRegex(ValueError,'provider event changed'):
                        motion.observe_activitywatch(self.root,'study',result['revision'],selection,'analyst','test',server.server_port,
                            max_polls=1,lookback_seconds=20,clock=lambda:datetime(2026,1,1,9,0,30,tzinfo=timezone.utc))
                current.update(changed=True,at='2026-01-01T09:00:02Z',duration=6)
                with self.assertRaisesRegex(ValueError,'provider event changed'):
                    motion.observe_activitywatch(self.root,'study',result['revision'],selection,'analyst','test',server.server_port,
                                                 poll_seconds=1,max_polls=1,lookback_seconds=20,clock=lambda:datetime(2026,1,1,9,0,30,tzinfo=timezone.utc),sleep=lambda _:None)
                self.assertEqual(motion.session_health(self.root,'study')['head'],result['revision'])
                modified=copy.deepcopy(doc)
                modified['provenance']['stream']['source_events'].clear()
                with self.assertRaisesRegex(ValueError,'stream'):
                    motion.record(self.root,'study',result['revision'],modified)
                self.assertEqual(motion.session_health(self.root,'study')['head'],result['revision'])
                reviewed=copy.deepcopy(doc)
                reviewed['corrections']=[{'event_id':doc['events'][0]['id'],'replacement':None,
                                           'reviewer':'analyst','reason':'exclude reviewed observation'}]
                latest=motion.record(self.root,'study',result['revision'],reviewed)['revision']
                current.update(changed=False,duration=8)
                with self.assertRaisesRegex(ValueError,'reviewed correction requires review'):
                    motion.observe_activitywatch(self.root,'study',latest,selection,'analyst','test',server.server_port,
                                                 poll_seconds=1,max_polls=1,lookback_seconds=20,clock=lambda:datetime(2026,1,1,9,0,30,tzinfo=timezone.utc),sleep=lambda _:None)
                self.assertEqual(motion.session_health(self.root,'study')['head'],latest)
            finally:server.shutdown();thread.join()

    def test_continuous_cli_uses_selected_loopback_and_persists_receipt(self):
        now=datetime.now(timezone.utc)
        timestamp=lambda value:value.isoformat(timespec='seconds').replace('+00:00','Z')
        selection={'buckets':['demo'],'start':timestamp(now-timedelta(seconds=20)),
                   'end':timestamp(now+timedelta(seconds=30))}
        selected=self.root/'selection.json';selected.write_text(json.dumps(selection))
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                if urlsplit(self.path).path=='/api/0/buckets/demo':payload={'id':'demo','type':'afkstatus'}
                else:payload=[{'id':1,'timestamp':timestamp(now-timedelta(seconds=5)),'duration':2,
                               'data':{'status':'not-afk','app':'PRIVATE SENTINEL'}}]
                self.send_response(200);self.end_headers();self.wfile.write(json.dumps(payload).encode())
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                p=subprocess.run([sys.executable,'-I','-B',str(ROOT/'motion.py'),'observe-activitywatch',str(selected),
                    '--data-root',str(self.root/'data'),'--session','study','--expect-revision','none',
                    '--provider-version','synthetic','--port',str(server.server_port),'--max-polls','1'],
                    capture_output=True,text=True,timeout=30)
                self.assertEqual(p.returncode,0,p.stderr)
                receipt=json.loads(p.stdout);self.assertEqual(receipt['new_events'],1)
                doc=motion.load_session(self.root/'data','study',receipt['revision'])
                self.assertNotIn('PRIVATE SENTINEL',json.dumps(doc))
            finally:server.shutdown();thread.join()

    def test_sliding_lookback_does_not_duplicate_already_recorded_intervals(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                if urlsplit(self.path).path=='/api/0/buckets/demo':payload={'id':'demo','type':'afkstatus'}
                else:payload=[{'id':1,'timestamp':'2026-01-01T09:00:02Z','duration':18,
                               'data':{'status':'not-afk'}}]
                self.send_response(200);self.end_headers();self.wfile.write(json.dumps(payload).encode())
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                selection={'buckets':['demo'],'start':'2026-01-01T09:00:00Z','end':'2026-01-01T09:01:00Z'}
                ticks=iter(datetime.fromisoformat(x.replace('Z','+00:00')) for x in
                           ['2026-01-01T09:00:10Z','2026-01-01T09:00:20Z','2026-01-01T09:00:25Z'])
                result=motion.observe_activitywatch(self.root,'study','none',selection,'analyst','test',server.server_port,
                    poll_seconds=1,max_polls=3,lookback_seconds=5,clock=lambda:next(ticks),sleep=lambda _:None)
                doc=motion.load_session(self.root,'study',result['revision'])
                intervals=sorted((e['at'],e['until']) for e in doc['events']+doc['late_observations'])
                self.assertEqual(intervals,[('2026-01-01T09:00:02Z','2026-01-01T09:00:10Z'),
                                            ('2026-01-01T09:00:10Z','2026-01-01T09:00:20Z')])
                self.assertEqual(result['new_events'],2)
                self.assertEqual(motion.session_health(self.root,'study')['revisions'],2)
            finally:server.shutdown();thread.join()


if __name__=='__main__':unittest.main()
