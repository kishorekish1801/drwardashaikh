"""One-time role setup and read-only connection check. No application data is copied."""
from pathlib import Path
import getpass, os, re, ssl, sys, tempfile, warnings
import psycopg

ROLE='warda_backend'
class SetupError(Exception): pass
def details(host,user):
    host=host.strip().lower()
    user=user.strip()
    if not re.fullmatch(r'aws-[0-9]+-[a-z0-9-]+\.pooler\.supabase\.com',host):
        raise SetupError('Enter only the Session pooler host, without port or URL.')
    if not re.fullmatch(r'postgres\.[a-z0-9]{20}',user):
        raise SetupError('Enter only the Session pooler username beginning with postgres.')
    return host,user.split('.')[1]

def open_db(host,ref,role,pwd,ca):
    return psycopg.connect(host=host,user=role+'.'+ref,port=5432,dbname='postgres',
        password=pwd,sslmode='verify-full',sslrootcert=str(ca),connect_timeout=12,
        autocommit=True,prepare_threshold=None)

def set_role(conn,password):
    flags=conn.execute("SELECT rolcanlogin,rolsuper,rolcreaterole,rolcreatedb,rolreplication,rolbypassrls FROM pg_catalog.pg_roles WHERE rolname='warda_backend'").fetchone()
    if flags!=(True,False,False,False,False,False):
        raise SetupError('Backend role missing or unexpected permissions. Check the role setup.')
    conn.execute("SET password_encryption='scram-sha-256'")
    conn.pgconn.change_password(ROLE.encode(),password.encode())

def verify(conn):
    with conn.transaction():
        conn.execute('SET TRANSACTION READ ONLY')
        if conn.execute('SELECT current_user').fetchone()[0]!=ROLE:
            raise SetupError('Unexpected database role.')
        conn.execute('SET LOCAL search_path TO warda_private')
        for table in ['appointments','reviews']:
            name='warda_private.'+table
            if not conn.execute("SELECT row_security_active(%s::text)",(name,)).fetchone()[0]:
                raise SetupError('Row-level security is not active for '+table)
            for priv in ('SELECT','INSERT','UPDATE','DELETE'):
                if not conn.execute('SELECT has_table_privilege(%s::text,%s::text)',(name,priv)).fetchone()[0]:
                    raise SetupError('Missing '+priv+' grant on '+table)
            if not conn.execute("SELECT EXISTS(SELECT 1 FROM pg_catalog.pg_policies WHERE schemaname='warda_private' AND tablename=%s AND policyname='server_access' AND cmd='ALL' AND 'warda_backend'=ANY(roles))",(table,)).fetchone()[0]:
                raise SetupError('Missing server_access policy on '+table)
            conn.execute('SELECT 1 FROM '+name+' LIMIT 0')
            print(table+': access and RLS checks passed')
        if not conn.execute("SELECT has_sequence_privilege(pg_get_serial_sequence('warda_private.reviews','id'),'USAGE')").fetchone()[0]:
            raise SetupError('Missing review sequence permission.')

def main():
    if not sys.stdin.isatty(): raise SetupError('Run from a private interactive terminal.')
    warnings.simplefilter('error',getpass.GetPassWarning)
    print('Open your Supabase project > Connect > Session pooler (5432).')
    host,ref=details(input('Host only: '),input('User only (postgres.xxxx): '))
    print('Confirm this is your clinic project:',ref)
    print('1 = set or replace the warda_backend password, then test')
    print('2 = test only (no changes)')
    mode=input('Choose 1 or 2: ').strip()
    if mode not in ('1','2'):return
    with tempfile.TemporaryDirectory() as folder:
        ca=Path(folder)/'roots.pem'
        roots=ssl.create_default_context().get_ca_certs(binary_form=True)
        ca.write_text(''.join(ssl.DER_cert_to_PEM_cert(r) for r in roots),encoding='ascii')
        extra=Path(__file__).with_name('supabase-ca.crt')
        if extra.exists():
            with ca.open('ab') as f:f.write(b'\n'+extra.read_bytes())
        if mode=='1':
            print('Save a unique password in your password manager first. Typing will be hidden.')
            new=getpass.getpass('New warda_backend password (20+ characters): ')
            if not 20<=len(new)<=128 or not new.isprintable() or not new.strip() or new!=getpass.getpass('Repeat new password: '):
                raise SetupError('Passwords did not match or failed length requirements.')
            original=getpass.getpass('Existing Supabase database password for postgres: ')
            if not original or original==new:raise SetupError('Use different passwords for the two roles.')
            print('Checking owner login over verified TLS...')
            with open_db(host,ref,'postgres',original,ca) as conn:
                set_role(conn,new)
            del original
            print('Backend password set. Use option 2 if the next test fails.')
        else:
            new=getpass.getpass('Existing warda_backend password: ')
            if not new:raise SetupError('Password required.')
        print('Checking restricted backend login over verified TLS...')
        with open_db(host,ref,ROLE,new,ca) as conn: verify(conn)
        print('PASS - Supabase connection verified. Website still uses its existing database.')

if __name__=='__main__':
    try:main()
    except SetupError as exc:print('Stopped:',exc);sys.exit(1)
    except (KeyboardInterrupt,EOFError):print('Cancelled.');sys.exit(1)
    except Exception as exc:
        msg=str(exc).lower()
        reason='Check network, host and project status.'
        if 'certificate' in msg or 'ssl' in msg:reason='TLS check failed. See SUPABASE-CHECK.txt for the Supabase CA certificate.'
        elif 'password' in msg or 'authentication' in msg:reason='Check the database password and Session pooler user.'
        elif 'permission' in msg:reason='Check the role and its grants.'
        print('Connection check failed.',getattr(exc,'sqlstate',None) or type(exc).__name__,reason)
        sys.exit(1)
