"""Google series contract, isolated from credentials and live network."""
from copy import deepcopy
import json
import unittest
from server.google_calendar import import_event, desired_events, GoogleError


def workspace():
    return {'profile': {'timezone': 'Asia/Ho_Chi_Minh'}, 'tasks': [], 'blocks': [], 'memories': [], 'trash': []}


def event(**changes):
    result = {'id': 'series', 'summary': 'Focus', 'start': {'dateTime': '2026-12-02T09:00:00+07:00', 'timeZone': 'Asia/Ho_Chi_Minh'}, 'end': {'dateTime': '2026-12-02T10:00:00+07:00', 'timeZone': 'Asia/Ho_Chi_Minh'}, 'updated': '2026-12-01T00:00:00Z', 'recurrence': ['RRULE:FREQ=WEEKLY;BYDAY=WE;COUNT=5']}
    result.update(changes)
    return result


def meta(payload, block):
    return json.loads(next(m['value'] for m in payload['memories'] if m['key'] == 'calendar_meta:' + block['id']))


class GoogleSeriesTests(unittest.TestCase):
    def test_series_round_trip_retains_one_master(self):
        for freq in ('DAILY', 'WEEKLY', 'MONTHLY', 'YEARLY'):
            with self.subTest(freq=freq):
                payload = workspace()
                remote = event(recurrence=['RRULE:FREQ=' + freq + ';COUNT=5'])
                key = import_event(payload, 'u', remote)
                self.assertEqual(len(payload['blocks']), 1)
                self.assertEqual(len(payload['tasks']), 1)
                self.assertEqual(desired_events(payload)[key]['recurrence'], remote['recurrence'])
                import_event(payload, 'u', remote, key)
                self.assertEqual(len(payload['blocks']), 1)

    def test_all_day_multiday_keeps_exclusive_end(self):
        payload = workspace()
        key = import_event(payload, 'u', event(recurrence=[], start={'date': '2026-12-02'}, end={'date': '2026-12-05'}))
        exported = desired_events(payload)[key]
        self.assertEqual(exported['start'], {'date': '2026-12-02'})
        self.assertEqual(exported['end'], {'date': '2026-12-05'})
        self.assertTrue(meta(payload, payload['blocks'][0])['all_day'])

    def test_exception_excludes_original_and_creates_one_stable_override(self):
        payload = workspace()
        master = import_event(payload, 'u', event())
        override = event(id='exception', recurringEventId='series', originalStartTime={'dateTime': '2026-12-09T09:00:00+07:00'}, recurrence=[], start={'dateTime': '2026-12-09T11:00:00+07:00'}, end={'dateTime': '2026-12-09T12:00:00+07:00'})
        key = import_event(payload, 'u', override)
        import_event(payload, 'u', override, key)
        self.assertEqual(len(payload['blocks']), 2)
        self.assertIn('EXDATE', '\n'.join(desired_events(payload)[master]['recurrence']))
        child = next(b for b in payload['blocks'] if 'block:' + b['id'] == key)
        self.assertEqual(meta(payload, child)['series_parent'], master.split(':', 1)[1])

    def test_cancelled_occurrence_preserves_master_and_task(self):
        payload = workspace()
        master = import_event(payload, 'u', event())
        import_event(payload, 'u', {'id': 'cancelled', 'status': 'cancelled', 'recurringEventId': 'series', 'originalStartTime': {'dateTime': '2026-12-09T09:00:00+07:00'}})
        self.assertEqual(len(payload['blocks']), 1)
        self.assertEqual(len(payload['tasks']), 1)
        self.assertIn('EXDATE', '\n'.join(desired_events(payload)[master]['recurrence']))

    def test_unsafe_rule_does_not_mutate_payload(self):
        payload = workspace()
        before = deepcopy(payload)
        with self.assertRaises((GoogleError, ValueError)):
            import_event(payload, 'u', event(recurrence=['RRULE:FREQ=SECONDLY']))
        self.assertEqual(payload, before)

class GoogleSeriesSyncTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        import time
        from server.app import empty_workspace
        from server.store import Store
        from server.google_calendar import GoogleCalendar
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(self.tmp.name + '/server.db')
        self.addCleanup(self.store.engine.dispose)
        self.google = GoogleCalendar(self.store)
        with self.store.connect() as db:
            db.execute('INSERT INTO accounts VALUES (?,?,?,?,?,?)', ('u', 'qa', 'qa@invalid.test', 'hash', 'QA', time.time()))
            db.upsert('workspaces', ('account',), {'account': 'u', 'revision': 1, 'payload': json.dumps(empty_workspace())})
            db.upsert('google_links', ('account',), {'account': 'u', 'calendar_id': 'cal', 'credentials': 'unused', 'sync_token': 'token', 'last_sync': 0, 'error': ''})
            db.upsert('google_jobs', ('account',), {'account': 'u', 'owner': 'owner', 'expires': time.time() + 3600})

    def test_http_pull_imports_master_before_cancellation_without_duplicate(self):
        from unittest.mock import patch
        calls = []
        cancellation = {'id': 'cancel', 'status': 'cancelled', 'recurringEventId': 'series', 'originalStartTime': {'dateTime': '2026-12-09T09:00:00+07:00'}}
        def http(method, url, data=None, token=None, etag=None):
            calls.append((method, url, data))
            if method == 'GET':
                return {'items': [cancellation, event()], 'nextSyncToken': 'next'}
            return dict(data, id='series', etag='new')
        with patch.object(self.google, 'token', return_value='unused'), patch('server.google_calendar.http', side_effect=http):
            self.google._sync('u', {'calendar_id': 'cal', 'sync_token': 'token'}, 'owner')
        with self.store.connect() as db:
            payload = json.loads(db.execute('SELECT payload FROM workspaces WHERE account=?', ('u',)).fetchone()['payload'])
            maps = db.execute('SELECT * FROM google_maps WHERE account=?', ('u',)).fetchall()
        self.assertEqual(len(payload['blocks']), 1)
        self.assertEqual(len(maps), 1)
        self.assertIn('singleEvents=false', calls[0][1])
        self.assertEqual([c[0] for c in calls], ['GET', 'PATCH'])
        self.assertIn('EXDATE', '\n'.join(calls[1][2]['recurrence']))

    def test_conflict_status_exposes_both_event_versions(self):
        remote = event()
        payload = workspace()
        local_id = import_event(payload, 'u', remote)
        with self.store.connect() as db:
            db.execute('UPDATE workspaces SET payload=? WHERE account=?', (json.dumps(payload), 'u'))
            db.upsert('google_maps', ('account', 'local_id'), {'account': 'u', 'local_id': local_id, 'event_id': 'series', 'local_hash': '', 'remote_hash': '', 'etag': 'tag', 'conflict': json.dumps({'event': dict(remote, summary='Remote title')})})
        conflict = self.google.status('u')['conflicts'][0]
        self.assertEqual(conflict['local_event']['summary'], 'Focus')
        self.assertEqual(conflict['remote_event']['summary'], 'Remote title')
        self.assertFalse(conflict['unsupported'])

    def test_revision_race_aborts_before_workspace_or_maps_write(self):
        from unittest.mock import patch
        def http(method, url, data=None, token=None, etag=None):
            with self.store.connect() as db:
                db.execute('UPDATE workspaces SET revision=2 WHERE account=?', ('u',))
            return {'items': [event()], 'nextSyncToken': 'next'}
        with patch.object(self.google, 'token', return_value='unused'), patch('server.google_calendar.http', side_effect=http):
            with self.assertRaisesRegex(GoogleError, 'vừa thay đổi'):
                self.google._sync('u', {'calendar_id': 'cal', 'sync_token': 'token'}, 'owner')
        with self.store.connect() as db:
            payload = json.loads(db.execute('SELECT payload FROM workspaces WHERE account=?', ('u',)).fetchone()['payload'])
            count = db.execute('SELECT COUNT(*) AS n FROM google_maps').fetchone()['n']
        self.assertEqual(payload['blocks'], [])
        self.assertEqual(count, 0)

    def test_recurring_event_hash_includes_wall_clock_timezone(self):
        from server.google_calendar import event_hash
        original = event()
        shifted = deepcopy(original)
        shifted['start'] = {'dateTime': '2026-12-02T02:00:00Z', 'timeZone': 'UTC'}
        shifted['end'] = {'dateTime': '2026-12-02T03:00:00Z', 'timeZone': 'UTC'}
        self.assertNotEqual(event_hash(original), event_hash(shifted))

    def test_foreign_series_timezone_round_trip_preserves_wall_clock(self):
        payload = workspace()
        remote = event(start={'dateTime': '2026-12-02T09:00:00-05:00', 'timeZone': 'America/New_York'}, end={'dateTime': '2026-12-02T10:00:00-05:00', 'timeZone': 'America/New_York'})
        key = import_event(payload, 'u', remote)
        exported = desired_events(payload)[key]
        self.assertEqual(exported['start']['timeZone'], 'America/New_York')
        self.assertEqual(exported['start']['dateTime'], '2026-12-02T09:00:00-05:00')

    def test_legacy_deadline_cannot_silently_truncate_new_series(self):
        payload = workspace()
        original = event(recurrence=[], start={'date': '2026-12-02'}, end={'date': '2026-12-03'})
        key = import_event(payload, 'u', original)
        before = deepcopy(payload)
        with self.assertRaises(GoogleError):
            import_event(payload, 'u', event(start={'date': '2026-12-02'}, end={'date': '2026-12-05'}), key)
        self.assertEqual(payload, before)

    def test_series_deletion_recovery_retains_metadata_and_suppresses_task_export(self):
        payload = workspace()
        key = import_event(payload, 'u', event())
        previous = deepcopy(meta(payload, payload['blocks'][0]))
        import_event(payload, 'u', {'id': 'series', 'status': 'cancelled'}, key)
        recovered = json.loads(next(m['value'] for m in payload['memories'] if m['key'] == 'calendar_recovery:' + key))
        self.assertEqual(recovered['calendar_meta'], previous)
        self.assertEqual(desired_events(payload), {})
        self.assertEqual(len(payload['tasks']), 1)

    def test_imported_task_revision_uses_remote_revision(self):
        payload = workspace()
        import_event(payload, 'u', event())
        self.assertEqual(payload['tasks'][0]['updated_at'], event()['updated'])

    def pending_conflict(self):
        from server.google_calendar import event_hash
        from server.app import empty_workspace
        payload = empty_workspace()
        key = import_event(payload, 'u', event())
        remote = event(summary='Remote title')
        with self.store.connect() as db:
            db.execute('DELETE FROM google_jobs WHERE account=?', ('u',))
            db.execute('UPDATE workspaces SET payload=? WHERE account=?', (json.dumps(payload), 'u'))
            db.upsert('google_maps', ('account', 'local_id'), {'account': 'u', 'local_id': key, 'event_id': 'series', 'local_hash': event_hash(desired_events(payload)[key]), 'remote_hash': 'old', 'etag': 'tag', 'conflict': json.dumps({'event': remote})})
        return key, payload, remote

    def test_resolve_rejects_comparison_if_local_or_remote_changed(self):
        for side in ('local', 'remote'):
            with self.subTest(side=side):
                key, payload, remote = self.pending_conflict()
                version = self.google.status('u')['conflicts'][0]['conflict_version']
                with self.store.connect() as db:
                    if side == 'local':
                        payload['blocks'][0]['title'] = 'New local edit'
                        db.execute('UPDATE workspaces SET payload=? WHERE account=?', (json.dumps(payload), 'u'))
                    else:
                        remote['summary'] = 'New remote edit'
                        db.execute('UPDATE google_maps SET conflict=? WHERE account=? AND local_id=?', (json.dumps({'event': remote}), 'u', key))
                with self.assertRaisesRegex(GoogleError, 'thay đổi'):
                    self.google.resolve('u', key, 'google', expected_version=version)

    def test_saved_choice_is_invalidated_by_changes_before_sync(self):
        import time
        from itertools import product
        from unittest.mock import patch
        for side, choice in product(('local', 'remote'), ('google', 'taskflow')):
            with self.subTest(side=side, choice=choice):
                key, payload, remote = self.pending_conflict()
                self.google.resolve('u', key, choice)
                with self.store.connect() as db:
                    if side == 'local':
                        payload['blocks'][0]['title'] = 'Edit after choosing'
                        db.execute('UPDATE workspaces SET payload=? WHERE account=?', (json.dumps(payload), 'u'))
                    else:
                        remote['summary'] = 'Remote after choosing'
                    db.upsert('google_jobs', ('account',), {'account': 'u', 'owner': 'owner', 'expires': time.time()+3600})
                def http(method, url, data=None, token=None, etag=None):
                    self.assertEqual(method, 'GET')
                    return {'items': [remote], 'nextSyncToken': 'next'}
                with patch.object(self.google, 'token', return_value='unused'), patch('server.google_calendar.http', side_effect=http):
                    self.google._sync('u', {'calendar_id': 'cal', 'sync_token': 'token'}, 'owner')
                with self.store.connect() as db:
                    after = json.loads(db.execute('SELECT payload FROM workspaces WHERE account=?', ('u',)).fetchone()['payload'])
                    conflict = json.loads(db.execute('SELECT conflict FROM google_maps WHERE account=? AND local_id=?', ('u',key)).fetchone()['conflict'])
                self.assertEqual(after['blocks'][0]['title'], payload['blocks'][0]['title'])
                self.assertNotIn('choice', conflict)


    def test_resolve_accepts_current_comparison_version(self):
        key, payload, remote = self.pending_conflict()
        item = self.google.status('u')['conflicts'][0]
        self.google.resolve('u', key, 'google', expected_version=item['conflict_version'])
        with self.store.connect() as db:
            pending = json.loads(db.execute('SELECT conflict FROM google_maps WHERE account=? AND local_id=?', ('u',key)).fetchone()['conflict'])
        self.assertEqual(pending['choice'], 'google')
        self.assertTrue(pending['choice_local_version'])
        self.assertTrue(pending['choice_remote_version'])

    def test_taskflow_choice_pushes_unchanged_local_baseline(self):
        import time
        from unittest.mock import patch
        key, payload, remote = self.pending_conflict()
        self.google.resolve('u', key, 'taskflow')
        with self.store.connect() as db:
            db.upsert('google_jobs', ('account',), {'account': 'u', 'owner': 'owner', 'expires': time.time()+3600})
        calls = []
        def http(method, url, data=None, token=None, etag=None):
            calls.append((method, data))
            if method == 'GET':
                return {'items': [remote], 'nextSyncToken': 'next'}
            return dict(data, id='series', etag='new')
        with patch.object(self.google, 'token', return_value='unused'), patch('server.google_calendar.http', side_effect=http):
            self.google._sync('u', {'calendar_id': 'cal', 'sync_token': 'token'}, 'owner')
        self.assertEqual([call[0] for call in calls], ['GET', 'PATCH'])
        self.assertEqual(calls[1][1]['summary'], 'Focus')

    def test_explicit_choices_apply_google_and_deleted_versions(self):
        import time
        from unittest.mock import patch
        for choice, deleted_side, expected_method in (('google', None, None), ('google', 'remote', None), ('taskflow', 'remote', 'POST'), ('taskflow', 'local', 'DELETE'), ('google', 'local', None)):
            with self.subTest(choice=choice, deleted_side=deleted_side):
                key, payload, remote = self.pending_conflict()
                with self.store.connect() as db:
                    if deleted_side == 'local':
                        payload['blocks'] = []
                        db.execute('UPDATE workspaces SET payload=? WHERE account=?', (json.dumps(payload),'u'))
                    elif deleted_side == 'remote':
                        remote = {'id': 'series', 'status': 'cancelled'}
                        db.execute('UPDATE google_maps SET conflict=? WHERE account=? AND local_id=?', (json.dumps({'event': remote}),'u',key))
                self.google.resolve('u', key, choice)
                with self.store.connect() as db:
                    db.upsert('google_jobs', ('account',), {'account': 'u', 'owner': 'owner', 'expires': time.time()+3600})
                calls = []
                def http(method, url, data=None, token=None, etag=None):
                    calls.append(method)
                    if method == 'GET':
                        return {'items': [remote], 'nextSyncToken': 'next'}
                    return dict(data or {}, id='series', etag='new')
                with patch.object(self.google, 'token', return_value='unused'), patch('server.google_calendar.http', side_effect=http):
                    self.google._sync('u', {'calendar_id': 'cal', 'sync_token': 'token'}, 'owner')
                self.assertEqual(calls, ['GET'] + ([expected_method] if expected_method else []))
                with self.store.connect() as db:
                    after = json.loads(db.execute('SELECT payload FROM workspaces WHERE account=?', ('u',)).fetchone()['payload'])
                if choice == 'google' and deleted_side != 'remote':
                    self.assertEqual(after['blocks'][0]['title'], 'Remote title')
                elif deleted_side in ('local', 'remote') and not (choice == 'taskflow' and deleted_side == 'remote'):
                    self.assertEqual(after['blocks'], [])
