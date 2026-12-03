"""Task toolbar switches only its content region."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import flet as ft
from screens.desktop_screen import build_tasks


class TaskViewTests(unittest.TestCase):
    def test_toolbar_switches_locally_and_preserves_header(self):
        page = SimpleNamespace(update=lambda: None, on_keyboard_event=None)
        routes = []
        with patch('screens.desktop_screen.TaskService.get_tasks', return_value=[]), \
             patch('screens.desktop_screen.ProjectService.get_projects', return_value=[]), \
             patch('screens.task_folder_screen.build_focus_panel', return_value=ft.Column()), \
             patch('screens.workspace_screen.build_schedule', return_value=ft.Text('calendar body')), \
             patch('screens.workspace_screen.build_projects', return_value=ft.Text('projects body')), \
             patch('screens.workspace_screen.build_trash', return_value=ft.Text('trash body')), \
             patch('core.access.access_for', return_value=SimpleNamespace(allows=lambda feature: True)):
            view = build_tasks(page, SimpleNamespace(id='test'), lambda route, **kw: routes.append(route))
            task_body = view.controls[-1].content
            header = tuple(view.controls[:-1])
            toolbar = next(c for c in view.controls if isinstance(c, ft.Row))
            tabs = toolbar.controls[:4]
            self.assertEqual(tabs[0].content, 'Công việc')
            self.assertEqual(task_body.controls[0].controls[0].content, 'Thêm công việc')
            for label, body in [('Lịch', 'calendar body'), ('Dự án', 'projects body'), ('Thùng rác', 'trash body')]:
                button = next(c for c in toolbar.controls if getattr(c, 'content', None) == label)
                button.on_click(None)
                self.assertEqual(button.style.bgcolor, '#111111')
                self.assertEqual(button.style.color, '#FFFFFF')
                self.assertEqual(sum(tab.style.bgcolor == '#111111' for tab in tabs), 1)
                self.assertEqual(routes, [], 'Toolbar must not navigate away from Công việc')
                self.assertEqual(tuple(view.controls[:-1]), header)
                self.assertEqual(view.controls[-1].content.controls[-1].value, body)
                tabs[0].on_click(None)
                self.assertIs(view.controls[-1].content, task_body)
                self.assertEqual(tuple(view.controls[:-1]), header)
