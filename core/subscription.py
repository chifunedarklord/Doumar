"""Verified subscription presentation and one reminder per registration period."""
from datetime import datetime,timezone,timedelta
import hashlib
from zoneinfo import ZoneInfo
import flet as ft
from core.access import access_for
from core.database import Storage


def subscription_info(access,now=None):
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now=now.replace(tzinfo=timezone.utc)
    expires=None
    try:
        if access.valid_until:
            expires=datetime.fromisoformat(access.valid_until.replace('Z','+00:00'))
            if expires.tzinfo is None:
                expires=expires.replace(tzinfo=timezone.utc)
    except (ValueError,TypeError):
        pass
    active=access.source=='verified' and access.plan in ('plus','pro') and expires is not None and expires>now
    return dict(active_paid=active,expires=expires,
                remind=bool(active and timedelta(0)<expires-now<=timedelta(days=7)),
                verified=access.source=='verified')


def expiry_label(expires,user):
    try:
        zone=ZoneInfo(getattr(user,'timezone','Asia/Ho_Chi_Minh'))
    except (ValueError,KeyError,TypeError):
        zone=ZoneInfo('Asia/Ho_Chi_Minh')
    return expires.astimezone(zone).strftime('%d/%m/%Y · %H:%M')


def remind_expiring(page,user,navigate,access=None,now=None):
    access=access if access is not None else access_for(user.id)
    info=subscription_info(access,now)
    if not info['remind']:
        return False
    marker=hashlib.sha256((access.plan+'|'+info['expires'].astimezone(timezone.utc).isoformat()).encode()).hexdigest()
    if Storage.get_memory_value(user.id,'system','subscription_expiry_notice',None)==marker:
        return False
    notice=ft.SnackBar(content=ft.Text(f"Gói {access.plan.title()} sắp hết hạn vào {expiry_label(info['expires'],user)}. Bạn có thể gia hạn trong Tài khoản."),
                       action='Gia hạn',on_action=lambda e:navigate('plans'),duration=12000)
    page.overlay.append(notice)
    notice.open=True
    page.update()
    Storage.set_memory(user.id,'system','subscription_expiry_notice',marker)
    return True
