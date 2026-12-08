"""DÉCLIC runs on the learner's own computer: refuse what only another site could send.

* Host header: only loopback names are served. A web page cannot then reach the local server through a domain that
  it re-points to 127.0.0.1 (DNS rebinding).
* Writes (POST, PUT, PATCH, DELETE) coming from a browser must come from a DÉCLIC page: when the browser states an
  Origin, it must be a loopback one. A page on another site cannot reset or delete data in the background.

This is not authentication: anybody sitting at the computer can use every profile, as the interface says.
Extra host names (e.g. a LAN name, at your own risk) can be allowed with DECLIC_ALLOWED_HOSTS=name1,name2.
"""
import os
from urllib.parse import urlsplit

LOOPBACK = {'127.0.0.1', 'localhost', '::1', 'testserver'}
UNSAFE = {'POST', 'PUT', 'PATCH', 'DELETE'}


def _allowed():
    extra = {h.strip().lower() for h in os.environ.get('DECLIC_ALLOWED_HOSTS', '').split(',') if h.strip()}
    return LOOPBACK | extra


def host_name(value):
    value = (value or '').strip().lower()
    if value.startswith('['):  # [::1]:8000
        return value[1:value.find(']')] if ']' in value else value
    return value.rsplit(':', 1)[0] if value.count(':') == 1 else value


class LocalOnly:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = {k.decode('latin-1').lower(): v.decode('latin-1') for k, v in scope.get('headers') or []}
        allowed = _allowed()
        if host_name(headers.get('host')) not in allowed:
            return await _refuse(send, 421, 'Hôte refusé : DÉCLIC ne répond qu’à 127.0.0.1 ou localhost.')
        origin = headers.get('origin')
        if scope.get('method') in UNSAFE and origin and origin != 'null' and host_name(urlsplit(origin).netloc) not in allowed:
            return await _refuse(send, 403, 'Requête d’un autre site refusée.')
        if scope.get('method') in UNSAFE and origin == 'null':
            return await _refuse(send, 403, 'Requête d’origine inconnue refusée.')
        return await self.app(scope, receive, send)


async def _refuse(send, status, detail):
    import json
    body = json.dumps({'detail': detail}, ensure_ascii=False).encode('utf-8')
    await send({'type': 'http.response.start', 'status': status,
                'headers': [(b'content-type', b'application/json; charset=utf-8'), (b'content-length', str(len(body)).encode())]})
    await send({'type': 'http.response.body', 'body': body})
