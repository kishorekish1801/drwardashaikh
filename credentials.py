"""Set or reset the single clinic login from a trusted terminal only."""
import hashlib, os, secrets, getpass
from pathlib import Path

path = Path(os.environ.get('WARDA_AUTH_FILE', Path(__file__).with_name('.clinic-auth')))

def derive(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf8'), salt, 800000)

def check(password, record):
    return len(record)==48 and secrets.compare_digest(derive(password, record[:16]),record[16:])

def set_password(password):
    if not 14<=len(password)<=128 or not password.strip():
        raise ValueError('Use 14 to 128 characters.')
    salt=secrets.token_bytes(16)
    new=path.with_name('.setup-'+secrets.token_hex(10))
    with os.fdopen(os.open(new,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
        f.write(salt+derive(password,salt))
    os.replace(new,path)

if __name__=='__main__':
    if path.exists() and input('Replace the existing clinic password? Type RESET to continue: ')!='RESET':
        raise SystemExit('No change.')
    print('Create a unique clinic password, 14 to 128 characters. Typing is hidden.')
    first=getpass.getpass('Password: ')
    if first!=getpass.getpass('Repeat password: '): raise SystemExit('Passwords did not match.')
    try: set_password(first)
    except ValueError as exc: raise SystemExit(str(exc))
    print('Password saved. Open /admin on the running clinic server.')
