"""New demo contracts. Isolated data, no real payments or provider requests."""
import os
import json
import unittest
from copy import deepcopy
from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit
import test_personal_planning as isolated
from core.models import Task
from server.app import empty_workspace

class CalendarPolicyTests(unittest.TestCase):
    def test_latest_edit_compares_instants_and_handles_unknown(self):
        from server.google_calendar import newer_side
        self.assertEqual(newer_side('2026-11-27T10:00:00+07:00','2026-11-27T03:01:00Z'), 'google')
        self.assertEqual(newer_side('2026-11-27T10:02:00+07:00','2026-11-27T03:01:00Z'), 'taskflow')
        self.assertEqual(newer_side(None,'2026-11-27T03:01:00Z'), None)
    def test_google_deletion_keeps_task_and_recovery(self):
        from server.google_calendar import import_event
        payload=empty_workspace()
        payload['tasks']=[asdict(Task(id='t',user_id='u',title='Giữ công việc',due_date='2027-01-01'))]
        import_event(payload,'u',{'id':'g','status':'cancelled'},'task:t')
        self.assertEqual(len(payload['tasks']),1)
        self.assertEqual(payload['tasks'][0]['due_date'],'2027-01-01')
        self.assertTrue(any(m['key'].startswith('calendar_recovery:') for m in payload['memories']))
    def test_export_timestamps_do_not_change_content_hash(self):
        from server.google_calendar import desired_events,event_hash
        payload=empty_workspace()
        payload['blocks']=[{'id':'b','title':'Họp','start_at':'2027-01-01T10:00','end_at':'2027-01-01T11:00','source':'manual','updated_at':'2026-11-27T10:00:00+07:00'}]
        event=desired_events(payload)['block:b']
        self.assertEqual(event['extendedProperties']['private']['taskflow_updated_at'],'2026-11-27T10:00:00+07:00')
        changed=deepcopy(event);changed['extendedProperties']['private']['taskflow_updated_at']='2026-11-28T10:00:00+07:00'
        self.assertEqual(event_hash(event),event_hash(changed))

class VnpayTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{'VNPAY_TMN_CODE':'TESTCODE','VNPAY_HASH_SECRET':'test-secret','TASKFLOW_PUBLIC_URL':'https://demo.example.invalid'})
        self.env.start();self.addCleanup(self.env.stop)
    def test_checkout_uses_sandbox_stable_ref_amount_and_signature(self):
        from server.vnpay import create,verify
        order={'id':'12345678-1234-1234-1234-123456789abc','amount':49000,'created':1795770000,'plan':'plus'}
        a=create(order);b=create(order)
        self.assertEqual(a,b)
        parts=urlsplit(a['checkout_url'])
        self.assertEqual(parts.hostname,'sandbox.vnpayment.vn')
        values={k:v[0] for k,v in parse_qs(parts.query).items()}
        self.assertEqual(values['vnp_Amount'],'4900000')
        self.assertEqual(values['vnp_TxnRef'],order['id'].replace('-',''))
        self.assertTrue(verify(values))
        values['vnp_Amount']='1'
        self.assertFalse(verify(values))
    def test_duplicate_query_rejected(self):
        from server.vnpay import parse_callback
        with self.assertRaises(ValueError):parse_callback('vnp_Amount=1&vnp_Amount=2')
    def test_wrong_merchant_rejected_even_with_valid_signature(self):
        from server.vnpay import signature,verify
        data={'vnp_TmnCode':'OTHER','vnp_Amount':'100'}
        data['vnp_SecureHash']=signature(data)
        self.assertFalse(verify(data))
    def test_missing_keys_disable_provider(self):
        from server.payments import configured
        with patch.dict(os.environ,{'VNPAY_HASH_SECRET':''}):self.assertFalse(configured('vnpay'))

if __name__=='__main__':unittest.main()

class CalendarSyncIntegrationTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        import time
        from server.store import Store
        from server.google_calendar import GoogleCalendar, desired_events, event_hash
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name+'/server.db');self.addCleanup(self.store.engine.dispose)
        self.calendar=GoogleCalendar(self.store)
        self.payload=empty_workspace()
        self.payload['blocks']=[{'id':'b','title':'Local new','start_at':'2027-01-01T10:00','end_at':'2027-01-01T11:00','source':'manual','updated_at':'2026-11-27T10:02:00+07:00'}]
        base=deepcopy(self.payload);base['blocks'][0]['title']='Original'
        baseline=desired_events(base)['block:b']
        with self.store.connect() as db:
            db.execute('INSERT INTO accounts VALUES (?,?,?,?,?,?)',('u','qa','qa@invalid.test','hash','QA',time.time()))
            db.upsert('workspaces',('account',),{'account':'u','revision':1,'payload':json.dumps(self.payload)})
            db.upsert('google_links',('account',),{'account':'u','calendar_id':'cal','credentials':'unused','sync_token':'token','last_sync':0,'error':''})
            db.upsert('google_jobs',('account',),{'account':'u','owner':'owner','expires':time.time()+3600})
            db.upsert('google_maps',('account','local_id'),{'account':'u','local_id':'block:b','event_id':'g','local_hash':event_hash(baseline),'remote_hash':event_hash(baseline),'etag':'old','conflict':None})
        self.remote=dict(baseline,id='g',etag='new',summary='Remote new',updated='2026-11-27T03:01:00Z')
    def run_sync(self):
        calls=[]
        def http(method,url,data=None,token=None,etag=None,**kwargs):
            calls.append((method,data))
            return dict(data or self.remote,id='g',etag='result')
        with patch.object(self.calendar,'token',return_value='unused'),patch.object(self.calendar,'pull',return_value=([self.remote],'next',False)),patch('server.google_calendar.http',side_effect=http):
            self.calendar._sync('u',{'calendar_id':'cal','sync_token':'token'},'owner')
        with self.store.connect() as db:
            result=json.loads(db.execute('SELECT payload FROM workspaces WHERE account=?',('u',)).fetchone()['payload'])
            conflict=db.execute('SELECT conflict FROM google_maps WHERE account=?',('u',)).fetchone()
        self.assertTrue(conflict is None or not conflict['conflict'])
        return result,calls
    def test_local_newer_pushes_without_manual_conflict(self):
        result,calls=self.run_sync()
        self.assertEqual(result['blocks'][0]['title'],'Local new')
        self.assertEqual(calls[0][0],'PATCH')
        self.assertEqual(calls[0][1]['summary'],'Local new')
        self.assertTrue(result['memories'])
    def test_remote_newer_imports_without_push(self):
        self.remote['updated']='2026-11-27T03:03:00Z'
        result,calls=self.run_sync()
        self.assertEqual(result['blocks'][0]['title'],'Remote new')
        self.assertEqual(calls,[])
        self.assertTrue(result['memories'])
    def test_remote_delete_removes_block_with_recovery(self):
        self.remote={'id':'g','status':'cancelled','updated':'2026-11-27T03:03:00Z'}
        result,calls=self.run_sync()
        self.assertEqual(result['blocks'],[])
        self.assertTrue(result['memories'])

class DemoSetupTests(unittest.TestCase):
    def test_setup_is_idempotent_and_preserves_secrets(self):
        import tempfile
        from pathlib import Path
        from scripts.demo_setup import initialize
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            initialize(root)
            desktop=(root/'.env').read_text()
            server=(root/'server/.env').read_text()
            self.assertIn('TASKFLOW_API_URL=http://127.0.0.1:8787',desktop)
            self.assertIn('TASKFLOW_TOKEN_ENCRYPTION_KEY=',server)
            (root/'server/.env').write_text(server+'\nGEMINI_API_KEY=keep-secret\n')
            initialize(root)
            self.assertIn('GEMINI_API_KEY=keep-secret',(root/'server/.env').read_text())
    def test_preflight_does_not_expose_secret_values(self):
        from scripts.demo_check import inspect_config
        config={'GEMINI_API_KEY':'never-print-this','TASKFLOW_TOKEN_ENCRYPTION_KEY':'bad'}
        result=inspect_config(config)
        self.assertNotIn('never-print-this',json.dumps(result))
        self.assertFalse(result['google_calendar'])
        self.assertFalse(result['encryption_key'])

def test_linked_task_edit_contributes_timestamp(self):
    from server.google_calendar import desired_events
    payload=empty_workspace()
    payload['tasks']=[asdict(Task(id='t',user_id='u',title='Task',updated_at='2026-11-27T10:04:00+07:00'))]
    payload['blocks']=[{'id':'b','task_id':'t','title':'Slot','start_at':'2027-01-01T10:00','end_at':'2027-01-01T11:00','source':'manual','updated_at':'2026-11-27T10:02:00+07:00'}]
    event=desired_events(payload)['block:b']
    self.assertEqual(event['extendedProperties']['private']['taskflow_updated_at'],'2026-11-27T10:04:00+07:00')
CalendarPolicyTests.test_linked_task_edit_contributes_timestamp=test_linked_task_edit_contributes_timestamp


def test_delete_does_not_recreate_task_deadline_event(self):
    from server.google_calendar import import_event,desired_events,remember_export
    payload=empty_workspace()
    remember_export(payload,'t')
    payload['tasks']=[asdict(Task(id='t',user_id='u',title='Keep deadline',due_date='2027-01-01'))]
    payload['blocks']=[{'id':'b','task_id':'t','title':'Slot','start_at':'2027-01-01T10:00','end_at':'2027-01-01T11:00','source':'manual'}]
    import_event(payload,'u',{'id':'g','status':'cancelled'},'block:b')
    self.assertEqual(payload['tasks'][0]['due_date'],'2027-01-01')
    self.assertEqual(desired_events(payload),{})
CalendarPolicyTests.test_delete_does_not_recreate_task_deadline_event=test_delete_does_not_recreate_task_deadline_event


def test_older_remote_delete_loses_to_new_local_edit(self):
    self.remote={'id':'g','status':'cancelled','updated':'2026-11-27T03:00:00Z'}
    result,calls=self.run_sync()
    self.assertEqual(len(result['blocks']),1)
    self.assertEqual(calls[0][0],'PATCH')
CalendarSyncIntegrationTests.test_older_remote_delete_loses_to_new_local_edit=test_older_remote_delete_loses_to_new_local_edit

class CalendarDeletionTimestampTests(unittest.TestCase):
    def test_delete_block_has_backup_and_timestamp(self):
        from core.database import Storage
        from core.models import User
        from core.workspace import Workspace
        import uuid
        uid=str(uuid.uuid4())
        Storage.save_user(User(id=uid,username=uid,email=uid+'@test.invalid',password_hash='test'))
        Workspace.save_blocks(uid,[{'title':'Keep a backup','start_at':'2027-01-01T10:00','end_at':'2027-01-01T11:00'}])
        block=Workspace.blocks(uid)[0]
        Workspace.delete_block(uid,block['id'])
        snapshot=Workspace.sync_snapshot(uid)
        self.assertEqual(snapshot['blocks'],[])
        self.assertTrue(any(m['key']=='calendar_deleted:block:'+block['id'] for m in snapshot['memories']))
        self.assertTrue(any(m['key']=='calendar_recovery:block:'+block['id'] for m in snapshot['memories']))

def test_deadline_without_execution_time_is_not_google_schedule(self):
    from server.google_calendar import desired_events
    payload=empty_workspace()
    payload['tasks']=[asdict(Task(id='t',user_id='u',title='Deadline only',due_date='2027-01-01',due_time='17:00'))]
    self.assertEqual(desired_events(payload),{})
CalendarPolicyTests.test_deadline_without_execution_time_is_not_google_schedule=test_deadline_without_execution_time_is_not_google_schedule

def test_querydr_verifies_signature_amount_and_ref(self):
    import hashlib,hmac
    from server.vnpay import status
    order={'id':'12345678-1234-1234-1234-123456789abc','provider':'12345678123412341234123456789abc','amount':49000,'created':1795770000}
    response={'vnp_ResponseId':'response','vnp_Command':'querydr','vnp_ResponseCode':'00','vnp_Message':'OK','vnp_TmnCode':'TESTCODE',
        'vnp_TxnRef':order['provider'],'vnp_Amount':'4900000','vnp_TransactionStatus':'00'}
    keys=('ResponseId','Command','ResponseCode','Message','TmnCode','TxnRef','Amount','BankCode','PayDate','TransactionNo','TransactionType','TransactionStatus','OrderInfo','PromotionCode','PromotionAmount')
    def signed(values):
        values=dict(values)
        encoded='|'.join(str(values.get('vnp_'+key) or '') for key in keys)
        values['vnp_SecureHash']=hmac.new(b'test-secret',encoded.encode(),hashlib.sha512).hexdigest()
        return values
    with patch('server.payments.request',return_value=signed(response)) as request:
        self.assertEqual(status(order),'paid')
        body=json.loads(request.call_args.args[2])
        self.assertEqual(body['vnp_TxnRef'],order['provider'])
        self.assertEqual(body['vnp_Command'],'querydr')
    for key,value in [('vnp_Amount','1'),('vnp_TxnRef','other'),('vnp_TmnCode','other')]:
        with self.subTest(key=key),patch('server.payments.request',return_value=signed(dict(response,**{key:value}))):
            with self.assertRaises(ValueError):status(order)
    bad=signed(response);bad['vnp_TransactionStatus']='02'
    with patch('server.payments.request',return_value=bad):
        with self.assertRaises(ValueError):status(order)
VnpayTests.test_querydr_verifies_signature_amount_and_ref=test_querydr_verifies_signature_amount_and_ref

def test_google_restore_reuses_original_task(self):
    from server.google_calendar import import_event
    payload=empty_workspace()
    payload['tasks']=[asdict(Task(id='t',user_id='u',title='Original'))]
    payload['memories']=[{'memory_type':'preference','key':'calendar_recovery:block:b','value':json.dumps({'id':'b','task_id':'t','title':'Old'}),'confidence':1.0,'updated_at':'2026-11-27T03:00:00Z'}]
    event={'id':'g','summary':'Remote newer','updated':'2026-11-27T03:03:00Z','start':{'dateTime':'2027-01-01T10:00:00+07:00'},'end':{'dateTime':'2027-01-01T11:00:00+07:00'}}
    import_event(payload,'u',event,'block:b')
    self.assertEqual(len(payload['tasks']),1)
    self.assertEqual(payload['blocks'][0]['task_id'],'t')
CalendarPolicyTests.test_google_restore_reuses_original_task=test_google_restore_reuses_original_task


def test_google_active_restore_clears_suppression(self):
    from server.google_calendar import import_event,desired_events
    payload=empty_workspace()
    event={'id':'g','summary':'Restored','updated':'2026-11-27T03:03:00Z','start':{'date':'2027-01-01'},'end':{'date':'2027-01-02'}}
    key=import_event(payload,'u',event)
    task_id=payload['tasks'][0]['id']
    payload['memories'].append({'memory_type':'preference','key':'calendar_suppressed:'+task_id,'value':'deleted_schedule','confidence':1.0,'updated_at':'2026-11-27T03:00:00Z'})
    import_event(payload,'u',event,key)
    self.assertIn(key,desired_events(payload))
CalendarPolicyTests.test_google_active_restore_clears_suppression=test_google_active_restore_clears_suppression


def test_task_trash_archives_attached_blocks(self):
    from core.database import Storage
    from core.models import User
    from core.workspace import Workspace
    import uuid
    uid=str(uuid.uuid4());tid=str(uuid.uuid4())
    Storage.save_user(User(id=uid,username=uid,email=uid+'@test.invalid',password_hash='test'))
    Storage.save_task(Task(id=tid,user_id=uid,title='Task'))
    Workspace.save_blocks(uid,[{'title':'Slot','task_id':tid,'start_at':'2027-01-01T10:00','end_at':'2027-01-01T11:00'},
        {'title':'Slot2','task_id':tid,'start_at':'2027-01-01T12:00','end_at':'2027-01-01T13:00'}])
    block=Workspace.blocks(uid)[0]
    Workspace.trash_task(uid,tid)
    snapshot=Workspace.sync_snapshot(uid)
    from core.snapshot import validate_snapshot
    validate_snapshot(snapshot)
    self.assertTrue(any(m['key']=='calendar_deleted:block:'+block['id'] for m in snapshot['memories']))
CalendarDeletionTimestampTests.test_task_trash_archives_attached_blocks=test_task_trash_archives_attached_blocks

class DemoBundleTests(unittest.TestCase):
    def test_bundle_excludes_private_and_generated_files(self):
        import tempfile,zipfile
        from pathlib import Path
        from scripts.build_demo_bundle import build_bundle
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            for filename in ['main.py','.env','.env.example','server/.env','server/app.py','data/customer.db','.venv/secret.py','reports/qa/customer.png']:
                path=root/filename;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('test')
            output=root/'dist/demo.zip';build_bundle(root,output)
            with zipfile.ZipFile(output) as archive:
                names=archive.namelist()
                self.assertIn('Doumar/main.py',names)
                self.assertIn('Doumar/.env.example',names)
                self.assertIn('Doumar/server/app.py',names)
                for excluded in ['Doumar/.env','Doumar/server/.env','Doumar/data/customer.db','Doumar/.venv/secret.py','Doumar/reports/qa/customer.png']:
                    self.assertNotIn(excluded,names)

def test_google_restore_from_trash_preserves_task_content(self):
    from server.google_calendar import import_event
    payload=empty_workspace()
    original=asdict(Task(id='t',user_id='u',title='Parent original',due_date='2027-02-01',notes='Important original notes'))
    payload['trash']=[{'id':'t','payload':original,'deleted_at':'2026-11-27T03:00:00Z'}]
    payload['memories']=[{'memory_type':'preference','key':'calendar_recovery:block:b','value':json.dumps({'id':'b','task_id':'t'}),'confidence':1.0,'updated_at':'2026-11-27T03:00:00Z'}]
    event={'id':'g','summary':'Slot title','updated':'2026-11-27T03:03:00Z','start':{'dateTime':'2027-01-01T10:00:00+07:00'},'end':{'dateTime':'2027-01-01T11:00:00+07:00'}}
    import_event(payload,'u',event,'block:b')
    self.assertEqual(payload['tasks'][0]['title'],original['title'])
    self.assertEqual(payload['tasks'][0]['due_date'],original['due_date'])
    self.assertEqual(payload['tasks'][0]['notes'],original['notes'])
    self.assertEqual(payload['blocks'][0]['title'],'Slot title')
    self.assertEqual(payload['trash'],[])
CalendarPolicyTests.test_google_restore_from_trash_preserves_task_content=test_google_restore_from_trash_preserves_task_content
