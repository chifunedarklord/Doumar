import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import flet as ft
from components.report_period_picker import ReportPeriodPicker

def walk(node):
    yield node
    for child in getattr(node,'controls',[]) or []:yield from walk(child)
    content=getattr(node,'content',None)
    if isinstance(content,ft.Control):yield from walk(content)

class ReportPeriodPickerTests(unittest.TestCase):
    def test_month_grid_and_year_grid_emit_canonical_anchor(self):
        page=SimpleNamespace(update=Mock(),show_dialog=Mock());changed=Mock()
        selector=ReportPeriodPicker(page,'2026-12-02',changed)
        selector.set_mode('month','2026-12-02');selector.open_picker(None)
        dialog=page.show_dialog.call_args.args[0]
        self.assertEqual(dialog.title.value,'Chọn tháng')
        months=[c for c in walk(dialog) if isinstance(c,ft.TextButton) and str(c.content).startswith('Tháng ')]
        self.assertEqual(len(months),12)
        months[1].on_click(None);changed.assert_called_with('2026-02-01')
        selector.set_mode('year','2026-02-01');selector.open_picker(None)
        dialog=page.show_dialog.call_args.args[0]
        self.assertEqual(dialog.title.value,'Chọn năm')
        years=[c for c in walk(dialog) if isinstance(c,ft.TextButton) and str(c.content).isdigit()]
        self.assertEqual(len(years),12)
        next(c for c in years if c.content=='2024').on_click(None)
        changed.assert_called_with('2024-01-01')
