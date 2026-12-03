from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from core.access import Access
from core.subscription import subscription_info, remind_expiring

NOW=datetime(2026,12,1,12,tzinfo=timezone.utc)


class SubscriptionTests(unittest.TestCase):
    def test_active_paid_and_expired_are_distinct(self):
        access=Access('pro','verified',(NOW+timedelta(days=10)).isoformat())
        self.assertTrue(subscription_info(access,NOW)['active_paid'])
        self.assertFalse(subscription_info(access,NOW+timedelta(days=11))['active_paid'])
        self.assertFalse(subscription_info(Access('pro','unavailable',access.valid_until),NOW)['active_paid'])

    def test_expiry_window_boundary(self):
        for days,expected in [(8,False),(7,True),(1,True),(0,False),(-1,False)]:
            access=Access('plus','verified',(NOW+timedelta(days=days)).isoformat())
            self.assertEqual(subscription_info(access,NOW)['remind'],expected)

    def test_reminder_is_persistent_and_new_expiry_can_notify(self):
        page=SimpleNamespace(overlay=[],update=Mock())
        user=SimpleNamespace(id='u',timezone='Asia/Ho_Chi_Minh')
        access=Access('pro','verified',(NOW+timedelta(days=5)).isoformat())
        saved={}
        with patch('core.subscription.Storage.get_memory_value',side_effect=lambda uid,kind,key,default=None:saved.get((uid,key),default)),patch('core.subscription.Storage.set_memory',side_effect=lambda uid,kind,key,value,**kw:saved.update({(uid,key):value})):
            self.assertTrue(remind_expiring(page,user,Mock(),access,NOW))
            self.assertFalse(remind_expiring(page,user,Mock(),access,NOW))
            renewed=Access('pro','verified',(NOW+timedelta(days=6)).isoformat())
            self.assertTrue(remind_expiring(page,user,Mock(),renewed,NOW))
        self.assertEqual(len(page.overlay),2)

    def test_no_notice_without_server_verified_active_subscription(self):
        page=SimpleNamespace(overlay=[],update=Mock())
        with patch('core.subscription.Storage.get_memory_value') as memory:
            self.assertFalse(remind_expiring(page,SimpleNamespace(id='u'),Mock(),Access('pro','pending'),NOW))
        memory.assert_not_called()
        self.assertEqual(page.overlay,[])

    def test_panel_shows_display_name_plan_expiry_and_renewal(self):
        import flet as ft
        from components.subscription_panel import SubscriptionPanel
        access=Access('pro','verified',(datetime.now(timezone.utc)+timedelta(days=20)).isoformat())
        user=SimpleNamespace(id='u',full_name='Bùi Đức Đoàn',username='google_technical',email='demo@example.invalid',settings={},timezone='Asia/Ho_Chi_Minh')
        navigate=Mock()
        with patch('components.subscription_panel.access_for',return_value=access):
            panel=SubscriptionPanel(SimpleNamespace(update=Mock()),user,navigate)
        labels=[c.value for c in panel.controls if isinstance(c,ft.Text)]
        self.assertIn('Bùi Đức Đoàn',labels)
        self.assertTrue(any(t.startswith('Hết hạn: ') for t in labels))
        renew=panel.controls[-1].controls[0]
        self.assertEqual(renew.content,'Gia hạn')
        renew.on_click(None)
        navigate.assert_called_once_with('plans')
