"""Calendar contracts against isolated storage."""
import test_personal_planning
import unittest
from core import calendar_rules as rules

class CalendarRulesTests(unittest.TestCase):
    def test_expands_dates_exclusions_and_multiday(self):
        block = dict(id='a', title='Trip', start_at='2026-12-01T00:00:00', end_at='2026-12-03T00:00:00')
        payload = {'memories': []}
        rules.put_metadata(payload, 'a', {'all_day':True, 'recurrence':['RRULE:FREQ=WEEKLY;COUNT=3','EXDATE;VALUE=DATE:20261208','RDATE;VALUE=DATE:20261210']})
        rows = rules.expand_blocks([block], payload['memories'], '2026-12-02', '2026-12-16')
        self.assertEqual([r['start_at'][:10] for r in rows], ['2026-12-01','2026-12-10','2026-12-15'])
        self.assertTrue(all(r['all_day'] for r in rows))
        self.assertEqual(rules.expand_blocks([block], [], '2026-12-03','2026-12-03'), [])

    def test_rejects_unbounded_query_and_high_frequency(self):
        with self.assertRaises(ValueError): rules.expand_blocks([], [], '2026-01-01','2028-01-01')
        with self.assertRaises(ValueError): rules.validate_metadata({'recurrence':['RRULE:FREQ=SECONDLY']})

    def test_google_all_day_and_timezone_roundtrip(self):
        start,end,meta = rules.event_fields({'start':{'date':'2026-12-01'},'end':{'date':'2026-12-04'}}, 'Asia/Ho_Chi_Minh')
        self.assertEqual(rules.google_fields(dict(start_at=start,end_at=end),meta,'Asia/Ho_Chi_Minh'), {'start':{'date':'2026-12-01'},'end':{'date':'2026-12-04'}})
        start,_,_ = rules.event_fields({'start':{'dateTime':'2026-12-01T03:00:00Z'},'end':{'dateTime':'2026-12-01T04:00:00Z'}},'Asia/Ho_Chi_Minh')
        self.assertEqual(start,'2026-12-01T10:00:00')

from core.calendar_service import CalendarService
from core.database import Storage
from core.models import User
from core.workspace import Workspace
from unittest.mock import patch
import uuid

class CalendarServiceTests(unittest.TestCase):
    def setUp(self):
        self.uid = str(uuid.uuid4())
        Storage.save_user(User(id=self.uid,username=self.uid,email=self.uid+'@test.invalid',password_hash='test'))
        self.event = dict(title='Study',start_at='2026-12-01T09:00:00',end_at='2026-12-01T10:00:00',recurrence=['RRULE:FREQ=DAILY;COUNT=3'])

    @patch('core.access.require_feature')
    def test_instance_edit_delete_and_recovery(self, gate):
        identifier=CalendarService.save(self.uid,self.event)
        rows=CalendarService.events(self.uid,'2026-12-01','2026-12-03')
        self.assertEqual(len(rows),3)
        edited=dict(self.event,title='Moved',start_at='2026-12-02T11:00:00',end_at='2026-12-02T12:00:00',recurrence=[])
        child=CalendarService.save(self.uid,edited,identifier,scope='occurrence',occurrence_start=rows[1]['occurrence_start'])
        self.assertNotEqual(child,identifier)
        self.assertEqual(len(Workspace.blocks(self.uid,'2026-12-02')),1)
        CalendarService.remove(self.uid,identifier,scope='occurrence',occurrence_start=rows[2]['occurrence_start'])
        self.assertEqual(CalendarService.events(self.uid,'2026-12-03','2026-12-03'),[])
        CalendarService.remove(self.uid,child)
        recovery=CalendarService.recovery(self.uid)[0]
        restored=CalendarService.restore(self.uid,recovery['key'],recovery['updated_at'])
        self.assertTrue(CalendarService.get(self.uid,restored))
        with self.assertRaises(ValueError): CalendarService.restore(self.uid,recovery['key'],recovery['updated_at'])

    def test_guards_and_atomic_overlap(self):
        event=dict(self.event,recurrence=[])
        identifier=CalendarService.save(self.uid,event)
        with self.assertRaises(ValueError): CalendarService.save(self.uid,event)
        with self.assertRaises(ValueError): CalendarService.save(self.uid,event,identifier,expected_revision='stale')
        with self.assertRaises(ValueError): CalendarService.get('other',identifier)
        CalendarService.save(self.uid,event,allow_overlap=True)
        self.assertEqual(len(Workspace.blocks(self.uid)),2)

class CalendarSafetyTests(unittest.TestCase):
    def test_all_day_until_date(self):
        payload={'memories':[]}
        rules.put_metadata(payload,'a',dict(all_day=True,recurrence=['RRULE:FREQ=DAILY;UNTIL=20261203']))
        rows=rules.expand_blocks([dict(id='a',start_at='2026-12-01T00:00:00',end_at='2026-12-02T00:00:00')],payload['memories'],'2026-12-01','2026-12-05')
        self.assertEqual(len(rows),3)

    def test_snapshot_rejects_corrupt_calendar_metadata(self):
        from core.snapshot import validate_snapshot
        uid=str(uuid.uuid4())
        Storage.save_user(User(id=uid,username=uid,email=uid+'@test.invalid',password_hash='test'))
        snapshot=Workspace.sync_snapshot(uid)
        snapshot['memories'].append(dict(memory_type='preference',key='calendar_meta:bad',value='{"recurrence":["RRULE:FREQ=SECONDLY"]}',confidence=1.0,updated_at='2026-12-01T00:00:00'))
        with self.assertRaises(ValueError): validate_snapshot(snapshot)

    @patch('core.access.require_feature')
    def test_proposal_cannot_overlap_recurring_future_instance(self, gate):
        uid=str(uuid.uuid4())
        Storage.save_user(User(id=uid,username=uid,email=uid+'@test.invalid',password_hash='test'))
        CalendarService.save(uid,dict(title='Series',start_at='2026-12-01T09:00:00',end_at='2026-12-01T10:00:00',recurrence=['RRULE:FREQ=DAILY;COUNT=3']))
        with self.assertRaises(ValueError): Workspace.save_blocks(uid,[dict(title='Clash',start_at='2026-12-02T09:30:00',end_at='2026-12-02T10:30:00')])

class CalendarZoneTests(unittest.TestCase):
    def test_series_keeps_original_wall_clock_across_dst(self):
        event={'start':{'dateTime':'2026-10-31T09:00:00-04:00','timeZone':'America/New_York'},'end':{'dateTime':'2026-10-31T10:00:00-04:00','timeZone':'America/New_York'},'recurrence':['RRULE:FREQ=DAILY;COUNT=3']}
        start,end,meta=rules.event_fields(event,'Asia/Ho_Chi_Minh')
        payload={'memories':[]}
        rules.put_metadata(payload,'zone',meta)
        block=dict(id='zone',start_at=start,end_at=end)
        rows=rules.expand_blocks([block],payload['memories'],'2026-10-31','2026-11-03')
        self.assertEqual([r['start_at'][11:16] for r in rows],['20:00','21:00','21:00'])
        self.assertEqual(rules.google_fields(block,meta,'Asia/Ho_Chi_Minh')['start']['dateTime'],'2026-10-31T09:00:00-04:00')

class CalendarRdateTests(unittest.TestCase):
    def test_rdate_adds_to_dtstart_without_rrule(self):
        payload={'memories':[]}
        rules.put_metadata(payload,'a',{'recurrence':['RDATE:20261203T090000']})
        rows=rules.expand_blocks([dict(id='a',start_at='2026-12-01T09:00:00',end_at='2026-12-01T10:00:00')],payload['memories'],'2026-12-01','2026-12-04')
        self.assertEqual([r['start_at'][:10] for r in rows],['2026-12-01','2026-12-03'])

class CalendarExceptionPreservationTests(unittest.TestCase):
    setUp = CalendarServiceTests.setUp
    @patch('core.access.require_feature')
    def test_editing_rule_preserves_instance_exclusions(self, gate):
        identifier=CalendarService.save(self.uid,self.event)
        CalendarService.remove(self.uid,identifier,scope='occurrence',occurrence_start='2026-12-02T09:00:00')
        with self.assertRaises(ValueError):
            CalendarService.save(self.uid,dict(self.event,recurrence=['RRULE:FREQ=DAILY;COUNT=4']),identifier)
        self.assertEqual(CalendarService.events(self.uid,'2026-12-02','2026-12-02'),[])

class CalendarAccountAndLinkTests(unittest.TestCase):
    setUp = CalendarServiceTests.setUp

    @patch('core.access.require_feature')
    def test_edit_override_preserves_parent_link(self, gate):
        parent=CalendarService.save(self.uid,self.event)
        child=CalendarService.save(self.uid,dict(self.event,recurrence=[],start_at='2026-12-02T11:00:00',end_at='2026-12-02T12:00:00'),parent,scope='occurrence',occurrence_start='2026-12-02T09:00:00')
        current=CalendarService.get(self.uid,child)
        CalendarService.save(self.uid,dict(title='Renamed',start_at=current['start_at'],end_at=current['end_at'],all_day=False,recurrence=[],timezone=current['timezone']),child)
        changed=CalendarService.get(self.uid,child)
        self.assertEqual(changed['series_parent'],parent)
        self.assertEqual(changed['original_start'],'2026-12-02T09:00:00')

    def test_save_requires_existing_account(self):
        unknown=str(uuid.uuid4())
        with self.assertRaises(ValueError):
            CalendarService.save(unknown,dict(self.event,recurrence=[]))
        self.assertEqual(Workspace.blocks(unknown),[])

class CalendarStructuralEditTests(unittest.TestCase):
    setUp = CalendarServiceTests.setUp

    @patch('core.access.require_feature')
    def test_time_shift_cannot_recreate_excluded_instance(self, gate):
        parent=CalendarService.save(self.uid,self.event)
        CalendarService.remove(self.uid,parent,scope='occurrence',occurrence_start='2026-12-02T09:00:00')
        with self.assertRaises(ValueError):
            CalendarService.save(self.uid,dict(self.event,start_at='2026-12-01T11:00:00',end_at='2026-12-01T12:00:00'),parent)
        CalendarService.save(self.uid,dict(self.event,title='Renamed'),parent)
        self.assertEqual(CalendarService.events(self.uid,'2026-12-02','2026-12-02'),[])

class CalendarProposalProvenanceTests(unittest.TestCase):
    setUp = CalendarServiceTests.setUp

    def test_user_edit_converts_proposal_to_manual(self):
        from core.orm import SessionLocal, ScheduleBlockModel
        identifier=str(uuid.uuid4())
        with SessionLocal.begin() as db:
            db.add(ScheduleBlockModel(id=identifier,user_id=self.uid,title='Suggested',start_at=self.event['start_at'],end_at=self.event['end_at'],source='proposal'))
        CalendarService.save(self.uid,dict(self.event,title='User edited',recurrence=[]),identifier)
        self.assertEqual(CalendarService.get(self.uid,identifier)['source'],'manual')

class CalendarRestoreLinkTests(unittest.TestCase):
    setUp = CalendarServiceTests.setUp

    @patch('core.access.require_feature')
    def test_restored_override_is_explicit_standalone(self, gate):
        parent=CalendarService.save(self.uid,self.event)
        child=CalendarService.save(self.uid,dict(self.event,recurrence=[],start_at='2026-12-02T11:00:00',end_at='2026-12-02T12:00:00'),parent,scope='occurrence',occurrence_start='2026-12-02T09:00:00')
        CalendarService.remove(self.uid,parent)
        recovery=next(r for r in CalendarService.recovery(self.uid) if r['value']['id']==child)
        restored=CalendarService.restore(self.uid,recovery['key'],recovery['updated_at'])
        value=CalendarService.get(self.uid,restored)
        self.assertNotIn('series_parent',value)
        self.assertNotIn('original_start',value)
        self.assertEqual(value['title'],self.event['title'])

    def test_touching_slot_with_legacy_minute_precision_does_not_conflict(self):
        from core.orm import SessionLocal, ScheduleBlockModel
        with SessionLocal.begin() as db:
            db.add(ScheduleBlockModel(id=str(uuid.uuid4()),user_id=self.uid,title='Legacy',start_at='2026-12-01T10:00',end_at='2026-12-01T11:00',source='manual'))
        identifier=CalendarService.save(self.uid,dict(self.event,recurrence=[]))
        self.assertTrue(identifier)

class CalendarDeletedOccurrenceRecoveryTests(unittest.TestCase):
    setUp = CalendarServiceTests.setUp

    @patch('core.access.require_feature')
    def test_deleted_occurrence_restores_once_as_independent_event(self, gate):
        parent=CalendarService.save(self.uid,self.event)
        original='2026-12-02T09:00:00'
        CalendarService.remove(self.uid,parent,scope='occurrence',occurrence_start=original)
        recovery=CalendarService.recovery(self.uid)
        self.assertEqual(len(recovery),1)
        self.assertEqual(CalendarService.events(self.uid,'2026-12-02','2026-12-02'),[])
        restored=CalendarService.restore(self.uid,recovery[0]['key'],recovery[0]['updated_at'])
        self.assertNotEqual(restored,parent)
        rows=CalendarService.events(self.uid,'2026-12-01','2026-12-03')
        self.assertEqual(len(rows),3)
        recovered=next(row for row in rows if row['base_id']==restored)
        self.assertEqual((recovered['title'],recovered['start_at'],recovered['end_at']),(self.event['title'],original,'2026-12-02T10:00:00'))
        self.assertEqual(recovered['recurrence'],[])
        self.assertNotIn('series_parent',CalendarService.get(self.uid,restored))
        with self.assertRaises(ValueError): CalendarService.restore(self.uid,recovery[0]['key'],recovery[0]['updated_at'])
