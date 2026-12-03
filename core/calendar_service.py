"""Account-scoped transactional calendar editing and recovery."""
from datetime import datetime, timedelta
import json
import uuid
from core.orm import SessionLocal, ScheduleBlockModel, AIMemoryModel, TaskModel, UserModel
from core.calendar_rules import metadata_for, validate_metadata, expand_blocks

FIELDS=('id','task_id','title','start_at','end_at','source','updated_at')

class CalendarOverlap(ValueError):
    def __init__(self, conflicts):
        self.conflicts=conflicts
        super().__init__('Lịch trùng giờ với một lịch đã lưu.')


def _account(db,uid):
    user=db.get(UserModel,uid)
    if user is None: raise ValueError('Tài khoản không tồn tại. Hãy đăng nhập lại.')
    return user

def _raw(row): return {key:getattr(row,key) for key in FIELDS}
def _memories(db,uid):
    return [{key:getattr(row,key) for key in ('memory_type','key','value','confidence','updated_at')} for row in db.query(AIMemoryModel).filter_by(user_id=uid,memory_type='preference')]
def _put(db,uid,key,value,now):
    row=db.query(AIMemoryModel).filter_by(user_id=uid,memory_type='preference',key=key).first()
    if row: row.value,row.updated_at=value,now
    else: db.add(AIMemoryModel(user_id=uid,memory_type='preference',key=key,value=value,confidence=1.0,updated_at=now))
    db.flush()
def _meta(db,uid,identifier,meta,now): _put(db,uid,'calendar_meta:'+identifier,json.dumps(meta,ensure_ascii=False),now)
def _owned(db,uid,identifier,revision=None):
    _account(db,uid)
    row=db.query(ScheduleBlockModel).filter_by(user_id=uid,id=identifier).first()
    if row is None: raise ValueError('Không tìm thấy lịch của tài khoản này.')
    if revision is not None and row.updated_at!=revision: raise ValueError('Lịch đã thay đổi. Hãy tải lại bản mới.')
    return row
def _begin(db):
    if db.bind.dialect.name=='sqlite':
        from sqlalchemy import text
        db.execute(text('BEGIN IMMEDIATE'))
def _zone(db,uid):
    user=_account(db,uid)
    return user.timezone or 'Asia/Ho_Chi_Minh'
def _rows(db,uid):
    tasks={r.id:r.status for r in db.query(TaskModel).filter_by(user_id=uid)}
    return [_raw(r) for r in db.query(ScheduleBlockModel).filter_by(user_id=uid) if not r.task_id or tasks.get(r.task_id) not in (None,'done','cancelled')]
def _overlap(db,uid,event,meta,excluded=()):
    start=datetime.fromisoformat(event['start_at'])
    # A bounded 366-day planning horizon applies equally to finite and endless series.
    last=(start.date()+timedelta(days=365)).isoformat() if meta['recurrence'] else datetime.fromisoformat(event['end_at']).date().isoformat()
    payload=[dict(memory_type='preference',key='calendar_meta:candidate',value=json.dumps(meta))]
    candidates=expand_blocks([dict(event,id='candidate')],payload,start.date().isoformat(),last,_zone(db,uid))
    rows=expand_blocks([r for r in _rows(db,uid) if r['id'] not in excluded],_memories(db,uid),start.date().isoformat(),last,_zone(db,uid))
    conflicts=[r for r in rows if any(c['start_at']<r['end_at'] and r['start_at']<c['end_at'] for c in candidates)]
    if conflicts: raise CalendarOverlap(conflicts)
def _exclude(meta,occurrence,profile_timezone):
    value=datetime.fromisoformat(occurrence)
    if value.tzinfo: raise ValueError('Lần lặp không hợp lệ.')
    if not meta.get('all_day'):
        from zoneinfo import ZoneInfo
        value=value.replace(tzinfo=ZoneInfo(profile_timezone)).astimezone(ZoneInfo(meta['timezone'])).replace(tzinfo=None)
    line='EXDATE;VALUE=DATE:'+value.strftime('%Y%m%d') if meta.get('all_day') else 'EXDATE;TZID='+meta['timezone']+':'+value.strftime('%Y%m%dT%H%M%S')
    return validate_metadata(dict(meta,recurrence=list(dict.fromkeys(meta['recurrence']+[line]))))
def _instance(db,uid,row,meta,occurrence):
    if not occurrence or not meta.get('recurrence'): raise ValueError('Cần chọn một lần trong chuỗi lịch.')
    day=datetime.fromisoformat(occurrence).date().isoformat()
    rows=expand_blocks([_raw(row)],_memories(db,uid),day,day,_zone(db,uid))
    if not any(r['occurrence_start']==datetime.fromisoformat(occurrence).isoformat() for r in rows):
        raise ValueError('Lần lặp đã thay đổi hoặc không tồn tại.')
    return next(r for r in rows if r['occurrence_start']==datetime.fromisoformat(occurrence).isoformat())

def _archive(db,uid,row,meta,now):
    value=dict(_raw(row),metadata=meta)
    _put(db,uid,'calendar_recovery:block:'+row.id,json.dumps(value,ensure_ascii=False),now)
    _put(db,uid,'calendar_deleted:block:'+row.id,now,now)
    if row.task_id: _put(db,uid,'calendar_suppressed:'+row.task_id,'deleted_schedule',now)

class CalendarService:
    @staticmethod
    def get(user_id,event_id):
        with SessionLocal() as db:
            row=_owned(db,user_id,event_id)
            return dict(_raw(row),**validate_metadata(metadata_for(_memories(db,user_id),row.id)))

    @staticmethod
    def events(user_id,start_day,end_day):
        with SessionLocal() as db:
            return expand_blocks(_rows(db,user_id),_memories(db,user_id),start_day,end_day,_zone(db,user_id))

    @staticmethod
    def save(user_id,event,event_id=None,scope='series',occurrence_start=None,expected_revision=None,allow_overlap=False):
        if scope not in ('series','occurrence'): raise ValueError('Phạm vi sửa không hợp lệ.')
        with SessionLocal.begin() as db:
            _begin(db)
            _account(db,user_id)
            now=datetime.now().astimezone().isoformat()
            row=_owned(db,user_id,event_id,expected_revision) if event_id else None
            memories=_memories(db,user_id)
            oldmeta=validate_metadata(metadata_for(memories,event_id)) if row else {}
            meta=validate_metadata({key:event.get(key,oldmeta.get(key,default)) for key,default in (('all_day',False),('recurrence',[]),('timezone',_zone(db,user_id)))})
            if scope == 'series' and meta['recurrence']:
                exceptions = [line for line in oldmeta.get('recurrence', []) if line.startswith(('EXDATE', 'RDATE'))]
                meta = validate_metadata(dict(meta, recurrence=list(dict.fromkeys(meta['recurrence'] + exceptions))))
            if meta['recurrence'] and meta['recurrence']!=oldmeta.get('recurrence'):
                from core.access import require_feature
                require_feature(user_id,'recurrence')
            start,end=datetime.fromisoformat(event['start_at']),datetime.fromisoformat(event['end_at'])
            if start.tzinfo or end.tzinfo or end<=start or end-start>timedelta(days=366): raise ValueError('Khoảng thời gian không hợp lệ.')
            if row and scope == 'series' and not oldmeta.get('series_parent'):
                exceptions = any(line.startswith(('EXDATE', 'RDATE')) for line in oldmeta.get('recurrence', []))
                overrides = any(metadata_for(memories,item['key'].removeprefix('calendar_meta:')).get('series_parent') == row.id for item in memories if item['key'].startswith('calendar_meta:'))
                structural = (start != datetime.fromisoformat(row.start_at) or end != datetime.fromisoformat(row.end_at) or meta['all_day'] != oldmeta['all_day'] or meta['timezone'] != oldmeta['timezone'] or meta['recurrence'] != oldmeta['recurrence'])
                if (exceptions or overrides) and structural:
                    raise ValueError('Chuỗi có lần đã sửa hoặc đã xóa. Hãy sửa từng lần hoặc tạo chuỗi mới để giữ các ngoại lệ.')
            if meta['all_day'] and (start.time()!=datetime.min.time() or end.time()!=datetime.min.time()): raise ValueError('Lịch cả ngày cần bắt đầu và kết thúc lúc 00:00.')
            title=str(event.get('title','')).strip()
            if not title or len(title)>500: raise ValueError('Hãy nhập tên lịch tối đa 500 ký tự.')
            task_id=event.get('task_id',row.task_id if row else None)
            if task_id:
                task=db.query(TaskModel).filter_by(id=task_id,user_id=user_id).first()
                if not task or task.status in ('done','cancelled'): raise ValueError('Công việc không còn khả dụng.')
            identifier=row.id if row else str(uuid.uuid4())
            excluded=[identifier]
            if scope=='occurrence':
                if row is None: raise ValueError('Không tìm thấy chuỗi lịch.')
                _instance(db,user_id,row,oldmeta,occurrence_start)
                _meta(db,user_id,row.id,_exclude(oldmeta,occurrence_start,_zone(db,user_id)),now)
                row.updated_at=now
                identifier=str(uuid.uuid5(uuid.NAMESPACE_URL,'calendar-instance:'+user_id+':'+row.id+':'+occurrence_start))
                if db.get(ScheduleBlockModel,identifier): raise ValueError('Lần lặp đã có bản chỉnh sửa.')
                meta=validate_metadata(dict(meta,recurrence=[],series_parent=row.id,original_start=occurrence_start))
                excluded=[] # master EXDATE already flushed into memory
                row=None
            elif oldmeta.get('series_parent'):
                meta.update({k:oldmeta[k] for k in ('series_parent','original_start')})
            fields=dict(title=title,start_at=start.isoformat(),end_at=end.isoformat(),task_id=task_id,source='manual',updated_at=now)
            if not allow_overlap: _overlap(db,user_id,fields,meta,excluded)
            if row:
                for key,value in fields.items(): setattr(row,key,value)
            else: db.add(ScheduleBlockModel(id=identifier,user_id=user_id,**fields))
            _meta(db,user_id,identifier,meta,now)
            if task_id: db.query(AIMemoryModel).filter_by(user_id=user_id,memory_type='preference',key='calendar_suppressed:'+task_id).delete()
            return identifier

    @staticmethod
    def remove(user_id,event_id,scope='series',occurrence_start=None,expected_revision=None):
        if scope not in ('series','occurrence'): raise ValueError('Phạm vi xóa không hợp lệ.')
        with SessionLocal.begin() as db:
            _begin(db)
            row=_owned(db,user_id,event_id,expected_revision)
            now=datetime.now().astimezone().isoformat()
            memories=_memories(db,user_id)
            meta=validate_metadata(metadata_for(memories,row.id))
            if scope=='occurrence':
                instance=_instance(db,user_id,row,meta,occurrence_start)
                # Archive the concrete interval, not the recurring master. The
                # EXDATE stays on the master when this independent copy returns.
                recovery_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'calendar-deleted-instance:'+user_id+':'+row.id+':'+instance['occurrence_start']))
                archived={key:instance.get(key) for key in FIELDS}
                archived['id']=recovery_id
                archived['metadata']=validate_metadata(dict(all_day=meta['all_day'],recurrence=[],timezone=meta['timezone']))
                _put(db,user_id,'calendar_recovery:occurrence:'+row.id+':'+instance['occurrence_start'],json.dumps(archived,ensure_ascii=False),now)
                _meta(db,user_id,row.id,_exclude(meta,occurrence_start,_zone(db,user_id)),now)
                row.updated_at=now
                return
            for candidate in list(db.query(ScheduleBlockModel).filter_by(user_id=user_id)):
                candidate_meta=metadata_for(memories,candidate.id)
                if candidate.id==row.id or candidate_meta.get('series_parent')==row.id:
                    _archive(db,user_id,candidate,candidate_meta,now)
                    db.delete(candidate)
                    db.query(AIMemoryModel).filter_by(user_id=user_id,memory_type='preference',key='calendar_meta:'+candidate.id).delete()

    @staticmethod
    def recovery(user_id):
        with SessionLocal() as db:
            _account(db,user_id)
            result=[]
            for row in db.query(AIMemoryModel).filter_by(user_id=user_id,memory_type='preference'):
                if not row.key.startswith('calendar_recovery:'): continue
                try:
                    value=json.loads(row.value)
                    if not isinstance(value,dict): continue
                    result.append(dict(key=row.key,title=value.get('title') or value.get('summary') or 'Lịch đã lưu',start_at=value.get('start_at'),end_at=value.get('end_at'),value=value,updated_at=row.updated_at))
                except (ValueError,TypeError): continue
            return sorted(result,key=lambda item:item['updated_at'],reverse=True)

    @staticmethod
    def restore(user_id,key,expected_updated_at,allow_overlap=False):
        if not key.startswith('calendar_recovery:'): raise ValueError('Bản phục hồi không hợp lệ.')
        with SessionLocal.begin() as db:
            _begin(db)
            _account(db,user_id)
            recovery=db.query(AIMemoryModel).filter_by(user_id=user_id,memory_type='preference',key=key).first()
            if not recovery or recovery.updated_at!=expected_updated_at: raise ValueError('Bản phục hồi đã thay đổi hoặc đã khôi phục.')
            value=json.loads(recovery.value)
            if 'start_at' not in value:
                if not isinstance(value.get('start'),dict) or not isinstance(value.get('end'),dict):
                    raise ValueError('Bản phục hồi này không chứa khoảng lịch; hãy phục hồi công việc trước.')
                from core.calendar_rules import event_fields
                start,end,meta=event_fields(value,_zone(db,user_id))
                value=dict(value,start_at=start,end_at=end,title=value.get('summary') or 'Lịch đã lưu',metadata=meta)
            meta=validate_metadata(value.get('metadata') or value.get('calendar_meta') or value.get('meta') or {})
            # Restoration creates a new independent event. The archived parent ID
            # may have been deleted or restored under another ID; never retain a
            # ghost exception link or silently attach it to unrelated newer data.
            meta.pop('series_parent', None)
            meta.pop('original_start', None)
            original=value.get('id') or key.removeprefix('calendar_recovery:block:')
            if db.get(ScheduleBlockModel,original): raise ValueError('Lịch hiện tại đã tồn tại; không ghi đè bản mới.')
            task_id=value.get('task_id')
            if task_id:
                task=db.query(TaskModel).filter_by(user_id=user_id,id=task_id).first()
                if not task or task.status in ('done','cancelled'): raise ValueError('Công việc liên kết không còn khả dụng.')
            fields={k:value.get(k) for k in ('title','start_at','end_at','task_id')}
            start,end=datetime.fromisoformat(fields['start_at']),datetime.fromisoformat(fields['end_at'])
            if start.tzinfo or end.tzinfo or end<=start: raise ValueError('Khoảng phục hồi không hợp lệ.')
            for existing in _rows(db,user_id):
                if all(existing.get(k)==fields.get(k) for k in ('title','start_at','end_at','task_id')): raise ValueError('Lịch này đã có trong dữ liệu hiện tại.')
            if not allow_overlap: _overlap(db,user_id,fields,meta)
            identifier=str(uuid.uuid4())
            now=datetime.now().astimezone().isoformat()
            db.add(ScheduleBlockModel(id=identifier,user_id=user_id,source='manual',updated_at=now,**fields))
            _meta(db,user_id,identifier,meta,now)
            db.delete(recovery)
            return identifier
