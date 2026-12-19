"""Review-gated candidate episodes from explicit fictional observations."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import motion


def obs(identifier,at,until,state,actor='analyst'):
    return {'id':identifier,'at':'2026-01-01T09:'+at+'Z','until':'2026-01-01T09:'+until+'Z',
            'kind':'observation','actor':actor,'case':'signal','label':'Signal','state':state,'source':'fixture'}


class TaskReview(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        doc={'schema_version':motion.SCHEMA,'events':[obs('a','00:00','00:10','active'),
            obs('idle','00:10','00:12','idle'),obs('b','00:12','00:20','focus'),
            obs('private','00:13','00:15','active','other')], 'snapshot_at':'2026-01-01T09:00:30Z'}
        self.revision=motion.record(self.root,'study','none',doc)['revision']

    def label_fixture(self):
        events=[]
        for i,state in enumerate(['active','active','focus','active']):
            row=obs('signal'+str(i),f'0{i}:00',f'0{i}:10',state)
            row['attributes']={'activity_code':{'type':'string','value':'sort'}}
            events.append(row)
        events.append(obs('excluded','03:17','03:23','active','other'))
        rev=motion.record(self.root,'labels','none',{'schema_version':motion.SCHEMA,'events':events,
                          'snapshot_at':'2026-01-01T09:04:00Z'})['revision']
        args=(self.root,'labels',rev,'analyst')
        proposal=motion.propose_task_candidates(*args)
        decisions=[{'candidate_id':row['id'],'decision':'accept','case':'c','task':f'task{i}',
                    'label':label,'reason':'private reason'} for i,(row,label) in enumerate(zip(
                        proposal['candidates'],['Sort files','Open case','Read note']))]
        decisions.append({'candidate_id':proposal['candidates'][-1]['id'],'decision':'reject','reason':'no task'})
        reference={'schema_version':'aegis-motion-task-review/1','proposal_sha256':proposal['proposal_sha256'],
                   'reviewer':'annotator','decisions':list(reversed(decisions))}
        mapping={'schema_version':'aegis-motion-activity-map/1','reviewer':'mapper',
                 'source':'fixture','labels':{'sort':'Sort files'}}
        ref=self.root/'reference.json'
        ref.write_bytes(motion.encoded(reference))
        path=self.root/'activities.json'
        path.write_bytes(motion.encoded(mapping))
        opts={'reference':ref,'reference_sha256':motion.digest(ref.read_bytes()),
              'task_map':path,'task_map_sha256':motion.digest(path.read_bytes())}
        return args,opts,reference

    def test_evaluate_task_labels_against_unprompted_review(self):
        args,opts,review=self.label_fixture()
        root,session,revision,actor=args
        before=motion.session_health(root,session)
        result=motion.evaluate_task_labels(*args,**opts)
        self.assertEqual(result['accepted'],3)
        self.assertEqual((result['matched'],result['mismatched'],result['abstained']),(1,1,1))
        self.assertEqual((result['rejected'],result['suggestions_on_rejected']),(1,1))
        self.assertEqual(result['proposal_sha256'],review['proposal_sha256'])
        self.assertEqual(result['reference_sha256'],opts['reference_sha256'])
        self.assertEqual(result['activity_map_sha256'],opts['task_map_sha256'])
        self.assertEqual(result['source_revision'],revision)
        self.assertFalse(result['independence_verified'])
        self.assertFalse(result['completion_inferred'])
        for private in ('signal0','Sort files','Open case','Read note','analyst','annotator','private reason'):
            self.assertNotIn(private,json.dumps(result))
        cmd=[sys.executable,'-I','-B',str(ROOT/'motion.py'),'evaluate-task-labels',session,
             '--actor',actor,'--expect-revision',revision,'--data-root',str(root)]
        for key,value in opts.items():cmd+=['--'+key.replace('_','-'),str(value)]
        self.assertEqual(json.loads(subprocess.check_output(cmd)),result)
        self.assertNotEqual(subprocess.run(cmd[:-2],capture_output=True).returncode,0)
        self.assertEqual(motion.session_health(root,session),before)

    def test_paired_comparison_exposes_losses_hidden_by_equal_totals(self):
        args,opts,_=self.label_fixture()
        root,session,revision,actor=args
        before=motion.session_health(root,session)
        baseline=root/'baseline.json'
        mapping=json.loads(opts['task_map'].read_bytes())
        mapping['labels']['sort']='Open case'
        baseline.write_bytes(motion.encoded(mapping))
        sha=motion.digest(baseline.read_bytes())
        old=motion.evaluate_task_labels(*args,**{**opts,'task_map':baseline,'task_map_sha256':sha})
        new=motion.evaluate_task_labels(*args,**opts)
        for key in ('matched','mismatched','abstained','rejected','suggestions_on_rejected'):
            self.assertEqual(old[key],new[key])
        opts.update(baseline_map=baseline,baseline_map_sha256=sha)
        result=motion.evaluate_task_labels(*args,**opts)
        paired=result.pop('baseline_comparison')
        self.assertEqual(new,result)
        self.assertEqual(paired,{'activity_map_sha256':sha,'mapped_proposal_sha256':old['mapped_proposal_sha256'],
            'regressed_candidates':1,'transitions':{'matched':{'mismatched':1},'mismatched':{'matched':1},
            'abstained':{'abstained':1},'suggested_on_rejected':{'suggested_on_rejected':1}}})
        cmd=[sys.executable,'-I','-B',str(ROOT/'motion.py'),'evaluate-task-labels',session,
             '--actor',actor,'--expect-revision',revision,'--data-root',str(root)]
        for key,value in opts.items():cmd+=['--'+key.replace('_','-'),str(value)]
        self.assertEqual(json.loads(subprocess.check_output(cmd)),dict(new,baseline_comparison=paired))
        for invalid in (cmd[:-2],cmd[:-1]+['0'*64],cmd[:4]+['propose-tasks']+cmd[5:]):
            proc=subprocess.run(invalid,capture_output=True)
            self.assertEqual((proc.returncode,proc.stdout),(2,b''))
        self.assertEqual(motion.session_health(root,session),before)

    def test_paired_comparison_tracks_abstentions_and_rejected_episodes(self):
        args,opts,_=self.label_fixture()
        other=self.root/'unknown.json'
        mapping=json.loads(opts['task_map'].read_bytes())
        mapping['labels']={'unknown':'No signal'}
        other.write_bytes(motion.encoded(mapping))
        unknown=(other,motion.digest(other.read_bytes()))
        known=(opts.pop('task_map'),opts.pop('task_map_sha256'))
        def compare(first,second):
            return motion.evaluate_task_labels(*args,**opts,baseline_map=first[0],baseline_map_sha256=first[1],
                       task_map=second[0],task_map_sha256=second[1])['baseline_comparison']
        gains=compare(unknown,known)
        self.assertEqual(gains['transitions']['abstained'],{'matched':1,'mismatched':1,'abstained':1})
        self.assertEqual(gains['transitions']['silent_on_rejected'],{'suggested_on_rejected':1})
        self.assertEqual(gains['regressed_candidates'],2)
        self.assertEqual(compare(known,unknown)['regressed_candidates'],1)
        self.assertEqual(compare(known,known)['regressed_candidates'],0)
        mapping['reviewer']='ANNOTATOR'
        other.write_bytes(motion.encoded(mapping))
        for pair in ((other,motion.digest(other.read_bytes())),(None,known[1]),(other,None),(other,unknown[1])):
            with self.subTest(pair=pair),self.assertRaises(ValueError):
                compare(pair,known)

    def test_evaluate_task_labels_keeps_all_rejections_separate(self):
        args,opts,review=self.label_fixture()
        review['decisions']=[{'candidate_id':d['candidate_id'],'decision':'reject','reason':'noise'}
                             for d in review['decisions']]
        raw=motion.encoded(review)
        opts['reference'].write_bytes(raw)
        opts['reference_sha256']=motion.digest(raw)
        result=motion.evaluate_task_labels(*args,**opts)
        self.assertEqual((result['accepted'],result['rejected'],result['suggestions_on_rejected']),(0,4,3))
        self.assertEqual((result['matched'],result['mismatched'],result['abstained']),(0,0,0))

    def test_label_evaluation_refuses_changed_inputs_or_partial_reviews(self):
        args,opts,review=self.label_fixture()
        for key in ('reference_sha256','task_map_sha256'):
            with self.subTest(key=key),self.assertRaises(ValueError):
                motion.evaluate_task_labels(*args,**{**opts,key:'0'*64})
        with self.assertRaises(ValueError):
            motion.evaluate_task_labels(*args[:-1],'other',**opts)
        with self.assertRaises(ValueError):
            motion.evaluate_task_labels(*args,**opts,max_gap_seconds=1)
        mapped=motion.propose_task_candidates(*args,task_map=opts['task_map'],task_map_sha256=opts['task_map_sha256'])
        prompted={**review,'proposal_sha256':mapped['proposal_sha256'],
                  'decisions':[{**d,'candidate_id':row['id']} for d,row in
                               zip(review['decisions'],reversed(mapped['candidates']))]}
        for bad in (prompted,{**review,'decisions':review['decisions'][:-1]},
                    {**review,'decisions':review['decisions']*2},{**review,'reviewer':'mapper'}):
            opts['reference'].write_bytes(motion.encoded(bad))
            with self.assertRaises(ValueError):
                motion.evaluate_task_labels(*args,**{**opts,'reference_sha256':motion.digest(opts['reference'].read_bytes())})
        opts['reference'].write_bytes(motion.encoded(review))
        motion.record(self.root,'labels',args[2],{**motion.load_session(*args[:3]),
                      'snapshot_at':'2026-01-01T09:05:00Z'})
        with self.assertRaisesRegex(ValueError,'changed'):
            motion.evaluate_task_labels(*args,**opts)

    def test_scoped_task_labels_are_proposals_and_review_can_disagree(self):
        doc=motion.load_session(self.root,'study',self.revision)
        for row in doc['events']:
            row['attributes']={'activity_code':{'type':'string','value':'sort'}}
        rev=motion.record(self.root,'coded','none',doc)['revision']
        path=self.root/'map.json'
        mapping={'schema_version':'aegis-motion-activity-map/1','reviewer':'reviewer',
                 'source':'fixture','labels':{'sort':'Sort files'}}
        path.write_bytes(motion.encoded(mapping))
        options={'task_map':path,'task_map_sha256':motion.digest(path.read_bytes())}
        args=(self.root,'coded',rev,'analyst')
        proposal=motion.propose_task_candidates(*args,**options)
        first,second=proposal['candidates']
        self.assertEqual(first['suggested_label'],'Sort files')
        self.assertIsNone(second['suggested_label'])  # focus alone
        self.assertTrue(first['review_required'])
        self.assertNotIn('task',first)
        review={'schema_version':'aegis-motion-task-review/1','proposal_sha256':proposal['proposal_sha256'],
                'reviewer':'analyst','decisions':[{'candidate_id':first['id'],'decision':'accept',
                'case':'case1','task':'task1','label':'Review documents','reason':'verified separately'}]}
        actual=motion.review_task_candidates(*args,review,**options)
        self.assertEqual(actual['accepted'][0]['label'],'Review documents')
        self.assertEqual(actual['accepted'][0]['suggested_label'],'Sort files')
        self.assertFalse(actual['completion_inferred'])
        cmd=[sys.executable,'-B',str(ROOT/'motion.py'),'propose-tasks','coded','--data-root',str(self.root),
             '--expect-revision',rev,'--actor','analyst','--task-map',str(path)]
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        self.assertEqual(json.loads(subprocess.check_output(cmd+['--task-map-sha256',options['task_map_sha256']])),proposal)
        with self.assertRaises(ValueError):
            motion.review_task_candidates(*args,review)
        path.write_bytes(motion.encoded({**mapping,'source':'other'}))
        with self.assertRaises(ValueError):
            motion.review_task_candidates(*args,review,**options)
        options['task_map_sha256']=motion.digest(path.read_bytes())
        self.assertIsNone(motion.propose_task_candidates(*args,**options)['candidates'][0]['suggested_label'])
        with self.assertRaises(ValueError):
            motion.review_task_candidates(*args,review,**options)

    def test_mixed_unmapped_missing_and_gapped_signals_abstain(self):
        path=self.root/'map.json'
        path.write_bytes(motion.encoded({'schema_version':'aegis-motion-activity-map/1','reviewer':'r',
            'source':'fixture','labels':{'read':'Read','write':'Write'}}))
        for n,(code,start) in enumerate([('write','00:10'),('unknown','00:10'),(None,'00:10'),('read','00:12')]):
            events=[obs('one','00:00','00:10','active'),obs('two',start,'00:20','active')]
            events[0]['attributes']={'activity_code':{'type':'string','value':'read'}}
            if code:
                events[1]['attributes']={'activity_code':{'type':'string','value':code}}
            name='trial'+str(n)
            doc={'schema_version':motion.SCHEMA,'events':events,'snapshot_at':'2026-01-01T09:00:30Z'}
            rev=motion.record(self.root,name,'none',doc)['revision']
            proposal=motion.propose_task_candidates(self.root,name,rev,'analyst',max_gap_seconds=5,
                         task_map=path,task_map_sha256=motion.digest(path.read_bytes()))
            self.assertEqual(len(proposal['candidates']),1)
            self.assertIsNone(proposal['candidates'][0]['suggested_label'])

    def test_signed_zero_cannot_change_append_only_observations(self):
        for field in ('events','late_observations'):
            doc=motion.load_session(self.root,'study',self.revision)
            if field=='late_observations':
                doc[field]=[doc['events'].pop(0)]
            doc[field][0]['attributes']={'rate':{'type':'float','value':-0.0}}
            rev=motion.record(self.root,field,'none',doc)['revision']
            doc[field][0]['attributes']['rate']['value']=0.0
            with self.assertRaisesRegex(ValueError,'append-only'):
                motion.record(self.root,field,rev,doc)

    def test_candidates_hold_idle_and_unknown_and_need_review(self):
        result=motion.propose_task_candidates(self.root,'study',self.revision,'analyst',max_gap_seconds=5)
        self.assertEqual(len(result['candidates']),2)
        self.assertEqual([row['event_ids'] for row in result['candidates']],[['a'],['b']])
        self.assertTrue(all(row['review_required'] and not row['completion_inferred'] for row in result['candidates']))
        self.assertNotIn('private',json.dumps(result))
        self.assertEqual(result['source_revision'],self.revision)
        self.assertTrue(result['proposal_sha256'])

    def test_review_binds_exact_source_and_never_mutates_recording(self):
        proposal=motion.propose_task_candidates(self.root,'study',self.revision,'analyst',max_gap_seconds=0)
        first=proposal['candidates'][0]['id']
        review={'schema_version':'aegis-motion-task-review/1','proposal_sha256':proposal['proposal_sha256'],
                'reviewer':'reviewer','decisions':[{'candidate_id':first,'decision':'accept',
                 'case':'case1','task':'task1','label':'Review fictional item','reason':'reviewed context'}]}
        result=motion.review_task_candidates(self.root,'study',self.revision,'analyst',review,max_gap_seconds=0)
        self.assertEqual(result['accepted'][0]['label'],'Review fictional item')
        self.assertEqual(result['accepted'][0]['completion'],'not_assessed')
        self.assertEqual(len(result['pending']),1)
        self.assertEqual(motion.session_health(self.root,'study')['head'],self.revision)
        bad=copy.deepcopy(review);bad['proposal_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'proposal'):motion.review_task_candidates(self.root,'study',self.revision,'analyst',bad)
        bad=copy.deepcopy(review);bad['decisions'][0]['candidate_id']='unknown'
        with self.assertRaises(ValueError):motion.review_task_candidates(self.root,'study',self.revision,'analyst',bad)
        bad=copy.deepcopy(review);bad['decisions'][0]['completion']='complete'
        with self.assertRaises(ValueError):motion.review_task_candidates(self.root,'study',self.revision,'analyst',bad)
        for key in ('label','reason'):
            bad=copy.deepcopy(review);bad['decisions'][0][key]='   '
            with self.subTest(key=key),self.assertRaises(ValueError):
                motion.review_task_candidates(self.root,'study',self.revision,'analyst',bad)
        source=motion.load_session(self.root,'study',self.revision);source['snapshot_at']='2026-01-01T09:00:31Z'
        motion.record(self.root,'study',self.revision,source)
        with self.assertRaisesRegex(ValueError,'source session changed'):
            motion.review_task_candidates(self.root,'study',self.revision,'analyst',review)

    def test_proposal_cli_returns_bound_review_candidates(self):
        p=subprocess.run([sys.executable,'-I','-B',str(ROOT/'motion.py'),'propose-tasks','study',
                          '--data-root',str(self.root),'--expect-revision',self.revision,'--actor','analyst'],
                         capture_output=True,text=True,timeout=30)
        self.assertEqual(p.returncode,0,p.stderr)
        out=json.loads(p.stdout);self.assertEqual(out['source_revision'],self.revision)
        self.assertEqual(len(out['candidates']),2)
        review={'schema_version':'aegis-motion-task-review/1','proposal_sha256':out['proposal_sha256'],
                'reviewer':'reviewer','decisions':[{'candidate_id':out['candidates'][0]['id'],'decision':'reject','reason':'not a task'}]}
        path=self.root/'review.json';path.write_text(json.dumps(review))
        p=subprocess.run([sys.executable,'-I','-B',str(ROOT/'motion.py'),'review-tasks',str(path),
                          '--data-root',str(self.root),'--session','study','--expect-revision',self.revision,'--actor','analyst'],
                         capture_output=True,text=True,timeout=30)
        self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(len(json.loads(p.stdout)['rejected']),1)

    def test_unobserved_gap_is_visible_not_counted_as_signal(self):
        doc={'schema_version':motion.SCHEMA,'events':[obs('a','00:00','00:10','focus'),
                 obs('b','00:12','00:20','focus')], 'snapshot_at':'2026-01-01T09:00:30Z'}
        revision=motion.record(self.root,'gaps','none',doc)['revision']
        self.assertEqual(len(motion.propose_task_candidates(self.root,'gaps',revision,'analyst')['candidates']),2)
        proposal=motion.propose_task_candidates(self.root,'gaps',revision,'analyst',max_gap_seconds=5)
        candidate=proposal['candidates'][0]
        self.assertEqual(candidate['covered_signal_seconds'],18)
        self.assertEqual(candidate['unobserved_gap_seconds'],2)
        self.assertEqual(candidate['signal_states'],['focus'])
        review={'schema_version':'aegis-motion-task-review/1','proposal_sha256':proposal['proposal_sha256'],
                'reviewer':'reader','decisions':[{'candidate_id':candidate['id'],'decision':'accept',
                 'case':'case1','task':'task1','label':'Review','reason':'confirmed'}]}
        accepted=motion.review_task_candidates(self.root,'gaps',revision,'analyst',review,max_gap_seconds=5)['accepted'][0]
        for key in ('actor','signal_states','unobserved_gap_seconds','covered_signal_seconds'):
            self.assertEqual(accepted[key],candidate[key])


if __name__=='__main__':unittest.main()
