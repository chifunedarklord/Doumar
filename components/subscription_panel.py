"""Account identity and server-confirmed subscription details."""
import asyncio
import flet as ft
from core.access import access_for
from core.subscription import subscription_info,expiry_label


class SubscriptionPanel(ft.Column):
    def __init__(self,page,user,navigate):
        super().__init__(spacing=12)
        self._host=page
        self._user=user
        self._navigate=navigate
        self.refresh()

    def refresh(self):
        user=self._user
        access=access_for(user.id)
        info=subscription_info(access)
        email=(user.settings or {}).get('cloud_email') or user.email
        display=user.full_name or (email.split('@')[0] if user.username.startswith('google_') and email else user.username)
        self.controls=[ft.Text(display,size=22,weight=ft.FontWeight.W_600),ft.Text(email,size=14,color='#666666')]
        if info['active_paid']:
            self.controls.extend([
                ft.Row([ft.Icon(ft.Icons.VERIFIED_OUTLINED,size=20,color='#27805B'),ft.Text('Gói '+access.plan.title()+' · Đang hoạt động',size=18,weight=ft.FontWeight.W_600)],spacing=8),
                ft.Text('Hết hạn: '+expiry_label(info['expires'],user),size=16),
            ])
        elif info['verified']:
            self.controls.append(ft.Text('Gói Free',size=16))
            if info['expires']:
                self.controls.append(ft.Text('Gói trước hết hạn: '+expiry_label(info['expires'],user),size=14,color='#666666'))
        elif access.source=='owner':
            self.controls.append(ft.Text('Pro · Quyền chủ ứng dụng',size=16))
        else:
            self.controls.append(ft.Text('Chưa xác minh được gói. Hãy thử lại.',size=16,color='#666666'))
        async def verify(_):
            button.disabled=True
            self._host.update()
            try:
                await asyncio.to_thread(access_for,user.id,True)
                self.refresh()
            finally:
                button.disabled=False
                self._host.update()
        button=ft.TextButton('Kiểm tra gói',icon=ft.Icons.REFRESH,on_click=verify)
        self.controls.append(ft.Row([
            ft.OutlinedButton('Gia hạn' if info['active_paid'] else 'Xem các gói',icon=ft.Icons.WORKSPACE_PREMIUM_OUTLINED,on_click=lambda e:self._navigate('plans')),
            button,
        ],wrap=True))
