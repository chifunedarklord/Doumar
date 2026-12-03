"""Payment success comes from verified order status, never browser return."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import flet as ft
from screens.upgrade_screen import build_checkout


def walk(node):
    yield node
    for child in getattr(node, 'controls', []) or []:
        yield from walk(child)
    content = getattr(node, 'content', None)
    if isinstance(content, ft.Control):
        yield from walk(content)


class PaymentNoticeTests(unittest.TestCase):
    def build(self, status='paid'):
        page = SimpleNamespace(services=[], overlay=[], update=Mock(), run_task=Mock())
        order = {'order_id':'demo-order','request_id':'demo-request','amount':67000,'status':'pending',
                 'checkout_url':'https://sandbox.vnpayment.vn/test','sandbox':True}
        client = SimpleNamespace(orders=Mock(return_value=[order]), order_status=Mock(return_value={'status':status}),
                                 create_checkout=Mock(return_value=dict(order)))
        return page, order, client

    async def immediate(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)

    def test_paid_order_opens_one_success_dialog(self):
        page, order, client = self.build()
        with patch('screens.upgrade_screen.BillingClient',return_value=client), patch('screens.upgrade_screen.access_for', return_value=SimpleNamespace(source='verified',plan='plus')), patch('asyncio.to_thread',side_effect=self.immediate):
            view = build_checkout(page,SimpleNamespace(id='u'),Mock(),'plus','monthly',request_id='demo-request',payment_method='vnpay')
            check = next(c for c in walk(view) if getattr(c,'content',None)=='Kiểm tra thanh toán')
            asyncio.run(check.on_click(None))
            asyncio.run(check.on_click(None))
        dialogs = [c for c in page.overlay if isinstance(c,ft.AlertDialog)]
        self.assertEqual(len(dialogs),1)
        self.assertEqual(dialogs[0].title.value,'Thanh toán thành công')
        self.assertTrue(dialogs[0].open)
        dialogs[0].actions[0].on_click(None)
        self.assertFalse(dialogs[0].open)

    def test_pending_order_does_not_show_success(self):
        page, order, client = self.build('pending')
        with patch('screens.upgrade_screen.BillingClient',return_value=client), patch('asyncio.to_thread',side_effect=self.immediate):
            view = build_checkout(page,SimpleNamespace(id='u'),Mock(),'plus','monthly',request_id='demo-request',payment_method='vnpay')
            check = next(c for c in walk(view) if getattr(c,'content',None)=='Kiểm tra thanh toán')
            asyncio.run(check.on_click(None))
        self.assertEqual(page.overlay,[])

    def test_new_vnpay_order_starts_polling_and_unmount_cancels_it(self):
        page, order, client = self.build()
        with patch('screens.upgrade_screen.BillingClient',return_value=client), patch('asyncio.to_thread',side_effect=self.immediate):
            view = build_checkout(page,SimpleNamespace(id='u'),Mock(),'plus','monthly',payment_method='vnpay')
            create = next(c for c in walk(view) if getattr(c,'content',None)=='Tạo đơn thanh toán')
            with patch.object(page.services[0],'launch_url',new=AsyncMock()):
                asyncio.run(create.on_click(None))
        page.run_task.assert_called_once()
        view.will_unmount()
        page.run_task.return_value.cancel.assert_called_once()

    def test_polling_shows_success_after_pending_becomes_paid(self):
        page, order, client = self.build()
        client.order_status.side_effect = [{'status':'pending'}, {'status':'paid'}]
        with patch('screens.upgrade_screen.BillingClient',return_value=client), patch('screens.upgrade_screen.access_for',return_value=SimpleNamespace(source='verified',plan='plus')), patch('asyncio.to_thread',side_effect=self.immediate), patch('asyncio.sleep',new=AsyncMock()):
            view = build_checkout(page,SimpleNamespace(id='u'),Mock(),'plus','monthly',payment_method='vnpay')
            create = next(c for c in walk(view) if getattr(c,'content',None)=='Tạo đơn thanh toán')
            with patch.object(page.services[0],'launch_url',new=AsyncMock()):
                asyncio.run(create.on_click(None))
            task = page.run_task.call_args
            asyncio.run(task.args[0](*task.args[1:]))
        self.assertEqual(client.order_status.call_count,2)
        self.assertEqual(len(page.overlay),1)
        self.assertEqual(page.overlay[0].title.value,'Thanh toán thành công')

    def test_verified_payment_refreshes_subscription_navigation(self):
        page, order, client = self.build()
        callback=Mock()
        with patch('screens.upgrade_screen.BillingClient',return_value=client), patch('screens.upgrade_screen.access_for',return_value=SimpleNamespace(source='verified',plan='plus')), patch('asyncio.to_thread',side_effect=self.immediate):
            view=build_checkout(page,SimpleNamespace(id='u'),Mock(),'plus','monthly',request_id='demo-request',payment_method='vnpay',on_access_changed=callback)
            check=next(c for c in walk(view) if getattr(c,'content',None)=='Kiểm tra thanh toán')
            asyncio.run(check.on_click(None))
        callback.assert_called_once()
