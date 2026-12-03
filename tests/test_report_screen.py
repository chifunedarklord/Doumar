"""Screen states, period access and data loading for reports."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import flet as ft
from screens.report_screen import build_report


def walk(node):
    yield node
    for child in getattr(node,'controls',[]) or []:
        yield from walk(child)
    content=getattr(node,'content',None)
    if isinstance(content,ft.Control):
        yield from walk(content)


class ReportScreenTests(unittest.TestCase):
    def test_empty_report_has_charts_and_no_fake_percentages(self):
        with patch('screens.report_screen.TaskService.get_tasks',return_value=[]),patch('screens.report_screen.ProjectService.get_projects',return_value=[]),patch('screens.report_screen.Storage.get_work_sessions',return_value=[]) as sessions:
            view=build_report(SimpleNamespace(update=Mock()),SimpleNamespace(id='u'),Mock())
        labels=[n.value for n in walk(view) if isinstance(n,ft.Text)]
        self.assertIn('Thời gian tập trung',labels)
        self.assertIn('Trạng thái công việc',labels)
        self.assertIn('—',labels)
        sessions.assert_called_once_with('u',limit=None)

    def test_load_error_has_retry(self):
        with patch('screens.report_screen.TaskService.get_tasks',side_effect=RuntimeError('private database detail')):
            view=build_report(SimpleNamespace(update=Mock()),SimpleNamespace(id='u'),Mock())
        labels=[n.value for n in walk(view) if isinstance(n,ft.Text)]
        self.assertTrue(any('Chưa tải được báo cáo' in t for t in labels))
        self.assertFalse(any('private database detail' in t for t in labels))

    def test_month_access_denied_restores_period(self):
        navigate=Mock()
        with patch('screens.report_screen.TaskService.get_tasks',return_value=[]),patch('screens.report_screen.ProjectService.get_projects',return_value=[]),patch('screens.report_screen.Storage.get_work_sessions',return_value=[]),patch('core.access.access_for',return_value=SimpleNamespace(allows=lambda f:False)):
            view=build_report(SimpleNamespace(update=Mock()),SimpleNamespace(id='u'),navigate)
            period=next(n for n in walk(view) if isinstance(n,ft.Dropdown))
            period.value='month';period.on_select(SimpleNamespace(control=period))
        self.assertEqual(period.value,'day')
        navigate.assert_called_once_with('plans')

    def test_calendar_selection_changes_requested_period_and_date(self):
        from core.reporting import summarize_report
        page=SimpleNamespace(update=Mock(),show_dialog=Mock())
        with patch('screens.report_screen.TaskService.get_tasks',return_value=[]),patch('screens.report_screen.ProjectService.get_projects',return_value=[]),patch('screens.report_screen.Storage.get_work_sessions',return_value=[]),patch('core.access.access_for',return_value=SimpleNamespace(allows=lambda f:True)),patch('screens.report_screen.summarize_report',wraps=summarize_report) as report:
            view=build_report(page,SimpleNamespace(id='u'),Mock())
            period=next(n for n in walk(view) if isinstance(n,ft.Dropdown))
            for mode in ('day','month','year'):
                period.value=mode;period.on_select(SimpleNamespace(control=period))
                self.assertEqual(report.call_args.kwargs['period'],mode)
            self.assertEqual([option.key for option in period.options],['day','month','year'])
            period.value='day';period.on_select(SimpleNamespace(control=period))
            selector=next(n for n in walk(view) if isinstance(n,ft.TextField))
            self.assertTrue(selector.visible)
            selector.on_click(None)
            picker=page.show_dialog.call_args.args[0]
            from datetime import date
            picker.value=date(2024,2,15);picker.on_change(None)
            self.assertEqual(report.call_args.kwargs['anchor'],'2024-02-15')
            period.value='year';period.on_select(SimpleNamespace(control=period))
            labels=[n.value for n in walk(view) if isinstance(n,ft.Text)]
            self.assertTrue(any('01/01/2024 — 31/12/2024' in str(t) for t in labels))
