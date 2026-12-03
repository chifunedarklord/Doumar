"""Native phase-1 workflow verification; fixtures live only in a temporary DB."""
import os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
TMP=tempfile.TemporaryDirectory(prefix='doumar-workflow-')
os.environ['DATABASE_URL']='sqlite:///'+TMP.name+'/preview.db'
os.environ['TASKFLOW_API_URL']=''
import asyncio
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
from types import SimpleNamespace
import flet as ft
import core.compat
from core.models import Task,User,Project
from core.database import Storage
from core.services import ProjectService
from core.access import Access
from components.bulk_toolbar import BulkToolbar
import main as app
OUT=ROOT/'reports'/'qa'/'workflow';OUT.mkdir(parents=True,exist_ok=True)
user=User(id='workflow-preview',username='workflow-preview',email='workflow@example.invalid',password_hash='test',full_name='Tài khoản kiểm thử')
Storage.save_user(user)
Storage.save_task(Task(id='a',user_id=user.id,title='Báo cáo tháng',notes='Gửi biên bản cho đối tác',subtasks=[{'id':'step','title':'Tổng hợp doanh thu','description':'Số liệu doanh thu từ các dự án trong tháng.'}]))
Storage.save_task(Task(id='b',user_id=user.id,title='Chuẩn bị cuộc họp',priority='high'))
Storage.save_task(Task(id='c',user_id=user.id,title='Kiểm tra bản phát hành',description='Kiểm thử trên Windows và Linux.'))
with patch('core.access.require_feature'):
    ProjectService.save_project(Project(id='p',user_id=user.id,name='Ra mắt sản phẩm',description='Kế hoạch phát hành'))
access=Access('pro','verified',(datetime.now(timezone.utc)+timedelta(days=30)).isoformat())

def walk(node):
    yield node
    for child in getattr(node,'controls',[]) or []:yield from walk(child)
    content=getattr(node,'content',None)
    if isinstance(content,ft.Control):yield from walk(content)

async def main(page):
    try:
        with patch('core.services.AuthService.restore_current_user',return_value=user),patch('core.access.access_for',return_value=access),patch('core.services.AIMemoryService.recall_value',return_value=True):
            app.main(page)
            root=page.controls[0];page.controls.clear();shot=ft.Screenshot(root,expand=True);page.add(shot)
            def nodes():return list(walk(root))
            async def capture(name):
                page.update();await asyncio.sleep(.6)
                (OUT/(name+'.png')).write_bytes(await shot.capture(pixel_ratio=1.0))
            await capture('tasks')
            bulk=next(n for n in nodes() if isinstance(n,BulkToolbar))
            bulk.toggle(None);bulk.select_visible(None)
            await capture('bulk-selected')
            calendar=next(n for n in nodes() if isinstance(n,ft.TextButton) and n.content=='Lịch')
            calendar.on_click(None);await asyncio.sleep(.2)
            tasks_tab=next(n for n in nodes() if isinstance(n,ft.TextButton) and n.content=='Công việc')
            tasks_tab.on_click(None);await asyncio.sleep(.2)
            assert not bulk._disposed

            # One concurrent edit must fail while other records complete.
            changed=next(t for t in Storage.get_tasks(user.id) if t.id=='b')
            changed.title+=' · cập nhật mới';Storage.save_task(changed)
            await bulk._complete.on_click(None)
            assert set(bulk.selected)=={'b'}
            assert next(t for t in Storage.get_tasks(user.id) if t.id=='a').status=='done'
            await capture('bulk-partial-result')
            bulk.clear(None)
            fresh=next(t for t in Storage.get_tasks(user.id) if t.id=='b')
            checkbox=bulk.checkbox(fresh);checkbox.value=True;checkbox.on_change(SimpleNamespace(control=checkbox))
            bulk._project.value='p';await bulk._move.on_click(None)
            assert next(t for t in Storage.get_tasks(user.id) if t.id=='b').project_id=='p'
            fresh=next(t for t in Storage.get_tasks(user.id) if t.id=='b')
            checkbox=bulk.checkbox(fresh);checkbox.value=True;checkbox.on_change(SimpleNamespace(control=checkbox))
            bulk.confirm_trash(None)
            assert len(Storage.get_tasks(user.id))==3
            await page.overlay[-1].actions[1].on_click(None)
            assert len(Storage.get_tasks(user.id))==2
            await page.on_keyboard_event(SimpleNamespace(ctrl=True,key='F'))
            field=next(n for n in nodes() if isinstance(n,ft.TextField) and n.hint_text=='Tìm kiếm toàn bộ…')
            field.value='doanh thu';field.on_change(None)
            await asyncio.sleep(.8);await capture('search-results')
            result=next(n for n in nodes() if isinstance(n,ft.Container) and n.on_click and any(isinstance(t,ft.Text) and t.value=='Tổng hợp doanh thu' for t in walk(n)))
            result.on_click(None)
            assert any(isinstance(n,ft.Text) and n.value=='Số liệu doanh thu từ các dự án trong tháng.' for n in nodes())
            await capture('search-child-detail')
            # The global shortcut must respect the existing dirty-editor guard.
            edit=next(n for n in nodes() if isinstance(n,ft.TextButton) and n.content=='Sửa công việc')
            edit.on_click(None)
            title=next(n for n in nodes() if isinstance(n,ft.TextField) and n.label=='Tên công việc')
            title.value+=' · chưa lưu'
            await page.on_keyboard_event(SimpleNamespace(ctrl=True,key='F'))
            dialog=page.overlay[-1]
            assert dialog.title.value=='Rời trang khi chưa lưu?'
            dialog.actions[1].on_click(None)
            field=next(n for n in nodes() if isinstance(n,ft.TextField) and n.hint_text=='Tìm kiếm toàn bộ…')
            field.value='phat hanh';field.on_change(None)
            await asyncio.sleep(.8)
            page.window.width=1040;page.window.height=600
            await capture('search-1040')
            home=next(n for n in nodes() if isinstance(n,ft.Container) and n.on_click and any(isinstance(t,ft.Text) and t.value=='Trang chủ' for t in walk(n)))
            Storage.save_task(Task(id='narrow',user_id=user.id,title='Kiểm tra bố cục và thao tác trên cửa sổ nhỏ',priority='high'))
            home.on_click(None)
            bulk=next(n for n in nodes() if isinstance(n,BulkToolbar));bulk.toggle(None);bulk.select_visible(None)
            await capture('bulk-1040')
            print('WORKFLOW PASS: native bulk revisions/project/trash, search deep link, dirty guard, 1280/1040',flush=True)
    finally:
        await page.window.destroy()

if __name__=='__main__':ft.run(main)
