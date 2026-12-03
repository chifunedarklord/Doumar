"""Revision-checked batch commands with honest per-task outcomes."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
import logging
from core.services import TaskService,ProjectService

log=logging.getLogger(__name__)


def apply_bulk(user_id,revisions,action,project_id=None):
    if not user_id or not isinstance(revisions,dict) or len(revisions)>500:
        raise ValueError('Chọn tối đa 500 công việc của tài khoản hiện tại.')
    if action not in ('complete','project','trash'):
        raise ValueError('Thao tác không hợp lệ.')
    if action=='project':
        from core.access import require_feature
        require_feature(user_id,'projects')
        if project_id and project_id not in {p.id for p in ProjectService.get_projects(user_id)}:
            raise ValueError('Dự án không còn tồn tại hoặc không thuộc tài khoản này.')
    current={t.id:t for t in TaskService.get_tasks(user_id) if t.user_id==user_id}
    result={'succeeded':[],'failed':{}}
    for task_id,revision in revisions.items():
        try:
            task=current.get(task_id)
            if task is None:
                raise ValueError('Công việc không còn tồn tại hoặc không thuộc tài khoản này.')
            if not isinstance(revision,str) or task.updated_at!=revision:
                raise ValueError('Công việc đã thay đổi. Bỏ chọn rồi chọn lại bản mới.')
            if action=='trash':
                TaskService.delete_task(task_id,user_id=user_id,expected_revision=revision,block_if_focused=True)
            elif action=='complete':
                if task.status=='cancelled':
                    raise ValueError('Công việc đã hủy. Hãy khôi phục trước khi hoàn thành.')
                if task.status!='done':
                    children=deepcopy(task.subtasks)
                    now=datetime.now().isoformat()
                    for child in children:
                        child.update(status='done',done=True,completed_at=child.get('completed_at') or now)
                    TaskService.save_task(replace(task,status='done',completed_at=now,subtasks=children),expected_revision=revision,block_if_focused=True)
            elif task.project_id!=(project_id or None):
                TaskService.save_task(replace(task,project_id=project_id or None),expected_revision=revision)
            result['succeeded'].append(task_id)
        except ValueError as exc:
            result['failed'][task_id]=str(exc)
        except Exception:
            log.exception('Bulk task action failed')
            result['failed'][task_id]='Không lưu được công việc. Hãy thử lại.'
    return result
