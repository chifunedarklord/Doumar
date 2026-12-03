"""Bulk changes use real repositories, revisions and account ownership."""
import uuid
import unittest
from datetime import date
from unittest.mock import patch
import test_personal_planning as isolated
from core.models import User,Task,Project
from core.database import Storage
from core.services import TaskService,ProjectService
from core.workspace import Workspace
from core.bulk_tasks import apply_bulk


class BulkTests(unittest.TestCase):
    def setUp(self):
        self.uid=uuid.uuid4().hex
        Storage.save_user(User(id=self.uid,username=self.uid,email=self.uid+'@qa.invalid',password_hash='test'))
    def task(self,**kw):
        t=Task(id=uuid.uuid4().hex,user_id=self.uid,title='Công việc',**kw)
        Storage.save_task(t)
        return next(x for x in Storage.get_tasks(self.uid) if x.id==t.id)
    def test_complete_children_and_recurring_only_once(self):
        task=self.task(subtasks=[{'id':'s','title':'Bước 1'}],is_recurring=True,recur_pattern='daily',due_date=date.today().isoformat())
        result=apply_bulk(self.uid,{task.id:task.updated_at},'complete')
        self.assertEqual(result['succeeded'],[task.id])
        saved=next(t for t in Storage.get_tasks(self.uid) if t.id==task.id)
        self.assertEqual(saved.status,'done')
        self.assertEqual(saved.subtask_progress,(1,1))
        count=len(Storage.get_tasks(self.uid))
        apply_bulk(self.uid,{saved.id:saved.updated_at},'complete')
        self.assertEqual(len(Storage.get_tasks(self.uid)),count)
        self.assertEqual(count,2)
    def test_stale_revision_and_foreign_id_are_not_changed(self):
        task=self.task()
        result=apply_bulk(self.uid,{task.id:'stale','foreign':'revision'},'trash')
        self.assertEqual(result['succeeded'],[])
        self.assertEqual(set(result['failed']),{task.id,'foreign'})
        self.assertEqual(len(Storage.get_tasks(self.uid)),1)
    def test_partial_failure_reports_success_separately(self):
        good=self.task();bad=self.task()
        result=apply_bulk(self.uid,{good.id:good.updated_at,bad.id:'stale'},'complete')
        self.assertEqual(result['succeeded'],[good.id])
        self.assertIn(bad.id,result['failed'])
    def test_change_project_validates_account_project(self):
        task=self.task()
        with patch('core.access.require_feature'):
            ProjectService.save_project(Project(id='project-'+self.uid,user_id=self.uid,name='Dự án'))
            result=apply_bulk(self.uid,{task.id:task.updated_at},'project','project-'+self.uid)
        self.assertEqual(result['succeeded'],[task.id])
        self.assertEqual(Storage.get_tasks(self.uid)[0].project_id,'project-'+self.uid)
        with patch('core.access.require_feature'):
            with self.assertRaises(ValueError):
                apply_bulk(self.uid,{task.id:task.updated_at},'project','foreign-project')
    def test_trash_is_recoverable(self):
        task=self.task()
        result=apply_bulk(self.uid,{task.id:task.updated_at},'trash')
        self.assertEqual(result['succeeded'],[task.id])
        self.assertEqual(Storage.get_tasks(self.uid),[])
        Workspace.restore_task(self.uid,task.id)
        self.assertEqual(Storage.get_tasks(self.uid)[0].title,task.title)

    def test_active_focus_is_not_implicitly_stopped_or_deleted(self):
        from core.task_focus import TaskFocus
        task=self.task()
        active=TaskFocus.start(self.uid,task.id)
        result=apply_bulk(self.uid,{task.id:task.updated_at},'trash')
        self.assertIn(task.id,result['failed'])
        self.assertEqual(TaskFocus.current(self.uid)['session_id'],active['session_id'])
        self.assertEqual(len(Storage.get_tasks(self.uid)),1)

    def test_trash_checks_revision_inside_the_write_transaction(self):
        task=self.task()
        with self.assertRaises(ValueError):
            Workspace.trash_task(self.uid,task.id,expected_revision='stale')
        self.assertEqual(len(Storage.get_tasks(self.uid)),1)

    def test_other_accounts_task_cannot_be_selected(self):
        owner=self.uid
        self.uid=uuid.uuid4().hex
        Storage.save_user(User(id=self.uid,username=self.uid,email=self.uid+'@qa.invalid',password_hash='test'))
        foreign=self.task()
        result=apply_bulk(owner,{foreign.id:foreign.updated_at},'complete')
        self.assertIn(foreign.id,result['failed'])
        self.assertEqual(Storage.get_tasks(self.uid)[0].status,'todo')

    def test_focus_started_during_batch_blocks_later_task(self):
        from core.task_focus import TaskFocus
        first=self.task();later=self.task()
        original=TaskService.save_task
        def save(task,**kwargs):
            if task.id==first.id:
                TaskFocus.start(self.uid,later.id)
            return original(task,**kwargs)
        with patch.object(TaskService,'save_task',side_effect=save):
            result=apply_bulk(self.uid,{first.id:first.updated_at,later.id:later.updated_at},'complete')
        self.assertEqual(result['succeeded'],[first.id])
        self.assertIn(later.id,result['failed'])
        self.assertEqual(next(t for t in Storage.get_tasks(self.uid) if t.id==later.id).status,'todo')

    def test_focus_started_immediately_before_delete_is_protected(self):
        from core.task_focus import TaskFocus
        task=self.task()
        original=TaskService.delete_task
        def delete(task_id,**kwargs):
            TaskFocus.start(self.uid,task_id)
            return original(task_id,**kwargs)
        with patch.object(TaskService,'delete_task',side_effect=delete):
            result=apply_bulk(self.uid,{task.id:task.updated_at},'trash')
        self.assertIn(task.id,result['failed'])
        self.assertEqual(len(Storage.get_tasks(self.uid)),1)
