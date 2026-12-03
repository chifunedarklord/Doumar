import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
import flet as ft
from screens.calendar_screen import build_calendar,CalendarRecoveryPanel
from screens.google_calendar_screen import GooglePanel


def walk(node):
    yield node
    for c in getattr(node,'controls',[]) or []:yield from walk(c)
    content=getattr(node,'content',None)
    if isinstance(content,ft.Control):yield from walk(content)

async def immediate(fn,*args,**kwargs):return fn(*args,**kwargs)


class CalendarUITests(unittest.TestCase):
    def page(self):return SimpleNamespace(update=Mock(),overlay=[],services=[],run_task=Mock())
    def user(self):return SimpleNamespace(id='u',timezone='Asia/Ho_Chi_Minh',work_start='08:00',work_end='18:00')
    def test_add_requires_form_save_and_passes_no_overlap_override(self):
        page=self.page()
        with patch('screens.calendar_screen.CalendarService.events',return_value=[]),patch('screens.calendar_screen.CalendarService.recovery',return_value=[]),patch('screens.calendar_screen.CalendarService.save',return_value='new') as save,patch('asyncio.to_thread',side_effect=immediate):
            view=build_calendar(page,self.user(),Mock())
            add=next(c for c in walk(view) if isinstance(c,ft.OutlinedButton) and c.content=='Thêm lịch')
            add.on_click(None);save.assert_not_called()
            dialog=page.overlay[-1]
            field=next(c for c in walk(dialog.content) if isinstance(c,ft.TextField) and c.label=='Tên lịch')
            field.value='Cuộc họp'
            asyncio.run(dialog.actions[-1].on_click(None))
        self.assertEqual(save.call_args.args[1]['title'],'Cuộc họp')
        self.assertFalse(save.call_args.kwargs['allow_overlap'])
        self.assertFalse(dialog.open)

    def test_recovery_preview_does_not_restore_until_confirmation(self):
        page=self.page();item=dict(key='calendar_recovery:block:b',title='Lịch cũ',start_at='2026-12-01T09:00',end_at='2026-12-01T10:00',value={},updated_at='stamp')
        with patch('screens.calendar_screen.CalendarService.recovery',return_value=[item]),patch('screens.calendar_screen.CalendarService.restore',return_value='new') as restore,patch('asyncio.to_thread',side_effect=immediate):
            panel=CalendarRecoveryPanel(page,self.user())
            panel.preview(item);restore.assert_not_called()
            asyncio.run(page.overlay[-1].actions[-1].on_click(None))
        restore.assert_called_once_with('u',item['key'],'stamp',allow_overlap=False)

    def test_conflict_compare_sends_version_user_reviewed(self):
        page=self.page();panel=GooglePanel(page,self.user())
        panel._start_action=Mock()
        panel.compare_conflict({'local_id':'block:b','conflict_version':'version-1',
            'local_event':{'summary':'Bản máy','start':{'date':'2026-12-01'},'end':{'date':'2026-12-03'}},
            'remote_event':{'summary':'Bản Google','status':'cancelled'}})
        page.overlay[-1].actions[-1].on_click(None)
        self.assertEqual(panel._start_action.call_args.args[1].get('expected_version'),'version-1')

    def test_deleted_parent_is_reported_without_opening_broken_dialog(self):
        page=self.page();stamp='revision'
        item=dict(id='child',base_id='child',title='Lịch riêng',start_at='2026-12-02T09:00:00',end_at='2026-12-02T10:00:00',occurrence_start='2026-12-02T09:00:00',updated_at=stamp)
        with patch('screens.calendar_screen.CalendarService.events',return_value=[item]),patch('screens.calendar_screen.CalendarService.recovery',return_value=[]),patch('screens.calendar_screen.CalendarService.get',side_effect=[dict(item,series_parent='gone'),ValueError('Không tìm thấy lịch của tài khoản này.')]):
            view=build_calendar(page,self.user(),Mock())
            card=next(c for c in walk(view) if isinstance(c,ft.Container) and c.tooltip=='Xem hoặc sửa Lịch riêng')
            card.on_click(None)
        self.assertFalse(page.overlay)

    def test_comparison_cannot_resolve_after_unmount(self):
        page=self.page();panel=GooglePanel(page,self.user());panel._start_action=Mock()
        panel.compare_conflict(dict(local_id='block:b',conflict_version='old'))
        dialog=page.overlay[-1];panel.will_unmount()
        dialog.actions[-1].on_click(None)
        panel._start_action.assert_not_called()
        self.assertFalse(dialog.open)

    def test_google_recovery_preview_includes_event_time(self):
        page=self.page();item=dict(key='calendar_recovery:block:b',title='Bản Google',updated_at='stamp',value=dict(summary='Bản Google',start={'date':'2026-12-01'},end={'date':'2026-12-03'}))
        with patch('screens.calendar_screen.CalendarService.recovery',return_value=[item]):
            panel=CalendarRecoveryPanel(page,self.user());panel.preview(item)
        labels=' '.join(str(c.value) for c in walk(page.overlay[-1].content) if isinstance(c,ft.Text))
        self.assertIn('01/12/2026',labels)
        self.assertIn('02/12/2026',labels)
        self.assertIn('Cả ngày',labels)
