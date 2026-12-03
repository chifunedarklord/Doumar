"""Distinct calendar-day, month-grid and year-grid selectors for reports."""
from datetime import date
import flet as ft
from components.datetime_inputs import date_field

class ReportPeriodPicker(ft.Row):
    def __init__(self,page,value,on_change):
        super().__init__(spacing=10)
        self._host=page;self._value=value;self._changed=on_change;self._mode='day'
        self.set_mode('day',value)

    def set_mode(self,mode,value):
        self._mode=mode;self._value=value
        selected=date.fromisoformat(value)
        if mode=='day':
            self.controls=[date_field(self._host,'Chọn ngày',value=value,on_value_changed=self._choose,allow_clear=False,width=260)]
        else:
            label='Chọn tháng' if mode=='month' else 'Chọn năm'
            display=selected.strftime('%m/%Y') if mode=='month' else str(selected.year)
            self.controls=[ft.OutlinedButton(display,icon=ft.Icons.CALENDAR_MONTH,tooltip=label,on_click=self.open_picker)]

    def _choose(self,value):
        self._value=value;self._changed(value)

    def open_picker(self,_):
        selected=date.fromisoformat(self._value)
        cursor={'year':selected.year,'first':selected.year-selected.year%12}
        grid=ft.Column(spacing=8);heading=ft.Text(weight=ft.FontWeight.W_600,expand=True,text_align=ft.TextAlign.CENTER)
        def choose(year,month=1):
            dialog.open=False
            self._choose(date(year,month,1).isoformat())
            self._host.update()
        def draw():
            if self._mode=='month':
                heading.value=str(cursor['year'])
                values=[(f'Tháng {m}',cursor['year'],m,cursor['year']==selected.year and m==selected.month) for m in range(1,13)]
            else:
                heading.value=f"{cursor['first']} – {cursor['first']+11}"
                values=[(str(y),y,1,y==selected.year) for y in range(cursor['first'],cursor['first']+12)]
            buttons=[ft.TextButton(label,expand=True,disabled=not 1900<=year<=2100,
                style=ft.ButtonStyle(bgcolor='#111111' if active else '#F3F3F3',color='#FFFFFF' if active else '#111111'),
                on_click=lambda e,y=year,m=month:choose(y,m)) for label,year,month,active in values]
            grid.controls=[ft.Row(buttons[i:i+3],spacing=8) for i in range(0,12,3)]
            back.disabled=cursor['year']<=1900 if self._mode=='month' else cursor['first']<=1900
            forward.disabled=cursor['year']>=2100 if self._mode=='month' else cursor['first']+11>=2100
        def shift(amount):
            if self._mode=='month':cursor['year']+=amount
            else:cursor['first']+=12*amount
            draw();self._host.update()
        back=ft.IconButton(ft.Icons.CHEVRON_LEFT,tooltip='Năm trước' if self._mode=='month' else 'Nhóm năm trước',on_click=lambda e:shift(-1))
        forward=ft.IconButton(ft.Icons.CHEVRON_RIGHT,tooltip='Năm sau' if self._mode=='month' else 'Nhóm năm sau',on_click=lambda e:shift(1))
        def close(_):dialog.open=False;self._host.update()
        dialog=ft.AlertDialog(title=ft.Text('Chọn tháng' if self._mode=='month' else 'Chọn năm'),
            content=ft.Container(ft.Column([ft.Row([back,heading,forward]),grid],spacing=16,tight=True),width=360),
            actions=[ft.TextButton('Đóng',on_click=close)])
        draw();self._host.show_dialog(dialog)
