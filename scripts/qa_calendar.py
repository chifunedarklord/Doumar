"""Native calendar verification with temporary account/data; no external calls."""
import os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
TMP=tempfile.TemporaryDirectory(prefix='doumar-calendar-')
os.environ['DATABASE_URL']='sqlite:///'+TMP.name+'/preview.db'
os.environ['TASKFLOW_API_URL']=''
import asyncio
from datetime import datetime,timedelta
from unittest.mock import patch
import flet as ft
import core.compat  # noqa: F401 -- activate Flet compatibility adapters
from core.models import User
from core.database import Storage
from core.calendar_service import CalendarService
from core.calendar_views import week_days
from screens.calendar_screen import build_calendar
from screens.google_calendar_screen import GooglePanel
OUT=ROOT/'reports'/'qa'/'calendar';OUT.mkdir(parents=True,exist_ok=True)
user=User(id='calendar-preview',username='calendar-preview',email='preview@example.invalid',password_hash='test',full_name='Tài khoản kiểm thử')
Storage.save_user(user)
today=datetime.now().date();monday=week_days(today)[0]
def event(title,day,hour=9,**extra):
    begin=datetime.combine(day,datetime.min.time())+timedelta(hours=hour)
    return dict(title=title,start_at=begin.isoformat(),end_at=(begin+timedelta(hours=1)).isoformat(),timezone=user.timezone,**extra)
with patch('core.access.require_feature'):
    series=CalendarService.save(user.id,event('Họp nhóm sản phẩm',monday,9,recurrence=['RRULE:FREQ=DAILY;COUNT=7']))
    CalendarService.save(user.id,dict(title='Nghỉ phép',start_at=(monday+timedelta(days=3)).isoformat()+'T00:00:00',end_at=(monday+timedelta(days=5)).isoformat()+'T00:00:00',all_day=True,timezone=user.timezone),allow_overlap=True)
    CalendarService.save(user.id,event('Rà soát bản phát hành',today,14),allow_overlap=True)
    archived=CalendarService.save(user.id,event('Chuẩn bị tài liệu',today,11),allow_overlap=True)
    CalendarService.remove(user.id,archived)

def walk(node):
    yield node
    for child in getattr(node,'controls',[]) or []:yield from walk(child)
    content=getattr(node,'content',None)
    if isinstance(content,ft.Control):yield from walk(content)
def button(node,label):return next(c for c in walk(node) if isinstance(c,(ft.TextButton,ft.OutlinedButton)) and c.content==label)

async def main(page):
    page.title='Kiểm tra lịch · Dữ liệu tạm';page.bgcolor='#FFFFFF';page.padding=24
    page.window.width=1280;page.window.height=900
    try:
        with patch('core.access.require_feature'):
            view=build_calendar(page,user,lambda *a:None)
            shot=ft.Screenshot(ft.Container(view,bgcolor='#FFFFFF',padding=24,expand=True),expand=True);page.add(shot)
            async def capture(name):
                page.update();await asyncio.sleep(.5)
                (OUT/(name+'.png')).write_bytes(await shot.capture(pixel_ratio=1.0))
                dialog=next((c for c in reversed(page.overlay) if isinstance(c,ft.AlertDialog) and c.open),None)
                if dialog:
                    original=dialog.content
                    detail=ft.Screenshot(ft.Container(original,bgcolor='#FFFFFF',padding=20))
                    dialog.content=detail;page.update();await asyncio.sleep(.2)
                    (OUT/(name+'-dialog.png')).write_bytes(await detail.capture(pixel_ratio=1.0))
                    dialog.content=original;page.update()
            await capture('week-1280')
            button(view,'Ngày').on_click(None);await capture('day-1280')
            button(view,'Thêm lịch').on_click(None);dialog=page.overlay[-1]
            fields={c.label:c for c in walk(dialog.content) if isinstance(c,ft.TextField)}
            fields['Tên lịch'].value='Kiểm tra xác nhận trùng giờ'
            await dialog.actions[-1].on_click(None)
            overlap=page.overlay[-1]
            assert overlap.title.value=='Trùng giờ với lịch đã có'
            assert not any(e['title']=='Kiểm tra xác nhận trùng giờ' for e in CalendarService.events(user.id,today.isoformat(),today.isoformat()))
            await capture('overlap-confirm')
            await overlap.actions[-1].on_click(None)
            assert any(e['title']=='Kiểm tra xác nhận trùng giờ' for e in CalendarService.events(user.id,today.isoformat(),today.isoformat()))
            card=next(c for c in walk(view) if isinstance(c,ft.Container) and c.tooltip=='Xem hoặc sửa Họp nhóm sản phẩm')
            card.on_click(None);inspect=page.overlay[-1]
            selector=next(c for c in walk(inspect.content) if isinstance(c,ft.Dropdown));assert selector.value=='occurrence'
            inspect.actions[-1].on_click(None);editor=page.overlay[-1]
            title=next(c for c in walk(editor.content) if isinstance(c,ft.TextField) and c.label=='Tên lịch');title.value='Họp đổi riêng hôm nay'
            await editor.actions[-1].on_click(None)
            # Existing deliberately overlapping fixture needs explicit acceptance.
            if page.overlay[-1].title.value=='Trùng giờ với lịch đã có':await page.overlay[-1].actions[-1].on_click(None)
            occurrences=CalendarService.events(user.id,monday.isoformat(),(monday+timedelta(days=6)).isoformat())
            assert sum(e['title']=='Họp đổi riêng hôm nay' for e in occurrences)==1
            assert sum(e['title']=='Họp nhóm sản phẩm' for e in occurrences)==6
            recovery=next(c for c in walk(view) if c.__class__.__name__=='CalendarRecoveryPanel')
            record=next(r for r in CalendarService.recovery(user.id) if r['title']=='Chuẩn bị tài liệu')
            recovery.preview(record);await capture('recovery-preview')
            await page.overlay[-1].actions[-1].on_click(None)
            if page.overlay[-1].title.value=='Trùng giờ với lịch đã có':await page.overlay[-1].actions[-1].on_click(None)
            assert any(e['title']=='Chuẩn bị tài liệu' for e in CalendarService.events(user.id,today.isoformat(),today.isoformat()))
            page.window.width=1040;page.window.height=720
            button(view,'Tuần').on_click(None);await capture('week-1040')
            button(view,'Ngày').on_click(None);await capture('day-1040')
            panel=GooglePanel(page,user)
            panel.compare_conflict(dict(local_id='block:b',conflict_version='fixture',local_event=dict(summary='Họp sản phẩm',start={'dateTime':'2026-12-02T09:00:00+07:00'},end={'dateTime':'2026-12-02T10:00:00+07:00'}),remote_event=dict(summary='Họp sản phẩm · dời giờ',start={'dateTime':'2026-12-02T10:00:00+07:00'},end={'dateTime':'2026-12-02T11:00:00+07:00'})))
            await capture('conflict-compare')
            page.overlay[-1].actions[0].on_click(None)
            print('CALENDAR PASS: native week/day 1280/1040, overlap confirmation, single occurrence edit, recovery preview/restore, conflict compare',flush=True)
    finally:await page.window.destroy()

if __name__=='__main__':ft.run(main)
