"""Execution slots created explicitly by the task editor, inside the task transaction."""
from datetime import date,datetime
import uuid
from core.orm import ScheduleBlockModel,UserModel,AIMemoryModel


def editor_block_id(user_id,task_id):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'doumar-editor-slot:'+user_id+':'+task_id))


def execution_times(execution):
    if not isinstance(execution,dict) or type(execution.get('enabled')) is not bool:
        raise ValueError('Lựa chọn lên lịch không hợp lệ.')
    if not execution['enabled']:
        return None
    for key,label in [('date','ngày thực hiện'),('start','giờ bắt đầu'),('end','giờ kết thúc')]:
        if not isinstance(execution.get(key),str) or not execution[key].strip():
            raise ValueError('Hãy chọn '+label+' để đưa công việc lên lịch.')
    try:
        day=date.fromisoformat(execution['date'])
        if day.isoformat()!=execution['date']:
            raise ValueError()
        start=datetime.strptime(execution['start'],'%H:%M').time()
        end=datetime.strptime(execution['end'],'%H:%M').time()
    except ValueError as exc:
        raise ValueError('Ngày hoặc giờ thực hiện không hợp lệ. Hãy chọn lại từ bộ chọn.') from exc
    begin,finish=datetime.combine(day,start),datetime.combine(day,end)
    if finish<=begin:
        raise ValueError('Giờ kết thúc phải sau giờ bắt đầu trong cùng ngày.')
    return begin,finish


def apply_editor_schedule(db,task,execution):
    times=execution_times(execution)
    account=db.query(UserModel).filter_by(id=task.user_id).with_for_update().first()
    if account is None:
        raise ValueError('Không tìm thấy tài khoản hiện tại.')
    block_id=editor_block_id(task.user_id,task.id)
    block=db.get(ScheduleBlockModel,block_id)
    if block and (block.user_id!=task.user_id or block.task_id!=task.id):
        raise ValueError('Lịch không thuộc công việc của tài khoản hiện tại.')
    if times is None:
        if block:
            if task.start_date == block.start_at[:10]:
                remaining=db.query(ScheduleBlockModel).filter(
                    ScheduleBlockModel.user_id==task.user_id, ScheduleBlockModel.task_id==task.id,
                    ScheduleBlockModel.id!=block_id).all()
                task.start_date=min((item.start_at[:10] for item in remaining),default=None)
            from core.workspace import _archive_calendar_block
            _archive_calendar_block(db,task.user_id,block)
            db.delete(block)
        return
    begin,finish=times
    if task.due_date and finish>datetime.fromisoformat(task.due_date+'T'+(task.due_time or '23:59:59')):
        raise ValueError('Giờ thực hiện vượt hạn hoàn thành. Hãy đổi giờ thực hiện hoặc hạn chót.')
    existing=db.query(ScheduleBlockModel).filter_by(user_id=task.user_id).all()
    if any(row.id!=block_id and begin<datetime.fromisoformat(row.end_at) and datetime.fromisoformat(row.start_at)<finish for row in existing):
        raise ValueError('Giờ thực hiện trùng lịch đã lưu. Hãy chọn khoảng giờ trống khác.')
    if block is None:
        block=ScheduleBlockModel(id=block_id,user_id=task.user_id,task_id=task.id)
        db.add(block)
    block.title=task.title
    block.start_at=begin.isoformat()
    block.end_at=finish.isoformat()
    block.source='manual'
    block.updated_at=datetime.now().astimezone().isoformat()
    task.start_date=begin.date().isoformat()
    db.query(AIMemoryModel).filter(AIMemoryModel.user_id==task.user_id,
        AIMemoryModel.memory_type=='preference',AIMemoryModel.key.in_(
            ['calendar_suppressed:'+task.id,'calendar_deleted:block:'+block_id])).delete(synchronize_session=False)
