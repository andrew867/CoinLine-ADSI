"""Private, disposable released-bank provisioning and member-only TLS fixture."""

import asyncio
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import ssl
import sys


async def provision(values):
    # Execute the released bank's actual provisioners inside its own image.
    sys.path.insert(0, '/app/src')
    import asyncpg
    from demo_seed import seed_demo, write_receipts
    from provision_totp import create_virtual_account
    from provision_member_pin import provision_on_connection
    from virtual_card_identifier import bank_card_identifier

    assert os.getenv('SHADYBANK_DEMO_SEED') == '1'
    pool = await asyncpg.create_pool(database='shadybucks')
    try:
        receipt, report = await seed_demo(pool)
        assert report['created'], 'A new bank fixture is required.'
        write_receipts('/app/demo-receipts', receipt, report)
        accounts = {'source': (report['account_id'], receipt['portal_identifier'])}
        for label in ('recipient', 'locked'):
            account, pan, _ = await create_virtual_account(pool, 'Synthetic ADSI ' + label)
            accounts[label] = (account, pan)
        async with pool.acquire() as db:
            for label, (_, pan) in accounts.items():
                await provision_on_connection(db, values[label + '_pin'], pan=pan)
            unknown = bank_card_identifier(999999)
            assert not await db.fetchval('SELECT EXISTS(SELECT 1 FROM cards WHERE pan=$1)', unknown)
        # Captured by the private driver, never forwarded to its public report.
        return {'accounts': {label: {'id': account, 'pan': pan} for label, (account, pan) in accounts.items()},
                'unknown_pan': unknown, 'opening_balance': report['balance']}
    finally:
        await pool.close()


async def witness(values):
    import asyncpg
    db = await asyncpg.connect(database='shadybucks')
    try:
        accounts = {}
        for label, account in values['accounts'].items():
            row = await db.fetchrow('SELECT balance,available FROM accounts WHERE id=$1', account['id'])
            accounts[label] = {key: str(value) for key, value in row.items()}
        count = await db.fetchval("SELECT COUNT(*) FROM transactions WHERE type='member_transfer'")
        return {'accounts': accounts, 'member_transfers': count}
    finally:
        await db.close()


def serve():
    allowed = {'/api/member/' + name for name in ('login', 'logout', 'balance', 'transactions', 'authorizations', 'transfer')}

    class Handler(BaseHTTPRequestHandler):
        def forward(self):
            if self.path not in allowed:
                self.send_error(404)
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 <= length <= 8192:
                    raise ValueError
                headers = {name: self.headers[name] for name in
                           ('Content-Type', 'Accept', 'Authorization', 'X-Shadybank-Member-Key') if name in self.headers}
                connection = http.client.HTTPConnection('api-endpoint', 8080, timeout=8)
                try:
                    connection.request(self.command, self.path, self.rfile.read(length), headers)
                    response = connection.getresponse()
                    payload = response.read(100001)
                    if len(payload) > 100000:
                        raise ValueError
                    self.send_response(response.status)
                    self.send_header('Content-Type', response.getheader('Content-Type', 'application/json'))
                    self.send_header('Content-Length', str(len(payload)))
                    self.send_header('Cache-Control', 'no-store')
                    self.end_headers()
                    self.wfile.write(payload)
                finally:
                    connection.close()
            except (ValueError, OSError, http.client.HTTPException):
                self.send_error(502)

        do_GET = do_POST = forward

        def log_message(self, *args):
            pass

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain('/tls/server.pem', '/tls/server.key')
    with ThreadingHTTPServer(('0.0.0.0', 8443), Handler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        print('Synthetic member TLS fixture ready.', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    if sys.argv[1] == 'serve':
        serve()
    elif sys.argv[1] in ('provision', 'witness'):
        values = json.load(sys.stdin)
        result = asyncio.run(provision(values) if sys.argv[1] == 'provision' else witness(values))
        print(json.dumps(result))
    else:
        raise SystemExit('Unknown fixture action.')
