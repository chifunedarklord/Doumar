"""VNPAY 2.1.0 sandbox only. Secrets never leave the API process."""
import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, urlencode
from zoneinfo import ZoneInfo
from core.billing import https_url

CHECKOUT_URL = 'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html'
QUERY_URL = 'https://sandbox.vnpayment.vn/merchant_webapi/api/transaction'
ZONE = ZoneInfo('Asia/Ho_Chi_Minh')


class VnpayUnavailable(ValueError):
    """A provider error is not a signed transaction-status response."""


def configured():
    return all(os.getenv(k) for k in ('VNPAY_TMN_CODE', 'VNPAY_HASH_SECRET', 'TASKFLOW_PUBLIC_URL'))


def signature(data):
    encoded = urlencode(sorted((k, str(v)) for k, v in data.items()
        if k.startswith('vnp_') and k not in ('vnp_SecureHash', 'vnp_SecureHashType') and v is not None and str(v) != ''))
    return _hmac(encoded)


def _hmac(value):
    return hmac.new(os.environ['VNPAY_HASH_SECRET'].encode(), value.encode(), hashlib.sha512).hexdigest()


def verify(data):
    if not configured() or data.get('vnp_TmnCode') != os.environ['VNPAY_TMN_CODE']:
        return False
    provided = data.get('vnp_SecureHash', '')
    return isinstance(provided, str) and hmac.compare_digest(signature(data), provided.lower())


def parse_callback(query):
    pairs = parse_qsl(query, keep_blank_values=True, max_num_fields=64)
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError('Trùng tham số callback.')
    return dict(pairs)


def create(order):
    if not configured():
        raise ValueError('Chưa cấu hình VNPAY Sandbox.')
    public = https_url(os.environ['TASKFLOW_PUBLIC_URL']).rstrip('/')
    created = datetime.fromtimestamp(order['created'], ZONE)
    fields = {'vnp_Version': '2.1.0', 'vnp_Command': 'pay', 'vnp_TmnCode': os.environ['VNPAY_TMN_CODE'],
        'vnp_Amount': str(order['amount'] * 100), 'vnp_CurrCode': 'VND',
        'vnp_TxnRef': uuid.UUID(order['id']).hex, 'vnp_OrderInfo': 'Doumar ' + order['plan'],
        'vnp_OrderType': 'other', 'vnp_Locale': 'vn', 'vnp_ReturnUrl': public + '/payment-return',
        'vnp_IpAddr': '127.0.0.1', 'vnp_CreateDate': created.strftime('%Y%m%d%H%M%S'),
        'vnp_ExpireDate': (created + timedelta(minutes=15)).strftime('%Y%m%d%H%M%S')}
    fields['vnp_SecureHash'] = signature(fields)
    return {'provider': fields['vnp_TxnRef'], 'checkout_url': CHECKOUT_URL + '?' + urlencode(sorted(fields.items())),
        'sandbox': True, 'expires_at': (created + timedelta(minutes=15)).isoformat()}


def status(order):
    from server.payments import request
    import json
    fields = {'vnp_RequestId': uuid.uuid4().hex, 'vnp_Version': '2.1.0', 'vnp_Command': 'querydr',
        'vnp_TmnCode': os.environ['VNPAY_TMN_CODE'], 'vnp_TxnRef': order['provider'],
        'vnp_TransactionDate': datetime.fromtimestamp(order['created'], ZONE).strftime('%Y%m%d%H%M%S'),
        'vnp_CreateDate': datetime.now(ZONE).strftime('%Y%m%d%H%M%S'),
        'vnp_IpAddr': '127.0.0.1', 'vnp_OrderInfo': 'Truy van Doumar'}
    keys = ('RequestId', 'Version', 'Command', 'TmnCode', 'TxnRef', 'TransactionDate', 'CreateDate', 'IpAddr', 'OrderInfo')
    fields['vnp_SecureHash'] = _hmac('|'.join(fields['vnp_' + k] for k in keys))
    result = request(QUERY_URL, {'Content-Type': 'application/json'}, json.dumps(fields).encode())
    if not isinstance(result, dict):
        raise VnpayUnavailable('VNPAY Sandbox tạm thời chưa trả được trạng thái. Đơn đang chờ được giữ nguyên.')
    if result.get('vnp_ResponseCode') != '00' and not result.get('vnp_SecureHash'):
        raise VnpayUnavailable('VNPAY Sandbox tạm thời chưa trả được trạng thái. Đơn đang chờ được giữ nguyên; hãy thử lại sau.')
    response_keys = ('ResponseId', 'Command', 'ResponseCode', 'Message', 'TmnCode', 'TxnRef', 'Amount',
        'BankCode', 'PayDate', 'TransactionNo', 'TransactionType', 'TransactionStatus', 'OrderInfo', 'PromotionCode', 'PromotionAmount')
    expected = _hmac('|'.join(str(result.get('vnp_' + k) or '') for k in response_keys))
    if not hmac.compare_digest(expected, result.get('vnp_SecureHash', '').lower()):
        raise ValueError('Chữ ký truy vấn VNPAY không hợp lệ.')
    if result.get('vnp_TmnCode') != os.environ['VNPAY_TMN_CODE'] or result.get('vnp_TxnRef') != order['provider']:
        raise ValueError('Truy vấn VNPAY không khớp đơn.')
    if result.get('vnp_ResponseCode') != '00':
        return 'pending'
    if int(result.get('vnp_Amount', '0')) != order['amount'] * 100:
        raise ValueError('Số tiền VNPAY không khớp.')
    state = result.get('vnp_TransactionStatus')
    return 'paid' if state == '00' else 'failed' if state in ('02', '03', '04', '05', '06', '07', '09') else 'pending'
