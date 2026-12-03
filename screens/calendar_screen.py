"""Weekly/day calendar, explicit series editing and recoverable schedule actions."""
import asyncio
from datetime import date,datetime,time,timedelta
from zoneinfo import ZoneInfo
import flet as ft
from components.datetime_inputs import date_field,time_field
from components.desktop_style import readable
from core.calendar_views import week_days,day_entries,free_windows,overlap_ids,recurrence_lines
from core.calendar_service import CalendarService,CalendarOverlap
from core.services import TaskService
from core.workspace import Workspace


def show_dialog(page,dialog):
    page.overlay.append(dialog);dialog.open=True;page.update();return dialog


def show_overlap(page,error,retry):
    def cancel(_):dialog.open=False;page.update()
    async def confirm(_):
        dialog.open=False;page.update();await retry()
    detail='\n'.join(str(item.get('title','Lịch khác')) if isinstance(item,dict) else str(item) for item in error.conflicts[:5])
    dialog=ft.AlertDialog(title=ft.Text('Trùng giờ với lịch đã có'),
        content=ft.Text((detail+'\n\n' if detail else '')+'Bạn có muốn giữ cả hai lịch?'),
        actions=[ft.TextButton('Quay lại',on_click=cancel),ft.TextButton('Vẫn lưu',on_click=confirm)])
    return show_dialog(page,dialog)


class CalendarRecoveryPanel(ft.Column):
    def __init__(self,page,user,on_changed=None):
        super().__init__(spacing=12)
        self._host=page;self._user=user;self._changed=on_changed
        self._disposed=False;self._busy=False;self._limit=20;self._dialogs=[]
        self._message=ft.Text('',visible=False)
        self.refresh()
    def did_mount(self):
        self._disposed=False;super().did_mount()
    def will_unmount(self):
        self._disposed=True
        for dialog in self._dialogs:dialog.open=False
        super().will_unmount()
    def refresh(self):
        try:
            records=CalendarService.recovery(self._user.id)
            self.controls=[ft.Text('Lịch có thể khôi phục',size=20,weight=ft.FontWeight.W_600),self._message]
            self.controls.extend(ft.Row([ft.Column([ft.Text(item['title'],max_lines=2,overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text((item.get('start_at') or item.get('updated_at',''))[:16].replace('T',' '),color='#666666')],expand=True),
                ft.TextButton('Xem',on_click=lambda e,item=item:self.preview(item))]) for item in records[:self._limit])
            if not records:self.controls.append(ft.Text('Chưa có lịch cần khôi phục.',color='#666666'))
            if len(records)>self._limit:
                def more(_):self._limit+=20;self.refresh();self._host.update()
                self.controls.append(ft.TextButton('Xem thêm',on_click=more))
            readable(self)
        except Exception:
            self.controls=[ft.Text('Chưa tải được lịch khôi phục.'),ft.TextButton('Thử lại',on_click=lambda e:(self.refresh(),self._host.update()))]
    def preview(self,item):
        def cancel(_):dialog.open=False;self._host.update()
        async def restore(_,allow=False):
            if self._busy or self._disposed:return
            self._busy=True;restore_button.disabled=True;self._host.update()
            try:
                await asyncio.to_thread(CalendarService.restore,self._user.id,item['key'],item['updated_at'],allow_overlap=allow)
                if self._disposed:return
                dialog.open=False;self._message.value='Đã khôi phục lịch.';self._message.visible=True
                self.refresh()
                if self._changed:self._changed()
            except CalendarOverlap as exc:
                if not self._disposed:self._dialogs.append(show_overlap(self._host,exc,lambda:restore(None,True)))
            except Exception as exc:
                if not self._disposed:
                    error.value=str(exc) if isinstance(exc,ValueError) else 'Không khôi phục được. Hãy thử lại.'
                    error.visible=True
            finally:
                self._busy=False
                if not self._disposed:restore_button.disabled=False;self._host.update()
        error=ft.Text('',visible=False)
        restore_button=ft.OutlinedButton('Khôi phục',on_click=restore)
        value=item.get('value',{});meta=value.get('metadata') or value.get('calendar_meta') or value.get('meta') or {}
        times='Bản sao lịch trước khi bị xóa hoặc thay đổi.'
        try:
            start,end=item.get('start_at'),item.get('end_at')
            if not start and value.get('start'):
                from core.calendar_rules import event_fields
                start,end,meta=event_fields(value,getattr(self._user,'timezone','Asia/Ho_Chi_Minh'))
            if start and end:
                begin,finish=datetime.fromisoformat(start),datetime.fromisoformat(end)
                times=('Cả ngày · '+begin.strftime('%d/%m/%Y')+' → '+(finish-timedelta(days=1)).strftime('%d/%m/%Y')
                       if meta.get('all_day') else begin.strftime('%d/%m/%Y · %H:%M')+' → '+finish.strftime('%d/%m/%Y · %H:%M'))
                if meta.get('recurrence'):times+=' · Lịch lặp'
        except (ValueError,TypeError,KeyError):pass
        dialog=ft.AlertDialog(title=ft.Text(item['title']),content=ft.Column([
            ft.Text(times),
            ft.Text('Lần lịch chỉnh riêng sẽ được khôi phục độc lập.',visible=bool((item.get('value',{}).get('metadata') or {}).get('series_parent')),color='#666666'),
            ft.Text('Lịch mới hơn sẽ không bị ghi đè.',color='#666666'),error,
        ],tight=True,spacing=12),actions=[ft.TextButton('Đóng',on_click=cancel),restore_button])
        self._dialogs.append(show_dialog(self._host,dialog))


def build_calendar(page,user,navigate):
    zone=ZoneInfo(getattr(user,'timezone','Asia/Ho_Chi_Minh'))
    state={'day':datetime.now(zone).date(),'mode':'week','busy':False,'disposed':False,'dialogs':[],'proposal':None,'proposal_day':None}
    board=ft.Column(spacing=12)
    period=ft.Text(size=20,weight=ft.FontWeight.W_600)
    message=ft.Text('',visible=False,color='#666666')
    proposals=ft.Column(spacing=10)
    apply_button=ft.OutlinedButton('Áp dụng lịch đề xuất',disabled=True)
    class CalendarView(ft.Column):
        def did_mount(self):state['disposed']=False;super().did_mount()
        def will_unmount(self):
            state['disposed']=True
            for dialog in state['dialogs']:dialog.open=False
            super().will_unmount()
    def inform(value):message.value=value;message.visible=bool(value)
    def dialog_open(dialog):state['dialogs'].append(dialog);show_dialog(page,dialog)
    def refresh():
        if state['disposed']:return
        try:
            days=week_days(state['day']) if state['mode']=='week' else [state['day']]
            events=CalendarService.events(user.id,days[0].isoformat(),days[-1].isoformat())
            collisions=overlap_ids(events)
            period.value=days[0].strftime('%d/%m')+' — '+days[-1].strftime('%d/%m/%Y') if len(days)>1 else days[0].strftime('%d/%m/%Y')
            def event_card(event):
                label='Cả ngày' if event.get('all_day') else event['display_start']+'–'+event['display_end']
                labels=[ft.Text(label,size=14,weight=ft.FontWeight.W_600),ft.Text(event['title'],size=16,max_lines=3,overflow=ft.TextOverflow.ELLIPSIS)]
                if event.get('recurrence'):labels.append(ft.Text('↻ Lặp lại',size=13,color='#666666'))
                if event['id'] in collisions:labels.append(ft.Text('Trùng giờ',size=13,color='#A14A12'))
                return ft.Container(ft.Column(labels,spacing=5),padding=10,bgcolor='#F3F3F3',border_radius=6,
                                    on_click=lambda e,item=event:inspect_event(item),ink=True,tooltip='Xem hoặc sửa '+event['title'])
            columns=[]
            for day in days:
                entries=day_entries(events,day)
                available=free_windows(events,day,user.work_start,user.work_end)
                heading=('T'+str(day.weekday()+2) if day.weekday()<6 else 'CN')+' · '+day.strftime('%d/%m')
                contents=[ft.Text(heading,weight=ft.FontWeight.W_600,color='#276448' if day==datetime.now(zone).date() else '#111111'),
                          *(event_card(event) for event in entries)]
                if not entries:contents.append(ft.Text('Chưa có lịch',color='#666666'))
                contents.append(ft.Divider(height=12))
                contents.append(ft.Text('Giờ trống',size=14,weight=ft.FontWeight.W_600))
                contents.extend(ft.Text(a+'–'+b,size=13,color='#666666') for a,b in available)
                if not available:contents.append(ft.Text('Kín lịch',color='#666666'))
                columns.append(ft.Container(ft.Column(contents,spacing=10),width=144 if len(days)>1 else None,
                    padding=12,border=ft.Border.all(1,'#E8E8E8'),border_radius=6))
            board.controls=[ft.Row(columns,scroll=ft.ScrollMode.AUTO,spacing=10,vertical_alignment=ft.CrossAxisAlignment.START)] if len(days)>1 else columns
            for key,button in mode_buttons.items():
                button.style=ft.ButtonStyle(bgcolor='#111111' if key==state['mode'] else '#FFFFFF',color='#FFFFFF' if key==state['mode'] else '#111111')
            readable(board)
        except Exception as exc:
            board.controls=[ft.Text(str(exc) if isinstance(exc,ValueError) else 'Chưa tải được lịch. Hãy làm mới.')]
        page.update()
    def change_day(value):
        try:state['day']=date.fromisoformat(value)
        except ValueError:inform('Chọn ngày hợp lệ.');page.update();return
        state['proposal']=None;proposals.controls=[];apply_button.disabled=True;refresh()
    picker=date_field(page,'Ngày',value=state['day'].isoformat(),width=210,allow_clear=False,on_value_changed=change_day)
    def shift(direction):
        state['day']+=timedelta(days=direction*(7 if state['mode']=='week' else 1));picker.value=state['day'].isoformat()
        change_day(picker.value)
    def today(_):state['day']=datetime.now(zone).date();picker.value=state['day'].isoformat();change_day(picker.value)
    def mode(value):state['mode']=value;refresh()
    mode_buttons={key:ft.TextButton(label,on_click=lambda e,k=key:mode(k)) for key,label in [('day','Ngày'),('week','Tuần')]}

    def inspect_event(item):
        try:
            base=CalendarService.get(user.id,item['base_id'])
            if base['updated_at']!=item['updated_at']:raise ValueError('Lịch đã thay đổi. Hãy làm mới trước khi sửa.')
            master=CalendarService.get(user.id,base['series_parent']) if base.get('series_parent') else base
        except ValueError as exc:inform(str(exc));refresh();return
        recurring=bool(master.get('recurrence'))
        scope=ft.Dropdown(label='Áp dụng cho',value='occurrence' if recurring else 'series',width=230,
                          options=[ft.DropdownOption('occurrence','Chỉ lần này'),ft.DropdownOption('series','Cả chuỗi')],visible=recurring)
        def close(_):dialog.open=False;page.update()
        def edit(_):
            dialog.open=False
            target=master if scope.value=='series' else base
            actual_scope='occurrence' if scope.value=='occurrence' and base.get('recurrence') else 'series'
            edit_event(target if scope.value=='series' else item,target,actual_scope,item['occurrence_start'])
        def delete(_):
            dialog.open=False
            def cancel(e):confirm.open=False;page.update()
            async def remove(e):
                if state['busy']:return
                state['busy']=True;remove_button.disabled=True;page.update()
                try:
                    target=master if scope.value=='series' else base
                    actual_scope='occurrence' if scope.value=='occurrence' and base.get('recurrence') else 'series'
                    await asyncio.to_thread(CalendarService.remove,user.id,target['id'],scope=actual_scope,
                        occurrence_start=item['occurrence_start'],expected_revision=target['updated_at'])
                    if not state['disposed']:confirm.open=False;inform('Đã xóa lịch. Có thể khôi phục bên dưới.');refresh();recovery.refresh()
                except Exception as exc:
                    if not state['disposed']:error.value=str(exc) if isinstance(exc,ValueError) else 'Không xóa được lịch.';error.visible=True
                finally:
                    state['busy']=False
                    if not state['disposed']:remove_button.disabled=False;page.update()
            remove_button=ft.TextButton('Xóa lịch',on_click=remove);error=ft.Text('',visible=False)
            confirm=ft.AlertDialog(title=ft.Text('Xóa cả chuỗi?' if recurring and scope.value=='series' else 'Xóa lần này?'),
                content=ft.Column([ft.Text(base['title']),ft.Text('Bản sao sẽ được giữ để khôi phục.',color='#666666'),error],tight=True),
                actions=[ft.TextButton('Hủy',on_click=cancel),remove_button]);dialog_open(confirm)
        when=('Cả ngày · '+item['start_at'][:10]+' → '+(datetime.fromisoformat(item['end_at']).date()-timedelta(days=1)).isoformat()
              if item.get('all_day') else item['start_at'][:16].replace('T',' ')+' → '+item['end_at'][:16].replace('T',' '))
        dialog=ft.AlertDialog(title=ft.Text(item['title']),content=ft.Column([
            ft.Text(when),scope,
        ],tight=True,spacing=14),actions=[ft.TextButton('Đóng',on_click=close),ft.TextButton('Xóa',on_click=delete),ft.OutlinedButton('Sửa lịch',on_click=edit)])
        dialog_open(dialog)

    def edit_event(item=None,base=None,scope='series',occurrence_start=None):
        item=item or {};begin=datetime.fromisoformat(item['start_at']) if item.get('start_at') else datetime.combine(state['day'],time(9))
        end=datetime.fromisoformat(item['end_at']) if item.get('end_at') else begin+timedelta(hours=1)
        all_day=ft.Checkbox(label='Cả ngày',value=bool(item.get('all_day')))
        title=ft.TextField(label='Tên lịch',value=item.get('title',''),max_length=500,counter='',autofocus=True)
        begin_day=date_field(page,'Bắt đầu',value=begin.date().isoformat(),allow_clear=False)
        finish_day=date_field(page,'Kết thúc',value=(end.date()-timedelta(days=1) if all_day.value else end.date()).isoformat(),allow_clear=False)
        begin_time=time_field(page,'Giờ bắt đầu',value=begin.strftime('%H:%M'),allow_clear=False)
        finish_time=time_field(page,'Giờ kết thúc',value=end.strftime('%H:%M'),allow_clear=False)
        clock_row=ft.ResponsiveRow([ft.Container(begin_time,col=6),ft.Container(finish_time,col=6)],visible=not all_day.value)
        def change_all(_):clock_row.visible=not all_day.value;page.update()
        all_day.on_change=change_all
        keep=bool(item.get('recurrence'))
        frequency=ft.Dropdown(label='Lặp lại',value='keep' if keep else 'none',visible=scope!='occurrence',options=[
            *([ft.DropdownOption('keep','Giữ quy tắc hiện có')] if keep else []),ft.DropdownOption('none','Không lặp'),
            ft.DropdownOption('daily','Hằng ngày'),ft.DropdownOption('weekly','Hằng tuần'),ft.DropdownOption('monthly','Hằng tháng'),ft.DropdownOption('yearly','Hằng năm')])
        until=date_field(page,'Lặp đến ngày',value=(begin.date()+timedelta(days=90)).isoformat(),allow_clear=False,visible=False)
        frequency.on_select=lambda e:(setattr(until,'visible',frequency.value not in ('none','keep')),page.update())
        error=ft.Text('',visible=False)
        def cancel(_):dialog.open=False;page.update()
        async def save(_,allow=False):
            if state['busy'] or state['disposed']:return
            title.error_text='Nhập tên lịch.' if not (title.value or '').strip() else None
            if title.error_text:page.update();return
            try:
                first=date.fromisoformat(begin_day.value);last=date.fromisoformat(finish_day.value)
                start_at=first.isoformat()+'T'+('00:00:00' if all_day.value else begin.time().isoformat() if begin_time.value==begin.strftime('%H:%M') else begin_time.value)
                end_at=((last+timedelta(days=1)).isoformat()+'T00:00:00' if all_day.value else last.isoformat()+'T'+(end.time().isoformat() if finish_time.value==end.strftime('%H:%M') else finish_time.value))
                rules=(item.get('recurrence',[]) if frequency.value=='keep' else recurrence_lines(frequency.value,until.value,str(zone),all_day.value)) if scope!='occurrence' else []
                if rules and frequency.value!='keep' and date.fromisoformat(until.value)<first:raise ValueError('Ngày kết thúc lặp phải sau ngày bắt đầu.')
                payload=dict(title=title.value.strip(),start_at=start_at,end_at=end_at,all_day=bool(all_day.value),recurrence=rules,timezone=item.get('timezone',str(zone)))
                if item.get('task_id'):payload['task_id']=item['task_id']
                state['busy']=True;save_button.disabled=True;error.visible=False;page.update()
                await asyncio.to_thread(CalendarService.save,user.id,payload,event_id=base['id'] if base else None,
                    scope=scope,occurrence_start=occurrence_start,expected_revision=base['updated_at'] if base else None,allow_overlap=allow)
                if not state['disposed']:dialog.open=False;inform('Đã lưu lịch.');refresh();recovery.refresh()
            except CalendarOverlap as exc:
                if not state['disposed']:state['dialogs'].append(show_overlap(page,exc,lambda:save(None,True)))
            except Exception as exc:
                if not state['disposed']:error.value=str(exc) if isinstance(exc,ValueError) else 'Không lưu được lịch. Hãy thử lại.';error.visible=True
            finally:
                state['busy']=False
                if not state['disposed']:save_button.disabled=False;page.update()
        save_button=ft.OutlinedButton('Lưu lịch',icon=ft.Icons.CHECK,on_click=save)
        dialog=ft.AlertDialog(modal=True,title=ft.Text('Sửa lịch' if base else 'Thêm lịch'),content=ft.Container(ft.Column([
            title,all_day,ft.ResponsiveRow([ft.Container(begin_day,col=6),ft.Container(finish_day,col=6)]),clock_row,frequency,until,error,
        ],spacing=14,tight=True,scroll=ft.ScrollMode.AUTO),width=560),actions=[ft.TextButton('Hủy',on_click=cancel),save_button])
        dialog_open(dialog)

    def propose(_):
        from core.access import require_feature
        from core.planning import propose_day
        try:
            require_feature(user.id,'smart_schedule')
            day=state['day'].isoformat();now=datetime.now(zone).replace(tzinfo=None)
            fixed=[b for b in Workspace.blocks(user.id,day) if b['source']!='proposal' or datetime.fromisoformat(b['start_at'])<now]
            ids={b.get('task_id') for b in fixed}
            result=propose_day([t for t in TaskService.get_tasks(user.id) if t.id not in ids],fixed,day,user.work_start,user.work_end)
            state['proposal']=result['blocks'];state['proposal_day']=day;proposals.controls=[]
            for item in result['blocks']:
                a=time_field(page,'Bắt đầu',value=item['start_at'][11:16],width=150,allow_clear=False)
                b=time_field(page,'Kết thúc',value=item['end_at'][11:16],width=150,allow_clear=False)
                item['_begin'],item['_finish']=a,b
                proposals.controls.append(ft.Row([a,b,ft.Text(item['title'],expand=True)]))
            if result['unscheduled']:proposals.controls.append(ft.Text('Chưa xếp đủ: '+'; '.join(dict.fromkeys(result['unscheduled']))))
            apply_button.disabled=not result['blocks'];inform('Đề xuất chưa được lưu. Kiểm tra giờ rồi áp dụng.')
        except Exception as exc:inform(str(exc) if isinstance(exc,ValueError) else 'Chưa tạo được đề xuất.')
        page.update()
    def apply(_):
        from core.access import require_feature
        try:
            require_feature(user.id,'smart_schedule')
            if not state['proposal'] or state['proposal_day']!=state['day'].isoformat():raise ValueError('Ngày đã đổi. Hãy tạo lại đề xuất.')
            edited=[]
            for item in state['proposal']:
                a=datetime.fromisoformat(state['proposal_day']+'T'+item['_begin'].value);b=datetime.fromisoformat(state['proposal_day']+'T'+item['_finish'].value)
                if (b-a)!=(datetime.fromisoformat(item['end_at'])-datetime.fromisoformat(item['start_at'])):raise ValueError('Giữ nguyên thời lượng khi dời giờ đề xuất.')
                edited.append({key:value for key,value in dict(item,start_at=a.isoformat(),end_at=b.isoformat()).items() if not key.startswith('_')})
            Workspace.save_blocks(user.id,edited,replace_day=state['proposal_day'])
            state['proposal']=None;proposals.controls=[];apply_button.disabled=True;inform('Đã áp dụng lịch đề xuất.');refresh()
        except Exception as exc:inform(str(exc) if isinstance(exc,ValueError) else 'Không áp dụng được lịch.')
        page.update()
    apply_button.on_click=apply
    recovery=CalendarRecoveryPanel(page,user,refresh)
    refresh()
    return CalendarView([
        ft.Row([ft.Text('Lịch',size=26,weight=ft.FontWeight.W_600,expand=True),ft.OutlinedButton('Thêm lịch',icon=ft.Icons.ADD,on_click=lambda e:edit_event())]),
        ft.Row([ft.IconButton(icon=ft.Icons.CHEVRON_LEFT,tooltip='Kỳ trước',on_click=lambda e:shift(-1)),period,
                ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT,tooltip='Kỳ sau',on_click=lambda e:shift(1)),ft.TextButton('Hôm nay',on_click=today),*mode_buttons.values()],wrap=True),
        ft.Row([picker,ft.TextButton('Làm mới',icon=ft.Icons.REFRESH,on_click=lambda e:refresh()),ft.TextButton('Đồng bộ và khôi phục',on_click=lambda e:navigate('sync')),ft.Text(str(zone),size=13,color='#666666')],wrap=True),
        message,board,
        ft.ExpansionTile(title=ft.Text('Sắp xếp thông minh'),controls=[ft.TextButton('Tạo lịch đề xuất cho ngày đã chọn',icon=ft.Icons.EVENT_REPEAT,on_click=propose),proposals,apply_button]),
        ft.ExpansionTile(title=ft.Text('Khôi phục lịch'),controls=[recovery]),
    ],spacing=18,expand=True,scroll=ft.ScrollMode.AUTO)
