from pathlib import Path

from .content import BANK, GOALS, NODES, order, question
from .db import (
    DATA,
    Activity,
    Assigned,
    Attendance,
    Audit,
    Grade,
    Lesson,
    LessonPass,
    LessonPoll,
    Member,
    Message,
    Notice,
    Position,
    Receipt,
    Resource,
    SlideMark,
    Submission,
    Task,
    Thread,
    now,
)

"""Class-bound writes, in a single transaction protected by classroom row lock."""
import secrets

from fastapi import HTTPException


def require(ok, detail="没有权限执行该操作", code=403):
    if not ok:
        raise HTTPException(code, detail)


def check(ok, detail):
    require(ok, detail, 422)


def field(data, key, limit=120, optional=False):
    v = data.get(key, "")
    check(
        isinstance(v, str) and (optional or v.strip()) and len(v) <= limit,
        f"请填写有效内容，最多 {limit} 字",
    )
    return v.strip()


def integer(v, lo=1, hi=2147483647):
    check(type(v) is int and lo <= v <= hi, "数值或范围无效")
    return v


def add(db, record):
    db.add(record)
    db.flush()
    return record


def lookup(db, model, key, **filters):
    obj = db.query(model).filter_by(id=integer(key), **filters).first()
    require(obj, "记录不存在或不在当前班级", 404)
    return obj


def grade_for(qs, answers):
    return [
        q["points"] if q["choices"] and a == q["correct"] else 0
        for q, a in zip(qs, answers)
    ]


def validate_questions(qs):
    check(isinstance(qs, list) and 1 <= len(qs) <= 40, "请设置 1 至 40 道题目")
    result = []
    for q in qs:
        check(isinstance(q, dict) and q.get("node") in NODES, "请选择知识点")
        options = q.get("choices", [])
        check(
            isinstance(options, list)
            and len(options) in (0, 2, 3, 4, 5, 6)
            and all(isinstance(s, str) and 0 < len(s.strip()) <= 200 for s in options),
            "请检查选项",
        )
        result.append(
            question(
                q["node"],
                field(q, "text", 2000),
                options,
                integer(q.get("correct"), 0, len(options) - 1) if options else None,
                field(q, "explain", 1000, True),
                integer(q.get("points", 10), 1, 100),
            )
        )
    return result


def write(db, g, user, op, p):
    teacher = user.id == g.teacher
    member = db.query(Member).filter_by(cid=g.id, uid=user.id).first()
    require(
        teacher or (member and (member.joined or op == "sign")),
        "请联系老师确认你在班级名单内",
    )
    require(not g.archived, "归档班级只读", 409)

    def inform(uid, kind, entity, label, opens=None):
        db.add(
            Notice(
                cid=g.id,
                uid=uid,
                kind=kind,
                target=entity.id,
                label=label[:160],
                opens=opens or now(),
            )
        )

    def student(uid):
        require(
            db.query(Member).filter_by(cid=g.id, uid=integer(uid), joined=True).first(),
            "该学生不在本班",
        )
        return uid

    def active():
        l = db.query(Lesson).filter_by(cid=g.id, closed=None).first()
        require(l and l.id == p.get("lesson"), "课堂已结束或已切换，请刷新", 409)
        return l

    if op == "read":
        q = (
            db.query(Notice)
            .filter_by(cid=g.id, uid=user.id, read_at=None)
            .filter(Notice.opens <= now())
        )
        if p.get("id") is not None:
            q = q.filter_by(id=integer(p["id"]))
        return {"count": q.update({"read_at": now()}, synchronize_session=False)}
    if op in ("goal", "diagnose"):
        require(member)
        require(member.goal_rev == p.get("rev"), "其他设备已经更改目标，请刷新", 409)
        check(p.get("goal") in GOALS or p.get("goal") == None, "请选择有效目标")
        member.goal = p.get("goal")
        if op == "diagnose":
            a = p.get("answers")
            check(isinstance(a, list) and len(a) == 6, "请完成六道诊断题")
            member.diagnosis = {
                q["node"]: 100 if integer(v, 0, 2) == q["correct"] else 0
                for q, v in zip(BANK, a)
            }
        member.goal_rev += 1
        return {"rev": member.goal_rev}
    if op == "graph":
        require(teacher)
        try:
            order(p["graph"], None, {})
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        g.graph = p["graph"]
    elif op == "reading":
        require(member)
        asset = lookup(db, Resource, p.get("asset"), cid=g.id)
        pos = db.query(Position).filter_by(member=member.id, asset=asset.id).first()
        if not pos:
            pos = add(db, Position(member=member.id, asset=asset.id))
        require(
            pos.rev == p.get("rev"),
            f"阅读进度已更新至第 {pos.page} 页，请重新打开",
            409,
        )
        pos.page = integer(p.get("page"), 1, len(asset.body.split("\n---\n")))
        if asset.file and asset.file.endswith(".mp4"):
            length = integer(p.get("duration"), 1, 43200)
            timeline = dict(pos.segments or {})
            for s in p.get("seconds", [])[:120]:
                sec = str(integer(s, 0, length - 1))
                timeline[sec] = timeline.get(sec, 0) + 1
            pos.segments = timeline
            pos.done = pos.done or len(timeline) >= length * 0.9
        elif p.get("done"):
            check(pos.page == len(asset.body.split("\n---\n")), "请读至最后一页")
            pos.done = True
        pos.rev += 1
        return {"page": pos.page, "rev": pos.rev, "done": pos.done}
    elif op == "publish":
        require(teacher)
        kind = p.get("kind")
        check(
            kind in ["作业", "测验", "考试", "报告", "补练", "课堂练习"], "任务类型无效"
        )
        opens = integer(p.get("opens") or now())
        due = integer(p.get("deadline"))
        check(due > max(now(), opens), "截止时间必须晚于当前和开放时间")
        qs = validate_questions(p.get("questions"))
        ids = (
            [student(p["uid"])]
            if p.get("uid")
            else [m.uid for m in db.query(Member).filter_by(cid=g.id, joined=True)]
        )
        check(ids, "班级尚无已加入的学生")
        t = add(
            db,
            Task(
                cid=g.id,
                title=field(p, "title"),
                instructions=field(p, "instructions", 3000, True),
                questions=qs,
                kind=kind,
                deadline=due,
                opens=opens,
                retry=bool(p.get("retry")),
            ),
        )
        for uid in ids:
            db.add(Assigned(task=t.id, uid=uid))
            inform(uid, "task", t, "新" + t.kind + " · " + t.title, opens)
        return {"task": t.id}
    elif op in ("submit", "draft"):
        require(member)
        task = lookup(db, Task, p.get("task"), cid=g.id)
        a = db.query(Assigned).filter_by(uid=user.id, task=task.id).first()
        require(a)
        require(task.opens <= now() < task.deadline, "任务未开放或已截止", 409)
        s = (
            db.query(Submission)
            .filter_by(assigned=a.id)
            .order_by(Submission.id.desc())
            .first()
        )
        if s:
            require(
                task.retry and not db.query(Grade).filter_by(submission=s.id).first(),
                "本次提交已锁定",
                409,
            )
        require(
            p.get("version", 0) == (s.version if s else 0),
            "已有更新的提交，请刷新",
            409,
        )
        answers = p.get("answers")
        check(
            isinstance(answers, list) and len(answers) == len(task.questions),
            "答卷不匹配",
        )
        for q, v in zip(task.questions, answers):
            if v == None:
                continue
            if q["choices"]:
                integer(v, 0, len(q["choices"]) - 1)
            else:
                check(isinstance(v, str) and len(v) <= 8000, "简答最多 8000 字")
        if op == "draft":
            a.draft = answers
            return {}
        file = p.get("file")
        if file:
            check(
                isinstance(file, str)
                and file.startswith(f"{g.id}_{user.id}_")
                and Path(file).name == file
                and file.endswith((".docx", ".pdf"))
                and (DATA / file).is_file(),
                "附件无效",
            )
        check(
            file or any(v is not None and v != "" for v in answers),
            "请选择答案或填写内容",
        )
        sub = add(
            db,
            Submission(
                assigned=a.id,
                version=s.version + 1 if s else 1,
                answers=answers,
                attachment=file,
            ),
        )
        a.draft = None
        inform(g.teacher, "task", task, user.name + " 已提交 · " + task.title)
        return {"submission": sub.id, "version": sub.version, "created": sub.created}
    elif op == "grade":
        require(teacher)
        sub = lookup(db, Submission, p.get("submission"))
        a = db.get(Assigned, sub.assigned)
        t = lookup(db, Task, a.task, cid=g.id)
        require(
            not db.query(Submission)
            .filter_by(assigned=a.id)
            .filter(Submission.version > sub.version)
            .first(),
            "学生已重交，需重新批改",
            409,
        )
        prev = (
            db.query(Grade)
            .filter_by(submission=sub.id)
            .order_by(Grade.id.desc())
            .first()
        )
        require(
            p.get("grade") == (prev.id if prev else None), "已有新成绩，请重新打开", 409
        )
        proposed = p.get("scores", [])
        check(len(proposed) == len(t.questions), "请逐项评分")
        scores = grade_for(t.questions, sub.answers)
        for i, q in enumerate(t.questions):
            if not q["choices"]:
                scores[i] = integer(proposed[i], 0, q["points"])
        note = field(p, "note", 2000)
        grade = add(
            db, Grade(submission=sub.id, scores=scores, note=note, author=user.id)
        )
        db.add(
            Audit(
                uid=user.id, kind="改分" if prev else "发布成绩", target=str(grade.id)
            )
        )
        inform(
            a.uid,
            "task",
            t,
            ("教师已更新成绩 · " if prev else "教师已批改 · ") + t.title,
        )
        return {"grade": grade.id}
    elif op == "start":
        require(teacher)
        require(
            not db.query(Lesson).filter_by(cid=g.id, closed=None).first(), "已开课", 409
        )
        if p.get("asset"):
            lookup(db, Resource, p["asset"], cid=g.id)
        l = add(
            db,
            Lesson(
                cid=g.id,
                title=field(p, "title", 100),
                sign_until=now() + 60 * integer(p.get("minutes", 15), 1, 180),
                asset=p.get("asset"),
            ),
        )
        if p.get("checkin") == "qr":
            db.add(LessonPass(lesson=l.id, code=secrets.token_hex(4).upper()))
        for m in db.query(Member).filter_by(cid=g.id, joined=True):
            inform(m.uid, "lesson", l, "老师已开课 · " + l.title)
    elif op in ("stopCheckin", "reopenCheckin"):
        require(teacher)
        lesson = active()
        entry = db.get(LessonPass, lesson.id)
        require(entry, "本节没有开启扫码签到", 409)
        t = now()
        if op == "stopCheckin":
            require(lesson.sign_until > t, "签到已结束", 409)
            lesson.sign_until = t
        else:
            require(lesson.sign_until <= t, "签到仍在进行", 409)
            entry.code = secrets.token_hex(4).upper()
            lesson.sign_until = t + 300
    elif op == "session":
        from .board import update_board

        update_board(db, active(), user.id, teacher, p)
    elif op in ("poll", "vote", "finishPoll"):
        lesson = active()
        poll = db.query(LessonPoll).filter_by(lesson=lesson.id, ended=0).first()
        if op == "poll":
            require(teacher)
            require(not poll, "请先结束上一次投票", 409)
            choices = p.get("options")
            check(
                isinstance(choices, list) and 2 <= len(choices) <= 6,
                "请设置 2 至 6 个选项",
            )
            choices = [field({"choice": v}, "choice", 60) for v in choices]
            check(len(set(choices)) == len(choices), "选项不可重复")
            db.add(
                LessonPoll(
                    lesson=lesson.id,
                    question=field(p, "question", 160),
                    options=choices,
                    votes={},
                )
            )
        else:
            require(poll and poll.id == p.get("poll"), "投票已结束", 409)
            if op == "finishPoll":
                require(teacher)
                poll.ended = 1
            else:
                require(
                    member
                    and db.query(Attendance)
                    .filter_by(lesson=lesson.id, uid=user.id)
                    .first(),
                    "请先签到",
                )
                require(str(user.id) not in poll.votes, "已经投过票", 409)
                poll.votes = {
                    **poll.votes,
                    str(user.id): integer(p.get("choice"), 0, len(poll.options) - 1),
                }
    elif op == "mark":
        require(member)
        lesson = active()
        require(lesson.asset, "本次课堂没有同步讲义", 409)
        asset = lookup(db, Resource, lesson.asset, cid=g.id)
        page = integer(p.get("page"), 1, len(asset.body.split("\n---\n")))
        kind = p.get("kind")
        check(
            kind in ("puzzled", "saved") and type(p.get("on")) is bool,
            "请选择收藏或疑问",
        )
        mark = (
            db.query(SlideMark)
            .filter_by(lesson=lesson.id, uid=user.id, page=page)
            .first()
        )
        if not mark:
            mark = add(db, SlideMark(lesson=lesson.id, uid=user.id, page=page))
        setattr(mark, kind, p["on"])
        return dict(page=page, kind=kind, on=p["on"])
    elif op in ("sign", "end", "page", "draw", "race", "buzz", "resetDraw", "project"):
        l = active()
        if op in ("sign", "buzz"):
            require(member)
            signed = db.query(Attendance).filter_by(lesson=l.id, uid=user.id).first()
            if op == "sign":
                if not signed:
                    require(now() < l.sign_until, "签到时间已过", 409)
                    entry = db.get(LessonPass, l.id)
                    require(member.joined or entry)
                    if entry:
                        require(
                            field(p, "code", 12, True).upper() == entry.code,
                            "请扫描教师展示的本节课二维码，或在电脑端输入正确的签到码",
                        )
                    member.joined = True
                    add(db, Attendance(lesson=l.id, uid=user.id))
            else:
                require(signed, "请先签到", 409)
                a = lookup(db, Activity, p.get("activity"), lesson=l.id, mode="race")
                require(not a.winner and now() < a.ends, "抢答已结束", 409)
                a.winner = user.id
        else:
            require(teacher)
            if op == "end":
                l.closed = now()
                db.query(Thread).filter_by(lesson=l.id, scope="class").update(
                    {"closed": True}
                )
            elif op == "project":
                require(not l.asset, "课堂已有课件，请刷新", 409)
                l.asset = lookup(db, Resource, p.get("asset"), cid=g.id).id
                l.page = 1
            elif op == "page":
                asset = lookup(db, Resource, l.asset, cid=g.id)
                l.page = integer(p.get("page"), 1, len(asset.body.split("\n---\n")))
            elif op == "resetDraw":
                l.round_no += 1
            else:
                winner = None
                if op == "draw":
                    people = {
                        a.uid for a in db.query(Attendance).filter_by(lesson=l.id)
                    }
                    drawn = {
                        a.winner
                        for a in db.query(Activity).filter_by(
                            lesson=l.id, round_no=l.round_no, mode="draw"
                        )
                    }
                    check(people - drawn, "暂无可抽取的签到学生，请等待签到或重置本轮")
                    winner = secrets.choice(sorted(people - drawn))
                else:
                    require(
                        not db.query(Activity)
                        .filter_by(lesson=l.id, mode="race", winner=None)
                        .filter(Activity.ends > now())
                        .first(),
                        "已有抢答进行中",
                        409,
                    )
                add(
                    db,
                    Activity(
                        lesson=l.id,
                        round_no=l.round_no,
                        mode=op,
                        winner=winner,
                        ends=now()
                        + (
                            integer(p.get("seconds", 30), 5, 300) if op == "race" else 0
                        ),
                        prompt=field(p, "prompt", 500),
                    ),
                )
    elif op in ("ask", "reply", "resolve", "seen", "pin", "close"):
        if op == "ask":
            scope = p.get("scope")
            check(scope in ["private", "discussion", "class"], "无效的可见范围")
            owner = student(p.get("uid")) if teacher and scope == "private" else user.id
            lesson = active() if scope == "class" else None
            thread = add(
                db,
                Thread(
                    cid=g.id,
                    owner=owner,
                    scope=scope,
                    lesson=lesson.id if lesson else None,
                    context=field(p, "context", 180, True),
                ),
            )
        else:
            thread = lookup(db, Thread, p.get("thread"), cid=g.id)
            require(teacher or thread.owner == user.id or thread.scope != "private")
        if op in ("ask", "reply"):
            require(not thread.closed, "讨论已关闭", 409)
            if thread.lesson:
                require(not db.get(Lesson, thread.lesson).closed, "课堂已结束", 409)
            if thread.scope != "private" and not teacher:
                exam = (
                    db.query(Task)
                    .join(Assigned)
                    .filter(
                        Task.cid == g.id,
                        Assigned.uid == user.id,
                        Task.kind == "考试",
                        Task.opens <= now(),
                        Task.deadline > now(),
                    )
                    .first()
                )
                require(not exam, "考试期间请使用私聊")
            thread.resolved = False
            msg = add(
                db, Message(thread=thread.id, uid=user.id, text=field(p, "text", 2000))
            )
            if thread.scope == "private":
                inform(
                    thread.owner if teacher else g.teacher,
                    "thread",
                    thread,
                    user.name + " 发来私聊 · " + (thread.context or "师生答疑"),
                )
            elif thread.scope == "discussion" and thread.owner != user.id:
                inform(
                    thread.owner,
                    "thread",
                    thread,
                    user.name + " 回复讨论 · " + (thread.context or "班级讨论"),
                )
            return {"thread": thread.id, "message": msg.id}
        if op == "seen":
            last = lookup(db, Message, p.get("last"), thread=thread.id)
            r = db.query(Receipt).filter_by(uid=user.id, thread=thread.id).first()
            if not r:
                db.add(Receipt(thread=thread.id, uid=user.id, last=last.id))
            else:
                r.last = max(r.last, last.id)
            if (
                db.query(Message)
                .filter_by(thread=thread.id)
                .order_by(Message.id.desc())
                .first()
                .id
                == last.id
            ):
                db.query(Notice).filter_by(
                    cid=g.id, uid=user.id, kind="thread", target=thread.id, read_at=None
                ).update({"read_at": now()})
        elif op == "resolve":
            require(thread.owner == user.id)
            require(
                db.query(Message)
                .filter_by(thread=thread.id)
                .order_by(Message.id.desc())
                .first()
                .id
                == p.get("last"),
                "有新回复，请先阅读",
                409,
            )
            thread.resolved = not thread.resolved
        else:
            require(teacher and thread.scope == "discussion")
            if op == "pin":
                thread.pinned = not thread.pinned
            else:
                thread.closed = not thread.closed
    elif op == "invite":
        require(teacher)
        g.invite = secrets.token_hex(4).upper()
    else:
        raise HTTPException(404, "未知操作")
    return {}
