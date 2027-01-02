"""Approval requires a reviewed, unchanged card and a single explicit action."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from gemini_fleet import account_approval, account_dispatch, account_tasks, config
from gemini_fleet.backend import state


class IdentityApprovalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        for obj, attr, value in ((account_dispatch, 'PENDING_CREATIONS_FILE', root/'pending.json'),
                                 (config, 'STATE_LOCK_FILE', root/'state.lock'),
                                 (state, 'SESSIONS_FILE', root/'sessions.json'),
                                 (state, 'STATE_FILE', root/'state.json')):
            p = mock.patch.object(obj, attr, value); p.start(); self.addCleanup(p.stop)
        self.addCleanup(self.temp.cleanup)
        self.account = {'accountKey': 'a'*64, 'surface': 'consumer', 'fleetSlot': 1}
        account_dispatch._register_created(self.account, 'worker', 'abc', '', 'prompt', 'Neon', 'high', 'demo', 'old')
        self.target = state.load_tracked_conversations()[0]

    def test_watcher_and_missing_confirmation_do_not_run_rpc(self):
        with mock.patch.object(account_approval, 'scoped_eval') as send:
            self.assertEqual(account_tasks.identity_approve(self.target, actor='watcher')['error'], 'approval_requires_explicit_action')
            self.assertEqual(account_tasks.identity_approve(self.target)['error'], 'approval_requires_card_fingerprint_and_action')
        send.assert_not_called()
        self.assertEqual(account_dispatch.list_pending_creations(), [])

    def test_consumer_card_confirmation_cannot_resume_enterprise_task(self):
        target = {**self.target, 'surface':'enterprise'}
        with mock.patch.object(account_tasks, 'scoped_eval') as send:
            result = account_tasks.identity_approve(target, fingerprint='b'*64, action_index=0)
        self.assertEqual(result['error'], 'consumer_card_confirmation_requires_consumer')
        send.assert_not_called()

    def test_changed_card_refuses_without_leaving_pending_operation(self):
        with mock.patch.object(account_approval, 'scoped_eval', return_value={'ok':False,'submitted':False,'error':'approval_card_changed'}):
            result = account_approval.confirm_consumer_approval(self.target, 'b'*64, 0)
        self.assertEqual(result['error'], 'approval_card_changed')
        self.assertEqual(account_dispatch.list_pending_creations(), [])
        self.assertEqual(state.load_sessions_raw()[0]['convId'], 'abc')

    def test_ambiguous_submission_is_never_automatically_repeated(self):
        with mock.patch.object(account_approval, 'scoped_eval', side_effect=RuntimeError('unavailable')) as send:
            first = account_approval.confirm_consumer_approval(self.target, 'b'*64, 0)
            second = account_approval.confirm_consumer_approval(self.target, 'b'*64, 0)
        self.assertEqual(first['error'], 'approval_outcome_unknown')
        self.assertEqual(second['error'], 'creation_reconciliation_required')
        self.assertEqual(send.call_count, 1)
        self.assertEqual(account_dispatch.list_pending_creations()[0]['kind'], 'approval')

    def test_verified_submission_completes_journal(self):
        with mock.patch.object(account_approval, 'scoped_eval', return_value={'ok':True,'submitted':True,'respId':'new'}):
            result = account_approval.confirm_consumer_approval(self.target, 'b'*64, 0)
        self.assertTrue(result['ok'])
        self.assertEqual(account_dispatch.list_pending_creations(), [])

    def test_card_fingerprint_changes_with_action_or_hidden_fields(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        script = r'''
globalThis.crypto=require('node:crypto').webcrypto;
const factory=new Function(process.env.HELPER+'; return describeApprovalCard;');
const describe=factory();
(async()=>{
 const card={headerText:'Run local task?',bodyText:'Review this action',primaryButtons:[{labelText:'Allow',action:{userQuery:'Allow'}}]};
 const a=await describe(card); const b=await describe({...card,bodyText:'Changed'});
 const c=await describe({...card,hidden:'changed'});
 if(!a || a.actions[0].query!=='Allow' || a.fingerprint.length!==64 || a.fingerprint===b.fingerprint || a.fingerprint===c.fingerprint) process.exit(1);
})().catch(()=>process.exit(1));
'''
        subprocess.run(['node','-e',script],env={**os.environ,'HELPER':account_approval.CARD_HELPER_JS},
                       check=True,capture_output=True,text=True)

    def test_changed_live_card_never_submits_selected_action(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        fake_gql = r'''
async function gqlExecuteQuery() { return {ok:true,body:{data:{viewer:{conversationTurns:{edges:[{node:{currentTurnIdentifiers:{requestId:'old'},response:{remyConfirmationCard:globalThis.card}}}]}}}}}; }
async function gqlSendTaskTurn() { globalThis.sent++; return {ok:true,reqId:'new'}; }
'''
        card = {'headerText':'Run task?', 'bodyText':'Review action', 'primaryButtons':[{'labelText':'Allow','action':{'userQuery':'Allow'}}]}
        def evaluate(expression, current):
            prefix = "globalThis.crypto=require('node:crypto').webcrypto;globalThis.fleetAccountIndex=1;globalThis.sent=0;globalThis.card=" + json.dumps(current) + ";"
            code = prefix + '(' + expression + ").then(r=>process.stdout.write(JSON.stringify({result:r,sent:globalThis.sent}))).catch(()=>process.exit(1));"
            p = subprocess.run(['node','-e',code],capture_output=True,text=True,check=True)
            return json.loads(p.stdout)
        with mock.patch.object(account_approval, 'GQL_HELPER_JS', fake_gql):
            inspected = evaluate(account_approval._expression('abc'), card)
            fingerprint = inspected['result']['card']['fingerprint']
            expression = account_approval._expression('abc', fingerprint=fingerprint, action_index=0)
            allowed = evaluate(expression, card)
            changed = evaluate(expression, {**card, 'bodyText':'A different action'})
        self.assertTrue(allowed['result']['ok'])
        self.assertEqual(allowed['sent'], 1)
        self.assertEqual(changed['result']['error'], 'approval_card_changed')
        self.assertEqual(changed['sent'], 0)

    def test_batch_approve_rejects_action_index_with_multiple_targets(self):
        from gemini_fleet.backend import dispatch
        with mock.patch('gemini_fleet.identities.IDENTITIES_FILE') as reg, \
             mock.patch.object(account_tasks, 'identity_approve') as approve:
            reg.exists.return_value = True
            res = dispatch.backend_approve_batch([self.target, {**self.target, 'name': 'w2'}], action_index=0)
        self.assertEqual(res, [{'ok': False, 'error': 'approval_confirmation_requires_one_worker'}])
        approve.assert_not_called()

    def test_failed_graphql_query_reports_query_error(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        fake_gql = r'''
async function gqlExecuteQuery() { return {ok:false,status:500,body:null}; }
async function gqlSendTaskTurn() { throw new Error('must not send'); }
'''
        with mock.patch.object(account_approval, 'GQL_HELPER_JS', fake_gql):
            expr = account_approval._expression('abc')
            code = "globalThis.crypto=require('node:crypto').webcrypto;globalThis.fleetAccountIndex=1;(" + expr + ").then(r=>process.stdout.write(JSON.stringify(r))).catch(()=>process.exit(1));"
            out = json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out, {'ok': False, 'submitted': False, 'error': 'approval_card_query_failed'})


if __name__ == '__main__':
    unittest.main()
