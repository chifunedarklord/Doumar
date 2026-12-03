"""Task and focus report with explicit period and snapshot scopes."""
from datetime import datetime
from zoneinfo import ZoneInfo
import flet as ft
from components.report_charts import bars, status_ring, distribution, INK, MUTED, LINE
from core.database import Storage
from core.services import TaskService, ProjectService
from core.reporting import summarize_report
from components.desktop_style import readable
from components.report_period_picker import ReportPeriodPicker


def minutes_label(minutes):
    minutes = round(minutes)
    return f'{minutes//60} giờ {minutes%60:02d} phút' if minutes>=60 else f'{minutes} phút'


def build_report(page,user,navigate):
    content = ft.Column(spacing=24)
    state = {'days':'day','anchor':datetime.now(ZoneInfo(getattr(user,'timezone','Asia/Ho_Chi_Minh'))).date().isoformat()}

    def text(value,size=13,color=INK,**kwargs):
        return ft.Text(value,size=size,color=color,**kwargs)

    def panel(title,caption,body):
        return ft.Container(ft.Column([text(title,18,weight=ft.FontWeight.W_600),text(caption,12,MUTED),body],spacing=14),
                            padding=ft.Padding.only(top=20,bottom=20),border=ft.Border(top=ft.BorderSide(1,LINE)))

    def stat(label,value,note):
        return ft.Container(ft.Column([text(label,12,MUTED),text(str(value),27,weight=ft.FontWeight.W_600),text(note,11,MUTED)],spacing=7),
                            col={'xs':6,'md':4,'xl':2},padding=ft.Padding.only(right=12,bottom=8))

    def task_list(tasks,empty):
        if not tasks:
            return text(empty,13,MUTED)
        def task_row(task):
            due = datetime.fromisoformat(task.due_date).strftime('%d/%m/%Y') + (' · '+task.due_time if task.due_time else '')
            priority = {'high':'Cao','medium':'Vừa','low':'Thấp'}.get(task.priority,task.priority)
            return ft.Container(ft.Row([
                ft.Column([text(task.title,14,max_lines=2,overflow=ft.TextOverflow.ELLIPSIS),text(due+' · Ưu tiên '+priority,11,MUTED)],expand=True,spacing=4),
                ft.IconButton(icon=ft.Icons.ARROW_FORWARD,tooltip='Mở công việc',on_click=lambda e,t=task:navigate('task_folder',task_id=t.id)),
            ]),padding=ft.Padding.symmetric(vertical=6),border=ft.Border(bottom=ft.BorderSide(1,LINE)))
        return ft.Column([*(task_row(t) for t in tasks[:8]),
                          *([text(f'Còn {len(tasks)-8} việc khác. Xem tất cả trong Trang chủ.',12,MUTED)] if len(tasks)>8 else [])],spacing=0)

    def render(days=None,update=True):
        from core.access import access_for
        days = str(days or state['days'])
        custom=days in ('day','month','year')
        if (days in ('month','year','30')) and not access_for(user.id).allows('advanced_reports'):
            period.value = str(state['days'])
            navigate('plans')
            return
        try:
            tasks = TaskService.get_tasks(user.id)
            projects = ProjectService.get_projects(user.id)
            sessions = Storage.get_work_sessions(user.id,limit=None)
            r = summarize_report(tasks,projects,sessions,int(days) if not custom else 7,
                timezone=getattr(user,"timezone","Asia/Ho_Chi_Minh"),period=days if custom else None,anchor=state['anchor'] if custom else None)
        except Exception:
            content.controls = [text('Chưa tải được báo cáo. Hãy bấm Làm mới để thử lại.',14),
                                ft.TextButton('Thử lại',icon=ft.Icons.REFRESH,on_click=lambda e:render(days))]
            if update:
                page.update()
            return
        state['days'] = days
        period.value = str(days)
        selected_date.set_mode(days,state['anchor'])
        scoped_caption='Công việc được tạo, có hạn hoặc hoàn thành trong kỳ' if custom else 'Toàn bộ công việc hiện có, gồm cả đã hủy'
        interval='tháng' if days=='year' else 'ngày'
        delta = r['completed']-r['previous_completed']
        comparison = ('+' if delta>0 else '')+str(delta)+' việc so với kỳ trước'
        rate = round(r['due_done']/r['due_count']*100) if r['due_count'] else None
        metrics = ft.ResponsiveRow([
            stat('Hoàn thành trong kỳ',r['completed'],comparison),
            stat('Đang mở',r['active'],'Trong kỳ · trạng thái hiện tại' if custom else 'Trạng thái hiện tại'),
            stat('Đang quá hạn',r['overdue_count'],'Trong kỳ · chưa hoàn thành' if custom else 'Chưa hoàn thành / chưa hủy'),
            stat('Hoàn thành việc có hạn',f'{rate}%' if rate is not None else '—',f"{r['due_done']}/{r['due_count']} việc có hạn trong kỳ"),
            stat('Hoàn thành đúng hạn',f"{r['on_time_rate']}%" if r['on_time_rate'] is not None else '—',f"{r['on_time_count']}/{r['due_count']} việc có hạn trong kỳ"),
            stat('Thời gian tập trung',(f"{r['focus_minutes']/60:.1f} giờ" if r['focus_minutes']>=60 else minutes_label(r['focus_minutes'])),f"{r['session_count']} phiên đã kết thúc"),
        ],spacing=14,run_spacing=16)
        project_rows=[]
        for project in r['projects']:
            percent=round(project['done']/project['total']*100)
            project_rows.append(ft.Column([
                ft.Row([text(project['name'],14,expand=True),text(f"{project['done']}/{project['total']} · {percent}%",12,MUTED),
                        ft.TextButton('Mở',on_click=lambda e,p=project:navigate('tasks',project_id=p['id'] or 'all'))]),
                ft.ProgressBar(value=project['done']/project['total'],height=8,color='#27805B',bgcolor=LINE),
            ],spacing=6))
        details = ft.ExpansionTile(title=text('Số liệu theo từng ngày',14),controls=[
            ft.Row([text(f"{d['day']:%d/%m/%Y}",12,expand=True),text(f"{d['completed']} việc",12),text(minutes_label(d['minutes']),12,MUTED,width=140)],spacing=16)
            for d in r['daily']])
        content.controls=[
            ft.Row([text(f"{r['start']:%d/%m/%Y} — {r['end']:%d/%m/%Y} · {r['timezone']}",13,MUTED,expand=True),text('Cập nhật '+datetime.now(ZoneInfo(r['timezone'])).strftime('%H:%M'),11,MUTED)]),
            metrics,
            ft.ResponsiveRow([
                ft.Container(panel('Tiến độ hoàn thành','Công việc hoàn thành theo '+interval+' trong kỳ',bars(r['chart'],'completed','công việc')),col={'xs':12,'md':7}),
                ft.Container(panel('Trạng thái công việc',scoped_caption,status_ring(r['statuses'])),col={'xs':12,'md':5}),
            ],spacing=28,run_spacing=0),
            ft.ResponsiveRow([
                ft.Container(panel('Thời gian tập trung','Phút đã ghi nhận theo '+interval+' · không tính phiên đang chạy',bars(r['chart'],'minutes','phút')),col={'xs':12,'md':7}),
                ft.Container(panel('Mức ưu tiên','Công việc đang mở trong kỳ' if custom else 'Phân bố công việc đang mở ở thời điểm hiện tại',distribution([(label,r['priorities'][key]) for key,label in [('high','Ưu tiên cao'),('medium','Ưu tiên vừa'),('low','Ưu tiên thấp')]])),col={'xs':12,'md':5}),
            ],spacing=28,run_spacing=0),
            text('Điểm tập trung đã lưu: '+(f"{r['focus_quality']}/10" if r['focus_quality'] is not None else 'chưa có phiên được đánh giá.'),12,MUTED),
            panel('Tiến độ theo dự án','Công việc trong kỳ · trạng thái hiện tại' if custom else 'Tổng tiến độ hiện tại · không gồm công việc đã hủy',ft.Column(project_rows,spacing=18) if project_rows else text('Chưa có công việc để thống kê theo dự án.',13,MUTED)),
            ft.ResponsiveRow([
                ft.Container(panel(f"Cần xử lý · {r['overdue_count']} việc quá hạn",'Danh sách hiện tại, ưu tiên hạn cũ nhất',task_list(r['overdue'],'Không có công việc quá hạn.')),col={'xs':12,'md':6}),
                ft.Container(panel(f"Sắp đến hạn · {len(r['upcoming'])} việc",'Từ hiện tại đến hết 7 ngày tới',task_list(r['upcoming'],'Không có công việc sắp đến hạn.')),col={'xs':12,'md':6}),
            ],spacing=28),
            details,
            ft.ExpansionTile(title=text('Cách tính báo cáo',14),controls=[text('Hoàn thành và tập trung tính theo kỳ đã chọn. Với ngày/tháng/năm, các nhóm công việc gồm việc được tạo, có hạn hoặc hoàn thành trong kỳ; trạng thái hiển thị là hiện tại, không phải lịch sử trạng thái. Đúng hạn so thời điểm hoàn thành với hạn; việc hủy không tính vào tỷ lệ. Dấu — nghĩa là chưa có công việc có hạn trong kỳ.',12,MUTED)]),
        ]
        readable(content)
        if update:
            page.update()

    def select_date(value):state['anchor']=value;render()
    selected_date=ReportPeriodPicker(page,state['anchor'],select_date)
    period=ft.Dropdown(value='day',width=180,on_select=lambda e:render(e.control.value),options=[
        ft.DropdownOption('day','Theo ngày'),ft.DropdownOption('month','Theo tháng'),ft.DropdownOption('year','Theo năm')])
    render(update=False)
    return readable(ft.Column([
        ft.Row([ft.Text('Báo cáo',size=30,weight=ft.FontWeight.W_600,color=INK,expand=True),period,
                ft.IconButton(icon=ft.Icons.REFRESH,tooltip='Làm mới báo cáo',on_click=lambda e:render())]),
        selected_date,
        content,
    ],spacing=22,scroll=ft.ScrollMode.AUTO,expand=True))
