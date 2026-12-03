import unittest
from unittest.mock import patch
from core.models import Task,Project
from core.workspace_search import search_workspace


class SearchTests(unittest.TestCase):
    def test_searches_notes_children_and_project_descriptions(self):
        tasks=[Task(id='a',user_id='u',title='Báo cáo',notes='Gửi đối tác',subtasks=[{'id':'s','title':'Tổng hợp','description':'Số liệu doanh thu'}]),
               Task(id='foreign',user_id='other',title='Gửi đối tác')]
        projects=[Project(id='p',name='Công ty',description='Khách hàng miền Bắc')]
        with patch('core.workspace_search.TaskService.get_tasks',return_value=tasks),patch('core.workspace_search.ProjectService.get_projects',return_value=projects):
            result=search_workspace('u','gui doi tac')
            self.assertEqual([h['task_id'] for h in result['items']],['a'])
            result=search_workspace('u','DOANH THU')
            self.assertEqual(result['items'][0]['subtask_id'],'s')
            result=search_workspace('u','miền bắc')
            self.assertEqual(result['items'][0]['project_id'],'p')

    def test_empty_query_does_not_load_private_data(self):
        with patch('core.workspace_search.TaskService.get_tasks') as tasks:
            self.assertEqual(search_workspace('u','  ')['items'],[])
        tasks.assert_not_called()

    def test_limit_counts_total_and_matches_across_fields(self):
        tasks=[Task(id=str(i),user_id='u',title='Báo cáo',notes='hàng tháng') for i in range(5)]
        with patch('core.workspace_search.TaskService.get_tasks',return_value=tasks),patch('core.workspace_search.ProjectService.get_projects',return_value=[]):
            r=search_workspace('u','bao thang',limit=2)
        self.assertEqual(r['total'],5)
        self.assertEqual(len(r['items']),2)
