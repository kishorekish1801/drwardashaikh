"""Local clinic launcher. Uses the existing FastAPI site, never copies SQLite rows."""
import getpass, os, sqlite3, sys, warnings
from pathlib import Path
from contextlib import closing
import psycopg, uvicorn
from psycopg.conninfo import make_conninfo
from check_supabase import verify, SetupError

ROOT = Path(__file__).resolve().parent
HOST = 'aws-0-ap-northeast-1.pooler.supabase.com'
USER = 'warda_backend.iatzypiwpotmjjrpccrr'
PORT = 5432

def check_local():
    db = Path(os.getenv('REVIEWS_DB', ROOT / 'reviews.sqlite3')).resolve()
    if db.is_file():
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as local:
            visits, reviews = local.execute(
                'SELECT (SELECT count(*) FROM appointments), (SELECT count(*) FROM reviews)'
            ).fetchone()
        if visits or reviews:
            print(f'Local SQLite contains {visits} appointment rows and {reviews} reviews.')
            print('They stay local. Existing reservations will not block cloud slots.')
            if input('For testing only, type TEST to continue with separate data, or Enter to stop: ') != 'TEST':
                raise SetupError('No changes made.')

def prepare(password, ca):
    if not password.strip():
        raise SetupError('Empty password.')
    public = make_conninfo(host=HOST, port=PORT, dbname='postgres', user=USER,
                           sslmode='verify-full', sslrootcert=str(ca), connect_timeout=12)
    private = make_conninfo(public, password=password)
    with psycopg.connect(private, autocommit=True, prepare_threshold=None) as conn:
        verify(conn)
    # Select PostgreSQL before importing storage. Keep password out of the environment.
    os.environ['DATABASE_URL'] = public
    import storage
    storage.url = private
    import server
    with storage.connect() as query:
        if query('SELECT current_user, current_schema()').fetchone() != ('warda_backend','warda_private'):
            raise SetupError('Unexpected FastAPI database identity.')
        for table in ('appointments','reviews'):
            query('SELECT 1 FROM '+table+' LIMIT 0')
    return server.app

def main():
    os.chdir(ROOT)
    warnings.simplefilter('error', getpass.GetPassWarning)
    if not sys.stdin.isatty() or os.getenv('APP_ENV') == 'production':
        raise SetupError('Run locally in interactive PowerShell only.')
    ca = ROOT / 'supabase-ca.crt'
    if not ca.is_file(): raise SetupError('Missing supabase-ca.crt beside the launcher.')
    if not Path(os.getenv('WARDA_AUTH_FILE', ROOT / '.clinic-auth')).is_file():
        raise SetupError('Missing clinic admin login. Check your original project folder.')
    check_local()
    print('Supabase project',USER.split('.')[1], '| Session pooler | TLS verification enabled')
    app = prepare(getpass.getpass('Existing warda_backend password (hidden): '), ca)
    print('FastAPI database verified. New actions will use Supabase.')
    print('Site http://127.0.0.1:8000/   Admin http://127.0.0.1:8000/admin')
    uvicorn.run(app, host='127.0.0.1', port=8000, access_log=False, proxy_headers=False)

if __name__ == '__main__':
    try: main()
    except (KeyboardInterrupt, EOFError): sys.exit('Cancelled.')
    except SetupError as e: sys.exit(str(e))
    except sqlite3.Error: sys.exit('Could not inspect local database. Stop the old server and check the original folder.')
    except psycopg.Error as e: sys.exit('Supabase check failed. Run check_supabase.py option 2. Code '+str(e.sqlstate or type(e).__name__))
    except Exception as e: sys.exit('Startup failed. Check the project files. '+type(e).__name__)
