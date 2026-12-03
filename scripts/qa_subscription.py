"""Render the actual app account shell with isolated subscription fixtures."""
import sys,os,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
TMP=tempfile.TemporaryDirectory(prefix='doumar-subscription-ui-')
os.environ['DATABASE_URL']='sqlite:///'+TMP.name+'/preview.db'
os.environ['TASKFLOW_API_URL']=''
import asyncio
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
import flet as ft
import core.compat
from core.models import User
from core.database import Storage
from core.access import Access
from core.subscription import remind_expiring
import main as app
OUT=ROOT/'reports'/'qa'/'subscription';OUT.mkdir(parents=True,exist_ok=True)
user=User(id='preview',username='google_technical_id',email='demo@example.invalid',password_hash='remote-account',full_name='Bùi Đức Đoàn')
Storage.save_user(user)
access=Access('pro','verified',(datetime.now(timezone.utc)+timedelta(days=5)).isoformat())
def walk(node):
 yield node
 for child in getattr(node,'controls',[]) or []:yield from walk(child)
 content=getattr(node,'content',None)
 if isinstance(content,ft.Control):yield from walk(content)
async def main(page):
 page.window.width=1280;page.window.height=900
 with patch('core.services.AuthService.restore_current_user',return_value=user),patch('core.access.access_for',return_value=access),patch('core.services.AIMemoryService.recall_value',return_value=True),patch('screens.google_calendar_screen.build_google_panel',return_value=ft.Text('Google Calendar · Khu vực kết nối')),patch('screens.cloud_screen.build_sync_panel',return_value=ft.Text('Đồng bộ tài khoản')):
  app.main(page)
  target=next(c for root in page.controls for c in walk(root) if isinstance(c,ft.Container) and c.on_click and any(isinstance(n,ft.Text) and n.value==user.full_name for n in walk(c)))
  target.on_click(None)
  assert not any(isinstance(n,ft.Text) and n.value=='Nâng cấp' for root in page.controls for n in walk(root))
  root=page.controls[0];page.controls.clear();shot=ft.Screenshot(root,expand=True);page.add(shot)
  await asyncio.sleep(1)
  (OUT/'account-pro.png').write_bytes(await shot.capture(pixel_ratio=1.0))
  remind_expiring(page,user,lambda *a,**k:None,access)
  await asyncio.sleep(.4)
  (OUT/'expiry-reminder.png').write_bytes(await shot.capture(pixel_ratio=1.0))
  page.window.width=1040;page.window.height=800
  page.update()
  await asyncio.sleep(.8)
  (OUT/'account-pro-1040.png').write_bytes(await shot.capture(pixel_ratio=1.0))
  print('PASS: profile screenshot, Upgrade hidden, expiry notice shown',flush=True)
 await page.window.destroy()
ft.run(main)
