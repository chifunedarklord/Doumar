"""State-driven Calendar connection panel; mounted polling is always cancelled."""
import asyncio
from datetime import datetime
import flet as ft
from core.cloud import CloudClient


class GooglePanel(ft.Column):
    def __init__(self, page, user):
        super().__init__(spacing=12)
        self._host_page = page
        self._client = CloudClient(user.id)
        self._busy = False
        self._operation_lock = asyncio.Lock()
        self._generation = 0
        self._actions = set()
        self._connected = None
        self._configured = False
        self._poll_task = None
        self._mounted = False
        self._launcher = ft.UrlLauncher()
        page.services.append(self._launcher)
        self.status_text = ft.Text('Đang kiểm tra kết nối Google Calendar…', size=15)
        self.account_text = ft.Text('', size=14, selectable=True, visible=False)
        self.auto_text = ft.Text('', size=13, color='#666666', visible=False)
        self.coverage_text = ft.Text('', size=13, color='#666666', visible=False)
        self.message = ft.Text('', size=13, color='#666666')
        self.conflicts = ft.Column(spacing=8)
        self.link_button = ft.OutlinedButton('Liên kết Google', visible=False,
            on_click=lambda e: self._start_action('connect'))
        self.identity_button = ft.TextButton('Hiển thị tài khoản Google', visible=False,
            on_click=lambda e: self._start_action('identify'))
        self.disconnect_button = ft.TextButton('Ngắt kết nối', visible=False, on_click=self.disconnect)
        self.sync_button = ft.TextButton('Đồng bộ ngay',icon=ft.Icons.SYNC,visible=False,on_click=lambda e:self._start_action('sync'))
        self._comparison = None
        self.retry_button = ft.TextButton('Thử lại', visible=False,
            on_click=lambda e: self._start_action('status'))
        self.controls = [
            ft.Text('Google Calendar', size=20, weight=ft.FontWeight.W_600),
            self.status_text, self.account_text, self.auto_text, self.coverage_text,
            ft.Row([self.link_button, self.identity_button, self.disconnect_button, self.sync_button, self.retry_button], wrap=True),
            self.message, self.conflicts]

    def did_mount(self):
        self._generation += 1
        self._mounted = True
        self._poll_task = self.page.run_task(self._poll)

    def will_unmount(self):
        self._mounted = False
        if self._comparison:self._comparison.open=False
        self._generation += 1
        for task in list(self._actions):
            task.cancel()
        self._actions.clear()
        if self._poll_task:
            self._poll_task.cancel()

    def _start_action(self, action, payload=None):
        task = self._host_page.run_task(self.run, action, payload)
        self._actions.add(task)
        task.add_done_callback(lambda done: self._actions.discard(done))

    async def _poll(self):
        try:
            while self._mounted:
                await self.run('status', quiet=True)
                await asyncio.sleep(5)
        except asyncio.CancelledError:
            pass

    def apply_status(self, result):
        self._connected = bool(result.get('connected'))
        self._configured = bool(result.get('configured'))
        self.link_button.visible = not self._connected
        self.disconnect_button.visible = self._connected
        self.sync_button.visible = self._connected
        email = result.get('account_email') or ''
        self.identity_button.visible = self._connected and not email
        self.account_text.visible = self._connected
        self.auto_text.visible = self._connected
        self.retry_button.visible = False
        self.coverage_text.visible = self._connected and 'scheduled_events' in result
        if self.coverage_text.visible:
            scheduled = result.get('scheduled_events', 0)
            exported = result.get('exported_events', 0)
            unscheduled = result.get('unscheduled_tasks', 0)
            self.coverage_text.value = (f'{exported}/{scheduled} lịch thực hiện đã đồng bộ. '
                if scheduled else 'Chưa có lịch thực hiện. ')
            if unscheduled:
                self.coverage_text.value += f'{unscheduled} công việc chưa xếp lịch.'
        if self._connected:
            self.status_text.value = 'Kết nối thành công'
            self.account_text.value = ('Tài khoản Google: ' + email) if email else 'Đã liên kết · Chưa có email'
            self.auto_text.value = ('Tự động đồng bộ mỗi phút.' if result.get('auto_sync') else
                'Đồng bộ đang tạm dừng.')
            if result.get('last_sync'):
                self.auto_text.value += ' Lần gần nhất: ' + datetime.fromtimestamp(result['last_sync']).strftime('%d/%m %H:%M')
            else:
                self.auto_text.value += ' Chưa đồng bộ.'
        else:
            self.status_text.value = 'Chưa kết nối Google Calendar' if self._configured else 'Google Calendar chưa được cấu hình trên máy chủ'
            self.account_text.value = ''
        self.message.value = result.get('error') or ''
        self.conflicts.controls = [ft.Row([
            ft.Text(item['title'], expand=True, max_lines=2),
            ft.TextButton('So sánh',on_click=lambda e,item=item:self.compare_conflict(item)),
        ]) for item in result.get('conflicts', [])]
        self._buttons()

    def compare_conflict(self,item):
        generation=self._generation
        def summary(event):
            if not event:
                return 'Không còn bản lịch đang hoạt động.'
            if event.get('status')=='cancelled':
                return 'Lịch đã bị xóa.'
            start,end=event.get('start',{}),event.get('end',{})
            lines=[str(event.get('summary') or 'Không có tên')]
            if start.get('date'):
                from datetime import date,timedelta
                last=date.fromisoformat(end['date'])-timedelta(days=1)
                lines.append('Cả ngày · '+date.fromisoformat(start['date']).strftime('%d/%m/%Y')+' → '+last.strftime('%d/%m/%Y'))
            else:
                def clock(value):
                    try:
                        parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
                        offset=parsed.strftime('%z')
                        return parsed.strftime('%d/%m/%Y · %H:%M')+(' (UTC'+offset[:3]+':'+offset[3:]+')' if offset else '')
                    except (ValueError,AttributeError):return str(value or 'Chưa có giờ')
                lines.append(clock(start.get('dateTime'))+' → '+clock(end.get('dateTime')))
            if event.get('recurrence'):lines.append('Có lịch lặp và ngoại lệ.')
            if event.get('description'):lines.append(str(event['description']))
            return '\n'.join(lines)
        def close(_):dialog.open=False;self._host_page.update()
        def choose(choice):
            def select(_):
                dialog.open=False
                if generation!=self._generation:
                    return
                self._start_action('resolve',{'local_id':item['local_id'],'choice':choice,'expected_version':item.get('conflict_version')})
            return select
        dialog=ft.AlertDialog(title=ft.Text('So sánh lịch'),content=ft.Container(ft.Column([
            ft.Text('TaskFlow',weight=ft.FontWeight.W_600),ft.Text(summary(item.get('local_event')),selectable=True),
            ft.Divider(),ft.Text('Google Calendar',weight=ft.FontWeight.W_600),ft.Text(summary(item.get('remote_event')),selectable=True),
        ],spacing=12,tight=True,scroll=ft.ScrollMode.AUTO),width=560),actions=[
            ft.TextButton('Đóng',on_click=close),
            ft.TextButton('Giữ TaskFlow',on_click=choose('taskflow'),disabled=bool(item.get('unsupported'))),
            ft.TextButton('Dùng Google',on_click=choose('google'),disabled=bool(item.get('unsupported'))),
        ])
        self._comparison=dialog
        self._host_page.overlay.append(dialog);dialog.open=True;self._host_page.update()

    def _buttons(self):
        self.link_button.disabled = self._busy or not self._configured
        self.identity_button.disabled = self._busy
        self.disconnect_button.disabled = self._busy
        self.retry_button.disabled = self._busy
        self.sync_button.disabled = self._busy or not self._connected

    async def run(self, action, payload=None, quiet=False):
        generation = self._generation
        if quiet and self._operation_lock.locked():
            return
        async with self._operation_lock:
            if generation != self._generation:
                return
            await self._run_locked(action, payload, quiet, generation)

    async def _run_locked(self, action, payload, quiet, generation):
        self._busy = True
        self._buttons()
        if not quiet:
            self.message.value = 'Đang xử lý…'
            self._host_page.update()
        try:
            result = await asyncio.to_thread(self._client.request,
                'GET' if action == 'status' else 'POST', '/v1/google/' + action, payload)
            if generation != self._generation:
                return
            if action in ('connect', 'identify'):
                from urllib.parse import urlsplit
                url = result['authorization_url']
                parts = urlsplit(url)
                if parts.scheme != 'https' or parts.hostname != 'accounts.google.com':
                    raise ValueError('Địa chỉ cấp quyền Google không hợp lệ.')
                await self._launcher.launch_url(url)
                self.message.value = 'Hoàn tất cấp quyền trên trình duyệt. Ứng dụng sẽ tự cập nhật kết nối.'
            elif 'connected' in result:
                self.apply_status(result)
            else:
                status = await asyncio.to_thread(self._client.request, 'GET', '/v1/google/status')
                if generation == self._generation:
                    self.apply_status(status)
                    if result.get('message'):self.message.value=result['message']
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if generation != self._generation:
                return
            self.message.value = str(exc) if isinstance(exc, ValueError) else 'Chưa kiểm tra được kết nối. Dữ liệu và liên kết hiện có được giữ.'
            self.retry_button.visible = True
        finally:
            self._busy = False
            self._buttons()
            if generation == self._generation and (self._mounted or not quiet):
                self._host_page.update()

    def disconnect(self, _):
        def confirm(_):
            dialog.open = False
            self._start_action('disconnect')
        def cancel(_):
            dialog.open = False
            self._host_page.update()
        dialog = ft.AlertDialog(title=ft.Text('Ngắt kết nối Google Calendar?'),
            content=ft.Text('Dừng tự động đồng bộ. Lịch trên Google và công việc trong Doumar được giữ nguyên.'),
            actions=[ft.TextButton('Hủy', on_click=cancel), ft.TextButton('Ngắt kết nối', on_click=confirm)])
        self._host_page.overlay.append(dialog)
        dialog.open = True
        self._host_page.update()


def build_google_panel(page, user):
    return GooglePanel(page, user)
