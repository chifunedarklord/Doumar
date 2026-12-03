"""Append a labelled, repeatable year of demo activity to one explicit account."""
import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime,time,timedelta
import json
from pathlib import Path
import sqlite3
import sys
import uuid
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
TAG='demo-year-v1'
TITLES=['Lập kế hoạch học tập','Thiết kế giao diện','Viết báo cáo tiến độ','Kiểm thử ứng dụng','Đọc tài liệu chuyên ngành','Ôn tập kiến thức','Chuẩn bị bài thuyết trình','Tập thể dục','Tổng hợp ghi chú','Rà soát công việc trong ngày','Thực hành lập trình','Nghiên cứu đề tài','Hoàn thiện bài tập','Chuẩn bị nội dung cuộc họp','Sắp xếp tài liệu']
def identifier(uid,key):return str(uuid.uuid5(uuid.NAMESPACE_URL,f'taskflow:{TAG}:{uid}:{key}'))
def generate(uid,now):
    from core.models import Task
    tasks=[];sessions=[]
    for offset in range(365):
        day=now.date()-timedelta(days=364-offset)
        for slot in range(3+offset%3):
            start=datetime.combine(day,time(8+slot*2));minutes=[30,45,60,50,40][slot]
            finish=start+timedelta(minutes=minutes)
            status=('done','todo','in_progress','cancelled','done')[(offset+slot)%5]
            if finish>now and status=='done':status='todo'
            stamp=finish if status in ('done','cancelled') else min(start+timedelta(minutes=10),now)
            created=min(start,now)
            if stamp>now:stamp=now
            tid=identifier(uid,day.isoformat()+':'+str(slot))
            children=[dict(id=identifier(uid,tid+':'+str(i)),title=text,status='done' if status=='done' or (status=='in_progress' and i==0) else 'todo',done=status=='done' or (status=='in_progress' and i==0)) for i,text in enumerate(['Chuẩn bị nội dung','Thực hiện và kiểm tra'])]
            task=Task(id=tid,user_id=uid,title=TITLES[(offset*3+slot)%len(TITLES)]+' · '+day.strftime('%d/%m/%Y'),description='Dữ liệu minh họa cho buổi demo TaskFlow.',notes='Công việc mẫu; có thể tìm bằng nhãn Demo.',tags=['Demo',TAG],category=['education','work','personal','health'][slot%4],priority=['high','medium','low'][(offset+slot)%3],status=status,start_date=day.isoformat(),due_date=day.isoformat(),due_time=(start+timedelta(hours=1)).strftime('%H:%M'),estimated_minutes=minutes,actual_minutes=minutes if status=='done' else 0,subtasks=children,created_at=created.isoformat(),updated_at=stamp.isoformat(),completed_at=finish.isoformat() if status=='done' else None)
            tasks.append(task)
            if status=='done':sessions.append(dict(id=identifier(uid,tid+':focus'),user_id=uid,task_id=tid,started_at=start.isoformat(),ended_at=finish.isoformat(),duration_minutes=minutes,focus_quality=6+(offset+slot)%5,interruptions=offset%3,notes='Phiên tập trung minh họa · Demo'))
    return tasks,sessions

def seed(db,uid,now):
    from core.orm import TaskModel,WorkSessionModel,UserModel
    if db.get(UserModel,uid) is None:raise ValueError('Không tìm thấy tài khoản.')
    tasks,sessions=generate(uid,now)
    existing={row[0] for row in db.query(TaskModel.id)}
    existing_sessions={row[0] for row in db.query(WorkSessionModel.id)}
    added=[t for t in tasks if t.id not in existing]
    for task in added:db.add(TaskModel(**asdict(task)))
    added_sessions=[s for s in sessions if s['id'] not in existing_sessions and s['task_id'] not in existing]
    for session in added_sessions:db.add(WorkSessionModel(**session))
    return dict(start=(now.date()-timedelta(days=364)).isoformat(),end=now.date().isoformat(),days=365,tasks=len(tasks),added=len(added),sessions_added=len(added_sessions),statuses=dict(Counter(t.status for t in tasks)))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--user-id',required=True);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    from core.orm import engine,SessionLocal,UserModel
    with SessionLocal() as db:
        user=db.get(UserModel,args.user_id)
        if not user:raise ValueError('Không tìm thấy tài khoản.')
        now=datetime.now(ZoneInfo(user.timezone or 'Asia/Ho_Chi_Minh')).replace(tzinfo=None)
        print('Tài khoản:',user.full_name or user.username)
    if not args.apply:
        tasks,sessions=generate(args.user_id,now)
        print(json.dumps(dict(tasks=len(tasks),days=365,sessions=len(sessions),statuses=dict(Counter(t.status for t in tasks))),ensure_ascii=False));return
    if engine.dialect.name!='sqlite':raise ValueError('Công cụ demo này chỉ hỗ trợ SQLite cục bộ.')
    backups=ROOT/'data'/'backups';backups.mkdir(exist_ok=True)
    backup=backups/('before-demo-year-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.db')
    with sqlite3.connect(engine.url.database) as src,sqlite3.connect(backup) as dst:src.backup(dst)
    with SessionLocal.begin() as db:result=seed(db,args.user_id,now)
    print('Bản sao lưu:',backup);print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
