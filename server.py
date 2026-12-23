from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse
from pathlib import Path
from contextlib import closing
import sqlite3, json, time, os, sys, unicodedata, threading
from collections import deque

base=Path(__file__).resolve().parent
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
import books
app.include_router(books.router)
from storage import connect
from appointments import router
app.include_router(router)
from admin import router as admin_routes
app.include_router(admin_routes)
recent=deque()
lock=threading.Lock()

@app.get('/')
def home():
    return FileResponse(base/'index.html',headers={'X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'})

@app.get('/api/reviews')
def feed():
    with connect() as query:
        return [dict(id=i,stars=s,body=b) for i,s,b in query('SELECT id,stars,body FROM reviews WHERE approved>0 ORDER BY approved DESC,id DESC LIMIT 30')]

@app.post('/api/reviews',status_code=201)
async def submit(request:Request):
    if request.headers.get('sec-fetch-site','same-origin')!='same-origin' or request.headers.get('content-type','').split(';')[0]!='application/json':
        raise HTTPException(403)
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>4096: raise HTTPException(413)
        raw.extend(chunk)
    try: data=json.loads(raw)
    except (ValueError,RecursionError): raise HTTPException(400)
    if type(data)!=dict or set(data)!={'stars','body','consent'} or data['consent'] is not True or type(data['stars'])!=int or not 1<=data['stars']<=5 or type(data['body'])!=str: raise HTTPException(422)
    body=' '.join(data['body'].split())
    if not 5<=len(body)<=350 or any(unicodedata.category(ch) in ('Cc','Cs') for ch in body): raise HTTPException(422)
    now=int(time.time())
    host=request.client.host if request.client else 'local'
    with lock:
        while recent and recent[0][0]<=now-3600: recent.popleft()
        if len(recent)>=500 or sum(h==host for _,h in recent)>=5: raise HTTPException(429)
        recent.append((now,host))
    with connect() as query:
        query('DELETE FROM reviews WHERE approved=0 AND submitted<?',(now-30*86400,))
        query('INSERT INTO reviews(stars,body,submitted) VALUES(?,?,?) ON CONFLICT(body) DO NOTHING',(data['stars'],body,now))
    return {'received':True}

if __name__=='__main__':
    args=sys.argv[1:]
    with connect() as query:
        if args in (['pending'],['published']):
            for i,s,b in query('SELECT id,stars,body FROM reviews WHERE (approved>0)=?',(args==['published'],)):
                print(i,s,ascii(b) if any(unicodedata.bidirectional(ch) in ('RLO','LRO') for ch in b) else b)
        elif len(args)==2 and args[0] in ('approve','remove'):
            sql='UPDATE reviews SET approved=? WHERE id=?' if args[0]=='approve' else 'DELETE FROM reviews WHERE id=?'
            print('Changed:',query(sql,(int(time.time()),int(args[1])) if args[0]=='approve' else (int(args[1]),)).rowcount)
        else: print('Use pending, published, approve ID or remove ID')
