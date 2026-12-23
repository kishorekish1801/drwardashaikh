"""Hosted FastAPI launch for the existing clinic project (single Render instance)."""
import os
import re
import ssl
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import uvicorn
from psycopg.conninfo import make_conninfo
from starlette.responses import JSONResponse

import cloud_books
from check_supabase import verify

HOST = 'aws-0-ap-northeast-1.pooler.supabase.com'
USER = 'warda_backend.iatzypiwpotmjjrpccrr'
READER_EMAIL = 'drwardashaikh4+storage@gmail.com'
READER_UUID = '1675862f-cf04-473e-84f1-7a416b60a2f7'
ROOT = Path(__file__).resolve().parent

class StartupError(Exception):
    pass

def required(name):
    value = os.environ.get(name, '')
    if not value.strip():
        raise StartupError('Missing environment variable: ' + name)
    return value

def canonical_origin(value):
    origin = urlsplit(value.rstrip('/'))
    if (origin.scheme != 'https' or not origin.hostname or origin.netloc != origin.hostname
            or origin.path or origin.query or origin.fragment):
        raise StartupError('ADMIN_ORIGIN must be a single HTTPS origin with no path or port.')
    return 'https://' + origin.hostname

class RenderBoundary:
    """Render terminates HTTPS at its edge. Accept only the configured host.
    Never use unverified forwarded client addresses as rate-limit identities.
    The internal health probe uses no private data and needs no HTTPS header.
    """
    def __init__(self, app, origin):
        self.app = app
        self.host = urlsplit(origin).netloc.encode('ascii')

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        if scope['path'] == '/health' and scope['method'] == 'GET':
            return await JSONResponse({'ready': True}, headers={'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow'})(scope, receive, send)
        headers = scope['headers']
        hosts = [v for k, v in headers if k == b'host']
        proto = [v for k, v in headers if k == b'x-forwarded-proto']
        if hosts != [self.host] or not (scope['scheme'] == 'https' or proto == [b'https']):
            return await JSONResponse({'detail': 'Use the configured HTTPS website.'}, status_code=403,
                                      headers={'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow'})(scope, receive, send)
        scope = dict(scope, scheme='https')
        async def secure_send(message):
            if message['type'] == 'http.response.start':
                response_headers = list(message.get('headers', []))
                response_headers.append((b'strict-transport-security', b'max-age=31536000'))
                if scope['path'].startswith(('/api/', '/admin')):
                    response_headers = [(k,v) for k,v in response_headers if k != b'cache-control']
                    response_headers.append((b'cache-control', b'private, no-store'))
                message = dict(message, headers=response_headers)
            await send(message)
        return await self.app(scope, receive, secure_send)

def prepare_app(folder, *, origin, admin_record, public_dsn, private_dsn, key, reader_password):
    """Complete all read-only readiness checks before exposing any route."""
    if len(admin_record) != 48:
        raise StartupError('Invalid clinic login record.')
    with psycopg.connect(private_dsn, autocommit=True, prepare_threshold=None) as conn:
        verify(conn)
    cache = folder / 'books'
    cache.mkdir(mode=0o700)
    cloud_books.populate(cache, key, READER_EMAIL, reader_password, READER_UUID)
    auth_file = folder / '.clinic-auth'
    with os.fdopen(os.open(auth_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as stream:
        stream.write(admin_record)
    # Configure before importing the application. No public PDF mount or owner database user.
    os.environ.update(APP_ENV='production', ADMIN_ORIGIN=origin, WARDA_PDF_DIR=str(cache),
                      WARDA_AUTH_FILE=str(auth_file), DATABASE_URL=public_dsn)
    import storage
    storage.url = private_dsn
    import server
    import admin
    with storage.connect() as q:
        q('SET TRANSACTION READ ONLY')
        if q('SELECT current_user, current_schema()').fetchone() != ('warda_backend', 'warda_private'):
            raise StartupError('Unexpected FastAPI database identity.')
        if admin.receipt_status(q) != 'ready':
            raise StartupError('Clinic payment tables or grants are missing.')
        if not q("""SELECT row_security_active('warda_private.book_orders'::text)
            AND has_table_privilege('warda_private.book_orders','SELECT')
            AND has_table_privilege('warda_private.book_orders','INSERT')
            AND has_column_privilege('warda_private.book_orders','paid','UPDATE')
            AND has_column_privilege('warda_private.book_orders','proof','UPDATE')
            AND NOT has_table_privilege('warda_private.book_orders','DELETE')
            AND (SELECT count(*) FROM pg_catalog.pg_policies WHERE
              schemaname='warda_private' AND tablename='book_orders'
              AND policyname='book_server' AND cmd='ALL' AND current_user=ANY(roles))=1""").fetchone()[0]:
            raise StartupError('Book order permissions or RLS checks failed.')
        q('SELECT payer FROM clinic_receipts LIMIT 0')
        q('SELECT ref, owner_hash, buyer, book, fee, created, paid, provider, proof FROM book_orders LIMIT 0')
    print('Clinic receipts and book order permissions verified.', flush=True)
    return RenderBoundary(server.app, origin)

def main():
    os.chdir(ROOT)
    os.umask(0o077)
    if os.environ.get('RENDER') != 'true':
        raise StartupError('Hosted launcher is for Render. Use Start-Supabase.py for local work.')
    origin = canonical_origin(os.environ.get('ADMIN_ORIGIN') or required('RENDER_EXTERNAL_URL'))
    ca = Path(os.environ.get('WARDA_CA_FILE', '/etc/secrets/supabase-ca.crt'))
    if not ca.is_file():
        raise StartupError('Missing Supabase CA secret file.')
    record_hex = required('WARDA_ADMIN_HASH')
    if not re.fullmatch(r'[0-9a-fA-F]{96}', record_hex):
        raise StartupError('WARDA_ADMIN_HASH must contain the 48-byte clinic login record in hex.')
    db_password = required('WARDA_DB_PASSWORD')
    key = required('WARDA_SUPABASE_PUBLISHABLE_KEY')
    reader_password = required('WARDA_STORAGE_PASSWORD')
    port = int(os.environ.get('PORT', '10000'))
    with tempfile.TemporaryDirectory(prefix='warda-runtime-') as folder:
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.load_verify_locations(cafile=str(ca))
        except (OSError, ssl.SSLError):
            raise StartupError('Invalid Supabase CA file. Upload the original PEM certificate.') from None

        roots = ssl.create_default_context().get_ca_certs(binary_form=True)
        if not roots:
            raise StartupError('System CA trust store is empty.')

        bundle = Path(folder) / 'roots.pem'
        bundle.write_bytes(
            ''.join(ssl.DER_cert_to_PEM_cert(r) for r in roots).encode('ascii')
            + b'\n' + ca.read_bytes()
        )

        public = make_conninfo(
            host=HOST, port=5432, dbname='postgres',
            user=USER, sslmode='verify-full',
            sslrootcert=str(bundle), connect_timeout=12
        )

        private = make_conninfo(public, password=db_password)
        print('CA bundle loaded. Checking Supabase with verified TLS.', flush=True)
        app = prepare_app(Path(folder), origin=origin, admin_record=bytes.fromhex(record_hex),
                          public_dsn=public, private_dsn=private, key=key, reader_password=reader_password)
        print('Clinic service ready. Private files cached for this process.', flush=True)
        uvicorn.run(app, host='0.0.0.0', port=port, workers=1, proxy_headers=False,
                    access_log=False, server_header=False)

if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit('Stopped.')
    except StartupError as exc:
        sys.exit(str(exc))
    except psycopg.OperationalError as exc:
        msg = str(exc).lower()
        if any(t in msg for t in ('certificate', 'ssl', 'tls')):
            reason = 'TLS certificate or handshake failed'
        elif any(t in msg for t in ('password', 'authentication', 'scram', 'sasl')):
            reason = 'Database authentication failed'
        elif 'tenant' in msg or 'user not found' in msg:
            reason = 'Pooler user or project not found'
        elif 'too many' in msg or 'circuit breaker' in msg:
            reason = 'Pooler connection limit or lockout'
        elif any(t in msg for t in ('timeout', 'timed out', 'network', 'refused', 'unreachable')):
            reason = 'Network or pooler availability failed'
        else:
            reason = 'Unclassified database connection error'
        sys.exit('Supabase startup check: ' + reason)
    except Exception as exc:
        # No exception detail containing a database DSN, token, password or internal file path.
        sys.exit('Hosted startup failed. Check configuration and permissions. ' + type(exc).__name__)
