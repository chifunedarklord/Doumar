"""Pure day/week projection and free-time display helpers."""
from datetime import datetime,date,time,timedelta,timezone
from zoneinfo import ZoneInfo


def week_days(anchor):
    day=date.fromisoformat(anchor) if isinstance(anchor,str) else anchor
    monday=day-timedelta(days=day.weekday())
    return [monday+timedelta(days=i) for i in range(7)]


def day_entries(events,day):
    day=date.fromisoformat(day) if isinstance(day,str) else day
    left=datetime.combine(day,time.min);right=left+timedelta(days=1)
    result=[]
    for event in events:
        begin=datetime.fromisoformat(event['start_at']);end=datetime.fromisoformat(event['end_at'])
        if begin<right and end>left:
            result.append(dict(event,display_start=max(begin,left).strftime('%H:%M'),
                               display_end='24:00' if end>=right else end.strftime('%H:%M')))
    return sorted(result,key=lambda e:(not e.get('all_day',False),e['start_at'],e['title'] if 'title' in e else e['id']))


def overlap_ids(events):
    result=set()
    ordered=sorted(events,key=lambda e:datetime.fromisoformat(e['start_at']))
    for i,event in enumerate(ordered):
        for other in ordered[i+1:]:
            if datetime.fromisoformat(other['start_at'])>=datetime.fromisoformat(event['end_at']):break
            if datetime.fromisoformat(other['end_at'])>datetime.fromisoformat(event['start_at']):
                result.update((event['id'],other['id']))
    return result


def free_windows(events,day,work_start,work_end):
    day=date.fromisoformat(day) if isinstance(day,str) else day
    left=datetime.combine(day,time.fromisoformat(work_start));right=datetime.combine(day,time.fromisoformat(work_end))
    if right<=left:raise ValueError('Giờ làm việc không hợp lệ.')
    occupied=[]
    for event in day_entries(events,day):
        begin=max(left,datetime.fromisoformat(event['start_at']));end=min(right,datetime.fromisoformat(event['end_at']))
        if end>begin:occupied.append((begin,end))
    cursor=left;free=[]
    for begin,end in sorted(occupied):
        if begin>cursor:free.append((cursor.strftime('%H:%M'),begin.strftime('%H:%M')))
        cursor=max(cursor,end)
    if cursor<right:free.append((cursor.strftime('%H:%M'),right.strftime('%H:%M')))
    return free


def recurrence_lines(frequency,until,zone,all_day=False):
    if frequency in ('none','',None):return []
    if frequency not in ('daily','weekly','monthly','yearly'):raise ValueError('Chu kỳ lặp không hợp lệ.')
    last=date.fromisoformat(until)
    ending=(last.strftime('%Y%m%d') if all_day else datetime.combine(last,time(23,59,59),ZoneInfo(zone)).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    return ['RRULE:FREQ='+frequency.upper()+';UNTIL='+ending]
