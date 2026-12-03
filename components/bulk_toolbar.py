"""Selection and confirmed batch commands, independent of task filters."""
import asyncio
import flet as ft
from core.bulk_tasks import apply_bulk
from core.services import ProjectService


class BulkToolbar(ft.Column):
    def __init__(self,page,user,on_changed):
        super().__init__(spacing=10)
        self._host=page;self._user=user;self._changed=on_changed
        self.selected={};self.selecting=False;self.busy=False;self._disposed=False
        self._visible=[];self._tasks={};self._dialog=None
        self._toggle=ft.TextButton('Chọn nhiều',icon=ft.Icons.CHECKLIST,on_click=self.toggle)
        self._count=ft.Text('',color='#666666')
        self._all=ft.TextButton('Chọn danh sách',on_click=self.select_visible)
        self._clear=ft.TextButton('Bỏ chọn',on_click=self.clear)
        async def complete(e):
            await self.run('complete')
        async def move(e):
            await self.run('project',self._project.value if self._project.value!='__none__' else None)
        self._complete=ft.OutlinedButton('Hoàn thành',icon=ft.Icons.CHECK,on_click=complete)
        self._project=ft.Dropdown(label='Chuyển dự án',width=220,dense=True,value='__none__')
        self._move=ft.TextButton('Chuyển',on_click=move)
        self._trash=ft.TextButton('Thùng rác',icon=ft.Icons.DELETE_OUTLINE,on_click=self.confirm_trash)
        self._actions=ft.Row([self._complete,self._project,self._move,self._trash],wrap=True,spacing=8)
        self._message=ft.Text('',color='#666666',visible=False)
        self._failures=ft.ExpansionTile(title=ft.Text('Không xử lý được'),visible=False)
        self.controls=[ft.Row([self._toggle,self._count,self._all,self._clear],wrap=True,spacing=6),self._actions,self._message,self._failures]
        self.refresh_projects();self._sync()

    def did_mount(self):
        self._disposed=False
        self._sync()
        super().did_mount()

    def will_unmount(self):
        self._disposed=True
        if self._dialog:
            self._dialog.open=False
        super().will_unmount()

    def refresh_projects(self):
        projects=ProjectService.get_projects(self._user.id)
        self._project.options=[ft.DropdownOption('__none__','Không có dự án')]+[ft.DropdownOption(p.id,p.name) for p in projects]
        if self._project.value not in {'__none__',*(p.id for p in projects)}:
            self._project.value='__none__'

    def _sync(self):
        hidden=len(set(self.selected)-{t.id for t in self._visible})
        self._toggle.content='Xong' if self.selecting else 'Chọn nhiều'
        self._toggle.disabled=self.busy
        self._count.value=f'Đã chọn {len(self.selected)}'+(f' · {hidden} ngoài bộ lọc' if hidden else '')
        self._count.visible=self._all.visible=self._clear.visible=self._actions.visible=self.selecting
        self._all.disabled=self.busy or not self._visible
        self._clear.disabled=self.busy or not self.selected
        for control in self._actions.controls:
            control.disabled=self.busy or not self.selected

    def update_tasks(self,all_tasks,visible_tasks):
        self._tasks={t.id:t for t in all_tasks}
        self._visible=list(visible_tasks)
        self.selected={key:rev for key,rev in self.selected.items() if key in self._tasks}
        self._sync()

    def toggle(self,_):
        if self.busy:return
        self.selecting=not self.selecting
        if not self.selecting:self.selected.clear()
        self._sync();self._changed()

    def clear(self,_):
        if self.busy:return
        self.selected.clear();self._sync();self._changed()

    def select_visible(self,_):
        if self.busy:return
        for task in self._visible:
            if len(self.selected)>=500:break
            self.selected.setdefault(task.id,task.updated_at)
        self._sync();self._changed()

    def checkbox(self,task):
        def change(e):
            if self.busy:return
            if e.control.value:
                if len(self.selected)>=500 and task.id not in self.selected:
                    e.control.value=False
                    self._message.value='Chọn tối đa 500 công việc.';self._message.visible=True
                else:self.selected[task.id]=task.updated_at
            else:self.selected.pop(task.id,None)
            self._sync();self._changed()
        return ft.Checkbox(value=task.id in self.selected,disabled=self.busy,width=48,
                           tooltip='Chọn '+task.title,on_change=change)

    async def run(self,action,project_id=None):
        if self.busy or not self.selected or self._disposed:return
        snapshot=dict(self.selected)
        self.busy=True
        self._message.value='Đang xử lý…';self._message.visible=True;self._failures.visible=False
        self._sync();self._host.update()
        try:
            result=await asyncio.to_thread(apply_bulk,self._user.id,snapshot,action,project_id)
            for task_id in result['succeeded']:self.selected.pop(task_id,None)
            self._message.value=f"Đã xử lý {len(result['succeeded'])}/{len(snapshot)} công việc."
            self._message.visible=True
            self._failures.visible=bool(result['failed'])
            self._failures.title=ft.Text(f"{len(result['failed'])} công việc chưa xử lý")
            self._failures.controls=[ft.Text((self._tasks[key].title if key in self._tasks else 'Công việc')+' · '+message)
                                      for key,message in result['failed'].items()]
        except Exception as exc:
            self._message.value=str(exc) if isinstance(exc,ValueError) else 'Không xử lý được. Các việc vẫn được giữ để thử lại.'
            self._message.visible=True
        finally:
            self.busy=False
            if not self._disposed:
                self._sync();self._changed()

    def confirm_trash(self,_):
        if self.busy or not self.selected:return
        def cancel(e):
            self._dialog.open=False;self._host.update()
        async def confirm(e):
            self._dialog.open=False
            await self.run('trash')
        self._dialog=ft.AlertDialog(title=ft.Text(f'Chuyển {len(self.selected)} công việc vào Thùng rác?'),
             content=ft.Text('Có thể khôi phục từ Thùng rác.'),
             actions=[ft.TextButton('Hủy',on_click=cancel),ft.TextButton('Chuyển vào Thùng rác',on_click=confirm)])
        self._host.overlay.append(self._dialog);self._dialog.open=True;self._host.update()
