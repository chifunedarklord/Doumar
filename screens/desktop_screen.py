"""Quiet desktop workspace backed by the existing task services."""
from datetime import date, datetime
from dataclasses import replace
import uuid

import flet as ft
from components.datetime_inputs import date_field, time_field
from core.models import Task
from core.services import TaskService, ProjectService


def palette(page):
    return {
        "bg": "#FFFFFF",
        "side": "#FAFAFA",
        "text": "#111111",
        "muted": "#666666",
        "line": "#E8E8E8",
        "selected": "#EEEEEE",
    }


def build_tasks(page, user, navigate, register_refresh=None, project_id=None):
    c = palette(page)
    rows = ft.Column(spacing=0)
    state = {"filter": "active", "query": "", "priority": "all", "sort": "due", "project": project_id or "all"}
    count = ft.Text(color=c["muted"], size=13)
    error = ft.Text(color=c["text"], size=13, visible=False)
    focus_area = ft.Column(spacing=0)

    def remove(task):
        def confirm(_):
            try:
                TaskService.delete_task(task.id, user_id=user.id)
                dialog.open = False
                refresh()
                def undo(_):
                    try:
                        from core.workspace import Workspace
                        Workspace.restore_task(user.id, task.id)
                        refresh()
                        notice.open = False
                    except Exception:
                        error.value, error.visible = 'Không hoàn tác được. Hãy mở Thùng rác để khôi phục.', True
                    page.update()
                notice = ft.SnackBar(content=ft.Text('Đã chuyển vào Thùng rác'), action='Hoàn tác', on_action=undo, duration=8000)
                page.overlay.append(notice)
                notice.open = True
                page.update()
            except Exception:
                dialog.content = ft.Text("Không thể xóa. Vui lòng thử lại.")
                page.update()

        def cancel(_):
            dialog.open = False
            page.update()

        dialog = ft.AlertDialog(
            title=ft.Text("Xóa công việc?"),
            content=ft.Text(task.title + "\n\nCông việc sẽ chuyển vào Thùng rác và có thể khôi phục."),
            actions=[ft.TextButton("Hủy", on_click=cancel),
                     ft.TextButton("Xóa", on_click=confirm)],
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    def refresh(update=True):
        tasks = TaskService.get_tasks(user.id)
        all_tasks = list(tasks)
        from screens.task_folder_screen import build_focus_panel
        focus_area.controls = [build_focus_panel(page, user, navigate, refresh, compact=True)]
        q = state["query"].casefold()
        today = date.today().isoformat()
        tasks = [task for task in tasks if q in (task.title + " " + (task.description or "") + " " + " ".join(task.tags) + " " + " ".join(child.get('title','') for child in task.subtasks)).casefold()]
        selected = state["filter"]
        if selected == "active":
            tasks = [task for task in tasks if task.status not in ("done", "cancelled")]
        elif selected == "today":
            from core.workspace import Workspace
            scheduled = {item['task_id'] for item in Workspace.blocks(user.id, today)}
            tasks = [task for task in tasks if task.status not in ('done', 'cancelled') and
                     (task.id in scheduled or (task.due_date and task.due_date <= today))]
        elif selected == "done":
            tasks = [task for task in tasks if task.status == "done"]
        elif selected == "overdue":
            tasks = [task for task in tasks if task.is_overdue]
        if state["priority"] != "all":
            tasks = [task for task in tasks if task.priority == state["priority"]]
        if state["project"] != "all":
            tasks = [task for task in tasks if task.project_id == state["project"]]
        priorities = {"high": 0, "medium": 1, "low": 2}
        key = (lambda task: (task.status == "done", priorities.get(task.priority, 1), task.due_date or "9999")) if state["sort"] == "priority" else (lambda task: (task.status == "done", task.due_date or "9999", task.due_time or '23:59', priorities.get(task.priority, 1), task.title.casefold()))
        tasks.sort(key=key)
        count.value = f"{len(tasks)} công việc"
        bulk.update_tasks(all_tasks,tasks)
        rows.controls.clear()
        for task in tasks:
            label = {"high": "Cao", "medium": "Vừa", "low": "Thấp"}.get(task.priority, task.priority)
            rows.controls.append(ft.Container(
                padding=ft.Padding.symmetric(vertical=3),
                border=ft.Border(bottom=ft.BorderSide(1, c["line"])),
                content=ft.Row([
                    (bulk.checkbox(task) if bulk.selecting else ft.IconButton(icon=ft.Icons.CHECK_BOX_OUTLINED, tooltip="Mở công việc", on_click=lambda e, task=task: navigate('task_folder', task_id=task.id))),
                    ft.Container(expand=True, on_click=lambda e, task=task: navigate("task_folder", task_id=task.id),
                                 content=ft.Text(task.title + (f" · {task.subtask_progress[0]}/{task.subtask_progress[1]}" if task.subtasks else ""), color=c["muted"] if task.status == "done" else c["text"],
                                                 style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH if task.status == "done" else None),
                                                 size=14, max_lines=2, tooltip=task.title, overflow=ft.TextOverflow.ELLIPSIS)),
                    ft.Text(("Quá hạn · " + date.fromisoformat(task.due_date).strftime("%d/%m" if date.fromisoformat(task.due_date).year == date.today().year else "%d/%m/%Y") if task.is_overdue else task.due_date_display) if task.due_date or task.status == "done" else "—", width=108, size=12,
                            weight=ft.FontWeight.W_600 if task.is_overdue else ft.FontWeight.W_400,
                            color=c["text"] if task.is_overdue else c["muted"]),
                    ft.Text(label, width=70, size=12, color=c["muted"]),
                    ft.PopupMenuButton(tooltip="Thao tác công việc", items=[
                        ft.PopupMenuItem(content=ft.Text("Sửa"), on_click=lambda e, task=task: navigate("task_edit", task=task)),
                        ft.PopupMenuItem(content=ft.Text("Xóa"), on_click=lambda e, task=task: remove(task)),
                        ft.PopupMenuItem(content=ft.Text("Nhân bản"), on_click=lambda e, task=task: duplicate(task)),
                    ]),
                ], spacing=8),
            ))
        if not tasks:
            rows.controls.append(ft.Container(padding=ft.Padding.symmetric(vertical=48, horizontal=16), content=ft.Column([
                ft.Text("Không có công việc phù hợp" if q else "Một khoảng trống cho việc tiếp theo", size=18, color=c["text"]),
                ft.Text("Thử bộ lọc khác hoặc thêm công việc mới.", color=c["muted"]),
                ft.TextButton("Thêm công việc", on_click=lambda e: navigate("task_edit")),
            ], spacing=12)))
        if update:
            page.update()

    def search(e):
        state["query"] = e.control.value
        refresh()

    def duplicate(task):
        now = datetime.now().isoformat()
        from copy import deepcopy
        children = deepcopy(task.subtasks)
        for child in children:
            child['status'] = 'todo'
            child['done'] = False
            child['id'] = str(uuid.uuid4())
            child.pop('start_at', None)
            child.pop('end_at', None)
        navigate("task_edit", task=replace(task, id=str(uuid.uuid4()), title=task.title + " (bản sao)", subtasks=children,
                  status="todo", completed_at=None, created_at=now, updated_at=now))

    def change_option(e, name):
        state[name] = e.control.value
        refresh()

    def select(e):
        state["filter"] = e.control.value
        refresh()

    quick_button = ft.OutlinedButton('Thêm công việc', icon=ft.Icons.ADD,
        on_click=lambda e:navigate('task_edit'))
    async def keyboard(e):
        if e.ctrl and str(e.key).lower() in ('n','k'):
            navigate('task_edit')
    page.on_keyboard_event = keyboard

    if register_refresh:
        register_refresh(refresh)
    from components.bulk_toolbar import BulkToolbar
    bulk = BulkToolbar(page,user,lambda:refresh())
    refresh(update=False)
    projects = ProjectService.get_projects(user.id)
    body = ft.Container(expand=True)
    current_view = {"route": "tasks"}

    def switch_view(route, **kwargs):
        if route not in ("tasks", "calendar", "projects", "trash"):
            navigate(route, **kwargs)
            return
        from screens.workspace_screen import build_schedule, build_projects, build_trash
        from core.access import access_for
        from screens.upgrade_screen import build_locked
        current_view["route"] = route
        for key, button in view_buttons.items():
            selected = key == route
            button.style = ft.ButtonStyle(
                bgcolor=c['text'] if selected else c['bg'],
                color=c['bg'] if selected else c['text'],
            )
        from components.navigation_keys import search_shortcut
        page.on_keyboard_event = search_shortcut(navigate,keyboard if route == "tasks" else None)
        if route == "tasks":
            bulk.refresh_projects()
            task_body.controls[2].controls[0].options = [ft.DropdownOption('all','Mọi dự án')] + [ft.DropdownOption(p.id,p.name) for p in ProjectService.get_projects(user.id)]
            if "project_id" in kwargs:
                state["project"] = kwargs["project_id"]
                task_body.controls[2].controls[0].value = state["project"]
            refresh(update=False)
            body.content = task_body
        else:
            builders = {"calendar": build_schedule, "projects": build_projects, "trash": build_trash}
            content = (build_locked(page, user, navigate, "projects")
                       if route == "projects" and not access_for(user.id).allows("projects")
                       else builders[route](page, user, switch_view))
            body.content = ft.Column([
                ft.TextButton("Về công việc", icon=ft.Icons.ARROW_BACK,
                              on_click=lambda e: switch_view("tasks")),
                content,
            ], expand=True)
        page.update()

    task_body = ft.ListView([
        ft.Row([quick_button], spacing=10),
        ft.Row([
            ft.Dropdown(value=state['filter'], width=200, text_size=13, dense=True, border_color=c["line"], border_radius=6, on_select=select, options=[
                ft.DropdownOption("active", "Đang thực hiện"), ft.DropdownOption("today", "Hôm nay"),
                ft.DropdownOption("all", "Tất cả"), ft.DropdownOption("done", "Đã hoàn thành"), ft.DropdownOption("overdue", "Quá hạn")]),
            ft.TextField(hint_text="Tìm công việc…", prefix_icon=ft.Icons.SEARCH, expand=True,
                         text_size=13, dense=True, border_color=c["line"], border_radius=6,
                         content_padding=ft.Padding.symmetric(horizontal=12, vertical=12), on_change=search),
        ]),
        ft.Row([
            ft.Dropdown(value=state["project"], width=190, dense=True, text_size=13, border_color=c["line"],
                options=[ft.DropdownOption("all", "Mọi dự án")] + [ft.DropdownOption(project.id, project.name) for project in projects],
                on_select=lambda e: change_option(e, "project")),
            ft.Dropdown(value="all", width=220, dense=True, text_size=13, border_color=c["line"],
                options=[ft.DropdownOption(key, label) for key, label in [("all", "Mọi mức ưu tiên"), ("high", "Ưu tiên cao"), ("medium", "Ưu tiên vừa"), ("low", "Ưu tiên thấp")]],
                on_select=lambda e: change_option(e, "priority")),
            ft.Dropdown(value="due", width=220, dense=True, text_size=13, border_color=c["line"],
                options=[ft.DropdownOption("due", "Sắp theo hạn"), ft.DropdownOption("priority", "Sắp theo ưu tiên")],
                on_select=lambda e: change_option(e, "sort")),
        ], wrap=True),
        ft.Container(height=4),
        ft.Row([ft.Container(width=48), ft.Text("Công việc", expand=True, size=12, color=c["muted"]),
                ft.Text("Hạn", width=108, size=12, color=c["muted"]),
                ft.Text("Ưu tiên", width=70, size=12, color=c["muted"]), ft.Container(width=48)], spacing=8),
        ft.Divider(height=1, color=c["line"]),
        rows,
        error,
    ], expand=True, spacing=12)
    task_body.controls.insert(3,bulk)
    view_buttons = {
        route: ft.TextButton(label, icon=icon,
            on_click=lambda e, route=route: switch_view(route),
            style=ft.ButtonStyle(bgcolor=c['text'] if route == 'tasks' else c['bg'],
                                 color=c['bg'] if route == 'tasks' else c['text']))
        for route, label, icon in [
            ('tasks', 'Công việc', ft.Icons.CHECK_BOX_OUTLINED),
            ('calendar', 'Lịch', ft.Icons.CALENDAR_TODAY_OUTLINED),
            ('projects', 'Dự án', ft.Icons.FOLDER_SPECIAL_OUTLINED),
            ('trash', 'Thùng rác', ft.Icons.DELETE_OUTLINE),
        ]
    }
    body.content = task_body
    return ft.Column([
        ft.Text("Công việc", size=30, weight=ft.FontWeight.W_600, color=c["text"]),
        count,
        focus_area,
        ft.Row([
            *view_buttons.values(),
            ft.TextButton("Làm mới", icon=ft.Icons.REFRESH, on_click=lambda e: switch_view(current_view["route"])),
        ], spacing=8, run_spacing=8, wrap=True),
        body,
    ], expand=True, spacing=12)



def build_editor(page, user, navigate, task=None, register_guard=None):
    c = palette(page)
    original = task or Task(id=str(uuid.uuid4()), user_id=user.id, title="")
    original_exists = any(item.id == original.id for item in TaskService.get_tasks(user.id))
    title = ft.TextField(label="Tên công việc", value=original.title, autofocus=True, text_size=14)
    description = ft.TextField(label="Mô tả", value=original.description, multiline=True, min_lines=4, max_lines=8, text_size=14)
    due = date_field(page, "Hạn hoàn thành", value=original.due_date or "")
    due_time = time_field(page, "Giờ hạn", value=original.due_time or "")
    from core.workspace import Workspace
    from core.editor_schedule import editor_block_id, execution_times
    saved_blocks = Workspace.blocks(user.id)
    managed_id = editor_block_id(user.id, original.id)
    original_slot = next((block for block in saved_blocks if block['id'] == managed_id), None)
    other_slots = [block for block in saved_blocks if block.get('task_id') == original.id and block['id'] != managed_id]
    schedule_enabled = ft.Switch(label='Lên lịch thực hiện', value=bool(original_slot))
    schedule_hint = ft.Text(size=13, color=c['muted'])
    execution_day = date_field(page, 'Ngày thực hiện', value=original_slot['start_at'][:10] if original_slot else '',
        on_value_changed=lambda _: schedule_feedback())
    execution_start = time_field(page, 'Giờ bắt đầu', value=original_slot['start_at'][11:16] if original_slot else '',
        on_value_changed=lambda _: schedule_feedback())
    execution_end = time_field(page, 'Giờ kết thúc', value=original_slot['end_at'][11:16] if original_slot else '',
        on_value_changed=lambda _: schedule_feedback())
    schedule_fields = ft.ResponsiveRow([
        ft.Container(execution_day, col={'xs':12, 'md':6}),
        ft.Container(execution_start, col={'xs':6, 'md':3}),
        ft.Container(execution_end, col={'xs':6, 'md':3}),
    ], visible=bool(schedule_enabled.value))
    def execution_payload():
        return {'enabled': bool(schedule_enabled.value), 'date': execution_day.value or '',
                'start': execution_start.value or '', 'end': execution_end.value or ''}
    initial_execution = execution_payload()
    def execution_for_save():
        payload = execution_payload()
        if original_slot and payload == initial_execution:
            return None  # Keep exact remote-edited times, including overnight/seconds.
        return payload if payload['enabled'] or original_slot else None
    def schedule_feedback(show_errors=False, update=True):
        schedule_fields.visible = bool(schedule_enabled.value)
        missing = []
        for field, label in [(execution_day,'ngày thực hiện'), (execution_start,'giờ bắt đầu'), (execution_end,'giờ kết thúc')]:
            absent = schedule_enabled.value and not (field.value or '').strip()
            field.error_text = 'Hãy chọn ' + label if absent and show_errors else None
            if absent: missing.append(label)
        if not schedule_enabled.value:
            schedule_hint.value = ('Tắt lịch sẽ bỏ khung giờ này, giữ nguyên công việc.' if original_slot else
                'Chưa xếp lịch Google Calendar.')
        elif missing:
            schedule_hint.value = 'Để đưa lên lịch, còn thiếu: ' + ', '.join(missing) + '.'
        elif original_slot and execution_for_save() is None:
            schedule_hint.value = 'Giữ nguyên lịch hiện có: ' + original_slot['start_at'].replace('T', ' ') + ' → ' + original_slot['end_at'].replace('T', ' ')
        elif status.value in ('done', 'cancelled'):
            schedule_hint.value = 'Công việc đã hoàn thành hoặc đã hủy sẽ không hiển thị trên Google Calendar.'
        else:
            try:
                execution_times(execution_payload())
                schedule_hint.value = 'Đã đủ thông tin xếp lịch.'
            except ValueError as exc:
                schedule_hint.value = str(exc)
                if show_errors:
                    execution_end.error_text = str(exc)
        if update: page.update()
    schedule_enabled.on_change = lambda _: schedule_feedback()
    priority = ft.Dropdown(label="Ưu tiên", width=375, value=original.priority, options=[ft.DropdownOption(k, v) for k, v in [("low", "Thấp"), ("medium", "Vừa"), ("high", "Cao")]])
    status = ft.Dropdown(label="Trạng thái", width=375, value=original.status, options=[ft.DropdownOption(k, v) for k, v in [("todo", "Chưa làm"), ("in_progress", "Đang làm"), ("done", "Hoàn thành"), ("cancelled", "Đã hủy")]])
    status.on_select = lambda _: schedule_feedback()
    projects = ProjectService.get_projects(user.id)
    project_options = [ft.DropdownOption("", "Không thuộc dự án")]
    project_options.extend(ft.DropdownOption(project.id, project.name) for project in projects)
    if original.project_id and original.project_id not in {project.id for project in projects}:
        project_options.append(ft.DropdownOption(original.project_id, "Dự án đã lưu trước đó"))
    project = ft.Dropdown(label="Dự án", width=375, value=original.project_id or "", options=project_options)
    category = ft.Dropdown(label="Danh mục", width=375, value=original.category, options=[
        ft.DropdownOption(key, label) for key, label in [
            ("work", "Công việc"), ("personal", "Cá nhân"), ("education", "Học tập"),
            ("finance", "Tài chính"), ("health", "Sức khỏe"),
        ]])
    minutes = ft.TextField(label="Thời lượng dự kiến (phút)", value=str(original.estimated_minutes),
                           keyboard_type=ft.KeyboardType.NUMBER, text_size=14)
    reminder = ft.Dropdown(label="Nhắc trước hạn", width=375, value=str(original.reminder_minutes), options=[
        ft.DropdownOption(str(value), label) for value, label in [
            (0, "Không nhắc"), (5, "5 phút"), (15, "15 phút"), (30, "30 phút"),
            (60, "1 giờ"), (1440, "1 ngày"),
        ]])
    if original.reminder_minutes not in (0, 5, 15, 30, 60, 1440):
        reminder.options.append(ft.DropdownOption(str(original.reminder_minutes), f"{original.reminder_minutes} phút"))
    tags = ft.TextField(label="Nhãn", hint_text="Ví dụ: khách hàng, tuần này", value=", ".join(original.tags), text_size=14)
    repeat = ft.Dropdown(label="Lặp lại sau khi hoàn thành", value=original.recur_pattern if original.is_recurring else "none", options=[
        ft.DropdownOption(key, label) for key, label in [("none", "Không lặp"), ("daily", "Hằng ngày"), ("weekly", "Hằng tuần"), ("monthly", "Hằng tháng")]])
    from core.access import access_for
    if not access_for(user.id).allows("recurrence"):
        repeat.label = "Lặp lại · Plus / Pro"
        for option in repeat.options[1:]:
            option.disabled = True
    if not access_for(user.id).allows("projects"):
        project.disabled = True
    from copy import deepcopy
    subtask_data = deepcopy(original.subtasks)
    subtask_view = ft.Column(spacing=6)
    new_subtask = ft.TextField(label="Thêm việc con", expand=True, text_size=13)

    def render_subtasks():
        subtask_view.controls = []
        from core.task_rules import subtask_done
        for index, item in enumerate(subtask_data):
            def move(e, item=item, offset=0):
                position = subtask_data.index(item)
                target = position + offset
                if 0 <= target < len(subtask_data):
                    subtask_data[position], subtask_data[target] = subtask_data[target], subtask_data[position]
                    render_subtasks()
                    page.update()
            def edit(e, item=item, key="title"):
                item[key] = e.control.value.strip() or None
            def number(e, item=item):
                value = e.control.value.strip()
                item['estimated_minutes'] = int(value) if value.isdigit() else value or None
            def toggle(e, item=item):
                item["status"] = "done" if e.control.value else "todo"
                if "done" in item:
                    item["done"] = e.control.value
            def remove(e, item=item):
                subtask_data.remove(item)
                render_subtasks()
                page.update()
            def dropped(e, item=item):
                source = e.src.data
                if source is item or source not in subtask_data:
                    return
                target = subtask_data.index(item)
                subtask_data.remove(source)
                subtask_data.insert(target, source)
                render_subtasks()
                page.update()
            row = ft.Row([
                ft.Draggable(content=ft.Icon(ft.Icons.DRAG_HANDLE, size=18, color=c['muted']),
                             group='subtask-priority', data=item, tooltip='Kéo để đổi thứ tự ưu tiên'),
                ft.Checkbox(value=subtask_done(item), on_change=toggle),
                ft.Column([
                    *([ft.Text("Lịch thực hiện: " + str(item.get('start_at')) + " → " + str(item.get('end_at') or 'theo thời lượng'), size=12, color=c['muted'])] if item.get('start_at') else []),
                    ft.TextField(value=item.get("title", ""), label="Việc nhỏ", on_change=lambda e, item=item: edit(e, item), text_size=13),
                    ft.TextField(value=str(item.get("estimated_minutes") or ""), label="Phút dự kiến",
                                 on_change=lambda e, item=item: number(e, item), text_size=12),
                    ft.Row([
                        date_field(page, "Hạn riêng", value=item.get("due_date") or "", expand=True,
                                     on_value_changed=lambda value, item=item: item.update(due_date=value or None), text_size=12),
                        time_field(page, "Giờ hạn riêng", value=item.get("due_time") or "", width=170,
                                     on_value_changed=lambda value, item=item: item.update(due_time=value or None), text_size=12),
                    ]),
                ], expand=True, spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
                ft.IconButton(icon=ft.Icons.ARROW_UPWARD, tooltip="Ưu tiên trước", disabled=index == 0,
                              on_click=lambda e, item=item: move(e, item, -1)),
                ft.IconButton(icon=ft.Icons.ARROW_DOWNWARD, tooltip="Ưu tiên sau", disabled=index == len(subtask_data)-1,
                              on_click=lambda e, item=item: move(e, item, 1)),
                ft.IconButton(icon=ft.Icons.CLOSE, tooltip="Bỏ việc con", on_click=remove),
            ])
            subtask_view.controls.append(ft.DragTarget(content=row, group='subtask-priority', on_accept=dropped))

    def add_subtask(_):
        if new_subtask.value and new_subtask.value.strip():
            subtask_data.append({"id": str(uuid.uuid4()), "title": new_subtask.value.strip(), "status": "todo"})
            new_subtask.value = ""
            render_subtasks()
            page.update()
    new_subtask.on_submit = add_subtask
    render_subtasks()
    notes = ft.TextField(label="Ghi chú", value=original.notes, multiline=True, min_lines=2)
    error = ft.Text(color=c["text"], weight=ft.FontWeight.W_600)

    def draft():
        import json
        return json.dumps([control.value for control in (title, description, due, due_time, priority, status, project, category, minutes, reminder, tags, repeat, notes)] + [subtask_data, execution_payload()], ensure_ascii=False, sort_keys=True)
    schedule_feedback(update=False)
    initial_draft = draft()
    def guard(continue_navigation):
        if draft() == initial_draft:
            continue_navigation()
            return
        def stay(_):
            dialog.open = False
            page.update()
        def leave(_):
            dialog.open = False
            continue_navigation()
        dialog = ft.AlertDialog(title=ft.Text('Rời trang khi chưa lưu?'), content=ft.Text('Thay đổi của bạn chưa được lưu.'),
            actions=[ft.TextButton('Tiếp tục sửa', on_click=stay), ft.TextButton('Bỏ thay đổi', on_click=leave)])
        page.overlay.append(dialog)
        dialog.open = True
        page.update()
    if register_guard:
        register_guard(guard)

    def save(_):
        title.error_text = 'Hãy nhập tên công việc.' if not (title.value or '').strip() else None
        schedule_feedback(show_errors=True, update=False)
        due.error_text = 'Hãy chọn ngày hạn hoàn thành.' if due_time.value and not due.value else None
        due_time.error_text = 'Nhắc việc cần chọn giờ hạn.' if int(reminder.value or '0') > 0 and not due_time.value else None
        if int(reminder.value or '0') > 0 and not due.value:
            due.error_text = 'Nhắc việc cần chọn ngày hạn.'
        try:
            if execution_for_save() is not None:
                execution_times(execution_for_save())
            if not title.value.strip():
                raise ValueError("Hãy nhập tên công việc.")
            estimated = int(minutes.value.strip())
            if estimated < 1 or estimated > 10080:
                raise ValueError("Thời lượng dự kiến cần từ 1 đến 10080 phút.")
            if due.value.strip():
                date.fromisoformat(due.value.strip())
            if due_time.value.strip():
                datetime.strptime(due_time.value.strip(), "%H:%M")
            if due_time.value.strip() and not due.value.strip():
                raise ValueError("Hãy chọn ngày cho giờ hoàn thành.")
            if int(reminder.value or "0") > 0 and (not due.value.strip() or not due_time.value.strip()):
                raise ValueError("Nhắc việc cần đủ ngày và giờ hoàn thành.")
        except ValueError as exc:
            error.value = str(exc) if str(exc).startswith(("Hãy", "Thời", "Nhắc", "Giờ", "Ngày", "Lựa")) else "Kiểm tra thời lượng, ngày YYYY-MM-DD và giờ HH:MM."
            page.update()
            return
        updated = replace(original, title=title.value.strip(), description=description.value or "",
                          due_date=due.value.strip() or None, due_time=due_time.value.strip() or None,
                          priority=priority.value, status=status.value, notes=notes.value or "",
                          project_id=project.value or None, category=category.value,
                          estimated_minutes=estimated, reminder_minutes=int(reminder.value or "0"),
                          tags=list(dict.fromkeys(tag.strip() for tag in tags.value.split(",") if tag.strip())),
                          is_recurring=repeat.value != "none", recur_pattern=repeat.value if repeat.value != "none" else "",
                          subtasks=deepcopy(subtask_data),
                          updated_at=datetime.now().isoformat())
        if status.value == "done" and original.status != "done":
            updated.completed_at = datetime.now().isoformat()
        elif status.value != "done":
            updated.completed_at = None
        try:
            TaskService.save_task(updated, expected_revision=original.updated_at if original_exists else None,
                execution=execution_for_save())
        except Exception as exc:
            error.value = str(exc) if isinstance(exc, ValueError) else "Không lưu được công việc. Vui lòng thử lại."
            if isinstance(exc, ValueError) and schedule_enabled.value:
                if 'trùng' in str(exc): execution_start.error_text = str(exc)
                elif 'vượt hạn' in str(exc): execution_end.error_text = str(exc)
            page.update()
            return
        if register_guard:
            register_guard(None)
        if schedule_enabled.value and hasattr(page, 'overlay'):
            notice = ft.SnackBar(content=ft.Text('Đã lưu công việc và lịch thực hiện.'))
            page.overlay.append(notice)
            notice.open = True
        navigate("tasks")

    async def keyboard(e):
        if e.ctrl and str(e.key).lower() == 's':
            save(None)
    page.on_keyboard_event = keyboard

    schedule_enabled.tooltip = 'Liên kết Google trong Tài khoản để xem lịch trên điện thoại.'
    due.tooltip = 'Hạn hoàn thành, khác với giờ thực hiện.'
    reminder.tooltip = 'Bật Nhắc nền trong Cài đặt để nhận nhắc khi đóng app.'
    subtask_view.tooltip = 'Kéo để sắp xếp. Việc nhỏ dùng hạn chung nếu không đặt riêng.'
    editor = ft.Column([
        ft.Row([ft.TextButton("Công việc", icon=ft.Icons.ARROW_BACK, on_click=lambda e: navigate("tasks"))]),
        ft.Text("Sửa công việc" if task else "Thêm công việc", size=30, color=c["text"], weight=ft.FontWeight.W_600),
        ft.Container(height=12), title,
        ft.Text('Lịch thực hiện', size=18, weight=ft.FontWeight.W_600),
        schedule_enabled, schedule_fields, schedule_hint,
        *([ft.Text(f'Công việc đang có {len(other_slots)} khung giờ khác. Sửa các khung giờ đó trong Lịch làm việc.', size=12, color=c['muted'])] if other_slots else []),
        ft.Text('Hạn hoàn thành · tùy chọn', size=18, weight=ft.FontWeight.W_600),
        ft.ResponsiveRow([ft.Container(due, col=7), ft.Container(due_time, col=5)]),
        description,
        ft.Text("Việc nhỏ · theo thứ tự ưu tiên", size=18, weight=ft.FontWeight.W_600),
        subtask_view, ft.Row([new_subtask, ft.IconButton(icon=ft.Icons.ADD, tooltip="Thêm việc con", on_click=add_subtask)]),
        ft.ResponsiveRow([ft.Container(ft.Column([priority], horizontal_alignment=ft.CrossAxisAlignment.STRETCH), col=6), ft.Container(ft.Column([status], horizontal_alignment=ft.CrossAxisAlignment.STRETCH), col=6)]),
        ft.ResponsiveRow([ft.Container(project, col=6), ft.Container(category, col=6)]),
        ft.ResponsiveRow([ft.Container(minutes, col=6), ft.Container(reminder, col=6)]),
        tags,
        repeat,
        notes, error,
        ft.Row([ft.OutlinedButton("Lưu công việc", icon=ft.Icons.CHECK, on_click=save), ft.TextButton("Hủy", on_click=lambda e: navigate("tasks"))]),
    ], spacing=18, scroll=ft.ScrollMode.AUTO, expand=True, width=760,
       horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    actions = editor.controls.pop()
    body = ft.Column([editor, ft.Divider(height=1, color=c["line"]), actions], expand=True, spacing=12)
    return ft.Row([ft.Container(body, width=760)], expand=True,
                  vertical_alignment=ft.CrossAxisAlignment.STRETCH)


def build_report(page, user, navigate):
    from screens.report_screen import build_report as build_report_view
    return build_report_view(page, user, navigate)
