"""Shared read-only date/time fields backed by native Flet pickers."""
from datetime import date,datetime,time
import flet as ft


def _field(page,label,value,on_value_changed,allow_clear,icon,**kwargs):
    field=ft.TextField(label=label,value=value or '',read_only=True,
        hint_text='Bấm để chọn',**kwargs)
    def changed(value):
        field.value=value
        clear.visible=allow_clear and bool(value)
        if on_value_changed:
            on_value_changed(value)
        page.update()
    clear=ft.IconButton(icon=ft.Icons.CLOSE,tooltip='Bỏ '+label.lower(),
        visible=allow_clear and bool(value),width=44,height=44,padding=8,
        on_click=lambda _:changed(''))
    choose=ft.IconButton(icon=icon,tooltip='Chọn '+label.lower(),width=44,height=44,padding=8)
    field.suffix=ft.Row([clear,choose],spacing=0,tight=True)
    return field,choose,changed


def date_field(page,label,value='',on_value_changed=None,allow_clear=True,**kwargs):
    field,choose,changed=_field(page,label,value,on_value_changed,allow_clear,
        ft.Icons.CALENDAR_TODAY_OUTLINED,**kwargs)
    def open_picker(_):
        try:selected=date.fromisoformat(field.value) if field.value else date.today()
        except (ValueError,TypeError):selected=date.today()
        picker=ft.DatePicker(value=selected,first_date=min(date(1900,1,1),selected),
            last_date=max(date(2100,12,31),selected),locale=ft.Locale('vi','VN'),
            entry_mode=ft.DatePickerEntryMode.CALENDAR_ONLY,
            help_text='Chọn '+label.lower(),cancel_text='Hủy',confirm_text='Chọn')
        def picked(_):
            if picker.value:
                result=picker.value
                if isinstance(result,datetime):
                    # Flet's transport normalizes native local midnight to UTC.
                    # Restore the desktop calendar date before dropping the time.
                    if result.tzinfo is not None:
                        result=result.astimezone()
                    result=result.date()
                changed(result.isoformat())
        picker.on_change=picked
        page.show_dialog(picker)
    field.on_click=open_picker
    choose.on_click=open_picker
    return field


def time_field(page,label,value='',on_value_changed=None,allow_clear=True,**kwargs):
    field,choose,changed=_field(page,label,value,on_value_changed,allow_clear,
        ft.Icons.ACCESS_TIME,**kwargs)
    def open_picker(_):
        try:selected=time.fromisoformat(field.value) if field.value else time(9,0)
        except (ValueError,TypeError):selected=time(9,0)
        picker=ft.TimePicker(value=selected,locale=ft.Locale('vi','VN'),
            entry_mode=ft.TimePickerEntryMode.DIAL_ONLY,hour_format=ft.TimePickerHourFormat.H24,
            help_text='Chọn '+label.lower(),cancel_text='Hủy',confirm_text='Chọn')
        def picked(_):
            if picker.value is not None:
                changed(picker.value.strftime('%H:%M'))
        picker.on_change=picked
        page.show_dialog(picker)
    field.on_click=open_picker
    choose.on_click=open_picker
    return field
