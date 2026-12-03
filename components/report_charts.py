"""Native labelled charts plus a local SVG ring; no external chart service."""
import math
import flet as ft

INK = '#111111'
MUTED = '#666666'
LINE = '#E8E8E8'
STATUS = [('todo','Chưa bắt đầu','#B8B8B8'),('in_progress','Đang thực hiện','#426A95'),
          ('done','Hoàn thành','#27805B'),('cancelled','Đã hủy','#E2E2E2')]


def bars(daily, field, unit):
    maximum = max((item[field] for item in daily),default=0) or 1
    slots = []
    for i, item in enumerate(daily):
        value = item[field]
        label = f'{value:g}'
        slots.append(ft.Column([
            ft.Container(ft.Text(label if len(daily)<=7 else '', size=11,no_wrap=True, text_align=ft.TextAlign.CENTER, color=MUTED),height=22),
            ft.Container(ft.Container(width=32,height=max(2,160*value/maximum),bgcolor=INK if value else LINE,border_radius=3),
                         height=160,alignment=ft.Alignment.BOTTOM_CENTER,
                         margin=ft.Margin.symmetric(horizontal=2 if len(daily)<=7 else 1),
                         tooltip=f"{item.get('label',item['day'].strftime('%d/%m'))}: {label} {unit}"),
            ft.Container(ft.Text(item.get('label',item['day'].strftime('%d') if len(daily)<=7 else ''),
                    size=10,no_wrap=True,max_lines=1,text_align=ft.TextAlign.CENTER,color=MUTED),height=24),
        ], expand=True,spacing=4,horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
    return ft.Column([
        ft.Row(slots, height=214,spacing=1,vertical_alignment=ft.CrossAxisAlignment.END),
        *([ft.Row([ft.Text(daily[i]['day'].strftime('%d/%m'),size=12,color=MUTED) for i in sorted(set([0,*range(5,len(daily),5),len(daily)-1]))],alignment=ft.MainAxisAlignment.SPACE_BETWEEN)] if len(daily)>7 and not daily[0].get('label') else []),
        ft.Text(('Tháng trong năm' if daily and daily[0].get('label') else 'Ngày trong kỳ')+' · '+unit, size=11,color=MUTED),
        *([ft.Text('Chưa có dữ liệu trong kỳ này.',size=12,color=MUTED)] if maximum==1 and not any(d[field] for d in daily) else []),
    ],spacing=8)


def status_ring(counts):
    total = sum(counts.values())
    radius = 60
    circles = ['<circle cx="80" cy="80" r="60" fill="none" stroke="#E8E8E8" stroke-width="17"/>']
    angle = -math.pi/2
    for key, _, color in STATUS:
        fraction = counts.get(key,0)/total if total else 0
        if fraction >= 1:
            circles.append(f'<circle cx="80" cy="80" r="60" fill="none" stroke="{color}" stroke-width="17"/>')
        elif fraction > 0:
            end = angle+fraction*2*math.pi
            x1,y1 = 80+radius*math.cos(angle),80+radius*math.sin(angle)
            x2,y2 = 80+radius*math.cos(end),80+radius*math.sin(end)
            circles.append(f'<path d="M {x1} {y1} A 60 60 0 {int(fraction>.5)} 1 {x2} {y2}" fill="none" stroke="{color}" stroke-width="17"/>')
        angle += fraction*2*math.pi
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160">'+''.join(circles)+'</svg>').encode()
    ring = ft.Stack([
        ft.Image(src=svg,width=160,height=160,semantics_label=f'Tổng {total} công việc; chi tiết trạng thái ở bên cạnh'),
        ft.Container(ft.Column([ft.Text(str(total),size=30,weight=ft.FontWeight.W_600),ft.Text('công việc',size=12,color=MUTED)],
                              spacing=0,alignment=ft.MainAxisAlignment.CENTER,horizontal_alignment=ft.CrossAxisAlignment.CENTER),width=160,height=160),
    ],width=160,height=160)
    legend = ft.Column([ft.Row([ft.Container(width=9,height=9,bgcolor=color,border_radius=3),
                               ft.Text(label,size=12,expand=True),ft.Text(str(counts.get(key,0)),size=13,weight=ft.FontWeight.W_600)],spacing=8)
                        for key,label,color in STATUS],spacing=14)
    return ft.ResponsiveRow([ft.Container(ring,col={'xs':12,'md':5},alignment=ft.Alignment.CENTER),
                             ft.Container(legend,col={'xs':12,'md':7},padding=ft.Padding.only(top=12))],spacing=12,run_spacing=12)


def distribution(values):
    maximum = max((value for _,value in values),default=0) or 1
    return ft.Column([ft.Column([ft.Row([ft.Text(label,size=13,expand=True),ft.Text(str(value),size=13)]),
                                 ft.ProgressBar(value=value/maximum,height=8,color=INK,bgcolor=LINE)],spacing=8)
                      for label,value in values],spacing=20)
