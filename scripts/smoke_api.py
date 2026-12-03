"""Verify real loopback HTTP with isolated SQLite, no provider calls or real data."""
import json
from pathlib import Path
import sys
import tempfile
import threading
from urllib.request import Request, urlopen
from wsgiref.simple_server import make_server, WSGIRequestHandler

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    from server.app import Application, empty_workspace
    class Quiet(WSGIRequestHandler):
        def log_message(self,*args): pass
    with tempfile.TemporaryDirectory(prefix='doumar-http-') as directory:
        app=Application(directory+'/api.sqlite')
        server=make_server('127.0.0.1',0,app,handler_class=Quiet)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        def call(path,method='GET',data=None,token=None):
            headers={'Content-Type':'application/json'}
            if token: headers['Authorization']='Bearer '+token
            request=Request('http://127.0.0.1:'+str(server.server_port)+path,
                data=json.dumps(data).encode() if data is not None else None,headers=headers,method=method)
            with urlopen(request,timeout=10) as response: return json.load(response)
        try:
            assert call('/health')['status']=='ok'
            credentials={'username':'qa_http','email':'qa-http@example.invalid','password':'Validpassword123'}
            call('/v1/auth/register','POST',credentials)
            token=call('/v1/auth/login','POST',credentials)['access_token']
            assert call('/v1/account',token=token)['account']['username']=='qa_http'
            current=call('/v1/sync',token=token)
            uploaded=call('/v1/sync','PUT',{'revision':current['revision'],'workspace':empty_workspace()},token)
            assert uploaded['revision']>current['revision']
            print('PASS: HTTP health, register, login, account, workspace sync (temporary SQLite; no providers).')
        finally:
            server.shutdown();server.server_close();thread.join();app.store.engine.dispose()


if __name__=='__main__': main()
