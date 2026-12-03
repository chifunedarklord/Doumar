"""Readable HTTP errors never imply a verified payment or overwrite an order."""
import io
import json
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError
from core.billing import BillingClient,BillingError

class BillingErrorTests(unittest.TestCase):
    def test_server_error_message_is_preserved(self):
        body=json.dumps({'error':'Chưa kiểm tra được với cổng thanh toán. Đơn và dữ liệu vẫn được giữ; hãy thử lại.'}).encode()
        error=HTTPError('https://api.example.invalid/v1/billing/checkouts/test',503,'Unavailable',{},io.BytesIO(body))
        client=BillingClient('https://api.example.invalid','test-token')
        with patch('core.billing.build_opener') as opener:
            opener.return_value.open.side_effect=error
            with self.assertRaisesRegex(BillingError,'Đơn và dữ liệu vẫn được giữ'):
                client._request('GET','/v1/billing/checkouts/test')
    def test_conflict_reports_existing_order_instead_of_connection_failure(self):
        message='Bạn có một đơn đang chờ. Mở Lịch sử giao dịch để hoàn tất hoặc kiểm tra đơn đó trước.'
        error=HTTPError('https://api.example.invalid/test',409,'Conflict',{},io.BytesIO(json.dumps({'error':message}).encode()))
        client=BillingClient('https://api.example.invalid','test-token')
        with patch('core.billing.build_opener') as opener:
            opener.return_value.open.side_effect=error
            with self.assertRaisesRegex(BillingError,'một đơn đang chờ'):client._request('POST','/test',{})
    def test_non_json_error_does_not_expose_html(self):
        error=HTTPError('https://api.example.invalid/test',502,'Bad gateway',{},io.BytesIO(b'<html>private server info</html>'))
        client=BillingClient('https://api.example.invalid','test-token')
        with patch('core.billing.build_opener') as opener:
            opener.return_value.open.side_effect=error
            with self.assertRaises(BillingError) as found:client._request('GET','/test')
        self.assertNotIn('private server info',str(found.exception))

class CheckoutResumeTests(unittest.TestCase):
    def test_each_vnpay_click_creates_fresh_request(self):
        import asyncio
        from types import SimpleNamespace
        import flet as ft
        from screens.upgrade_screen import build_checkout
        page=SimpleNamespace(services=[],update=lambda:None,run_task=Mock())
        calls=[]
        order={'account_id':'u','order_id':'order','request_id':'original-request','plan':'pro','cycle':'monthly','payment_method':'vnpay','status':'pending','amount':399000,'currency':'VND','sandbox':True,'checkout_url':'https://sandbox.vnpayment.vn/test'}
        def create_checkout(*args):
            calls.append(args)
            return dict(order, order_id=args[-1], request_id=args[-1],
                        checkout_url='https://sandbox.vnpayment.vn/test?ref='+args[-1])
        fake=SimpleNamespace(orders=lambda uid:[order],create_checkout=create_checkout)
        def walk(node):
            yield node
            for child in getattr(node,'controls',[]) or []:yield from walk(child)
            content=getattr(node,'content',None)
            if isinstance(content,ft.Control):yield from walk(content)
        async def immediate(fn,*args,**kwargs):return fn(*args,**kwargs)
        with patch('screens.upgrade_screen.BillingClient',return_value=fake):
            view=build_checkout(page,SimpleNamespace(id='u'),lambda *a,**k:None,'pro','monthly',request_id='new-attempt',payment_method='vnpay')
            create=next(c for c in walk(view) if getattr(c,'content',None)=='Tạo đơn thanh toán')
            with patch('asyncio.to_thread',side_effect=immediate), patch.object(page.services[0], 'launch_url', new=AsyncMock()) as launch:
                asyncio.run(create.on_click(None))
                self.assertFalse(create.disabled)
                asyncio.run(create.on_click(None))
                self.assertEqual(launch.await_count, 2)
                self.assertNotEqual(launch.await_args_list[0].args, launch.await_args_list[1].args)
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0][-1], 'original-request')
        self.assertNotEqual(calls[0][-1], calls[1][-1])

    def test_history_can_check_old_order_without_creating_new_one(self):
        import asyncio
        from types import SimpleNamespace
        from screens.upgrade_screen import build_checkout
        old = {'order_id':'old-order','request_id':'old-request','amount':67000,'status':'pending'}
        fake = SimpleNamespace(orders=lambda uid:[old], order_status=Mock(return_value={'status':'pending'}),
                               create_checkout=Mock())
        page = SimpleNamespace(services=[],update=lambda:None,run_task=Mock())
        with patch('screens.upgrade_screen.BillingClient',return_value=fake):
            view = build_checkout(page,SimpleNamespace(id='u'),lambda *a,**k:None,'plus','monthly',request_id='old-request',payment_method='vnpay')
            check = next(c for row in view.controls for c in (getattr(row, 'controls', []) or []) if getattr(c, 'content', None) == 'Kiểm tra thanh toán')
            self.assertFalse(check.disabled)
            async def immediate(fn, *args, **kwargs):
                return fn(*args, **kwargs)
            with patch('asyncio.to_thread', side_effect=immediate):
                asyncio.run(check.on_click(None))
            fake.order_status.assert_called_once_with('u','old-order')
            fake.create_checkout.assert_not_called()

class VnpayAvailabilityTests(unittest.TestCase):
    def test_unsigned_error_is_not_reported_as_bad_payment_signature(self):
        from server.vnpay import status
        import os
        order={'provider':'ref','created':1795770000,'amount':399000}
        with patch.dict(os.environ,{'VNPAY_TMN_CODE':'TEST','VNPAY_HASH_SECRET':'private'}),patch('server.payments.request',return_value={'vnp_ResponseCode':'99','vnp_Message':'Unexpected error'}):
            with self.assertRaisesRegex(ValueError,'tạm thời'):status(order)
