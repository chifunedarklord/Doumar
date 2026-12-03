"""Pure, date-bounded task and focus reporting; no inferred AI scores."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo('Asia/Ho_Chi_Minh')


def local_stamp(value, zone=ZONE):
    if not value:
        return None
    try:
        result = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return result.astimezone(zone).replace(tzinfo=None) if result.tzinfo else result
    except (ValueError, TypeError):
        return None


def deadline(task):
    if not task.due_date:
        return None
    try:
        return datetime.fromisoformat(task.due_date + 'T' + (task.due_time or '23:59:59.999999'))
    except ValueError:
        return None


def calendar_bounds(period,anchor):
    selected=date.fromisoformat(anchor) if isinstance(anchor,str) else anchor
    if period=='day':
        return selected,selected+timedelta(days=1),selected-timedelta(days=1)
    if period=='month':
        start=selected.replace(day=1)
        end=(start.replace(day=28)+timedelta(days=4)).replace(day=1)
        return start,end,(start-timedelta(days=1)).replace(day=1)
    if period=='year':
        return date(selected.year,1,1),date(selected.year+1,1,1),date(selected.year-1,1,1)
    raise ValueError('Kỳ báo cáo không hợp lệ.')


def summarize_report(tasks, projects, sessions, days=7, now=None, timezone="Asia/Ho_Chi_Minh",period=None,anchor=None):
    if days not in (1, 7, 30):
        raise ValueError('Kỳ báo cáo không hợp lệ.')
    try:
        zone = ZoneInfo(timezone)
    except (ValueError, KeyError, TypeError):
        zone = ZONE
    def stamp(value):
        return local_stamp(value, zone)
    now = now or datetime.now(zone)
    if now.tzinfo:
        now = now.astimezone(zone).replace(tzinfo=None)
    today = now.date()
    start = datetime.combine(today-timedelta(days=days-1), time.min)
    previous = start-timedelta(days=days)
    end=datetime.combine(today+timedelta(days=1),time.min)
    if period:
        first,last,before=calendar_bounds(period,anchor or today)
        start,end,previous=(datetime.combine(d,time.min) for d in (first,last,before))
        days=(end-start).days
    cutoff=min(end,now)
    scoped=tasks
    if period:
        scoped=[t for t in tasks if any(value is not None and start<=value<end for value in (deadline(t),stamp(t.created_at),stamp(t.completed_at)))]
    daily = {start.date()+timedelta(days=i): {'completed':0, 'minutes':0.0} for i in range(days)}
    completed, previous_completed = [], []
    active = [t for t in scoped if t.status not in ('done','cancelled')]
    due = [t for t in tasks if t.status != 'cancelled' and deadline(t) and start<=deadline(t)<end]
    on_time = [t for t in due if t.status == 'done' and stamp(t.completed_at)
               and stamp(t.completed_at) <= min(deadline(t), cutoff) and stamp(t.completed_at)<end]
    for task in tasks:
        completed_stamp = stamp(task.completed_at)
        if task.status != 'done' or not completed_stamp:
            continue
        if start <= completed_stamp <= now and completed_stamp<end:
            completed.append(task)
            daily[completed_stamp.date()]['completed'] += 1
        elif previous <= completed_stamp < start and completed_stamp<=now:
            previous_completed.append(task)
    overdue = sorted([t for t in active if deadline(t) and deadline(t) < now], key=lambda t: deadline(t))
    upcoming = sorted([t for t in active if deadline(t) and now <= deadline(t)
                       and deadline(t).date() <= today+timedelta(days=7)], key=lambda t: deadline(t))
    session_count, quality = 0, []
    for session in sessions:
        begin, finish = stamp(session.get('started_at')), stamp(session.get('ended_at'))
        if not begin or not finish or finish <= begin:
            continue
        left, right = max(begin,start), min(finish,cutoff)
        if right <= left:
            continue
        minutes = max(0, float(session.get('duration_minutes') or 0))
        if not minutes:
            continue
        # Preserve recorded duration and apportion it over a session crossing days.
        ratio = minutes / (finish-begin).total_seconds()
        cursor = left
        while cursor < right:
            segment_end = min(right,datetime.combine(cursor.date()+timedelta(days=1),time.min))
            daily[cursor.date()]['minutes'] += (segment_end-cursor).total_seconds()*ratio
            cursor = segment_end
        session_count += 1
        score = session.get('focus_quality')
        if isinstance(score, (float,int)) and 1 <= score <= 10:
            quality.append(score)
    statuses = {key:sum(t.status==key for t in scoped) for key in ('todo','in_progress','done','cancelled')}
    priorities = {key:sum(t.priority==key for t in active) for key in ('high','medium','low')}
    names = {p.id:p.name for p in projects}
    grouped = {}
    for task in scoped:
        if task.status == 'cancelled':
            continue
        key = task.project_id or ''
        group = grouped.setdefault(key,{'id':key,'name':names.get(key,'Dự án đã gỡ' if key else 'Chưa có dự án'),'total':0,'done':0})
        group['total'] += 1
        group['done'] += task.status == 'done'
    chart=[dict(day=day,**values) for day,values in daily.items()]
    if period=='year':
        chart=[dict(day=date(start.year,month,1),completed=sum(v['completed'] for d,v in daily.items() if d.month==month),minutes=sum(v['minutes'] for d,v in daily.items() if d.month==month),label=f'T{month}') for month in range(1,13)]
    return dict(timezone=str(zone),start=start.date(),end=(end-timedelta(days=1)).date(),days=days,total=len(scoped),active=len(active),completed=len(completed),chart=chart,
                previous_completed=len(previous_completed),overdue_count=len(overdue),overdue=overdue,upcoming=upcoming,
                due_count=len(due),due_done=sum(t.status=='done' and (stamp(t.completed_at) is None or (stamp(t.completed_at)<=now and stamp(t.completed_at)<end)) for t in due),
                on_time_count=len(on_time),on_time_rate=round(len(on_time)/len(due)*100) if due else None,
                daily=[dict(day=day,**values) for day,values in daily.items()],statuses=statuses,priorities=priorities,
                projects=sorted(grouped.values(),key=lambda g:(-g['total'],g['name'].casefold())),
                focus_minutes=round(sum(d['minutes'] for d in daily.values()),1),session_count=session_count,
                focus_quality=round(sum(quality)/len(quality),1) if quality else None)
