"""Account-scoped search of tasks, child steps, notes and projects."""
import unicodedata
from core.services import TaskService,ProjectService


def folded(value):
    return ''.join(c for c in unicodedata.normalize('NFD',str(value or '').casefold().replace('đ','d'))
                   if unicodedata.category(c)!='Mn')


def excerpt(fields,tokens):
    value=next((str(v) for v in fields if v and any(t in folded(v) for t in tokens)),'')
    positions=[folded(value).find(t) for t in tokens if t in folded(value)]
    start=max(0,min(positions,default=0)-40)
    return ('…' if start else '')+value[start:start+160].replace('\n',' ')+('…' if len(value)>start+160 else '')


def search_workspace(user_id,query,limit=100):
    query=(query or '').strip()
    if not user_id:
        raise ValueError('Hãy đăng nhập để tìm kiếm.')
    if len(query)>200:
        raise ValueError('Từ khóa tối đa 200 ký tự.')
    tokens=folded(query).split()
    if not tokens:
        return {'items':[],'total':0}
    if not isinstance(limit,int) or not 1<=limit<=200:
        raise ValueError('Giới hạn kết quả không hợp lệ.')
    hits=[]
    def matches(fields):
        haystack=folded(' '.join(str(v or '') for v in fields))
        return all(t in haystack for t in tokens)
    for task in TaskService.get_tasks(user_id):
        if task.user_id!=user_id:
            continue
        fields=[task.title,task.description,task.notes,' '.join(task.tags)]
        if matches(fields):
            hits.append(dict(kind='task',id=task.id,task_id=task.id,title=task.title,
                             subtitle=excerpt(fields[1:],tokens),status=task.status))
        for index,child in enumerate(task.subtasks):
            fields=[child.get('title'),child.get('description'),child.get('notes')]
            if matches(fields):
                hits.append(dict(kind='subtask',id=child.get('id') or f'{task.id}:{index}',task_id=task.id,
                                 subtask_id=child.get('id'),title=child.get('title') or 'Việc nhỏ',
                                 subtitle=' · '.join(value for value in (task.title,excerpt(fields[1:],tokens)) if value),status=child.get('status','todo')))
    for project in ProjectService.get_projects(user_id):
        if getattr(project,'user_id','') not in ('',user_id):
            continue
        fields=[project.name,project.description]
        if matches(fields):
            hits.append(dict(kind='project',id=project.id,project_id=project.id,title=project.name,
                             subtitle=excerpt(fields[1:],tokens)))
    hits.sort(key=lambda h:(0 if folded(h['title']).startswith(folded(query)) else 1,h['kind'],folded(h['title']),h['id']))
    return {'items':hits[:limit],'total':len(hits)}
