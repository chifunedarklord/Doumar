"""Preserve screen shortcuts while routing search through the navigation guard."""
import inspect


def search_shortcut(navigate,handler=None):
    async def keyboard(event):
        if (event.ctrl or getattr(event,'meta',False)) and str(event.key).lower()=='f':
            navigate('search')
        elif handler:
            result=handler(event)
            if inspect.isawaitable(result):
                await result
    return keyboard
