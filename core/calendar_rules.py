"""Pure bounded RFC5545 calendar conversion; no database dependencies."""
from datetime import date, datetime, time, timedelta
import json
import re
from zoneinfo import ZoneInfo
from dateutil.rrule import rrulestr

DEFAULT_ZONE = 'Asia/Ho_Chi_Minh'


def validate_metadata(meta):
    if not isinstance(meta, dict):
        raise ValueError('Metadata lịch không hợp lệ.')
    result = dict(meta)
    if type(meta.get('all_day', False)) is not bool:
        raise ValueError('Ngày lịch không hợp lệ.')
    result['all_day'] = meta.get('all_day', False)
    result['timezone'] = meta.get('timezone') or DEFAULT_ZONE
    try:
        ZoneInfo(result['timezone'])
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError('Múi giờ không hợp lệ.') from exc
    lines = meta.get('recurrence', [])
    if not isinstance(lines, list) or len(lines) > 256 or any(not isinstance(s,str) or len(s)>4096 for s in lines):
        raise ValueError('Quy tắc lặp quá lớn hoặc không hợp lệ.')
    for line in lines:
        kind = line.split(':',1)[0].split(';')[0]
        if kind not in ('RRULE','RDATE','EXDATE') or ':' not in line:
            raise ValueError('Quy tắc lặp không được hỗ trợ.')
        if kind == 'RRULE':
            fields = dict(part.split('=',1) for part in line.split(':',1)[1].split(';') if '=' in part)
            if fields.get('FREQ') not in ('DAILY','WEEKLY','MONTHLY','YEARLY'):
                raise ValueError('Tần suất lặp không được hỗ trợ.')
        try:
            _rules([line], datetime(2026,1,1), result['timezone'])
        except Exception as exc:
            raise ValueError('Quy tắc lặp không hợp lệ.') from exc
    result['recurrence'] = list(lines)
    for key in ('series_parent','original_start'):
        if key in result and (not isinstance(result[key],str) or not result[key] or len(result[key])>500):
            raise ValueError('Ngoại lệ chuỗi không hợp lệ.')
    if result.get('original_start'):
        datetime.fromisoformat(result['original_start'])
    return result


def _rules(lines, start, timezone):
    # dateutil accepts DATE values, but not RFC VALUE=DATE parameters.
    from dateutil.rrule import rruleset
    zone = timezone if isinstance(timezone, ZoneInfo) else ZoneInfo(timezone)
    result = rruleset()
    for line in lines:
        if line.startswith('RRULE:'):
            match = re.search(r'UNTIL=(\d{8})(?=;|$)',line)
            if match:
                until = datetime.strptime(match.group(1),'%Y%m%d').replace(hour=23,minute=59,second=59,tzinfo=zone).astimezone(ZoneInfo('UTC')).strftime('%Y%m%dT%H%M%SZ')
                line = line[:match.start(1)]+until+line[match.end(1):]
            result.rrule(rrulestr(line, dtstart=start.replace(tzinfo=zone)))
            continue
        head, values = line.split(':',1)
        tz = next((part[5:] for part in head.split(';') if part.startswith('TZID=')), None)
        for value in values.split(','):
            fmt = '%Y%m%d' if len(value)==8 else '%Y%m%dT%H%M%SZ' if value.endswith('Z') else '%Y%m%dT%H%M%S'
            parsed = datetime.strptime(value,fmt).replace(tzinfo=ZoneInfo('UTC') if value.endswith('Z') else ZoneInfo(tz) if tz else zone)
            (result.exdate if head.startswith('EXDATE') else result.rdate)(parsed)
    return result


def metadata_for(memories, block_id):
    for memory in memories:
        if memory.get('memory_type') == 'preference' and memory.get('key') == 'calendar_meta:' + block_id:
            try:
                return validate_metadata(json.loads(memory['value']))
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError('Metadata lịch không hợp lệ.') from exc
    return {}


def put_metadata(payload, block_id, meta, updated_at=None):
    item = dict(memory_type='preference',key='calendar_meta:' + block_id,
                value=json.dumps(validate_metadata(meta),ensure_ascii=False),confidence=1.0,
                updated_at=updated_at or datetime.now().astimezone().isoformat())
    memories = payload.setdefault('memories',[])
    memories[:] = [m for m in memories if not (m.get('memory_type')=='preference' and m.get('key')==item['key'])]
    memories.append(item)


def google_fields(block, meta, timezone):
    meta = validate_metadata(dict(meta,timezone=meta.get('timezone') or timezone))
    if meta['all_day']:
        result = {k:{'date':block[k+'_at'][:10]} for k in ('start','end')}
    else:
        result = {k:{'dateTime':datetime.fromisoformat(block[k+'_at']).replace(tzinfo=ZoneInfo(timezone)).astimezone(ZoneInfo(meta['timezone'])).isoformat(),'timeZone':meta['timezone']} for k in ('start','end')}
    if meta['recurrence']:
        result['recurrence'] = meta['recurrence']
    return result


def event_fields(event, timezone):
    zone = ZoneInfo(timezone)
    all_day = 'date' in event.get('start',{})
    def local(part):
        value = part['date'] if all_day else part['dateTime']
        parsed = datetime.fromisoformat(value.replace('Z','+00:00'))
        if parsed.tzinfo:
            parsed = parsed.astimezone(zone).replace(tzinfo=None)
        elif not all_day and part.get('timeZone'):
            parsed = parsed.replace(tzinfo=ZoneInfo(part['timeZone'])).astimezone(zone).replace(tzinfo=None)
        return parsed.isoformat()
    start,end = local(event['start']),local(event['end'])
    if end <= start:
        raise ValueError('Khoảng lịch không hợp lệ.')
    meta = validate_metadata(dict(all_day=all_day,recurrence=event.get('recurrence',[]),timezone=event['start'].get('timeZone') or timezone))
    return start,end,meta


def expand_blocks(blocks, memories, start_day, end_day, timezone=DEFAULT_ZONE):
    first,last = date.fromisoformat(start_day),date.fromisoformat(end_day)
    if last < first or (last-first).days >= 366:
        raise ValueError('Chỉ xem tối đa 366 ngày mỗi lần.')
    lower,upper = datetime.combine(first,time()),datetime.combine(last+timedelta(days=1),time())
    result=[]
    for block in blocks:
        meta=metadata_for(memories,block['id'])
        start,end = datetime.fromisoformat(block['start_at']),datetime.fromisoformat(block['end_at'])
        if start.tzinfo or end.tzinfo or end<=start:
            raise ValueError('Khoảng lịch không hợp lệ.')
        duration=end-start
        lines=meta.get('recurrence',[])
        zone=ZoneInfo(meta.get('timezone') or timezone)
        profile_zone=ZoneInfo(timezone)
        series_start=start.replace(tzinfo=profile_zone).astimezone(zone).replace(tzinfo=None) if not meta.get('all_day') else start
        if lines:
            rules=_rules(lines,series_start,zone)
            # EXDATE-only metadata retains the original single occurrence.
            rules.rdate(series_start.replace(tzinfo=zone))
            occurrences=rules.xafter((lower-duration).replace(tzinfo=profile_zone).astimezone(zone),count=1001,inc=True)
        else:
            occurrences=[start]
        count=0
        for occurrence in occurrences:
            local=occurrence.astimezone(profile_zone if not meta.get('all_day') else zone).replace(tzinfo=None) if occurrence.tzinfo else occurrence
            if local>=upper: break
            if local+duration<=lower: continue
            count+=1
            if count>1000 or len(result)>=1000: raise ValueError('Lịch vượt quá 1000 lần xuất hiện.')
            result.append(dict(block,id=block['id']+'@'+local.isoformat() if lines else block['id'],base_id=block['id'],
                               occurrence_start=local.isoformat(),start_at=local.isoformat(),end_at=(local+duration).isoformat(),
                               all_day=meta.get('all_day',False),recurrence=lines,timezone=meta.get('timezone',timezone)))
    return sorted(result,key=lambda row:(row['start_at'],row['id']))
