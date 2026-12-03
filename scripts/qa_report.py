"""Capture the real report screen using an isolated database and temporary fixtures."""
import os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
TMP=tempfile.TemporaryDirectory(prefix='doumar-report-')
os.environ['DATABASE_URL']='sqlite:///'+TMP.name+'/preview.db'
os.environ['TASKFLOW_API_URL']=''
import asyncio
from datetime import date,datetime,timedelta
from types import SimpleNamespace
from unittest.mock import patch
import flet as ft
import core.compat
from core.models import Task,Project
from screens.report_screen import build_report
OUT=ROOT/'reports'/'qa'/'report';OUT.mkdir(parents=True,exist_ok=True)
now=datetime.now();today=now.date()
tasks=[Task(id=str(i),user_id='preview',title=['Chuẩn bị tài liệu cuộc họp','Hoàn thiện giao diện báo cáo','Kiểm tra luồng thanh toán','Tổng hợp kế hoạch tuần'][i%4],
 status='done' if i<12 else 'in_progress' if i<17 else 'todo',priority=['high','medium','low'][i%3],project_id='p'+str(i%2),
 completed_at=(now-timedelta(days=i%6,hours=1)).isoformat() if i<12 else None,
 due_date=(today+timedelta(days=i-19)).isoformat()) for i in range(24)]
sessions=[dict(started_at=(now-timedelta(days=i,hours=3)).isoformat(),ended_at=(now-timedelta(days=i,hours=2)).isoformat(),duration_minutes=45+i*5,focus_quality=7) for i in range(7)]
projects=[Project(id='p0',name='Phát triển TaskFlow'),Project(id='p1',name='Kế hoạch cá nhân')]
async def main(page):
 page.title='Kiểm tra Báo cáo · Dữ liệu minh họa tạm'
 page.bgcolor='#FFFFFF';page.padding=0
 with patch('screens.report_screen.TaskService.get_tasks',return_value=tasks),patch('screens.report_screen.ProjectService.get_projects',return_value=projects),patch('screens.report_screen.Storage.get_work_sessions',return_value=sessions),patch('core.access.access_for',return_value=SimpleNamespace(allows=lambda f:True)):
  for width,height in [(1280,900),(1040,800)]:
   page.window.width=width;page.window.height=height
   view=build_report(page,SimpleNamespace(id='preview'),lambda *a,**k:None)
   shot=ft.Screenshot(ft.Container(view,padding=ft.Padding.only(left=220,right=30,top=30,bottom=30),bgcolor='#FFFFFF',expand=True),expand=True)
   page.controls.clear();page.add(shot)
   await asyncio.sleep(1)
   (OUT/f'report-{width}.png').write_bytes(await shot.capture(pixel_ratio=1.0))
   await view.scroll_to(offset=650,duration=0)
   await asyncio.sleep(.3)
   (OUT/f'report-{width}-details.png').write_bytes(await shot.capture(pixel_ratio=1.0))
   await view.scroll_to(offset=1800,duration=0)
   await asyncio.sleep(.3)
   (OUT/f'report-{width}-actions.png').write_bytes(await shot.capture(pixel_ratio=1.0))
   print('SCREEN PASS',width,flush=True)
  period=next(c for c in view.controls[0].controls if isinstance(c,ft.Dropdown))
  for mode in ('day','month','year'):
   period.value=mode;period.on_select(SimpleNamespace(control=period))
   await view.scroll_to(offset=0,duration=0);await asyncio.sleep(.4)
   (OUT/('report-'+mode+'.png')).write_bytes(await shot.capture(pixel_ratio=1.0))
   if mode=='year':
    await view.scroll_to(offset=420,duration=0);await asyncio.sleep(.3)
    (OUT/'report-year-bars.png').write_bytes(await shot.capture(pixel_ratio=1.0))
    await view.scroll_to(offset=0,duration=0)
   selector=view.controls[1]
   with patch.object(page,'show_dialog',wraps=page.show_dialog) as shown:
    if mode=='day':selector.controls[0].on_click(None)
    else:selector.controls[0].on_click(None)
    await asyncio.sleep(.3)
    picker=shown.call_args.args[0]
   if mode=='day':
    picker.value=today-timedelta(days=2);picker.on_change(None);picker.open=False;page.update()
    assert selector._value==(today-timedelta(days=2)).isoformat()
   else:
    original=picker.content
    detail=ft.Screenshot(ft.Container(original,bgcolor='#FFFFFF',padding=16))
    picker.content=detail;page.update();await asyncio.sleep(.3)
    (OUT/('picker-'+mode+'.png')).write_bytes(await detail.capture(pixel_ratio=1.0))
    picker.content=original;picker.open=False;page.update()
  print('REPORT PERIODS PASS: native day calendar, month grid, year grid and aligned annual charts',flush=True)
  tasks.clear();sessions.clear();projects.clear()
  view=build_report(page,SimpleNamespace(id='preview'),lambda *a,**k:None)
  shot=ft.Screenshot(ft.Container(view,padding=ft.Padding.only(left=220,right=30,top=30,bottom=30),bgcolor='#FFFFFF',expand=True),expand=True)
  page.controls.clear();page.add(shot);await asyncio.sleep(.4)
  (OUT/'report-empty.png').write_bytes(await shot.capture(pixel_ratio=1.0))
 await page.window.destroy()
ft.run(main)
