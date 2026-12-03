"""Report cohorts, deadlines and focus totals use actual stored timestamps."""
from datetime import datetime
import unittest
from core.models import Task, Project
from core.reporting import summarize_report

NOW = datetime(2026,12,1,18,0)


class ReportingTests(unittest.TestCase):
    def task(self, key, **kw):
        return Task(id=key,user_id='u',title=key,**kw)

    def test_empty_data_has_defined_zero_totals(self):
        r=summarize_report([],[],[],7,NOW)
        self.assertEqual(r['completed'],0)
        self.assertIsNone(r['on_time_rate'])
        self.assertEqual(len(r['daily']),7)
        self.assertEqual(r['focus_minutes'],0)

    def test_period_completion_and_deadline_accuracy_are_distinct(self):
        tasks=[self.task('late',status='done',completed_at='2026-12-01T12:00',due_date='2026-12-01',due_time='09:00'),
               self.task('ontime',status='done',completed_at='2026-11-30T08:00',due_date='2026-11-30'),
               self.task('previous',status='done',completed_at='2026-11-24T10:00'),
               self.task('overdue',due_date='2026-11-29'),
               self.task('cancel',status='cancelled',due_date='2026-11-28')]
        r=summarize_report(tasks,[],[],7,NOW)
        self.assertEqual(r['completed'],2)
        self.assertEqual(r['previous_completed'],1)
        self.assertEqual(r['due_count'],3)
        self.assertEqual(r['on_time_count'],1)
        self.assertEqual(r['on_time_rate'],33)
        self.assertEqual(r['overdue_count'],1)
        self.assertEqual(sum(d['completed'] for d in r['daily']),2)

    def test_sessions_split_at_midnight_and_ignore_running_sessions(self):
        sessions=[{'started_at':'2026-11-30T23:30','ended_at':'2026-12-01T00:30','duration_minutes':60,'focus_quality':8},
                  {'started_at':'2026-12-01T10:00','ended_at':None,'duration_minutes':99}]
        r=summarize_report([],[],sessions,1,NOW)
        self.assertEqual(r['focus_minutes'],30)
        self.assertEqual(r['session_count'],1)
        self.assertEqual(r['focus_quality'],8)

    def test_future_completions_are_not_counted_and_groups_use_snapshot(self):
        tasks=[self.task('a',priority='high',project_id='p'),self.task('b',status='done',completed_at='2026-12-02T01:00'),
               self.task('soon',due_date='2026-12-03')]
        r=summarize_report(tasks,[Project(id='p',name='Dự án A')],[],7,NOW)
        self.assertEqual(r['completed'],0)
        self.assertEqual(r['priorities']['high'],1)
        self.assertEqual(next(p for p in r['projects'] if p['id']=='p')['total'],1)
        self.assertEqual([t.id for t in r['upcoming']],['soon'])

    def test_timezone_and_period_boundary(self):
        tasks=[self.task('utc',status='done',completed_at='2026-11-30T18:30:00Z')]
        r=summarize_report(tasks,[],[],1,NOW)
        self.assertEqual(r['completed'],1)
        self.assertEqual(r['daily'][0]['completed'],1)

    def test_missing_completion_timestamp_is_not_assumed_on_time(self):
        r=summarize_report([self.task('unknown',status='done',due_date='2026-12-01')],[],[],7,NOW)
        self.assertEqual(r['on_time_count'],0)
        self.assertEqual(r['completed'],0)

    def test_session_beginning_before_period_is_clipped(self):
        sessions=[{'started_at':'2026-11-24T23:00','ended_at':'2026-11-25T01:00','duration_minutes':120,'focus_quality':9}]
        r=summarize_report([],[],sessions,7,NOW)
        self.assertEqual(r['focus_minutes'],60)
        self.assertEqual(r['daily'][0]['minutes'],60)

    def test_project_totals_exclude_cancelled_tasks(self):
        tasks=[self.task('done',status='done',project_id='p'),self.task('cancel',status='cancelled',project_id='p')]
        r=summarize_report(tasks,[Project(id='p',name='A')],[],7,NOW)
        self.assertEqual(r['projects'][0]['total'],1)
        self.assertEqual(r['projects'][0]['done'],1)

    def test_explicit_reporting_timezone_is_used_for_aware_timestamps(self):
        tasks=[self.task('utc',status='done',completed_at='2026-12-01T01:30:00Z')]
        r=summarize_report(tasks,[],[],1,datetime.fromisoformat('2026-12-01T03:00:00Z'),timezone='UTC')
        self.assertEqual(r['completed'],1)
        self.assertEqual(r['timezone'],'UTC')
        r=summarize_report(tasks,[],[],1,datetime.fromisoformat('2026-12-01T03:00:00Z'),timezone='America/New_York')
        self.assertEqual(r['start'].isoformat(),'2026-11-30')
        self.assertEqual(r['completed'],1)

class CalendarPeriodReportingTests(unittest.TestCase):
    def test_focus_session_does_not_change_period_end_or_due_totals(self):
        task=Task(id='a',user_id='u',title='a',status='done',due_date='2024-02-20',completed_at='2024-02-20T10:00:00Z')
        session=dict(started_at='2024-02-03T09:00:00Z',ended_at='2024-02-03T10:00:00Z',duration_minutes=60)
        r=summarize_report([task],[],[session],now=NOW,timezone='UTC',period='month',anchor='2024-02-01')
        self.assertEqual(r['end'].isoformat(),'2024-02-29')
        self.assertEqual(r['due_done'],1)
    def test_naive_stored_time_belongs_to_profile_timezone(self):
        task=Task(id='a',user_id='u',title='a',status='done',completed_at='2024-02-01T00:15:00',created_at='2024-02-01T00:00:00')
        r=summarize_report([task],[],[],now=NOW,timezone='America/New_York',period='day',anchor='2024-02-01')
        self.assertEqual(r['completed'],1)

    def test_selected_day_excludes_other_day_and_clips_cross_midnight_session(self):
        tasks=[Task(id='a',user_id='u',title='a',status='done',due_date='2026-11-20',completed_at='2026-11-20T10:00',created_at='2026-11-20T08:00'),Task(id='b',user_id='u',title='b',status='done',due_date='2026-11-21',completed_at='2026-11-21T10:00',created_at='2026-11-21T08:00')]
        sessions=[dict(started_at='2026-11-20T23:30',ended_at='2026-11-21T00:30',duration_minutes=60)]
        r=summarize_report(tasks,[],sessions,now=NOW,period='day',anchor='2026-11-20')
        self.assertEqual(r['completed'],1);self.assertEqual(r['total'],1)
        self.assertEqual(r['focus_minutes'],30)
        self.assertEqual(r['start'],r['end'])

    def test_leap_month_and_previous_calendar_month(self):
        tasks=[Task(id='a',user_id='u',title='a',status='done',completed_at='2024-01-01T10:00'),Task(id='b',user_id='u',title='b',status='done',completed_at='2024-02-29T10:00'),Task(id='c',user_id='u',title='c',status='done',completed_at='2024-03-01T00:00')]
        r=summarize_report(tasks,[],[],now=NOW,period='month',anchor='2024-02-12')
        self.assertEqual(r['days'],29);self.assertEqual(r['end'].isoformat(),'2024-02-29')
        self.assertEqual(r['completed'],1);self.assertEqual(r['previous_completed'],1)

    def test_year_groups_twelve_months_and_excludes_next_year(self):
        tasks=[Task(id='a',user_id='u',title='a',status='done',completed_at='2024-12-31T23:59'),Task(id='b',user_id='u',title='b',status='done',completed_at='2025-01-01T00:00')]
        r=summarize_report(tasks,[],[],now=NOW,period='year',anchor='2024-06-01')
        self.assertEqual(r['days'],366);self.assertEqual(len(r['chart']),12)
        self.assertEqual(sum(d['completed'] for d in r['chart']),1)
        self.assertEqual(r['chart'][-1]['completed'],1)
