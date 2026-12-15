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
