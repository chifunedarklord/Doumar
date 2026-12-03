"""Account/app boundaries and linked Calendar presentation."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import test_personal_planning as isolated
import flet as ft
import core.compat
from core.models import User
from core.database import Storage


def walk(node):
    yield node
    for child in getattr(node,'controls',[]) or []:yield from walk(child)
    child=getattr(node,'content',None)
    if isinstance(child,ft.Control):yield from walk(child)

class SettingsTests(unittest.TestCase):
    def setUp(self):
        import uuid
        uid=str(uuid.uuid4())
        self.user=User(id=uid,username=uid,email=uid+'@example.invalid',password_hash='x')
        Storage.save_user(self.user)
        self.page=SimpleNamespace(services=[],overlay=[],update=lambda:None)
    def test_connected_panel_hides_connect_and_shows_actual_account(self):
        from screens.google_calendar_screen import build_google_panel
        panel=build_google_panel(self.page,self.user)
        panel.apply_status({'connected':True,'configured':True,'account_email':'calendar@example.invalid','last_sync':time.time(),'auto_sync':True,'conflicts':[]})
        self.assertFalse(panel.link_button.visible)
        self.assertTrue(panel.disconnect_button.visible)
        texts=[c.value for c in walk(panel) if isinstance(c,ft.Text) and c.visible]
        self.assertTrue(any('calendar@example.invalid' in t for t in texts))
        self.assertTrue(any('Kết nối thành công' in t for t in texts))
        self.assertTrue(any('Tự động' in t or 'tự động' in t for t in texts))
    def test_disconnected_panel_offers_connect_only(self):
        from screens.google_calendar_screen import build_google_panel
        panel=build_google_panel(self.page,self.user)
        panel.apply_status({'connected':False,'configured':True,'conflicts':[]})
        self.assertTrue(panel.link_button.visible)
        self.assertFalse(panel.disconnect_button.visible)
    def test_app_and_account_screens_have_different_responsibilities(self):
        from screens.workspace_screen import build_app_settings,build_account_settings
        with patch('screens.cloud_screen.build_reminder_settings',return_value=ft.Text('APP_REMINDERS')):
            app=build_app_settings(self.page,self.user,lambda *a,**kw:None)
            account=build_account_settings(self.page,self.user,lambda *a,**kw:None,lambda:None)
        app_text=[c.value for c in walk(app) if isinstance(c,ft.Text)]
        account_text=[c.value for c in walk(account) if isinstance(c,ft.Text)]
        self.assertIn('APP_REMINDERS',app_text)
        self.assertNotIn('APP_REMINDERS',account_text)
        self.assertNotIn('Google Calendar',app_text)
        self.assertIn('Google Calendar',account_text)
        self.assertNotIn('Đổi mật khẩu',app_text)
        self.assertIn('Đổi mật khẩu',account_text)

class GoogleIdentityTests(unittest.TestCase):
    def setUp(self):
        from cryptography.fernet import Fernet
        from server.store import Store
        from server.google_calendar import GoogleCalendar
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(self.tmp.name+'/server.sqlite');self.addCleanup(self.store.engine.dispose)
        self.env=patch.dict(os.environ,{'GOOGLE_CLIENT_ID':'test','GOOGLE_CLIENT_SECRET':'test','GOOGLE_REDIRECT_URI':'http://127.0.0.1:8787/v1/google/callback','TASKFLOW_TOKEN_ENCRYPTION_KEY':Fernet.generate_key().decode()})
        self.env.start();self.addCleanup(self.env.stop)
        self.google=GoogleCalendar(self.store)
        with self.store.connect() as db:db.execute('INSERT INTO accounts VALUES (?,?,?,?,?,?)',('u','qa','login@example.invalid','x','QA',time.time()))
    def test_status_returns_calendar_identity_not_login_email(self):
        from server.google_calendar import cipher
        tokens={'account_email':'calendar@example.invalid','access_token':'must-not-expose','refresh_token':'private'}
        with self.store.connect() as db:
            db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)',('u','calendar',cipher().encrypt(json.dumps(tokens).encode()).decode(),None,0,''))
        result=self.google.status('u')
        self.assertEqual(result['account_email'],'calendar@example.invalid')
        self.assertNotIn('private',json.dumps(result));self.assertNotIn('must-not-expose',json.dumps(result))
    def test_identity_refresh_preserves_existing_calendar(self):
        from server.google_calendar import cipher,digest
        state='identity.'+digest('existing-calendar')+'.test'
        with self.store.connect() as db:
            db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)',('u','existing-calendar',cipher().encrypt(json.dumps({'refresh_token':'old','account_subject':'subject'}).encode()).decode(),'sync-token',123,''))
            db.execute('INSERT INTO google_states VALUES (?,?,?)',(digest(state),'u',time.time()+600))
        def http(method,url,data=None,token=None,**kwargs):
            if 'oauth2.googleapis.com/token' in url:return {'access_token':'new','refresh_token':'new-refresh'}
            if 'userinfo' in url:return {'email':'calendar@example.invalid','email_verified':True,'sub':'subject'}
            self.assertEqual(method,'GET')
            self.assertIn('existing-calendar',url)
            return {'id':'existing-calendar'}
        with patch('server.google_calendar.http',side_effect=http):self.google.callback(state,'code')
        with self.store.connect() as db:row=db.execute('SELECT * FROM google_links WHERE account=?',('u',)).fetchone()
        self.assertEqual(row['calendar_id'],'existing-calendar');self.assertEqual(row['sync_token'],'sync-token')
        self.assertEqual(self.google.status('u')['account_email'],'calendar@example.invalid')

class AutoWorkerTests(unittest.TestCase):
    setUp = GoogleIdentityTests.setUp
    def test_worker_announces_real_heartbeat_and_processes_links(self):
        from server.calendar_worker import CalendarWorker
        from server.google_calendar import cipher
        with self.store.connect() as db:
            db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)',('u','calendar',cipher().encrypt(json.dumps({'refresh_token':'test'}).encode()).decode(),None,0,''))
        app=SimpleNamespace(store=self.store,google=self.google)
        worker=CalendarWorker(app)
        with patch.object(self.google,'sync',return_value={}) as sync:
            worker.run_once()
        sync.assert_called_once_with('u')
        self.assertTrue(self.google.status('u')['auto_sync'])
        worker.close()
        self.assertFalse(self.google.status('u')['auto_sync'])

def test_identity_refresh_wrong_google_account_keeps_existing_credentials(self):
    from server.google_calendar import cipher,digest,GoogleError
    state='identity.'+digest('existing-calendar')+'.wrong-account'
    original=cipher().encrypt(json.dumps({'refresh_token':'keep-original','account_subject':'subject'}).encode()).decode()
    with self.store.connect() as db:
        db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)',('u','existing-calendar',original,'sync-token',123,''))
        db.execute('INSERT INTO google_states VALUES (?,?,?)',(digest(state),'u',time.time()+600))
    def http(method,url,data=None,token=None,**kwargs):
        if 'oauth2.googleapis.com/token' in url:return {'access_token':'other','refresh_token':'other'}
        if 'userinfo' in url:return {'email':'other@example.invalid','email_verified':True,'sub':'other'}
        raise GoogleError('Forbidden',403)
    with patch('server.google_calendar.http',side_effect=http):
        with self.assertRaises(GoogleError):self.google.callback(state,'code')
    with self.store.connect() as db:
        row=db.execute('SELECT * FROM google_links WHERE account=?',('u',)).fetchone()
    self.assertEqual(row['credentials'],original)
    self.assertEqual(row['calendar_id'],'existing-calendar')
GoogleIdentityTests.test_identity_refresh_wrong_google_account_keeps_existing_credentials=test_identity_refresh_wrong_google_account_keeps_existing_credentials

def test_identity_refresh_rejects_other_subject_even_if_calendar_accessible(self):
    from server.google_calendar import cipher,digest,GoogleError
    state='identity.'+digest('existing-calendar')+'.other-subject'
    original=cipher().encrypt(json.dumps({'refresh_token':'old','account_subject':'original-subject'}).encode()).decode()
    with self.store.connect() as db:
        db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)',('u','existing-calendar',original,'sync-token',123,''))
        db.execute('INSERT INTO google_states VALUES (?,?,?)',(digest(state),'u',time.time()+600))
    def http(method,url,data=None,token=None,**kwargs):
        if 'oauth2.googleapis.com/token' in url:return {'access_token':'other','refresh_token':'other'}
        if 'userinfo' in url:return {'email':'other@example.invalid','email_verified':True,'sub':'other-subject'}
        return {'id':'existing-calendar'}
    with patch('server.google_calendar.http',side_effect=http):
        with self.assertRaises(GoogleError):self.google.callback(state,'code')
    with self.store.connect() as db:
        row=db.execute('SELECT credentials FROM google_links WHERE account=?',('u',)).fetchone()
    self.assertEqual(row['credentials'],original)
GoogleIdentityTests.test_identity_refresh_rejects_other_subject_even_if_calendar_accessible=test_identity_refresh_rejects_other_subject_even_if_calendar_accessible


def test_action_does_not_open_browser_after_unmount(self):
    from screens.google_calendar_screen import build_google_panel
    panel=build_google_panel(self.page,self.user)
    panel._mounted=True
    opened=[]
    class Launcher:
        async def launch_url(self,url):opened.append(url)
    panel._launcher=Launcher()
    def request(*args,**kwargs):
        panel.will_unmount()
        return {'authorization_url':'https://accounts.google.com/o/oauth2/v2/auth?test=1'}
    panel._client=SimpleNamespace(request=request)
    async def immediate(fn,*args,**kwargs):return fn(*args,**kwargs)
    with patch('asyncio.to_thread',side_effect=immediate):
        asyncio.run(panel.run('connect'))
    self.assertEqual(opened,[])
SettingsTests.test_action_does_not_open_browser_after_unmount=test_action_does_not_open_browser_after_unmount

def test_disconnect_waits_for_poll_instead_of_being_dropped(self):
    from screens.google_calendar_screen import build_google_panel
    panel=build_google_panel(self.page,self.user)
    calls=[]
    panel._client=SimpleNamespace(request=lambda method,path,*args: calls.append(path) or {'connected':False,'configured':True})
    async def exercise():
        started=asyncio.Event();release=asyncio.Event()
        async def request_thread(fn,*args,**kwargs):
            if args[1]=='/v1/google/status' and not started.is_set():
                started.set();await release.wait()
            return fn(*args,**kwargs)
        with patch('asyncio.to_thread',side_effect=request_thread):
            poll=asyncio.create_task(panel.run('status',quiet=True))
            await started.wait()
            disconnect=asyncio.create_task(panel.run('disconnect'))
            await asyncio.sleep(0)
            release.set()
            await asyncio.wait_for(asyncio.gather(poll,disconnect),1)
    asyncio.run(exercise())
    self.assertIn('/v1/google/disconnect',calls)
SettingsTests.test_disconnect_waits_for_poll_instead_of_being_dropped=test_disconnect_waits_for_poll_instead_of_being_dropped

def test_legacy_identity_binds_tokeninfo_subject_before_new_consent(self):
    from server.google_calendar import cipher,digest,GoogleError
    state='identity.'+digest('existing-calendar')+'.legacy'
    old={'access_token':'old-access','refresh_token':'old-refresh','expires_at':time.time()+3600}
    with self.store.connect() as db:
        db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)',('u','existing-calendar',cipher().encrypt(json.dumps(old).encode()).decode(),'sync-token',123,''))
        db.execute('INSERT INTO google_states VALUES (?,?,?)',(digest(state),'u',time.time()+600))
    def http(method,url,data=None,token=None,**kwargs):
        if 'tokeninfo' in url:return {'audience':'test','user_id':'original-subject','expires_in':1000}
        if 'oauth2.googleapis.com/token' in url:return {'access_token':'new','refresh_token':'new-refresh'}
        if 'userinfo' in url:
            if token=='old-access':raise GoogleError('Insufficient scope',403)
            return {'sub':'original-subject','email':'calendar@example.invalid','email_verified':True}
        return {'id':'existing-calendar'}
    with patch('server.google_calendar.http',side_effect=http):self.google.callback(state,'code')
    self.assertEqual(self.google.status('u')['account_email'],'calendar@example.invalid')
GoogleIdentityTests.test_legacy_identity_binds_tokeninfo_subject_before_new_consent=test_legacy_identity_binds_tokeninfo_subject_before_new_consent

def test_cancelled_calendar_consent_never_exchanges_empty_code(self):
    from server.google_calendar import digest,GoogleError
    with self.store.connect() as db:
        db.execute('INSERT INTO google_states VALUES (?,?,?)',(digest('cancel-state'),'u',time.time()+600))
    with patch('server.google_calendar.http') as http:
        with self.assertRaisesRegex(GoogleError,'hủy'):self.google.callback('cancel-state','',denied=True)
    http.assert_not_called()
GoogleIdentityTests.test_cancelled_calendar_consent_never_exchanges_empty_code=test_cancelled_calendar_consent_never_exchanges_empty_code
