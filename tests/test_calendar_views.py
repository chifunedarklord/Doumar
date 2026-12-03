from datetime import date
import unittest
from core.calendar_views import week_days,day_entries,free_windows,overlap_ids,recurrence_lines


class CalendarViewTests(unittest.TestCase):
    def test_week_is_monday_to_sunday(self):
        days=week_days('2026-12-02')
        self.assertEqual(days[0],date(2026,11,30));self.assertEqual(days[-1],date(2026,12,6))
    def test_overnight_event_is_visible_on_both_days(self):
        events=[dict(id='a',start_at='2026-12-01T23:30',end_at='2026-12-02T00:30',all_day=False)]
        self.assertEqual(len(day_entries(events,'2026-12-02')),1)
        self.assertEqual(day_entries(events,'2026-12-03'),[])
    def test_free_time_merges_overlap_and_ignores_outside_work_hours(self):
        events=[dict(id='a',start_at='2026-12-02T07:00',end_at='2026-12-02T09:00'),dict(id='b',start_at='2026-12-02T08:30',end_at='2026-12-02T10:00'),dict(id='c',start_at='2026-12-02T12:00',end_at='2026-12-02T13:00')]
        self.assertEqual(free_windows(events,'2026-12-02','08:00','18:00'),[('10:00','12:00'),('13:00','18:00')])
        self.assertEqual(overlap_ids(events),{'a','b'})
    def test_all_day_blocks_workday_and_end_is_exclusive(self):
        events=[dict(id='all',start_at='2026-12-01T00:00',end_at='2026-12-03T00:00',all_day=True)]
        self.assertEqual(free_windows(events,'2026-12-02','08:00','18:00'),[])
        self.assertEqual(day_entries(events,'2026-12-03'),[])
    def test_recurrence_until_uses_rfc5545_date_or_utc(self):
        self.assertIn('UNTIL=20261231',recurrence_lines('daily','2026-12-31','Asia/Ho_Chi_Minh',True)[0])
        self.assertIn('UNTIL=20261231T165959Z',recurrence_lines('daily','2026-12-31','Asia/Ho_Chi_Minh',False)[0])
