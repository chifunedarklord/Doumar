"""Native pickers update canonical values without typing date/time formats."""
from datetime import datetime,time
from types import SimpleNamespace
import unittest
import flet as ft

class PickerTests(unittest.TestCase):
    def setUp(self):
        self.dialogs=[]
        self.page=SimpleNamespace(show_dialog=self.dialogs.append,update=lambda:None)
    def test_date_selection_updates_value_and_notifies(self):
        from components.datetime_inputs import date_field
        changed=[]
        field=date_field(self.page,'Hạn hoàn thành',value='',on_value_changed=changed.append)
        self.assertTrue(field.read_only)
        field.on_click(None)
        picker=self.dialogs[-1]
        self.assertIsInstance(picker,ft.DatePicker)
        picker.value=datetime(2027,2,28)
        picker.on_change(SimpleNamespace(control=picker))
        self.assertEqual(field.value,'2027-02-28')
        self.assertEqual(changed,['2027-02-28'])
    def test_cancel_preserves_value(self):
        from components.datetime_inputs import date_field
        field=date_field(self.page,'Hạn riêng',value='2027-01-02')
        field.on_click(None)
        self.dialogs[-1].open=False
        self.assertEqual(field.value,'2027-01-02')
    def test_time_selection_and_clear(self):
        from components.datetime_inputs import time_field
        changed=[]
        field=time_field(self.page,'Giờ hạn',value='09:00',on_value_changed=changed.append)
        self.assertTrue(field.read_only)
        field.on_click(None)
        picker=self.dialogs[-1]
        self.assertIsInstance(picker,ft.TimePicker)
        self.assertEqual(picker.hour_format,ft.TimePickerHourFormat.H24)
        picker.value=time(18,5)
        picker.on_change(SimpleNamespace(control=picker))
        self.assertEqual(field.value,'18:05')
        field.suffix.controls[0].on_click(None)
        self.assertEqual(field.value,'')
        self.assertEqual(changed,['18:05',''])
    def test_required_day_has_no_clear_action(self):
        from components.datetime_inputs import date_field
        field=date_field(self.page,'Ngày',value='2027-01-02',allow_clear=False)
        self.assertFalse(field.suffix.controls[0].visible)

    def test_native_transport_preserves_selected_calendar_day(self):
        import msgpack
        from flet.messaging.protocol import configure_encode_object_for_msgpack,decode_ext_from_msgpack
        from components.datetime_inputs import date_field
        encode=configure_encode_object_for_msgpack(ft.Control)
        for year,month,day in [(2026,11,30),(2026,12,1),(2027,1,1),(2028,3,1)]:
            with self.subTest(selected=(year,month,day)):
                field=date_field(self.page,'Ngày')
                field.on_click(None)
                picker=self.dialogs[-1]
                # Flutter selects local midnight; Flet normalizes it to UTC on the wire.
                selected=datetime(year,month,day).astimezone()
                incoming=msgpack.unpackb(msgpack.packb(selected,default=encode),ext_hook=decode_ext_from_msgpack)
                picker.value=incoming
                picker.on_change(SimpleNamespace(control=picker))
                self.assertEqual(field.value,selected.date().isoformat())
