"""Opt-in two-way synchronization of a dedicated app-created Google calendar.

All OAuth secrets and refresh tokens stay on the server. External calls happen
outside workspace transactions; revision checks protect concurrent desktop edits.
"""
import hashlib
import json
import os
import secrets
import time
import uuid
from copy import deepcopy
from datetime import datetime, date, timedelta, timezone
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
from core.billing import NoRedirect, https_url
from core.models import Task
from core.calendar_rules import metadata_for, put_metadata, event_fields, google_fields
from dataclasses import asdict
from core.snapshot import validate_snapshot
from server.store import digest

SCOPE = 'https://www.googleapis.com/auth/calendar.app.created'


class GoogleError(ValueError):
    def __init__(self, message, status=0):
        self.status = status
        super().__init__(message)


def configured():
    return all(os.getenv(key) for key in ('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_REDIRECT_URI', 'TASKFLOW_TOKEN_ENCRYPTION_KEY'))


def cipher():
    from cryptography.fernet import Fernet
    try:
        return Fernet(os.environ['TASKFLOW_TOKEN_ENCRYPTION_KEY'].encode())
    except (KeyError, ValueError):
        raise GoogleError('Chưa cấu hình khóa mã hóa OAuth trên máy chủ.')


def http(method, url, data=None, token=None, etag=None, form=False):
    https_url(url)
    headers = {'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if etag:
        headers['If-Match'] = etag
    body = None
    if data is not None:
        body = urlencode(data).encode() if form else json.dumps(data).encode()
        headers['Content-Type'] = 'application/x-www-form-urlencoded' if form else 'application/json'
    try:
        with build_opener(NoRedirect()).open(Request(url, method=method, data=body, headers=headers), timeout=20) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise GoogleError('Phản hồi Google quá lớn.')
            return json.loads(raw) if raw else {}
    except HTTPError as exc:
        reason = ''
        try:
            error = json.loads(exc.read(4096)).get('error', '')
            if isinstance(error, str):
                reason = error
            elif isinstance(error, dict):
                reason = next((item.get('reason', '') for item in error.get('details', [])
                    if isinstance(item, dict) and item.get('reason')), error.get('status', ''))
        except (ValueError, AttributeError, OSError):
            pass
        messages = {
            'invalid_grant': 'Mã cấp quyền Google đã hết hạn hoặc đã sử dụng. Quay lại Doumar và bắt đầu liên kết mới.',
            'invalid_client': 'Google chưa chấp nhận cấu hình OAuth. Kiểm tra Client ID và Client secret trên máy chủ.',
            'access_denied': 'Bạn chưa chấp thuận quyền Google cần thiết. Quay lại Doumar và liên kết lại.',
            'SERVICE_DISABLED': 'Google Calendar API chưa được bật cho dự án OAuth. Hãy bật API rồi liên kết lại.',
            'ACCESS_TOKEN_SCOPE_INSUFFICIENT': 'Google chưa cấp đủ quyền. Hãy liên kết lại và chấp thuận quyền Calendar cùng email tài khoản.',
        }
        message = messages.get(reason, 'Google chưa chấp nhận yêu cầu (HTTP ' + str(exc.code) + '). Hãy kiểm tra quyền đã cấp hoặc thử lại.')
        raise GoogleError(message, exc.code) from exc
    except (URLError, OSError, ValueError) as exc:
        if isinstance(exc, GoogleError):
            raise
        raise GoogleError('Chưa kết nối được Google Calendar. Dữ liệu hiện có vẫn được giữ.') from exc


def _hash(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


def event_hash(event):
    def instant(value):
        if value.get('dateTime'):
            moment = datetime.fromisoformat(value['dateTime'].replace('Z', '+00:00'))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=ZoneInfo(value.get('timeZone', 'UTC')))
            return moment.astimezone(timezone.utc).isoformat()
        return value.get('date')
    reminders = event.get('reminders', {})
    return _hash({'title': event.get('summary', ''), 'description': event.get('description', ''),
        'start': instant(event.get('start', {})), 'end': instant(event.get('end', {})),
        'series_timezone': event.get('start', {}).get('timeZone') if event.get('recurrence') else None,
        'recurrence': event.get('recurrence', []), 'status': 'cancelled' if event.get('status') == 'cancelled' else 'active',
        'reminders': {'useDefault': bool(reminders.get('useDefault', False)),
                      'overrides': sorted(reminders.get('overrides', []), key=lambda item: (item.get('method', ''), item.get('minutes', 0)))}})


def newer_side(local_updated, remote_updated, zone='Asia/Ho_Chi_Minh'):
    """Compare actual instants; legacy/missing timestamps cannot justify overwrite."""
    try:
        def instant(raw):
            result = datetime.fromisoformat(raw.replace('Z', '+00:00'))
            return (result if result.tzinfo else result.replace(tzinfo=ZoneInfo(zone))).astimezone(timezone.utc)
        left, right = instant(local_updated), instant(remote_updated)
        return 'taskflow' if left > right else 'google'
    except (AttributeError, TypeError, ValueError):
        return None


def recover_calendar(payload, local_id, value):
    """Account-scoped recovery copy travels with existing workspace memories."""
    now = datetime.now(timezone.utc).isoformat()
    key = 'calendar_recovery:' + local_id
    payload.setdefault('memories', [])
    previous = next((m.get('value') for m in payload['memories'] if (m['memory_type'], m['key']) == ('preference', key)), None)
    try:
        previous = json.loads(previous) if isinstance(previous, str) else previous
        if isinstance(value, dict) and not value.get('task_id') and isinstance(previous, dict) and previous.get('task_id'):
            value = dict(value, task_id=previous['task_id'])
    except (ValueError, TypeError):
        pass
    payload['memories'] = [m for m in payload['memories'] if (m['memory_type'], m['key']) != ('preference', key)]
    payload['memories'].append({'memory_type': 'preference', 'key': key,
        'value': json.dumps(value, ensure_ascii=False), 'confidence': 1.0, 'updated_at': now})


def remember_export(payload, task_id):
    key = 'calendar_export:' + task_id
    memories = payload.setdefault('memories', [])
    if not any(m.get('memory_type') == 'preference' and m.get('key') == key for m in memories):
        memories.append({'memory_type': 'preference', 'key': key, 'value': 'explicit_calendar_event',
            'confidence': 1.0, 'updated_at': datetime.now(timezone.utc).isoformat()})


def desired_events(payload):
    tz = payload.get('profile', {}).get('timezone', 'Asia/Ho_Chi_Minh')
    zone = ZoneInfo(tz)
    tasks = {item['id']: item for item in payload.get('tasks', [])}
    scheduled = set()
    suppressed = {m['key'].removeprefix('calendar_suppressed:') for m in payload.get('memories', [])
        if m.get('memory_type') == 'preference' and m.get('key', '').startswith('calendar_suppressed:')}
    exported = {m['key'].removeprefix('calendar_export:') for m in payload.get('memories', [])
        if m.get('memory_type') == 'preference' and m.get('key', '').startswith('calendar_export:')}
    result = {}
    def timed(title, description, begin, end, lead, local_id):
        return {'summary': title, 'description': description or '',
            'start': {'dateTime': begin.replace(tzinfo=zone).isoformat(), 'timeZone': tz},
            'end': {'dateTime': end.replace(tzinfo=zone).isoformat(), 'timeZone': tz},
            'reminders': {'useDefault': False, 'overrides': [{'method': 'popup', 'minutes': min(40320, max(0, lead))}]},
            'extendedProperties': {'private': {'taskflow_id': local_id}}}
    for block in payload.get('blocks', []):
        task = tasks.get(block.get('task_id'))
        if task and task['status'] in ('done', 'cancelled'):
            continue
        if task:
            scheduled.add(task['id'])
        key = 'block:' + block['id']
        result[key] = timed(block['title'], task.get('notes', '') if task else '', datetime.fromisoformat(block['start_at']),
            datetime.fromisoformat(block['end_at']), int(task.get('reminder_minutes', 0)) if task else 0, key)
        result[key].update(google_fields(block, metadata_for(payload.get('memories', []), block['id']), tz))
        stamp = block.get('updated_at') or ''
        if task and (not stamp or newer_side(stamp, task.get('updated_at'), tz) == 'google'):
            stamp = task['updated_at']
        result[key]['extendedProperties']['private']['taskflow_updated_at'] = stamp
    for task in tasks.values():
        if task['id'] not in exported or task['id'] in suppressed or task['id'] in scheduled or task['status'] in ('done', 'cancelled') or not task.get('due_date'):
            continue
        key = 'task:' + task['id']
        if task.get('due_time'):
            begin = datetime.fromisoformat(task['due_date'] + 'T' + task['due_time'])
            result[key] = timed(task['title'], task.get('notes', ''), begin, begin + timedelta(minutes=task['estimated_minutes']), task.get('reminder_minutes', 0), key)
        else:
            result[key] = {'summary': task['title'], 'description': task.get('notes', ''),
                'start': {'date': task['due_date']}, 'end': {'date': (date.fromisoformat(task['due_date']) + timedelta(days=1)).isoformat()},
                'reminders': {'useDefault': False, 'overrides': []}, 'extendedProperties': {'private': {'taskflow_id': key}}}
        result[key]['extendedProperties']['private']['taskflow_updated_at'] = task.get('updated_at') or ''
    return result


def import_event(payload, uid, event, local_id=None, series_local_id=None):
    """Import a master once; exceptions exclude its original and use a finite slot."""
    tz = payload.get('profile', {}).get('timezone', 'Asia/Ho_Chi_Minh')
    exception_meta = None
    if event.get('recurringEventId'):
        parent_id = (series_local_id or 'block:' + str(uuid.uuid5(uuid.NAMESPACE_URL,
            'taskflow-google-block:' + uid + ':' + event['recurringEventId']))).split(':', 1)[1]
        parent = next((b for b in payload['blocks'] if b['id'] == parent_id), None)
        if parent is None:
            raise GoogleError('Chưa có chuỗi gốc của ngoại lệ Google; giữ sự kiện để thử lại.')
        original = event.get('originalStartTime', {})
        if not original.get('date') and not original.get('dateTime'):
            raise GoogleError('Ngoại lệ Google thiếu thời điểm gốc.')
        parent_meta = metadata_for(payload.get('memories', []), parent_id)
        if original.get('date'):
            original_start = datetime.fromisoformat(original['date']).isoformat()
            exclusion = 'EXDATE;VALUE=DATE:' + original['date'].replace('-', '')
        else:
            moment = datetime.fromisoformat(original['dateTime'].replace('Z', '+00:00'))
            series_zone = parent_meta.get('timezone', tz)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=ZoneInfo(original.get('timeZone', series_zone)))
            original_start = moment.astimezone(ZoneInfo(tz)).replace(tzinfo=None).isoformat()
            exclusion = 'EXDATE:' + moment.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        lines = list(parent_meta.get('recurrence', []))
        if exclusion not in lines:
            lines.append(exclusion)
        exception_meta = {'series_parent': parent_id, 'original_start': original_start}
        # Validate the override before mutating its master.
        if event.get('status') != 'cancelled':
            try:
                event_fields(event, tz)
            except ValueError as exc:
                raise GoogleError(str(exc)) from exc
        parent_meta['recurrence'] = lines
        if newer_side(parent.get('updated_at'), event.get('updated'), tz) != 'taskflow':
            parent['updated_at'] = event.get('updated') or parent.get('updated_at') or datetime.now(timezone.utc).isoformat()
        put_metadata(payload, parent_id, parent_meta, updated_at=parent['updated_at'])
        if event.get('status') == 'cancelled':
            child_id = local_id.split(':', 1)[1] if local_id else str(uuid.uuid5(uuid.NAMESPACE_URL,
                'taskflow-google-block:' + uid + ':' + event['id']))
            child = next((b for b in payload['blocks'] if b['id'] == child_id), None)
            if child:
                recover_calendar(payload, 'block:' + child_id, dict(child, calendar_meta=metadata_for(payload.get('memories', []), child_id)))
                payload['blocks'].remove(child)
            return 'block:' + child_id
    if event.get('status') != 'cancelled':
        try:
            start_at, end_at, calendar_meta = event_fields(event, tz)
        except ValueError as exc:
            raise GoogleError(str(exc)) from exc
        if exception_meta:
            calendar_meta.update(exception_meta)
    task_id = str(uuid.uuid5(uuid.NAMESPACE_URL, 'taskflow-google-task:' + uid + ':' + event['id']))
    google_task_id = task_id
    block_id = str(uuid.uuid5(uuid.NAMESPACE_URL, 'taskflow-google-block:' + uid + ':' + event['id']))
    needs_block = bool(event.get('start', {}).get('dateTime') or event.get('recurrence') or exception_meta or (event.get('start', {}).get('date') and event.get('end', {}).get('date') != (date.fromisoformat(event['start']['date']) + timedelta(days=1)).isoformat()))
    if local_id:
        kind, identifier = local_id.split(':', 1)
    else:
        kind, identifier = ('block', block_id) if needs_block else ('task', task_id)
    if kind == 'task' and event.get('status') != 'cancelled' and (event.get('recurrence') or (calendar_meta['all_day'] and (datetime.fromisoformat(end_at) - datetime.fromisoformat(start_at)).days != 1)):
        raise GoogleError('Đổi hạn công việc thành chuỗi hoặc lịch nhiều ngày cần kiểm tra thủ công; bản cũ được giữ.')
    existing_block = next((item for item in payload['blocks'] if item['id'] == identifier), None) if kind == 'block' else None
    linked_task_id = existing_block.get('task_id') if existing_block else None
    if kind == 'block' and not existing_block:
        archived = next((m.get('value') for m in payload.get('memories', [])
            if m.get('memory_type') == 'preference' and m.get('key') == 'calendar_recovery:' + kind + ':' + identifier), None)
        try:
            archived = json.loads(archived) if isinstance(archived, str) else archived
            linked_task_id = archived.get('task_id') if isinstance(archived, dict) else None
        except (ValueError, TypeError):
            linked_task_id = None
    wanted_task_id = linked_task_id or (identifier if kind == 'task' else task_id)
    existing_task = next((item for item in payload['tasks'] if item['id'] == wanted_task_id), None)
    if not existing_task and linked_task_id and event.get('status') != 'cancelled':
        archived_task = next((row for row in payload.get('trash', []) if row['id'] == linked_task_id), None)
        if archived_task:
            existing_task = deepcopy(archived_task['payload'])
            payload['tasks'].append(existing_task)
            payload['trash'].remove(archived_task)
        task_id = linked_task_id
    if event.get('status') == 'cancelled':
        if existing_block:
            recover_calendar(payload, kind + ':' + identifier, dict(existing_block, calendar_meta=metadata_for(payload.get('memories', []), identifier)))
            payload['blocks'] = [item for item in payload['blocks'] if item['id'] != identifier]
        if existing_task:
            if kind == 'task':
                recover_calendar(payload, kind + ':' + identifier, existing_task)
            now = datetime.now(timezone.utc).isoformat()
            key = 'calendar_suppressed:' + existing_task['id']
            payload.setdefault('memories', [])
            payload['memories'] = [m for m in payload['memories'] if (m['memory_type'], m['key']) != ('preference', key)]
            payload['memories'].append({'memory_type': 'preference', 'key': key,
                'value': 'deleted_schedule', 'confidence': 1.0, 'updated_at': now})
        return kind + ':' + identifier
    title = str(event.get('summary') or 'Lịch Google')[:500]
    start = event['start']
    begin, finish = datetime.fromisoformat(start_at), datetime.fromisoformat(end_at)
    minutes = max(1, min(10080, int((finish - begin).total_seconds() // 60))) if start.get('dateTime') else 30
    lead = next((int(item['minutes']) for item in event.get('reminders', {}).get('overrides', []) if item.get('method') == 'popup'), 0)
    if existing_task:
        if kind == 'task' or existing_task['id'] == google_task_id:
            existing_task['title'] = title
        if existing_task['id'] == google_task_id or kind == 'task':
            existing_task['updated_at'] = event.get('updated') or datetime.now(timezone.utc).isoformat()
            existing_task.update(due_date=begin.date().isoformat(), due_time=begin.strftime('%H:%M') if start.get('dateTime') else None,
                estimated_minutes=minutes, reminder_minutes=lead, notes=str(event.get('description', ''))[:60000])
        task_id = existing_task['id']
    else:
        if kind == 'task':
            task_id = identifier
        payload['tasks'].append(asdict(Task(id=task_id, user_id=uid, title=title,
            updated_at=event.get('updated') or datetime.now(timezone.utc).isoformat(), due_date=begin.date().isoformat(),
            due_time=begin.strftime('%H:%M') if start.get('dateTime') else None, estimated_minutes=minutes,
            reminder_minutes=lead, notes=str(event.get('description', ''))[:60000])))
    payload['memories'] = [m for m in payload.get('memories', []) if not (
        m.get('memory_type') == 'preference' and m.get('key') in (
            'calendar_suppressed:' + task_id, 'calendar_deleted:' + kind + ':' + identifier))]
    if kind == 'task':
        remember_export(payload, task_id)
    if kind == 'block':
        block = {'id': identifier, 'task_id': task_id, 'title': title, 'start_at': begin.isoformat(), 'end_at': finish.isoformat(), 'source': 'manual', 'updated_at': event.get('updated') or datetime.now(timezone.utc).isoformat()}
        if existing_block:
            existing_block.update(block)
        else:
            payload['blocks'].append(block)
        put_metadata(payload, identifier, calendar_meta, updated_at=block['updated_at'])
    return kind + ':' + identifier


class GoogleCalendar:
    def __init__(self, store):
        self.store = store
        self.auto_sync = False

    def status(self, uid):
        with self.store.connect() as db:
            link = db.execute('SELECT * FROM google_links WHERE account=?', (uid,)).fetchone()
            rows = db.execute('SELECT local_id,local_hash,remote_hash,conflict FROM google_maps WHERE account=?', (uid,)).fetchall()
            workspace = db.execute('SELECT payload FROM workspaces WHERE account=?', (uid,)).fetchone()
            heartbeat = db.execute('SELECT MAX(updated) AS updated FROM service_heartbeats WHERE service=?', ('google-calendar',)).fetchone()
        payload = json.loads(workspace['payload']) if workspace else {}
        events = desired_events(payload)
        exported = sum(bool(row['remote_hash'] and not row['conflict'] and row['local_id'] in events
            and row['local_hash'] == event_hash(events[row['local_id']])) for row in rows)
        scheduled_tasks = {block.get('task_id') for block in payload.get('blocks', [])}
        scheduled_tasks.update(key.split(':', 1)[1] for key in events if key.startswith('task:'))
        unscheduled = sum(task['status'] not in ('done', 'cancelled') and task['id'] not in scheduled_tasks
            for task in payload.get('tasks', []))
        email = ''
        if link:
            try:
                email = json.loads(cipher().decrypt(link['credentials'].encode())).get('account_email', '')
            except Exception:
                pass  # Legacy links keep working; identity is never guessed from login.
        return {'configured': configured(), 'connected': bool(link), 'account_email': email,
                'scheduled_events': len(events), 'exported_events': exported, 'unscheduled_tasks': unscheduled,
                'auto_sync': bool(self.auto_sync or (heartbeat and heartbeat['updated'] and heartbeat['updated'] > time.time() - 150)), 'last_sync': link['last_sync'] if link else None,
                'error': link['error'] if link else '', 'conflicts': [{'local_id': row['local_id'], 'title': json.loads(row['conflict']).get('event', {}).get('summary', 'Sự kiện đã thay đổi'),
                    'conflict_version': _hash({'conflict': json.loads(row['conflict']), 'local': events.get(row['local_id'])}),
                    'local_event': events.get(row['local_id']), 'remote_event': json.loads(row['conflict']).get('event'),
                    'unsupported': bool(json.loads(row['conflict']).get('unsupported'))} for row in rows if row['conflict'] and not json.loads(row['conflict']).get('unsupported')]}

    def start(self, uid, refresh_identity=False):
        if not configured():
            raise GoogleError('Dịch vụ liên kết Google Calendar chưa được nhà phát hành thiết lập.')
        cipher()
        redirect = os.environ['GOOGLE_REDIRECT_URI']
        from urllib.parse import urlsplit
        parts = urlsplit(redirect)
        if parts.scheme != 'https' and not (parts.scheme == 'http' and parts.hostname in ('127.0.0.1', 'localhost')):
            raise GoogleError('OAuth callback cần HTTPS; chỉ localhost được dùng HTTP khi phát triển.')
        connected = self.status(uid)['connected']
        if connected and not refresh_identity:
            raise GoogleError('Tài khoản này đã liên kết. Ngắt liên kết trước khi đổi tài khoản Google.')
        if refresh_identity and not connected:
            raise GoogleError('Chưa liên kết Google Calendar.')
        prefix = ''
        if refresh_identity:
            with self.store.connect() as db:
                link = db.execute('SELECT calendar_id FROM google_links WHERE account=?', (uid,)).fetchone()
            if not link:
                raise GoogleError('Liên kết đã thay đổi. Hãy thử lại.')
            prefix = 'identity.' + digest(link['calendar_id']) + '.'
        state = prefix + secrets.token_urlsafe(32)
        with self.store.connect() as db:
            db.execute('DELETE FROM google_states WHERE expires<?', (time.time(),))
            db.execute('INSERT INTO google_states VALUES (?,?,?)', (digest(state), uid, time.time() + 600))
        return {'authorization_url': 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
            'client_id': os.environ['GOOGLE_CLIENT_ID'], 'redirect_uri': redirect, 'response_type': 'code',
            'scope': SCOPE + ' openid email', 'state': state, 'access_type': 'offline', 'prompt': 'consent select_account'})}

    def callback(self, state, code, denied=False):
        with self.store.connect(lock='google-oauth') as db:
            row = db.execute('SELECT * FROM google_states WHERE hash=? AND expires>?', (digest(state), time.time())).fetchone()
            if not row:
                raise GoogleError('Yêu cầu liên kết hết hạn hoặc đã sử dụng.')
            uid = row['account']
            db.execute('DELETE FROM google_states WHERE hash=?', (digest(state),))
        if denied or not code:
            raise GoogleError('Bạn đã hủy hoặc chưa hoàn tất cấp quyền Google Calendar. Quay lại Doumar để liên kết lại.')
        existing_link = None
        expected_subject = None
        if state.startswith('identity.'):
            with self.store.connect() as db:
                existing = db.execute('SELECT * FROM google_links WHERE account=?', (uid,)).fetchone()
            if not existing or state.split('.')[1] != digest(existing['calendar_id']):
                raise GoogleError('Liên kết đã thay đổi từ khi bắt đầu xác nhận. Hãy thử lại.')
            existing_link = dict(existing)
            previous_tokens = json.loads(cipher().decrypt(existing_link['credentials'].encode()))
            expected_subject = previous_tokens.get('account_subject')
            if not expected_subject:
                previous_access = self.token(existing_link)
                try:
                    old_identity = http('GET', 'https://openidconnect.googleapis.com/v1/userinfo', token=previous_access)
                    expected_subject = old_identity.get('sub')
                except GoogleError:
                    pass
                if not expected_subject:
                    try:
                        # Google can identify an existing Calendar-only grant
                        # without requiring that it already include email scope.
                        info = http('GET', 'https://www.googleapis.com/oauth2/v2/tokeninfo?' +
                            urlencode({'access_token': previous_access}))
                        if ((info.get('audience') or info.get('aud')) == os.environ['GOOGLE_CLIENT_ID']
                                and int(info.get('expires_in', 0)) > 0):
                            expected_subject = info.get('user_id') or info.get('sub')
                    except (GoogleError, ValueError, TypeError):
                        pass
                if not expected_subject:
                    raise GoogleError('Liên kết cũ chưa có danh tính Google xác minh. Hãy ngắt kết nối rồi liên kết lại để hiển thị tài khoản; lịch cũ vẫn được giữ trên Google.')
                with self.store.connect() as db:
                    refreshed = db.execute('SELECT * FROM google_links WHERE account=?', (uid,)).fetchone()
                if not refreshed or refreshed['calendar_id'] != existing_link['calendar_id']:
                    raise GoogleError('Liên kết đã thay đổi. Hãy thử lại.')
                existing_link = dict(refreshed)
        tokens = http('POST', 'https://oauth2.googleapis.com/token', {'code': code,
            'client_id': os.environ['GOOGLE_CLIENT_ID'], 'client_secret': os.environ['GOOGLE_CLIENT_SECRET'],
            'redirect_uri': os.environ['GOOGLE_REDIRECT_URI'], 'grant_type': 'authorization_code'}, form=True)
        if not tokens.get('refresh_token') or not tokens.get('access_token'):
            raise GoogleError('Google chưa cấp quyền truy cập nền. Hãy liên kết lại và cho phép truy cập.')
        identity = http('GET', 'https://openidconnect.googleapis.com/v1/userinfo', token=tokens['access_token'])
        if identity.get('email_verified') is not True or not identity.get('email') or not identity.get('sub'):
            raise GoogleError('Google chưa cung cấp email đã xác minh. Liên kết cũ vẫn được giữ nếu có.')
        if expected_subject and identity['sub'] != expected_subject:
            raise GoogleError('Hãy chọn đúng tài khoản Google đang liên kết. Liên kết và lịch cũ được giữ nguyên.')
        tokens['account_email'] = identity['email']
        tokens['account_subject'] = identity.get('sub', '')
        tokens['expires_at'] = time.time() + tokens.get('expires_in', 3600)
        if state.startswith('identity.'):
            with self.store.connect() as db:
                existing = db.execute('SELECT calendar_id FROM google_links WHERE account=?', (uid,)).fetchone()
            if not existing:
                raise GoogleError('Liên kết đã được ngắt. Hãy liên kết lại từ ứng dụng.')
            # Verify these credentials can access the very same dedicated calendar.
            calendar = http('GET', 'https://www.googleapis.com/calendar/v3/calendars/' + quote(existing['calendar_id'], safe=''), token=tokens['access_token'])
            if calendar.get('id') != existing['calendar_id']:
                raise GoogleError('Tài khoản Google không khớp với lịch đang liên kết.')
            with self.store.connect(lock='google:' + uid) as db:
                row = db.execute('SELECT calendar_id,credentials FROM google_links WHERE account=?', (uid,)).fetchone()
                if not row or row['calendar_id'] != calendar['id'] or row['credentials'] != existing_link['credentials']:
                    raise GoogleError('Liên kết đã thay đổi. Hãy kiểm tra lại.')
                db.execute('UPDATE google_links SET credentials=? WHERE account=?',
                    (cipher().encrypt(json.dumps(tokens).encode()).decode(), uid))
            return {'message': 'Đã cập nhật tài khoản Google. Lịch đang dùng được giữ nguyên.'}
        calendar = http('POST', 'https://www.googleapis.com/calendar/v3/calendars', {'summary': 'TaskFlow', 'timeZone': 'Asia/Ho_Chi_Minh'}, tokens['access_token'])
        with self.store.connect(lock='google-oauth') as db:
            if db.execute('SELECT 1 FROM google_links WHERE account=?', (uid,)).fetchone():
                raise GoogleError('Tài khoản đã có liên kết; không thay thế lịch đang dùng.')
            db.execute('INSERT INTO google_links VALUES (?,?,?,?,?,?)', (uid, calendar['id'], cipher().encrypt(json.dumps(tokens).encode()).decode(), None, 0, ''))
        return {'message': 'Đã liên kết lịch Google TaskFlow. Quay lại ứng dụng để kiểm tra.'}

    def disconnect(self, uid):
        with self.store.connect(lock='google:' + uid) as db:
            link = db.execute('SELECT credentials FROM google_links WHERE account=?', (uid,)).fetchone()
            for table in ('google_maps', 'google_jobs', 'google_states', 'google_links'):
                db.execute('DELETE FROM ' + table + ' WHERE account=?', (uid,))
        if link:
            try:
                token = json.loads(cipher().decrypt(link['credentials'].encode()))['refresh_token']
                http('POST', 'https://oauth2.googleapis.com/revoke', {'token': token}, form=True)
            except Exception:
                pass
        return {'message': 'Đã ngắt liên kết trong TaskFlow. Lịch Google hiện có được giữ lại.'}

    def resolve(self, uid, local_id, choice, expected_version=None):
        if choice not in ('google', 'taskflow'):
            raise GoogleError('Lựa chọn xung đột không hợp lệ.')
        with self.store.connect(lock=['google:' + uid, 'workspace:' + uid]) as db:
            running = db.execute('SELECT 1 FROM google_jobs WHERE account=? AND expires>?', (uid, time.time())).fetchone()
            if running:
                raise GoogleError('Google đang đồng bộ. Chờ kết thúc rồi chọn cách xử lý xung đột.')
            row = db.execute('SELECT * FROM google_maps WHERE account=? AND local_id=?', (uid, local_id)).fetchone()
            if not row or not row['conflict']:
                raise GoogleError('Xung đột đã thay đổi. Hãy kiểm tra lại.')
            conflict = json.loads(row['conflict'])
            workspace = db.execute('SELECT payload FROM workspaces WHERE account=?', (uid,)).fetchone()
            payload = json.loads(workspace['payload']) if workspace else {}
            local = desired_events(payload).get(local_id)
            version = _hash({'conflict': conflict, 'local': local})
            if expected_version is not None and expected_version != version:
                raise GoogleError('Xung đột hoặc lịch trong ứng dụng đã thay đổi. Hãy mở so sánh lại.')
            if conflict.get('unsupported'):
                raise GoogleError('Kiểu sự kiện này chưa hỗ trợ. Hãy chỉnh sự kiện trong Google Calendar trước.')
            conflict['choice'] = choice
            conflict['choice_local_version'] = _hash(local)
            conflict['choice_remote_version'] = _hash(conflict['event'])
            db.execute('UPDATE google_maps SET conflict=? WHERE account=? AND local_id=?', (json.dumps(conflict), uid, local_id))
        return {'message': 'Đã ghi lựa chọn. Chọn Đồng bộ Google để áp dụng.'}

    def token(self, link):
        tokens = json.loads(cipher().decrypt(link['credentials'].encode()))
        if tokens.get('expires_at', 0) < time.time() + 120:
            refreshed = http('POST', 'https://oauth2.googleapis.com/token', {'client_id': os.environ['GOOGLE_CLIENT_ID'],
                'client_secret': os.environ['GOOGLE_CLIENT_SECRET'], 'refresh_token': tokens['refresh_token'], 'grant_type': 'refresh_token'}, form=True)
            tokens.update(refreshed, expires_at=time.time() + refreshed.get('expires_in', 3600))
            with self.store.connect() as db:
                db.execute('UPDATE google_links SET credentials=? WHERE account=? AND calendar_id=? AND credentials=?', (cipher().encrypt(json.dumps(tokens).encode()).decode(), link['account'], link['calendar_id'], link['credentials']))
        return tokens['access_token']

    def pull(self, calendar_url, token, sync_token):
        params = {'maxResults': 250, 'showDeleted': 'true', 'singleEvents': 'false'}
        if sync_token:
            params['syncToken'] = sync_token
        events = []
        for _ in range(100):
            try:
                response = http('GET', calendar_url + '/events?' + urlencode(params), token=token)
            except GoogleError as exc:
                if exc.status == 410 and sync_token:
                    return self.pull(calendar_url, token, None)
                raise
            events.extend(response.get('items', []))
            if len(events) > 10000:
                raise GoogleError('Lịch Google vượt giới hạn 10.000 sự kiện.')
            if not response.get('nextPageToken'):
                return events, response.get('nextSyncToken'), not bool(sync_token)
            params['pageToken'] = response['nextPageToken']
        raise GoogleError('Lịch Google có quá nhiều trang dữ liệu.')

    def sync(self, uid):
        owner = str(uuid.uuid4())
        with self.store.connect(lock='google:' + uid) as db:
            job = db.execute('SELECT * FROM google_jobs WHERE account=?', (uid,)).fetchone()
            if job and job['expires'] > time.time():
                return {'message': 'Google Calendar đang được đồng bộ.'}
            link = db.execute('SELECT * FROM google_links WHERE account=?', (uid,)).fetchone()
            if not link:
                raise GoogleError('Tài khoản chưa liên kết Google Calendar.')
            db.upsert('google_jobs', ('account',), {'account': uid, 'owner': owner, 'expires': time.time() + 3600})
        try:
            return self._sync(uid, dict(link), owner)
        except Exception as exc:
            message = str(exc) if isinstance(exc, GoogleError) else 'Chưa đồng bộ Google được. Dữ liệu hiện có được giữ; hãy thử lại.'
            with self.store.connect() as db:
                db.execute('UPDATE google_links SET error=? WHERE account=?', (message[:500], uid))
            raise GoogleError(message) from exc
        finally:
            with self.store.connect() as db:
                db.execute('DELETE FROM google_jobs WHERE account=? AND owner=?', (uid, owner))

    def lease(self, db, uid, owner):
        job = db.execute('SELECT 1 FROM google_jobs WHERE account=? AND owner=? AND expires>?', (uid, owner, time.time())).fetchone()
        if not job or not db.execute('SELECT 1 FROM google_links WHERE account=?', (uid,)).fetchone():
            raise GoogleError('Liên kết hoặc phiên đồng bộ đã thay đổi. Hãy thử lại.')

    def _sync(self, uid, link, owner):
        from server.app import empty_workspace
        token = self.token(link)
        url = 'https://www.googleapis.com/calendar/v3/calendars/' + quote(link['calendar_id'], safe='')
        with self.store.connect() as db:
            workspace = db.execute('SELECT * FROM workspaces WHERE account=?', (uid,)).fetchone()
            maps = {row['local_id']: dict(row) for row in db.execute('SELECT * FROM google_maps WHERE account=?', (uid,)).fetchall()}
        revision = workspace['revision'] if workspace else 0
        payload = json.loads(workspace['payload']) if workspace else empty_workspace()
        payload.setdefault('trash', [])
        before = _hash(payload)
        # Preserve existing legacy task/event links, but never turn a new deadline into a work slot.
        for local_id in maps:
            if local_id.startswith('task:'):
                remember_export(payload, local_id.split(':', 1)[1])
        desired = desired_events(payload)
        changes, sync_token, full = self.pull(url, token, link['sync_token'])
        seen = {item['id'] for item in changes}
        if full:
            changes.extend({'id': item['event_id'], 'status': 'cancelled'} for item in maps.values() if item['remote_hash'] and item['event_id'] not in seen)
        changes_by_id = {item['id']: item for item in changes}
        for mapping in maps.values():
            if mapping.get('conflict'):
                pending = json.loads(mapping['conflict'])
                changes_by_id.setdefault(mapping['event_id'], pending['event'])
        errors = []
        def unsupported(event, mapping, message):
            errors.append(message)
            key = mapping['local_id'] if mapping else 'unsupported:' + digest(event['id'])
            maps[key] = dict(mapping or {'account': uid, 'local_id': key, 'event_id': event['id'],
                'local_hash': '', 'remote_hash': '', 'etag': event.get('etag')},
                conflict=json.dumps({'event': event, 'unsupported': True}))
        # Masters must be available before their sparse Google exceptions.
        for event in sorted(changes_by_id.values(), key=lambda item: bool(item.get('recurringEventId'))):
            mapping = next((item for item in maps.values() if item['event_id'] == event['id']), None)
            if event.get('status') == 'cancelled' and mapping is None and not event.get('recurringEventId'):
                continue
            if mapping and mapping['local_id'].startswith('unsupported:'):
                maps.pop(mapping['local_id'], None)
                mapping = None
            local_id = mapping['local_id'] if mapping else event.get('extendedProperties', {}).get('private', {}).get('taskflow_id')
            local = desired.get(local_id)
            if not mapping and local_id and not local:
                errors.append('Sự kiện TaskFlow không còn bản tương ứng trong app; giữ lịch Google để kiểm tra thủ công.')
                continue
            remote_hash = event_hash(event)
            local_hash = event_hash(local) if local else ''
            if mapping and not local and event.get('status') == 'cancelled':
                maps.pop(mapping['local_id'], None)
                continue
            if mapping:
                pending = json.loads(mapping['conflict']) if mapping.get('conflict') else {}
                if pending.get('choice') and (pending.get('choice_local_version', _hash(local)) != _hash(local)
                        or pending.get('choice_remote_version', _hash(event)) != _hash(event)):
                    mapping['conflict'] = json.dumps({'event': event})
                    errors.append('Lịch đã thay đổi sau khi chọn bản giữ lại; hãy so sánh và chọn lại.')
                    continue
                if pending.get('choice') == 'taskflow':
                    if event.get('status') == 'cancelled':
                        mapping.update(event_id=uuid.uuid4().hex, local_hash='', remote_hash='', etag=None, conflict=None)
                    else:
                        # The selected local version must replace the remote state
                        # even when it matches our previous local baseline.
                        mapping.update(local_hash=remote_hash, remote_hash=remote_hash,
                            etag=event.get('etag'), conflict=None)
                    continue
                remote_changed = remote_hash != mapping['remote_hash']
                local_changed = local_hash != mapping['local_hash']
                if remote_changed and local_changed and local_hash != remote_hash and pending.get('choice') != 'google':
                    local_stamp = (local or {}).get('extendedProperties', {}).get('private', {}).get('taskflow_updated_at')
                    if not local:
                        local_stamp = next((m['value'] for m in payload.get('memories', [])
                            if m.get('memory_type') == 'preference' and m.get('key') == 'calendar_deleted:' + mapping['local_id']), None)
                    winner = newer_side(local_stamp,
                        event.get('updated'), payload.get('profile', {}).get('timezone', 'Asia/Ho_Chi_Minh'))
                    if winner == 'taskflow':
                        recover_calendar(payload, mapping['local_id'], event)
                        if event.get('status') == 'cancelled' and local:
                            local['status'] = 'confirmed'
                        mapping.update(remote_hash=remote_hash, etag=event.get('etag'), conflict=None)
                        if event.get('status') == 'cancelled':
                            mapping['conflict'] = json.dumps({'event': event, 'choice': 'taskflow'})
                        continue
                    if winner is None:
                        mapping['conflict'] = json.dumps({'event': event})
                        errors.append('Thiếu thời điểm chỉnh sửa để chọn bản mới nhất; giữ cả hai bản.')
                        continue
                    if local:
                        recover_calendar(payload, mapping['local_id'], local)
                if not remote_changed and pending.get('choice') != 'google':
                    mapping['etag'] = event.get('etag', mapping['etag'])
                    continue
            elif local_id and local and local_hash != remote_hash:
                maps[local_id] = {'account': uid, 'local_id': local_id, 'event_id': event['id'], 'local_hash': local_hash,
                    'remote_hash': '', 'etag': event.get('etag'), 'conflict': json.dumps({'event': event})}
                continue
            elif event.get('status') == 'cancelled' and not event.get('recurringEventId'):
                continue
            candidate = deepcopy(payload)
            try:
                parent_mapping = next((m for m in maps.values() if m['event_id'] == event.get('recurringEventId')), None)
                local_id = import_event(candidate, uid, event, local_id if local_id in desired else mapping['local_id'] if mapping else None, parent_mapping['local_id'] if parent_mapping else None)
            except GoogleError as exc:
                unsupported(event, mapping, str(exc))
                continue
            payload = candidate
            if event.get('status') == 'cancelled':
                maps.pop(local_id, None)
            else:
                updated = desired_events(payload).get(local_id)
                maps[local_id] = {'account': uid, 'local_id': local_id, 'event_id': event['id'],
                    'local_hash': event_hash(updated) if updated else '', 'remote_hash': remote_hash, 'etag': event.get('etag'), 'conflict': None}
        validate_snapshot(payload)
        with self.store.connect(lock=['google:' + uid, 'workspace:' + uid]) as db:
            self.lease(db, uid, owner)
            current = db.execute('SELECT revision FROM workspaces WHERE account=?', (uid,)).fetchone()
            if (current['revision'] if current else 0) != revision:
                raise GoogleError('Dữ liệu TaskFlow vừa thay đổi. Sẽ thử đồng bộ Google lại, chưa ghi đè dữ liệu.')
            if _hash(payload) != before:
                db.upsert('workspaces', ('account',), {'account': uid, 'revision': revision + 1, 'payload': json.dumps(payload, ensure_ascii=False)})
            db.execute('DELETE FROM google_maps WHERE account=?', (uid,))
            for mapping in maps.values():
                db.upsert('google_maps', ('account', 'local_id'), mapping)
            db.execute('UPDATE google_links SET sync_token=?,last_sync=?,error=? WHERE account=?', (sync_token, time.time(), '; '.join(errors)[:500], uid))
        desired = desired_events(payload)
        processed = 0
        for local_id in list(dict.fromkeys(list(desired) + list(maps))):
            mapping, local = maps.get(local_id), desired.get(local_id)
            if mapping and mapping.get('conflict'):
                pending = json.loads(mapping['conflict'])
                if pending.get('choice') == 'taskflow' and pending.get('event', {}).get('status') == 'cancelled' and local:
                    local['status'] = 'confirmed'
                else:
                    continue
            local_hash = event_hash(local) if local else ''
            if mapping and local_hash == mapping['local_hash']:
                continue
            if processed >= 500:
                break
            processed += 1
            with self.store.connect() as db:
                self.lease(db, uid, owner)
            try:
                if not local and mapping:
                    try:
                        http('DELETE', url + '/events/' + quote(mapping['event_id'], safe=''), token=token, etag=mapping['etag'])
                    except GoogleError as exc:
                        if exc.status not in (404, 410):
                            raise
                    with self.store.connect() as db:
                        db.execute('DELETE FROM google_maps WHERE account=? AND local_id=?', (uid, local_id))
                    continue
                if mapping and mapping['remote_hash']:
                    result = http('PATCH', url + '/events/' + quote(mapping['event_id'], safe=''), local, token, mapping['etag'])
                else:
                    event_id = mapping['event_id'] if mapping else hashlib.sha256((uid + ':' + local_id).encode()).hexdigest()
                    try:
                        result = http('POST', url + '/events', dict(local, id=event_id), token)
                    except GoogleError as exc:
                        if exc.status != 409:
                            raise
                        result = http('GET', url + '/events/' + event_id, token=token)
                        if result.get('extendedProperties', {}).get('private', {}).get('taskflow_id') != local_id:
                            raise GoogleError('Mã sự kiện Google bị trùng. Không ghi đè sự kiện khác.')
                        if event_hash(result) != local_hash:
                            with self.store.connect() as db:
                                db.upsert('google_maps', ('account', 'local_id'), {'account': uid, 'local_id': local_id, 'event_id': result['id'],
                                    'local_hash': local_hash, 'remote_hash': '', 'etag': result.get('etag'), 'conflict': json.dumps({'event': result})})
                            continue
                with self.store.connect() as db:
                    self.lease(db, uid, owner)
                    db.upsert('google_maps', ('account', 'local_id'), {'account': uid, 'local_id': local_id, 'event_id': result['id'],
                        'local_hash': local_hash, 'remote_hash': event_hash(result), 'etag': result.get('etag'), 'conflict': None})
            except GoogleError as exc:
                if exc.status in (404, 410, 412) and mapping:
                    try:
                        event = http('GET', url + '/events/' + quote(mapping['event_id'], safe=''), token=token)
                    except GoogleError as missing:
                        if missing.status not in (404, 410):
                            raise
                        event = {'id': mapping['event_id'], 'status': 'cancelled'}
                    with self.store.connect() as db:
                        db.execute('UPDATE google_maps SET conflict=? WHERE account=? AND local_id=?', (json.dumps({'event': event}), uid, local_id))
                else:
                    raise
        return {'message': 'Đã đồng bộ lịch Google TaskFlow.', **self.status(uid)}
