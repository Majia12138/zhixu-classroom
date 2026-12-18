import asyncio
import hashlib
import io
import json
import logging
import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

import qrcode
from argon2.exceptions import VerificationError
from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Request,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook, load_workbook
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .actions import check, field, integer, lookup, require, write
from .content import BANK, NODES, public
from .db import (
    DATA,
    ROOT,
    TZ,
    Account,
    Assigned,
    Audit,
    Code,
    Course,
    Group,
    Identifier,
    Lesson,
    LessonPass,
    SlideDeck,
    Member,
    Message,
    Report,
    RequestLog,
    Resource,
    Session,
    Submission,
    Task,
    Thread,
    Ticket,
    engine,
    now,
)
from .seed import DEMO, account, hasher, init, setup_class
from .views import assess, snapshot, weekly


def run_reports():
    with Session.begin() as db:
        today = datetime.now(TZ).date()
        monday = today - timedelta(days=today.weekday())
        changed = []
        db.query(Ticket).filter(Ticket.expires <= now()).delete()
        for g in db.query(Group).filter_by(archived=False):
            if (
                db.query(Report)
                .filter_by(cid=g.id, uid=g.teacher, week=monday.isoformat())
                .first()
            ):
                continue
            weekly(db, g, monday.isoformat())
            changed.append(g.id)
        return changed


async def scheduler():
    while True:
        await asyncio.sleep(60)
        try:
            for cid in await asyncio.to_thread(run_reports):
                await notify(cid)
        except Exception:
            logging.exception("生成周报失败，下轮重试")


@asynccontextmanager
async def lifespan(app):
    init()
    run_reports()
    job = asyncio.create_task(scheduler())
    yield
    job.cancel()


app = FastAPI(title="知序课堂", lifespan=lifespan)
secure = os.environ.get("COOKIE_SECURE") == "1"
base = "/api/v1"
auth = base + "/auth"
classes = base + "/classes/{cid}"
connections = {}
failed = {}
dummy = hasher.hash(secrets.token_hex(20))


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def database():
    with Session() as db:
        yield db


def lock(db):
    if engine.dialect.name == "sqlite" and not db.in_transaction():
        db.execute(text("BEGIN IMMEDIATE"))


def valid(db, token):
    ticket = db.query(Ticket).filter_by(digest=sha(token or "")).first()
    if ticket and ticket.expires > now():
        a = db.get(Account, ticket.uid)
        if a.active and a.rev == ticket.rev:
            return a, ticket
    return None, None


def identity(request: Request, db=Depends(database)):
    if request.method != "GET":
        lock(db)
    user, ticket = valid(db, request.cookies.get("sid"))
    require(user, "请先登录", 401)
    if request.method != "GET":
        require(
            ticket.csrf == request.headers.get("x-csrf-token"), "会话已切换，请刷新页面"
        )
    return user


def group(db, cid, user, writing=False, allow_roster=False):
    q = db.query(Group).filter_by(id=cid)
    g = (q.with_for_update() if writing else q).first()
    require(
        g
        and (
            g.teacher == user.id
            or db.query(Member)
            .filter_by(cid=cid, uid=user.id)
            .filter((Member.joined == True) | allow_roster)
            .first()
        )
    )
    return g


def phone(db, uid):
    n = db.query(Identifier).filter_by(uid=uid, kind="phone").first()
    return n.value[:3] + "****" + n.value[-4:] if n else None


def profile(db, u):
    groups = (
        db.query(Group)
        .filter(
            (Group.teacher == u.id)
            | Group.id.in_(db.query(Member.cid).filter_by(uid=u.id, joined=True))
        )
        .order_by(Group.id)
    )
    return dict(
        id=u.id,
        name=u.name,
        role=u.role,
        phone=phone(db, u.id),
        classes=[
            dict(id=g.id, name=g.name, term=g.term, archived=g.archived) for g in groups
        ],
    )


async def notify(cid=None, uid=None):
    for ws, (user, room, token) in list(connections.items()):
        if uid is not None and user != uid:
            continue
        if cid is not None and room != cid:
            continue
        try:
            if uid is not None:
                with Session() as db:
                    if not valid(db, token)[0]:
                        await ws.close(code=4401)
                        connections.pop(ws, None)
                        continue
            await asyncio.wait_for(ws.send_text("refresh"), 1)
        except Exception:
            connections.pop(ws, None)


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail": "记录或标识已存在，请刷新后重试"}, 409)


@app.middleware("http")
async def gate(req, call_next):
    if req.method not in ("GET", "HEAD"):
        if req.headers.get("origin") and req.headers["origin"] != str(
            req.base_url
        ).rstrip("/"):
            return JSONResponse({"detail": "请从本站提交"}, 403)
        if int(req.headers.get("content-length", "0")) > 55 * 1024 * 1024:
            return JSONResponse({"detail": "文件过大"}, 413)
    response = await call_next(req)
    if req.url.path.startswith("/api") or req.url.path in ("/web/", "/m/", "/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get(base + "/health")
def health(db=Depends(database)):
    db.execute(text("select 1"))
    return {"ok": True, "version": (ROOT / "VERSION").read_text("utf-8").strip()}


def public_root(request):
    return os.getenv("CLASSROOM_PUBLIC_URL", "").rstrip("/") or str(
        request.base_url
    ).rstrip("/")


def qr_png(url):
    f = io.BytesIO()
    qrcode.make(url).save(f, format="PNG")
    return Response(f.getvalue(), media_type="image/png")


@app.get(base + "/mobile-qr")
def mobile_qr(request: Request):
    return qr_png(public_root(request) + "/m/")


@app.get(auth + "/capabilities")
def capabilities(request: Request):
    return dict(
        password=True,
        mobileUrl=public_root(request) + "/m/",
        wechat=False,
        demo=DEMO,
        ai=bool(os.getenv("MODEL_URL") and os.getenv("MODEL_KEY")),
    )


@app.post(auth + "/wechat/exchange")
def wechat():
    return JSONResponse({"code": "WECHAT_DISABLED", "message": "微信登录暂未启用"}, 501)


@app.post(auth + "/login")
def login(p: dict, request: Request, response: Response, db=Depends(database)):
    name = field(p, "identifier", 80)
    password = p.get("password")
    check(isinstance(password, str) and len(password) <= 256, "请输入密码")
    key = (request.client.host, sha(name))
    attempt = [x for x in failed.get(key, []) if x > now() - 900]
    if len(attempt) >= 5:
        raise HTTPException(429, "请稍后再试", headers={"Retry-After": "900"})
    a = db.query(Account).join(Identifier).filter(Identifier.value == name).first()
    try:
        ok = hasher.verify((a and a.password_hash) or dummy, password)
    except VerificationError:
        ok = False
    if not ok or not a or not a.active:
        failed[key] = attempt + [now()]
        raise HTTPException(401, "账号或密码错误")
    failed.pop(key, None)
    token = secrets.token_urlsafe(32)
    t = Ticket(
        uid=a.id,
        digest=sha(token),
        csrf=secrets.token_urlsafe(32),
        expires=now() + 28800,
        rev=a.rev,
    )
    # Replacing a login in this browser must also end its old live connection.
    db.query(Ticket).filter(
        (Ticket.expires <= now())
        | (Ticket.digest == sha(request.cookies.get("sid", "")))
    ).delete()
    db.add(t)
    db.commit()
    response.set_cookie(
        "sid", token, httponly=True, samesite="lax", secure=secure, max_age=28800
    )
    return dict(userId=a.id, roles=[a.role], expiresAt=t.expires, csrf=t.csrf)


@app.get(auth + "/csrf")
def csrf(request: Request, db=Depends(database)):
    t = valid(db, request.cookies.get("sid"))[1]
    require(t, "请登录", 401)
    return {"csrf": t.csrf}


@app.get(auth + "/me")
def me(u=Depends(identity), db=Depends(database)):
    return profile(db, u)


@app.post(auth + "/logout")
async def logout(request: Request, u=Depends(identity), db=Depends(database)):
    db.query(Ticket).filter_by(digest=sha(request.cookies["sid"])).delete()
    db.commit()
    await notify(uid=u.id)
    res = Response(status_code=204)
    res.delete_cookie("sid")
    return res


def issue(db, uid, kind):
    db.query(Code).filter_by(uid=uid, purpose=kind).delete()
    token = secrets.token_hex(6)
    db.add(
        Code(
            uid=uid,
            purpose=kind,
            digest=sha(token),
            expires=now() + (900 if kind == "reset" else 86400),
        )
    )
    return token


@app.post(auth + "/activate")
@app.post(auth + "/reset")
async def change(request: Request, p: dict, db=Depends(database)):
    lock(db)
    purpose = request.url.path.split("/")[-1]
    pwd = p.get("password" if purpose == "activate" else "newPassword", "")
    check(isinstance(pwd, str) and 8 <= len(pwd) <= 128, "密码长度应为 8 至 128 位")
    a = (
        db.query(Account)
        .join(Identifier)
        .filter(Identifier.value == field(p, "studentNo"), Identifier.kind == "school")
        .with_for_update()
        .first()
    )
    check(
        a and a.active and (purpose != "activate" or not a.password_hash),
        "账号或凭证无效",
    )
    code = (
        db.query(Code)
        .filter_by(uid=a.id, purpose=purpose, digest=sha(field(p, "code")))
        .first()
    )
    check(code and code.expires > now(), "凭证已失效")
    a.password_hash = hasher.hash(pwd)
    a.rev += 1
    db.query(Code).filter_by(uid=a.id).delete()
    db.commit()
    await notify(uid=a.id)
    return {"ok": True}


@app.get(classes + "/state")
def state(cid: int, u=Depends(identity), db=Depends(database)):
    return snapshot(db, group(db, cid, u), u)


@app.post(classes + "/actions/{op}")
async def action(
    cid: int,
    op: str,
    p: dict,
    request: Request,
    u=Depends(identity),
    db=Depends(database),
):
    g = group(db, cid, u, True, allow_roster=op == "sign")
    key = request.headers.get("idempotency-key", "")
    check(0 < len(key) <= 100, "缺少请求编号")
    digest = sha(op + json.dumps(p, sort_keys=True))
    old = db.query(RequestLog).filter_by(uid=u.id, cid=cid, key=key).first()
    if old:
        require(digest == old.digest, "请求编号重复", 409)
        return old.response
    result = write(db, g, u, op, p)
    db.add(RequestLog(uid=u.id, cid=cid, key=key, digest=digest, response=result))
    db.commit()
    if op in ("read", "reading", "goal", "diagnose", "draft"):
        await notify(cid, u.id)
    elif op in ("ask", "reply", "resolve", "seen"):
        conversation = db.get(Thread, result.get("thread") or p.get("thread"))
        if conversation.scope == "private":
            recipients = {conversation.owner, g.teacher}
            db.commit()
            await asyncio.gather(*(notify(cid, uid) for uid in recipients))
        else:
            db.commit()
            await notify(cid)
    else:
        await notify(cid)
    return result


@app.websocket(base + "/ws/{cid}")
async def events(ws: WebSocket, cid: int):
    token = ws.cookies.get("sid")
    if ws.headers.get("origin") and ws.headers["origin"].split("://")[
        -1
    ] != ws.headers.get("host"):
        return await ws.close(code=4403)
    with Session() as db:
        u, _ = valid(db, token)
        if not u:
            return await ws.close(code=4401)
        try:
            group(db, cid, u)
        except HTTPException:
            return await ws.close(code=4403)
        uid = u.id
    await ws.accept()
    connections[ws] = (uid, cid, token)
    try:
        await ws.send_text("refresh")
        while True:
            await ws.receive_text()
            with Session() as db:
                if not valid(db, token)[0]:
                    await ws.close(code=4401)
                    break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        connections.pop(ws, None)


@app.post(base + "/join")
async def join(p: dict, u=Depends(identity), db=Depends(database)):
    require(u.role == "student")
    g = (
        db.query(Group)
        .filter_by(invite=field(p, "invite").upper(), archived=False)
        .first()
    )
    check(g, "邀请码无效或已过期")
    m = db.query(Member).filter_by(cid=g.id, uid=u.id).first()
    require(m, "不在本班名单中，请联系管理员")
    if p.get("confirm") == g.id:
        m.joined = True
        db.commit()
        await notify(g.id)
    return {"id": g.id, "name": g.name, "teacher": db.get(Account, g.teacher).name}


@app.get(classes + "/qr")
def qr(request: Request, cid: int, u=Depends(identity), db=Depends(database)):
    g = group(db, cid, u)
    require(g.teacher == u.id)
    return qr_png(public_root(request) + "/m/?join=" + g.invite)


@app.get(classes + "/lesson-qr")
def lesson_qr(
    request: Request, cid: int, lesson: int, u=Depends(identity), db=Depends(database)
):
    g = group(db, cid, u)
    require(g.teacher == u.id)
    current = lookup(db, Lesson, lesson, cid=cid)
    entry = db.get(LessonPass, lesson)
    require(
        entry and not current.closed and now() < current.sign_until,
        "本次签到已结束",
        409,
    )
    response = qr_png(public_root(request) + f"/web/?checkin={cid}.{lesson}.{entry.code}")
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.post(classes + "/upload")
async def upload(cid: int, file: UploadFile, u=Depends(identity), db=Depends(database)):
    g = group(db, cid, u)
    require(not g.archived)
    suffix = Path(file.filename or "").suffix.lower()
    check(
        suffix
        in (
            [".mp4", ".pptx", ".txt", ".pdf", ".docx", ".jpg"]
            if u.id == g.teacher
            else [".pdf", ".docx"]
        ),
        "不支持此文件格式",
    )
    name = f"{cid}_{u.id}_{secrets.token_hex(16)}{suffix}"
    content = await file.read(50 * 1024 * 1024 + 1)
    check(0 < len(content) <= 50 * 1024 * 1024, "文件须在 50 MB 以内")
    if suffix == ".jpg":
        check(
            len(content) <= 2097152
            and content.startswith(b"\xff\xd8\xff")
            and content.endswith(b"\xff\xd9"),
            "课件页面格式不正确或超过 2 MB",
        )
    (DATA / name).write_bytes(content)
    return dict(file=name)


@app.post(classes + "/resources")
async def resource(cid: int, p: dict, u=Depends(identity), db=Depends(database)):
    g = group(db, cid, u)
    require(u.id == g.teacher and not g.archived)
    check(p.get("node") in NODES, "请选择知识点")
    f = field(p, "file", 150, True)
    check(
        not f
        or (
            f.startswith(f"{cid}_{u.id}_")
            and Path(f).name == f
            and (DATA / f).is_file()
        ),
        "附件无效",
    )
    pages = p.get("slides")
    if pages is not None:
        check(
            not f and isinstance(pages, list) and 1 <= len(pages) <= 300,
            "每次同步 1 至 300 页",
        )
        for page in pages:
            check(
                isinstance(page, str)
                and re.fullmatch(rf"{cid}_{u.id}_[0-9a-f]{{32}}\.jpg", page)
                and (DATA / page).is_file(),
                "课件页面无效",
            )
    item = Resource(
        cid=cid,
        title=field(p, "title"),
        node=p["node"],
        author=u.id,
        file=f or None,
        body="\n---\n".join(f"第 {i + 1} 页" for i in range(len(pages)))
        if pages
        else field(p, "body", 20000),
    )
    db.add(item)
    db.flush()
    rid = item.id
    if pages:
        db.add(SlideDeck(asset=rid, pages=pages))
    db.commit()
    await notify(cid)
    return {"id": rid}


@app.get(classes + "/files/{name}")
def download(cid: int, name: str, u=Depends(identity), db=Depends(database)):
    g = group(db, cid, u)
    require(Path(name).name == name and name.startswith(str(cid) + "_"))
    if name.endswith(".jpg"):
        decks = db.query(SlideDeck).join(Resource).filter(Resource.cid == cid)
        require(any(name in deck.pages for deck in decks))
        require((DATA / name).is_file(), "页面不存在", 404)
        return FileResponse(
            DATA / name,
            media_type="image/jpeg",
            headers={
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "private, no-store",
            },
        )
    if not db.query(Resource).filter_by(cid=cid, file=name).first():
        q = (
            db.query(Submission)
            .join(Assigned)
            .join(Task)
            .filter(Task.cid == cid, Submission.attachment == name)
        )
        require((q if u.id == g.teacher else q.filter(Assigned.uid == u.id)).first())
    require((DATA / name).is_file(), "文件不存在", 404)
    return FileResponse(DATA / name, filename=None if name.endswith(".mp4") else name)


@app.get(base + "/admin")
def manage(u=Depends(identity), db=Depends(database)):
    require(u.role == "admin")
    users = [
        dict(
            id=a.id,
            name=a.name,
            number=i.value,
            phone=phone(db, a.id),
            role=a.role,
            active=a.active,
            activated=bool(a.password_hash),
            classes=[m.cid for m in db.query(Member).filter_by(uid=a.id)],
        )
        for a, i in db.query(Account, Identifier)
        .join(Identifier)
        .filter(Identifier.kind == "school")
    ]
    return dict(
        users=users,
        classes=[
            dict(id=g.id, name=g.name, teacher=g.teacher, term=g.term, invite=g.invite)
            for g in db.query(Group)
        ],
    )


def enroll(db, number, name, role, cid):
    check(role in ("student", "teacher") and number and name, "信息不完整")
    if role == "student":
        lookup(db, Group, cid)
    a = (
        db.query(Account)
        .join(Identifier)
        .filter(Identifier.kind == "school", Identifier.value == number)
        .first()
    )
    code = None
    if not a:
        check(
            not db.query(Identifier).filter_by(value=number).first(), "登录标识已占用"
        )
        a = account(db, name, number, role)
        code = issue(db, a.id, "activate")
    else:
        check(
            a.role == role and a.name == name and role == "student",
            "账号重复或姓名不符",
        )
        check(not db.query(Member).filter_by(uid=a.id, cid=cid).first(), "本班学号重复")
    if role == "student":
        db.add(Member(uid=a.id, cid=cid))
    return code


@app.post(base + "/admin/add")
def append(p: dict, u=Depends(identity), db=Depends(database)):
    require(u.role == "admin")
    if p.get("role") == "class":
        t = lookup(db, Account, p.get("teacher"), role="teacher")
        g = setup_class(
            db,
            db.query(Course).first().id,
            t.id,
            field(p, "name", 80),
            field(p, "term", 50),
        )
        result = {"invite": g.invite}
    else:
        result = {
            "code": enroll(
                db,
                field(p, "number", 60),
                field(p, "name", 50),
                p.get("role"),
                p.get("cid"),
            )
        }
    db.commit()
    return result


@app.put(base + "/admin/users/{uid}/phone")
@app.post(base + "/admin/users/{uid}/reset-code")
@app.post(base + "/admin/users/{uid}/toggle")
async def edit_user(
    uid: int, p: dict, request: Request, u=Depends(identity), db=Depends(database)
):
    require(u.role == "admin" and uid != u.id)
    target = lookup(db, Account, uid)
    op = request.url.path.split("/")[-1]
    result = {}
    if op == "phone":
        require(target.role == "student")
        proof = field(p, "proofId", 40)
        num = p.get("phone")
        prev = db.query(Identifier).filter_by(uid=uid, kind="phone").first()
        if num:
            check(
                isinstance(num, str) and re.fullmatch("1[0-9]{10}", num),
                "请填写有效的 11 位手机号",
            )
            if prev:
                prev.value = num
            else:
                db.add(Identifier(uid=uid, kind="phone", value=num))
        elif prev:
            db.delete(prev)
        db.flush()
        result["phone"] = phone(db, uid)
        target.rev += 1
        op += " " + proof
    elif op == "reset-code":
        result["code"] = issue(db, uid, "reset" if target.password_hash else "activate")
    else:
        target.active = not target.active
        target.rev += 1
    db.add(Audit(uid=u.id, kind=op[:40], target=str(uid)))
    db.commit()
    await notify(uid=uid)
    return result


@app.post(base + "/admin/roster")
def roster(file: UploadFile, u=Depends(identity), db=Depends(database)):
    require(u.role == "admin")
    try:
        book = load_workbook(file.file, read_only=True, data_only=True)
        rows = list(book.active.iter_rows(min_row=1, max_col=3, values_only=True))
        check(rows[0] == ("学号", "姓名", "班级编号"), "表头应为学号、姓名、班级编号")
    except Exception:
        raise HTTPException(422, "请使用含学号、姓名、班级编号三列的 XLSX")
    results = []
    for i, (number, name, cid) in enumerate(rows[1:], 2):
        try:
            with db.begin_nested():
                check(bool(number and name), "学号、姓名不能为空")
                code = enroll(
                    db, str(number).strip(), str(name).strip(), "student", int(cid)
                )
            results.append(f"第{i}行成功 " + (code or "原账号"))
        except (HTTPException, ValueError, TypeError, IntegrityError) as e:
            results.append(f"第{i}行失败：" + getattr(e, "detail", "无效班级或重复"))
    db.commit()
    return {"results": results}


@app.get(base + "/export/{cid}")
def export(cid: int, u=Depends(identity), db=Depends(database)):
    wb = Workbook()
    sheet = wb.active

    def line(values):
        sheet.append(
            [
                "'" + v
                if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                else v
                for v in values
            ]
        )

    if u.role == "admin":
        line(["学号", "姓名", "班级编号"])
        for n, a, m in (
            db.query(Identifier, Account, Member)
            .select_from(Member)
            .join(Account, Member.uid == Account.id)
            .join(Identifier)
            .filter(Identifier.kind == "school")
        ):
            line([n.value, a.name, m.cid])
    else:
        g = group(db, cid, u)
        require(g.teacher == u.id)
        items, reports = assess(db, g, u)
        line(
            [
                "学生",
                "阶段成绩",
                "完成率(%)",
                "连续未达标",
                *[t["title"] for t in items],
            ]
        )
        for r in reports:
            line(
                [
                    r["name"],
                    r["score"],
                    r["rate"],
                    "、".join(NODES[k][0] for k in r["watch"]),
                    *[
                        next(
                            (a["points"] for a in t["rows"] if a["uid"] == r["uid"]),
                            None,
                        )
                        for t in items
                    ],
                ]
            )
    db.add(Audit(uid=u.id, kind="导出", target=str(cid)))
    db.commit()
    f = io.BytesIO()
    wb.save(f)
    return Response(
        f.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=course.xlsx"},
    )


@app.get("/", include_in_schema=False)
def index(request: Request):
    mobile = re.search("Android|iPhone|Mobile", request.headers.get("user-agent", ""))
    return RedirectResponse("/m/" if mobile else "/web/")


app.mount("/web", StaticFiles(directory=ROOT / "web/dist", html=True, check_dir=False))
app.mount(
    "/m",
    StaticFiles(directory=ROOT / "mobile/dist/build/h5", html=True, check_dir=False),
)


@app.get("/favicon.ico")
def icon():
    return Response(status_code=204)


def closest(content):
    words = {
        "syntax": ["变量", "条件", "语法", "循环", "if ", "//"],
        "list": ["列表", "下标", "字典", "键名"],
        "read": ["表格", "csv", "read_csv", "表头"],
        "clean": ["缺考", "缺失", "空值", "零分", "均分", "dropna", "fillna"],
        "group": ["分组", "聚合", "groupby", "count"],
        "chart": ["画图", "图表", "柱状图", "可视化"],
    }
    rank = {k: sum(1 for w in ws if w in content.lower()) for k, ws in words.items()}
    return max(rank, key=rank.get) if max(rank.values()) else None


async def model_answer(reference):
    # Only curated course content is allowed to leave this installation.
    import httpx

    if not os.getenv("MODEL_URL") or not os.getenv("MODEL_KEY"):
        return None
    async with httpx.AsyncClient(timeout=13) as client:
        response = await client.post(
            os.environ["MODEL_URL"],
            headers={"Authorization": "Bearer " + os.environ["MODEL_KEY"]},
            json={
                "model": os.getenv("MODEL_NAME", "course"),
                "messages": [
                    {
                        "role": "user",
                        "content": "仅依据下面课程资料，给初学者一个简短的中文解释和一个验证练习。不要添加链接。\n"
                        + reference,
                    }
                ],
            },
        )
        response.raise_for_status()
        result = response.json()["choices"][0]["message"]["content"]
        if isinstance(result, str) and 10 < len(result) < 1300 and "http" not in result:
            return result


@app.post(classes + "/assist")
async def assist(
    cid: int, p: dict, request: Request, u=Depends(identity), db=Depends(database)
):
    group(db, cid, u)

    def question():
        thread = lookup(
            db, Thread, p.get("thread"), cid=cid, scope="private", owner=u.id
        )
        require(not thread.resolved and not thread.closed, "请先重新打开问题", 409)
        last = (
            db.query(Message)
            .filter_by(thread=thread.id)
            .order_by(Message.id.desc())
            .first()
        )
        require(last and last.uid == u.id and not last.ai, "请先发送一条新的问题", 409)
        return thread, last

    thread, last = question()
    seq = last.id
    k = closest(last.text) or closest(thread.context)
    db.commit()
    answer = "没有找到对应的课程资料，问题已保留在老师的待答列表。"
    if k:
        v = NODES[k]
        try:
            tip = await asyncio.wait_for(model_answer("\n".join(v)), 14)
        except Exception:
            tip = None
        answer = (
            ("AI 辅助解释" if tip else "课程讲义提示")
            + " · "
            + v[0]
            + "\n"
            + (tip or v[3] + "\n" + v[5])
            + "\n可继续追问老师。"
        )
    lock(db)
    require(valid(db, request.cookies.get("sid"))[0], "请登录", 401)
    group(db, cid, u, True)
    thread, last = question()
    require(last.id == seq, "已有新消息", 409)
    db.add(Message(thread=thread.id, uid=u.id, ai=True, text=answer))
    db.commit()
    await notify(cid, u.id)
    return {}


@app.get(classes + "/practice/{node}")
@app.post(classes + "/practice/{node}")
def self_test(
    cid: int,
    node: str,
    p: dict | None = None,
    u=Depends(identity),
    db=Depends(database),
):
    group(db, cid, u)
    check(node in NODES, "知识点不存在")
    q = next(q for q in reversed(BANK) if q["node"] == node)
    if p is None:
        return public(q)
    index = integer(p.get("answer"), 0, len(q["choices"]) - 1)
    return dict(correct=index == q["correct"], answer=index, explain=q["explain"])
