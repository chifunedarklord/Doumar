"""Demo data must cover every day, preserve existing records, and be repeatable."""
import unittest
from collections import Counter
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from core.orm import Base,UserModel,TaskModel,WorkSessionModel
from scripts.seed_demo_year import generate,seed

class DemoYearTests(unittest.TestCase):
    def test_year_has_three_to_five_tasks_daily_and_consistent_activity(self):
        now=datetime(2026,12,2,12)
        tasks,sessions=generate('u',now)
        counts=Counter(t.due_date for t in tasks)
        self.assertEqual(len(counts),365)
        self.assertTrue(all(3<=n<=5 for n in counts.values()))
        self.assertEqual(set(t.status for t in tasks),{'todo','in_progress','done','cancelled'})
        self.assertTrue(all(datetime.fromisoformat(t.completed_at)<=now for t in tasks if t.completed_at))
        self.assertEqual(len(sessions),sum(t.status=='done' for t in tasks))
        self.assertTrue(all(t.subtasks and t.tags for t in tasks))

    def test_seed_is_idempotent_and_keeps_existing_and_other_account(self):
        engine=create_engine('sqlite://')
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add_all([UserModel(id='u',username='u',email='u@invalid',password_hash='test'),UserModel(id='other',username='other',email='other@invalid',password_hash='test')])
            db.add(TaskModel(id='existing',user_id='u',title='Nội dung thật',status='todo'))
            db.add(TaskModel(id='other-task',user_id='other',title='Tài khoản khác',status='todo'))
            db.commit()
            first=seed(db,'u',datetime(2026,12,2,12));db.commit()
            second=seed(db,'u',datetime(2026,12,2,12));db.commit()
            self.assertEqual(first['added'],1459)
            self.assertEqual(second['added'],0)
            self.assertEqual(second['sessions_added'],0)
            self.assertEqual(db.get(TaskModel,'existing').title,'Nội dung thật')
            self.assertEqual(db.query(TaskModel).filter_by(user_id='other').count(),1)
            self.assertEqual(db.query(WorkSessionModel).filter_by(user_id='u').count(),first['sessions_added'])
        engine.dispose()
