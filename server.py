"""Private authorized-media prototype. Serve behind HTTPS for remote access."""
import os, sqlite3, secrets, hashlib, hmac, time, sys, getpass, asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from telethon import TelegramClient

DB = Path(os.getenv("ROBIN_DB", "robin.sqlite"))
CACHE = Path("cache")
sessions = {}
tickets = {}
attempts = {}
locks = {}
def db():
    c=sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, salt TEXT, hash TEXT)")
    return c
def digest(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
def user_exists(name):
    with db() as c:
        return c.execute("SELECT 1 FROM users WHERE name=?",(name,)).fetchone() is not None
def client():
    return TelegramClient("robin",int(os.environ["TG_API_ID"]),os.environ["TG_API_HASH"])
@asynccontextmanager
async def lifespan(app):
    global tg, channel
    tg=client()
    await tg.connect()
    if not await tg.is_user_authorized():
        await tg.disconnect()
        raise RuntimeError("Run python server.py telegram-login first")
    channel=await tg.get_entity(int(os.environ["TG_CHANNEL"]))
    CACHE.mkdir(exist_ok=True)
    yield
    await tg.disconnect()
app=FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=[os.getenv("WEB_ORIGIN","https://ehsan-estakhrianhaghighi.github.io")],allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type","Range"])
class Login(BaseModel):
    username:str
    password:str
def auth(authorization:str=Header(default="")):
    token=authorization.removeprefix("Bearer ")
    item=sessions.get(token)
    if not item or item[1]<time.time() or not user_exists(item[0]):
        raise HTTPException(401)
    return token
@app.post("/login")
def login(body:Login):
    now=time.time()
    key=body.username
    count,until=attempts.get(key,(0,now+60))
    if until<now: count,until=0,now+60
    if count>=5: raise HTTPException(429)
    attempts[key]=(count+1,until)
    with db() as c:
        row=c.execute("SELECT salt,hash FROM users WHERE name=?",(key,)).fetchone()
    if not row or not hmac.compare_digest(digest(body.password,row[0]),row[1]):
        raise HTTPException(401,"Invalid credentials")
    token=secrets.token_urlsafe(32)
    sessions[token]=(key,now+86400)
    attempts.pop(key,None)
    return {"token":token}
@app.post("/logout")
def logout(token=Depends(auth)):
    sessions.pop(token,None)
    return {"ok":True}
@app.get("/movies")
async def movies(token=Depends(auth)):
    result=[]
    async for msg in tg.iter_messages(channel,limit=500):
        if msg.file and msg.file.mime_type=="video/mp4":
            result.append({"id":msg.id,"title":(msg.text or msg.file.name or f"Video {msg.id}").splitlines()[0]})
    return result
@app.post("/play/{mid}")
async def play(mid:int,token=Depends(auth)):
    msg=await tg.get_messages(channel,ids=mid)
    if not msg or not msg.file or msg.file.mime_type!="video/mp4": raise HTTPException(404)
    ticket=secrets.token_urlsafe(32)
    tickets[ticket]=(token,mid,time.time()+14400)
    return {"ticket":ticket}
@app.get("/video/{mid}")
async def video(mid:int,ticket:str):
    item=tickets.get(ticket)
    if not item or item[1]!=mid or item[2]<time.time(): raise HTTPException(403)
    auth("Bearer "+item[0])
    msg=await tg.get_messages(channel,ids=mid)
    if not msg or not msg.file or msg.file.mime_type!="video/mp4": raise HTTPException(404)
    path=CACHE/f"{mid}.mp4"
    async with locks.setdefault(mid,asyncio.Lock()):
        if not path.exists():
            tmp=CACHE/f"{mid}.part"
            try:
                await tg.download_media(msg,file=str(tmp))
                if tmp.stat().st_size!=msg.file.size: raise RuntimeError("Incomplete download")
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
    return FileResponse(path,media_type="video/mp4",headers={"Cache-Control":"private, no-store","Referrer-Policy":"no-referrer"})
if __name__=="__main__":
    cmd=sys.argv[1] if len(sys.argv)>1 else ""
    if cmd=="telegram-login":
        with client() as t: print("Telegram authorized.")
    elif cmd=="add-user":
        name=input("Username: ").strip()
        password=getpass.getpass("Password (12+ characters): ")
        if not name or len(password)<12: raise SystemExit("Invalid username or password")
        salt=secrets.token_hex(16)
        with db() as c: c.execute("INSERT INTO users VALUES (?,?,?)",(name,salt,digest(password,salt)))
    elif cmd=="remove-user":
        with db() as c: c.execute("DELETE FROM users WHERE name=?",(input("Username: ").strip(),))
    else: print("Commands: telegram-login, add-user, remove-user")
