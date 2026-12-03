import unittest
from unittest.mock import patch
import test_editor_schedule as editor
from core.workspace import Workspace
from core.intelligence.event_bus import EventBus, Events
from server.google_calendar import desired_events

class TrashSyncTests(unittest.TestCase):
    setUp = editor.EditorScheduleTests.setUp

    def create_scheduled(self):
        editor.EditorScheduleTests.test_scheduled_task_exports_one_google_event(self)

    def test_trash_notifies_sync_and_removes_google_desired(self):
        self.create_scheduled()
        with patch.object(EventBus.get_instance(), 'publish') as publish:
            Workspace.trash_task(self.uid,self.task.id)
        publish.assert_called_with(Events.ANALYTICS_UPDATE, {'user_id':self.uid})
        self.assertEqual(desired_events(Workspace.sync_snapshot(self.uid)), {})
        self.assertTrue(Workspace.trash(self.uid))

    def test_purge_is_account_scoped_and_keeps_deletion_markers(self):
        self.create_scheduled()
        Workspace.trash_task(self.uid,self.task.id)
        with self.assertRaises(ValueError): Workspace.purge_task('other',self.task.id)
        with patch.object(EventBus.get_instance(), 'publish') as publish:
            Workspace.purge_task(self.uid,self.task.id)
        publish.assert_called_with(Events.ANALYTICS_UPDATE, {'user_id':self.uid})
        self.assertEqual(Workspace.trash(self.uid),[])
        self.assertTrue(any(m['key'].startswith('calendar_deleted:') for m in Workspace.sync_snapshot(self.uid)['memories']))
