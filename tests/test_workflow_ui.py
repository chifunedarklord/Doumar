import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch,AsyncMock
import flet as ft
from core.models import Task
from components.bulk_toolbar import BulkToolbar
from components.navigation_keys import search_shortcut
from screens.search_screen import build_search


async def immediate(fn,*args,**kwargs):
    return fn(*args,**kwargs)


class BulkUITests(unittest.TestCase):
    def toolbar(self):
        page=SimpleNamespace(update=Mock(),overlay=[])
        with patch('components.bulk_toolbar.ProjectService.get_projects',return_value=[]):
            toolbar=BulkToolbar(page,SimpleNamespace(id='u'),Mock())
        task=Task(id='a',user_id='u',title='A');toolbar.update_tasks([task],[task])
        toolbar.selecting=True;toolbar.select_visible(None)
        return page,toolbar,task

    def test_selection_keeps_revision_across_filter_and_reports_partial_failure(self):
        page,toolbar,task=self.toolbar()
        toolbar.selected['b']='old'
        other=Task(id='b',user_id='u',title='B')
        toolbar.update_tasks([task,other],[])
        self.assertEqual(set(toolbar.selected),{'a','b'})
        result={'succeeded':['a'],'failed':{'b':'Đã thay đổi'}}
        with patch('components.bulk_toolbar.apply_bulk',return_value=result),patch('asyncio.to_thread',side_effect=immediate):
            asyncio.run(toolbar._complete.on_click(None))
        self.assertEqual(toolbar.selected,{'b':'old'})
        self.assertTrue(toolbar._failures.visible)
        self.assertFalse(toolbar.busy)

    def test_trash_waits_for_confirmation_and_cancel_keeps_selection(self):
        page,toolbar,task=self.toolbar()
        with patch('components.bulk_toolbar.apply_bulk') as command:
            toolbar.confirm_trash(None)
            command.assert_not_called()
            page.overlay[-1].actions[0].on_click(None)
        self.assertEqual(toolbar.selected,{task.id:task.updated_at})
        self.assertFalse(page.overlay[-1].open)

    def test_busy_blocks_second_action(self):
        page,toolbar,task=self.toolbar();toolbar.busy=True
        with patch('components.bulk_toolbar.apply_bulk') as command:
            asyncio.run(toolbar.run('complete'))
        command.assert_not_called()

    def test_remount_restores_bulk_actions(self):
        page,toolbar,task=self.toolbar()
        toolbar.will_unmount()
        toolbar.did_mount()
        with patch('components.bulk_toolbar.apply_bulk',return_value={'succeeded':['a'],'failed':{}}) as command,patch('asyncio.to_thread',side_effect=immediate):
            asyncio.run(toolbar.run('complete'))
        command.assert_called_once()

    def test_inflight_result_is_retained_while_task_tab_is_unmounted(self):
        page,toolbar,task=self.toolbar()
        async def scenario():
            started=asyncio.Event();finish=asyncio.Event()
            async def work(*args,**kwargs):
                started.set();await finish.wait()
                return {'succeeded':['a'],'failed':{}}
            with patch('asyncio.to_thread',side_effect=work):
                running=asyncio.create_task(toolbar.run('complete'))
                await started.wait()
                toolbar.will_unmount();finish.set();await running
            self.assertEqual(toolbar.selected,{})
            self.assertFalse(toolbar.busy)
            toolbar.did_mount()
            self.assertFalse(toolbar._disposed)
        asyncio.run(scenario())


class SearchUITests(unittest.TestCase):
    def test_only_latest_query_updates_screen_and_opens_correct_child(self):
        page=SimpleNamespace(update=Mock(),run_task=Mock(),on_keyboard_event=None)
        navigate=Mock()
        view=build_search(page,SimpleNamespace(id='u'),navigate)
        field=view.controls[1]
        field.value='old';field.on_change(None);old=page.run_task.call_args.args
        field.value='new';field.on_change(None);new=page.run_task.call_args.args
        hit={'kind':'subtask','task_id':'parent','subtask_id':'child','title':'New','subtitle':'Parent'}
        with patch('screens.search_screen.search_workspace',return_value={'items':[hit],'total':1}) as search,patch('asyncio.to_thread',side_effect=immediate),patch('asyncio.sleep',new=AsyncMock()):
            asyncio.run(old[0](*old[1:]))
            search.assert_not_called()
            asyncio.run(new[0](*new[1:]))
        view.controls[3].controls[0].on_click(None)
        self.assertEqual(navigate.call_args.kwargs['subtask_id'],'child')
        self.assertEqual(navigate.call_args.kwargs['task_id'],'parent')

    def test_search_shortcut_preserves_screen_keys(self):
        navigate=Mock();previous=AsyncMock()
        handler=search_shortcut(navigate,previous)
        asyncio.run(handler(SimpleNamespace(ctrl=True,key='F')))
        navigate.assert_called_once_with('search')
        previous.assert_not_called()
        event=SimpleNamespace(ctrl=True,key='N')
        asyncio.run(handler(event));previous.assert_awaited_once_with(event)

    def test_unmounted_search_does_not_fetch_or_update_results(self):
        page=SimpleNamespace(update=Mock(),run_task=Mock(),on_keyboard_event=None)
        view=build_search(page,SimpleNamespace(id='u'),Mock())
        field=view.controls[1];field.value='query';field.on_change(None)
        task=page.run_task.call_args.args
        view.will_unmount()
        with patch('screens.search_screen.search_workspace') as search,patch('asyncio.sleep',new=AsyncMock()):
            asyncio.run(task[0](*task[1:]))
        search.assert_not_called()
