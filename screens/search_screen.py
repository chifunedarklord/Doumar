"""Global account search with stale-result protection."""
import asyncio
import flet as ft
from core.workspace_search import search_workspace
from components.desktop_style import readable


def build_search(page,user,navigate):
    results=ft.Column(spacing=0)
    message=ft.Text('Tìm công việc, việc nhỏ, ghi chú hoặc dự án.',color='#666666')
    state={'epoch':0,'disposed':False,'task':None}
    class SearchView(ft.Column):
        def will_unmount(self):
            state['disposed']=True
            state['epoch']+=1
            if state['task'] is not None:
                state['task'].cancel()
            super().will_unmount()
    def open_hit(hit):
        if hit['kind']=='project':
            navigate('tasks',project_id=hit['project_id'])
        else:
            navigate('task_folder',task_id=hit['task_id'],subtask_id=hit.get('subtask_id'),subtask_title=hit['title'] if hit['kind']=='subtask' else None)
    async def run(epoch,query):
        await asyncio.sleep(.2)
        if state['disposed'] or epoch!=state['epoch']:
            return
        try:
            data=await asyncio.to_thread(search_workspace,user.id,query)
            if state['disposed'] or epoch!=state['epoch']:
                return
            message.value=('Nhập từ khóa để tìm kiếm.' if not query.strip() else
                           f"{data['total']} kết quả"+(' · Hiển thị 100 kết quả đầu' if data['total']>100 else ''))
            results.controls=[]
            for hit in data['items']:
                label,icon={'task':('Công việc',ft.Icons.CHECK_BOX_OUTLINED),'subtask':('Việc nhỏ',ft.Icons.CHECKLIST),'project':('Dự án',ft.Icons.FOLDER_SPECIAL_OUTLINED)}[hit['kind']]
                status_label={'done':'Hoàn thành','cancelled':'Đã hủy','in_progress':'Đang làm'}.get(hit.get('status'),'')
                subtitle=' · '.join(value for value in (label,status_label,hit['subtitle']) if value)
                results.controls.append(ft.Container(ft.Row([
                    ft.Icon(icon,size=21),
                    ft.Column([ft.Text(hit['title'],size=17,weight=ft.FontWeight.W_600,max_lines=2,overflow=ft.TextOverflow.ELLIPSIS),
                               ft.Text(subtitle,size=14,color='#666666',max_lines=2,overflow=ft.TextOverflow.ELLIPSIS)],expand=True,spacing=4),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT,size=20),
                ],spacing=12),padding=ft.Padding.symmetric(vertical=14,horizontal=8),
                   border=ft.Border(bottom=ft.BorderSide(1,'#E8E8E8')),on_click=lambda e,h=hit:open_hit(h),ink=True))
            if query.strip() and not data['items']:
                results.controls=[ft.Text('Không tìm thấy kết quả. Thử từ khóa khác.',color='#666666')]
            readable(results)
        except Exception as exc:
            if state['disposed'] or epoch!=state['epoch']:
                return
            message.value=str(exc) if isinstance(exc,ValueError) else 'Không tìm kiếm được. Hãy thử lại.'
            results.controls=[]
        page.update()
    def search(e):
        state['epoch']+=1
        if state['task'] is not None:
            state['task'].cancel()
        message.value='Đang tìm…' if (field.value or '').strip() else 'Nhập từ khóa để tìm kiếm.'
        page.update()
        state['task']=page.run_task(run,state['epoch'],field.value or '')
    field=ft.TextField(hint_text='Tìm kiếm toàn bộ…',prefix_icon=ft.Icons.SEARCH,autofocus=True,
                       on_change=search,on_submit=search,max_length=200,counter='')
    async def keyboard(e):
        if (e.ctrl or getattr(e,'meta',False)) and str(e.key).lower()=='f':
            await field.focus()
        elif str(e.key).lower()=='escape':
            navigate('tasks')
    page.on_keyboard_event=keyboard
    return SearchView([ft.Text('Tìm kiếm',size=30,weight=ft.FontWeight.W_600),field,message,results],
                      spacing=20,expand=True,scroll=ft.ScrollMode.AUTO,horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
