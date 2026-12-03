"""Task editor must create a real work slot, atomically, for Calendar export."""
from dataclasses import replace
from datetime import date,timedelta
import unittest
import uuid
import test_personal_planning as isolated
from core.models import Task,User
from core.database import Storage
from core.workspace import Workspace
from server.google_calendar import desired_events

class EditorScheduleTests(unittest.TestCase):
    def setUp(self):
        self.uid=str(uuid.uuid4())
        Storage.save_user(User(id=self.uid,username=self.uid,email=self.uid+'@test.invalid',password_hash='test'))
        self.day=(date.today()+timedelta(days=5)).isoformat()
        self.task=Task(id=str(uuid.uuid4()),user_id=self.uid,title='Scheduled task')
        self.slot={'enabled':True,'date':self.day,'start':'09:00','end':'10:00'}
    def test_scheduled_task_exports_one_google_event(self):
        Storage.save_task(self.task,execution=self.slot)
        blocks=Workspace.blocks(self.uid)
        self.assertEqual(len(blocks),1)
        self.assertEqual(blocks[0]['task_id'],self.task.id)
        self.assertIsNone(Storage.get_tasks(self.uid)[0].due_date)
        self.assertEqual(len(desired_events(Workspace.sync_snapshot(self.uid))),1)
    def test_missing_field_rejects_entire_save(self):
        for field in ['date','start','end']:
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'Hãy chọn'):
                Storage.save_task(self.task,execution=dict(self.slot,**{field:''}))
        self.assertEqual(Storage.get_tasks(self.uid),[])
        self.assertEqual(Workspace.blocks(self.uid),[])
    def test_conflict_keeps_original_task_and_schedule(self):
        Workspace.save_blocks(self.uid,[{'title':'Existing','start_at':self.day+'T09:30','end_at':self.day+'T10:30'}])
        with self.assertRaisesRegex(ValueError,'trùng'):
            Storage.save_task(self.task,execution=self.slot)
        self.assertEqual(Storage.get_tasks(self.uid),[])
        self.assertEqual(len(Workspace.blocks(self.uid)),1)
    def test_repeat_save_updates_same_block(self):
        Storage.save_task(self.task,execution=self.slot)
        first=Workspace.blocks(self.uid)[0]
        Storage.save_task(self.task,expected_revision=self.task.updated_at,execution=dict(self.slot,start='10:00',end='11:00'))
        blocks=Workspace.blocks(self.uid)
        self.assertEqual(len(blocks),1)
        self.assertEqual(blocks[0]['id'],first['id'])
        self.assertTrue(blocks[0]['start_at'].endswith('10:00:00'))
    def test_end_before_start_or_after_deadline_is_rejected(self):
        for change in [{'start':'11:00','end':'10:00'},{'start':'10:00','end':'10:00'}]:
            with self.assertRaises(ValueError):Storage.save_task(self.task,execution=dict(self.slot,**change))
        self.task.due_date=self.day;self.task.due_time='09:30'
        with self.assertRaisesRegex(ValueError,'hạn'):
            Storage.save_task(self.task,execution=self.slot)
        self.assertEqual(Storage.get_tasks(self.uid),[])
    def test_disable_only_removes_editor_managed_slot(self):
        Storage.save_task(self.task,execution=self.slot)
        Workspace.save_blocks(self.uid,[{'title':'Other slot','task_id':self.task.id,'start_at':self.day+'T12:00','end_at':self.day+'T13:00'}])
        Storage.save_task(self.task,execution={'enabled':False})
        self.assertEqual([b['title'] for b in Workspace.blocks(self.uid)],['Other slot'])
    def test_stale_revision_does_not_move_schedule(self):
        Storage.save_task(self.task,execution=self.slot)
        before=Workspace.blocks(self.uid)
        with self.assertRaises(ValueError):
            Storage.save_task(self.task,expected_revision='stale',execution=dict(self.slot,start='10:00',end='11:00'))
        self.assertEqual(Workspace.blocks(self.uid),before)

class CalendarSyncChainTests(unittest.TestCase):
    def test_upload_then_google_sync_reports_success(self):
        from unittest.mock import patch
        from core.sync import synchronize_with_calendar
        from types import SimpleNamespace
        calls=[]
        def request(method,path,*args):
            calls.append((method,path))
            return {'connected':True,'last_sync':123,'error':''}
        with patch('core.sync.synchronize',return_value={'state':'uploaded','message':'Đã đồng bộ'}),patch('core.sync.CloudClient',return_value=SimpleNamespace(request=request)):
            result=synchronize_with_calendar('u')
        self.assertEqual(calls,[('GET','/v1/google/status'),('POST','/v1/google/sync')])
        self.assertEqual(result['calendar_state'],'synced')
    def test_missing_google_link_does_not_claim_calendar_synced(self):
        from unittest.mock import patch
        from core.sync import synchronize_with_calendar
        from types import SimpleNamespace
        with patch('core.sync.synchronize',return_value={'state':'uploaded','message':'Đã đồng bộ'}),patch('core.sync.CloudClient',return_value=SimpleNamespace(request=lambda *args:{'connected':False})):
            result=synchronize_with_calendar('u')
        self.assertEqual(result['calendar_state'],'not_connected')
        self.assertIn('chưa liên kết',result['message'])
    def test_conflict_never_pushes_google(self):
        from unittest.mock import patch
        from core.sync import synchronize_with_calendar
        with patch('core.sync.synchronize',return_value={'state':'conflict','message':'Conflict'}),patch('core.sync.CloudClient') as client:
            result=synchronize_with_calendar('u')
        client.assert_not_called()
        self.assertEqual(result['state'],'conflict')

    def test_empty_calendar_does_not_claim_events_were_exported(self):
        from unittest.mock import patch
        from core.sync import synchronize_with_calendar
        from types import SimpleNamespace
        fake=SimpleNamespace(request=lambda *args:{'connected':True,'last_sync':123,'error':'','scheduled_events':0,'exported_events':0})
        with patch('core.sync.synchronize',return_value={'state':'uploaded','message':'Đã đồng bộ'}),patch('core.sync.CloudClient',return_value=fake):
            result=synchronize_with_calendar('u')
        self.assertEqual(result['calendar_state'],'no_schedule')
        self.assertNotIn('Đã đồng bộ Google Calendar',result['message'])

    def test_unresolved_conflict_never_claims_success(self):
        from unittest.mock import patch
        from core.sync import synchronize_with_calendar
        from types import SimpleNamespace
        fake=SimpleNamespace(request=lambda *args:{'connected':True,'last_sync':123,'error':'','conflicts':[{'local_id':'block:b'}]})
        with patch('core.sync.synchronize',return_value={'state':'uploaded','message':'Đã đồng bộ'}),patch('core.sync.CloudClient',return_value=fake):
            result=synchronize_with_calendar('u')
        self.assertNotEqual(result['calendar_state'],'synced')
        self.assertNotIn('Đã đồng bộ Google Calendar',result['message'])


def test_disabling_only_execution_clears_derived_start_date(self):
    Storage.save_task(self.task,execution=self.slot)
    Storage.save_task(self.task,execution={'enabled':False})
    self.assertIsNone(Storage.get_tasks(self.uid)[0].start_date)
EditorScheduleTests.test_disabling_only_execution_clears_derived_start_date=test_disabling_only_execution_clears_derived_start_date


def test_editor_snapshot_flows_to_google_event_without_duplicates(self):
    import json,tempfile,time
    from unittest.mock import patch
    from server.store import Store
    from server.google_calendar import GoogleCalendar
    Storage.save_task(self.task,execution=self.slot)
    snapshot=Workspace.sync_snapshot(self.uid)
    with tempfile.TemporaryDirectory() as directory:
        store=Store(directory+'/server.sqlite')
        try:
            with store.connect() as db:
                db.execute('INSERT INTO accounts VALUES (?,?,?,?,?,?)',(self.uid,'qa','qa@invalid.test','x','QA',time.time()))
                db.upsert('workspaces',('account',),{'account':self.uid,'revision':1,'payload':json.dumps(snapshot)})
                db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)',(self.uid,'calendar','test-credentials',None,0,''))
                db.upsert('google_jobs',('account',),{'account':self.uid,'owner':'owner','expires':time.time()+3600})
            google=GoogleCalendar(store);created=[]
            def provider(method,url,data=None,token=None,etag=None,**kwargs):
                self.assertEqual(method,'POST')
                created.append(data)
                return dict(data,etag='etag')
            with patch.object(google,'token',return_value='test'),patch.object(google,'pull',return_value=([],'next-token',False)),patch('server.google_calendar.http',side_effect=provider):
                google._sync(self.uid,{'calendar_id':'calendar','sync_token':None},'owner')
                google._sync(self.uid,{'calendar_id':'calendar','sync_token':'next-token'},'owner')
            self.assertEqual(len(created),1)
            event=created[0]
            self.assertEqual(event['summary'],self.task.title)
            self.assertTrue(event['start']['dateTime'].startswith(self.day+'T09:00:00'))
            status=google.status(self.uid)
            self.assertEqual(status['scheduled_events'],1)
            self.assertEqual(status['exported_events'],1)
            Workspace.trash_task(self.uid,self.task.id)
            Workspace.purge_task(self.uid,self.task.id)
            with store.connect() as db:
                db.execute('UPDATE workspaces SET revision=revision+1,payload=? WHERE account=?',
                    (json.dumps(Workspace.sync_snapshot(self.uid)),self.uid))
            deleted=[]
            def delete_provider(method,url,data=None,token=None,etag=None,**kwargs):
                self.assertEqual(method,'DELETE')
                deleted.append(url)
                return {}
            with patch.object(google,'token',return_value='test'),patch.object(google,'pull',return_value=([],'next-token',False)),patch('server.google_calendar.http',side_effect=delete_provider):
                google._sync(self.uid,{'calendar_id':'calendar','sync_token':'next-token'},'owner')
                google._sync(self.uid,{'calendar_id':'calendar','sync_token':'next-token'},'owner')
            self.assertEqual(len(deleted),1)
            self.assertEqual(google.status(self.uid)['exported_events'],0)
        finally:store.engine.dispose()
EditorScheduleTests.test_editor_snapshot_flows_to_google_event_without_duplicates=test_editor_snapshot_flows_to_google_event_without_duplicates
