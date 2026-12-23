from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException,Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from storage import connect
from collections import deque
import secrets,sys,time,json,threading
router=APIRouter()
pk=ZoneInfo('Asia/Karachi')
prices={'clinic':1500,'online':1000}
recent=deque()
lock=threading.Lock()
def schedule(now):
    current=datetime.fromtimestamp(now,pk)
    d=current.date()
    days=0
    while days<14:
        if d.weekday() not in (4,6) and (d!=current.date() or current.hour<20):
            days+=1
            for h in range(16,21):
                ts=int(datetime(d.year,d.month,d.day,h,tzinfo=pk).timestamp())
                if ts>now: yield ts
        d+=timedelta(days=1)

@router.get('/api/slots')
def slots():
    now=int(time.time())
    with connect() as q:
        busy={x[0] for x in q('SELECT slot FROM appointments WHERE slot>? AND (confirmed=1 OR expires>?)',(now,now))}
    return JSONResponse({'available':[t for t in schedule(now) if t not in busy],'fees':prices},headers={'Cache-Control':'no-store'})

def reserve(slot,mode):
    now=int(time.time())
    if slot not in schedule(now): raise HTTPException(422)
    ref=secrets.token_hex(8).upper()
    expires=min(slot,now+600)
    with connect() as q:
        row=q("""INSERT INTO appointments(slot,ref,mode,fee,expires) VALUES(?,?,?,?,?)
           ON CONFLICT(slot) DO UPDATE SET ref=excluded.ref, mode=excluded.mode, fee=excluded.fee, expires=excluded.expires
           WHERE appointments.confirmed=0 AND appointments.expires<=?
           RETURNING ref""",(slot,ref,mode,prices[mode],expires,now)).fetchone()
        if not row: raise HTTPException(409)
        q('DELETE FROM appointments WHERE slot<?',(now-30*86400,))
    return JSONResponse(dict(ref=ref,expires=expires,fee=prices[mode]),status_code=201,headers={'Cache-Control':'no-store'})

@router.post('/api/holds')
async def hold(request:Request):
    if request.headers.get('sec-fetch-site','same-origin')!='same-origin' or request.headers.get('content-type','').split(';')[0]!='application/json': raise HTTPException(403)
    raw=bytearray()
    async for part in request.stream():
        if len(raw)+len(part)>512: raise HTTPException(413)
        raw.extend(part)
    try: data=json.loads(raw)
    except (ValueError,RecursionError): raise HTTPException(400)
    if not isinstance(data,dict) or set(data)!={'slot','mode','consent'} or data['consent'] is not True or type(data['slot'])!=int or data['mode'] not in ('clinic','online'): raise HTTPException(422)
    host=request.client.host if request.client else 'local'
    now=time.monotonic()
    with lock:
        while recent and recent[0][0]<=now-600: recent.popleft()
        if len(recent)>=300 or sum(h==host for _,h in recent)>=8: raise HTTPException(429)
        recent.append((now,host))
    return await run_in_threadpool(reserve,data['slot'],data['mode'])

def manage(action,ref=None):
    now=int(time.time())
    with connect() as q:
        if action=='list':
            return list(q('SELECT ref,slot,mode,fee,confirmed,expires FROM appointments WHERE slot>? AND (confirmed=1 OR expires>?) ORDER BY slot',(now,now)))
        if action=='confirm':
            return q('UPDATE appointments SET confirmed=1 WHERE ref=? AND confirmed=0 AND expires>? AND slot>?',(ref,now,now)).rowcount
        if action=='cancel':
            return 0 if ref.startswith('OFF-') else q('DELETE FROM appointments WHERE ref=?',(ref,)).rowcount
        raise ValueError('Unknown command')

if __name__=='__main__':
    args=sys.argv[1:]
    if args==['list']:
        for ref,slot,mode,fee,confirmed,expires in manage('list'):
            print(ref,datetime.fromtimestamp(slot,pk),'blocked' if ref.startswith('OFF-') else mode,0 if ref.startswith('OFF-') else fee,'confirmed' if confirmed else 'held until '+str(datetime.fromtimestamp(expires,pk)))
    elif len(args)==2 and args[0] in ('confirm','cancel'):
        print('Changed:',manage(args[0],args[1].upper()))
    else: print('Use list, confirm REF or cancel REF')
