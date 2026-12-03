"""One place for workspace sync, Google conflicts and schedule recovery."""
import flet as ft
from screens.cloud_screen import build_sync_panel
from screens.google_calendar_screen import build_google_panel
from screens.calendar_screen import CalendarRecoveryPanel


def build_sync_tools(page,user,navigate):
    return ft.Column([
        ft.Row([ft.Text('Đồng bộ và khôi phục',size=28,weight=ft.FontWeight.W_600,expand=True),
                ft.TextButton('Dữ liệu',icon=ft.Icons.ARROW_BACK,on_click=lambda e:navigate('data'))]),
        build_sync_panel(page,user),ft.Divider(),build_google_panel(page,user),ft.Divider(),CalendarRecoveryPanel(page,user),
    ],spacing=20,expand=True,scroll=ft.ScrollMode.AUTO)
