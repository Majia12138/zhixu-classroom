from datetime import datetime

from .board import board_view, include_quizzes
from .content import BANK, GOALS, NODES, plan, public
from .db import (
    TZ,
    Account,
    Activity,
    Assigned,
    Attendance,
    Grade,
    Lesson,
    LessonPass,
    LessonPoll,
    LessonBoard,
    SlideDeck,
    Identifier,
    Member,
    Message,
    Notice,
    Position,
    Receipt,
    Report,
    Resource,
    SlideMark,
    Submission,
    Task,
    Thread,
    now,
)

"""Build role-filtered projections. Never return another student's work."""
from collections import defaultdict


def pct(n, d):
    return round(n * 100 / d, 1) if d else None


def assess(db, g, user, as_of=None):
    cutoff = as_of or now() + 1
    teacher = user.id == g.teacher
    members = db.query(Member).filter_by(cid=g.id, joined=True)
    if not teacher:
        members = members.filter_by(uid=user.id)
    people = {m.uid: m for m in members}
    names = dict(
        db.query(Account.id, Account.name).filter(Account.id.in_(people.keys())).all()
    )
    history = {u: [] for u in people}
    tasks = db.query(Task).filter_by(cid=g.id).order_by(Task.id.desc()).all()
    if as_of is not None:
        tasks = [t for t in tasks if t.opens < as_of]
    ids = [t.id for t in tasks]
    assignments = defaultdict(list)
    for a in db.query(Assigned).filter(
        Assigned.task.in_(ids), Assigned.uid.in_(people.keys())
    ):
        assignments[a.task].append(a)
    subs = {
        s.assigned: s
        for s in db.query(Submission)
        .join(Assigned)
        .filter(
            Assigned.task.in_(ids),
            Assigned.uid.in_(people.keys()),
            Submission.created < cutoff,
        )
        .order_by(Submission.id)
    }
    grades = {
        r.submission: r
        for r in db.query(Grade)
        .filter(
            Grade.submission.in_([s.id for s in subs.values()]), Grade.created < cutoff
        )
        .order_by(Grade.id)
    }
    items = []
    for t in tasks:
        if not teacher and (t.opens > now() or not assignments[t.id]):
            continue
        qs = t.questions
        maximum = sum(q["points"] for q in qs)
        correct = [0] * len(qs)
        rows = []
        for a in assignments[t.id]:
            s = subs.get(a.id)
            grade = grades.get(s.id) if s else None
            row = dict(
                uid=a.uid,
                name=names[a.uid],
                submission=s.id if s else None,
                submitted=s.created if s else None,
                version=s.version if s else 0,
                answers=s.answers if s else [],
                file=s.attachment if s else None,
                graded=grade.created if grade else None,
                grade=grade.id if grade else None,
                points=sum(grade.scores) if grade else None,
                scores=grade.scores if grade else [],
                note=grade.note if grade else "",
            )
            if not teacher:
                row["draft"] = a.draft
            if s:
                for i, q in enumerate(qs):
                    if q["choices"] and s.answers[i] == q["correct"]:
                        correct[i] += 1
            if t.opens <= now():
                history[a.uid].append((t, row, maximum))
            rows.append(row)
        submitted = sum(1 for r in rows if r["submission"])
        shown = teacher or bool(rows[0]["grade"])
        obj = sum(bool(q["choices"]) for q in qs)
        item = dict(
            id=t.id,
            title=t.title,
            kind=t.kind,
            deadline=t.deadline,
            opens=t.opens,
            instructions=t.instructions,
            retry=t.retry,
            maximum=maximum,
            rows=rows,
            questions=qs if shown else [public(q) for q in qs],
        )
        if teacher:
            item.update(
                count=len(rows),
                submitted=submitted,
                pending=sum(1 for r in rows if r["submission"] and not r["grade"]),
                accuracy=pct(sum(correct), submitted * obj),
                rates=[
                    pct(n, submitted) if q["choices"] else None
                    for n, q in zip(correct, qs)
                ],
            )
        items.append(item)
    board_states = [
        row.state
        for row in db.query(LessonBoard)
        .join(Lesson, Lesson.id == LessonBoard.lesson)
        .filter(Lesson.cid == g.id)
        .order_by(Lesson.id.desc())
    ]
    reports = []
    for uid, m in people.items():
        marks = dict(m.diagnosis or {})
        dims = defaultdict(lambda: [0, 0])
        evidence = defaultdict(list)
        earned = total = complete = 0
        missed = []
        for t, r, maximum in history[uid]:
            if r["submission"]:
                complete += 1
            elif t.deadline < cutoff:
                missed.append(t.title)
            if not r["grade"]:
                continue
            earned += r["points"]
            total += maximum
            per = defaultdict(lambda: [0, 0])
            for q, v in zip(t.questions, r["scores"]):
                for pair in (per[q["node"]], dims[NODES[q["node"]][1]]):
                    pair[0] += v
                    pair[1] += q["points"]
            for k, (n, d) in per.items():
                evidence[k].append((r["submitted"], t.id, n / d * 100))
        watch = []
        change = {}
        for k, events in evidence.items():
            events.sort(reverse=True)
            last = events[0][2]
            prev = events[1][2] if len(events) > 1 else marks.get(k)
            if len(events) > 1 and max(prev, last) < 60:
                watch.append(k)
            marks[k] = round(last, 1)
            if prev is not None:
                change[k] = round(last - prev, 1)
        sources = include_quizzes(board_states, uid, cutoff, marks, evidence)
        reports.append(
            dict(
                uid=uid,
                sources=sources,
                name=names[uid],
                marks=marks,
                watch=watch,
                change=change,
                missed=missed,
                score=pct(earned, total),
                complete=complete,
                total=len(history[uid]),
                rate=pct(complete, len(history[uid])),
                dimensions={k: pct(*p) for k, p in dims.items()},
                goal=m.goal,
                diagnosis=m.diagnosis,
                rev=m.goal_rev,
                plan=plan(g.graph, m.goal, marks),
            )
        )
    return items, reports


def conversations(db, g, user, names):
    teacher = g.teacher == user.id
    threads = db.query(Thread).filter_by(cid=g.id)
    if not teacher:
        threads = threads.filter(
            (Thread.scope != "private") | (Thread.owner == user.id)
        )
    threads = threads.all()
    ids = [t.id for t in threads]
    lines = defaultdict(list)
    seen = defaultdict(dict)
    for r in db.query(Receipt).filter(Receipt.thread.in_(ids)):
        seen[r.thread][r.uid] = r.last
    for m in db.query(Message).filter(Message.thread.in_(ids)).order_by(Message.id):
        lines[m.thread].append(
            dict(
                id=m.id,
                uid=m.uid,
                name="课程助手" if m.ai else names.get(m.uid, "同学"),
                created=m.created,
                text=m.text,
                ai=m.ai,
            )
        )
    result = []
    for t in threads:
        messages = lines[t.id]
        other = g.teacher if not teacher else t.owner
        result.append(
            dict(
                id=t.id,
                owner=t.owner,
                name=names.get(t.owner),
                scope=t.scope,
                lesson=t.lesson,
                context=t.context,
                resolved=t.resolved,
                pinned=t.pinned,
                closed=t.closed,
                messages=messages,
                delivered=seen[t.id].get(other, 0) if t.scope == "private" else 0,
                unread=sum(
                    x["id"] > seen[t.id].get(user.id, 0) and x["uid"] != user.id
                    for x in messages
                ),
            )
        )
    return sorted(
        result, key=lambda t: (t["pinned"], t["messages"][-1]["id"]), reverse=True
    )


def lesson_details(db, g, user, names, threads):
    """A teacher sees attendance totals and aggregated flags. A student sees only their own marks."""
    teacher = user.id == g.teacher
    recent = (
        db.query(Lesson).filter_by(cid=g.id).order_by(Lesson.id.desc()).limit(21).all()
    )
    ids = [l.id for l in recent]
    attendance = defaultdict(list)
    times = defaultdict(dict)
    roster = []
    if teacher:
        roster = (
            db.query(Account.id, Account.name, Identifier.value)
            .join(Member, Member.uid == Account.id)
            .outerjoin(
                Identifier,
                (Identifier.uid == Account.id) & (Identifier.kind == "school"),
            )
            .filter(Member.cid == g.id)
            .order_by(Account.id)
            .all()
        )
    for a in db.query(Attendance).filter(Attendance.lesson.in_(ids)):
        attendance[a.lesson].append(a.uid)
        times[a.lesson][a.uid] = a.created
    pages = defaultdict(dict)
    marks = db.query(SlideMark).filter(SlideMark.lesson.in_(ids))
    if not teacher:
        marks = marks.filter_by(uid=user.id)
    for mark in marks:
        if not (mark.puzzled or mark.saved):
            continue
        row = pages[mark.lesson].setdefault(
            mark.page, {"page": mark.page, "puzzled": 0, "saved": 0}
        )
        row["puzzled"] += int(mark.puzzled)
        row["saved"] += int(mark.saved)
    events = defaultdict(list)
    for a in (
        db.query(Activity).filter(Activity.lesson.in_(ids)).order_by(Activity.id.desc())
    ):
        events[a.lesson].append(
            dict(
                id=a.id,
                mode=a.mode,
                prompt=a.prompt,
                winner=names.get(a.winner),
                mine=a.winner == user.id,
                ends=a.ends,
                round=a.round_no,
            )
        )
    live = None
    history = []
    boards = {
        b.lesson: b.state
        for b in db.query(LessonBoard).filter(LessonBoard.lesson.in_(ids))
    }
    for lesson in recent:
        signs = attendance[lesson.id]
        rec_polls = []
        for poll in (
            db.query(LessonPoll)
            .filter_by(lesson=lesson.id)
            .order_by(LessonPoll.id.desc())
        ):
            rec_polls.append(
                dict(
                    id=poll.id,
                    question=poll.question,
                    options=poll.options,
                    ended=bool(lesson.closed or poll.ended),
                    mine=poll.votes.get(str(user.id)),
                    counts=[
                        list(poll.votes.values()).count(i)
                        for i in range(len(poll.options))
                    ],
                )
            )
        rec = dict(
            id=lesson.id,
            title=lesson.title,
            opened=lesson.opened,
            closed=lesson.closed,
            sign_until=lesson.sign_until,
            polls=rec_polls,
            board=board_view(
                boards.get(lesson.id, {}), user.id, teacher, lesson.closed, names
            ),
            signs=len(signs),
            signed=user.id in signs,
            present=[names[u] for u in signs if u in names] if teacher else [],
            page=lesson.page,
            asset=lesson.asset,
            round=lesson.round_no,
            activities=events[lesson.id],
            flags=sorted(pages[lesson.id].values(), key=lambda x: x["page"]),
            questions=[
                t["id"]
                for t in threads
                if t["lesson"] == lesson.id and t["scope"] == "class"
            ],
        )
        if teacher:
            rec["roster"] = [
                dict(uid=uid, name=name, number=number, at=times[lesson.id].get(uid))
                for uid, name, number in roster
            ]
        if lesson.closed is None:
            entry = db.get(LessonPass, lesson.id)
            rec["requiresCode"] = bool(entry)
            if teacher and entry and now() < lesson.sign_until:
                rec["signCode"] = entry.code
            live = rec
        else:
            history.append(rec)
    return live, history[:20]


def snapshot(db, g, user):
    teacher = g.teacher == user.id
    items, reports = assess(db, g, user)
    members = {m.uid: m for m in db.query(Member).filter_by(cid=g.id, joined=True)}
    names = dict(
        db.query(Account.id, Account.name)
        .filter(Account.id.in_([g.teacher, *members]))
        .all()
    )
    threads = conversations(db, g, user, names)
    live, history = lesson_details(db, g, user, names, threads)
    positions = (
        {p.asset: p for p in db.query(Position).filter_by(member=members[user.id].id)}
        if not teacher
        else {}
    )
    decks = {
        d.asset: d.pages
        for d in db.query(SlideDeck).join(Resource).filter(Resource.cid == g.id)
    }
    resources = []
    for a in db.query(Resource).filter_by(cid=g.id).order_by(Resource.id.desc()):
        p = positions.get(a.id)
        resources.append(
            dict(
                id=a.id,
                title=a.title,
                body=a.body,
                slides=decks.get(a.id),
                file=a.file,
                node=a.node,
                rev=p.rev if p else 0,
                page=p.page if p else 1,
                done=p.done if p else False,
                segments=p.segments if p else {},
            )
        )
    weeks = [
        dict(week=r.week, **r.body)
        for r in db.query(Report)
        .filter_by(cid=g.id, uid=user.id)
        .order_by(Report.week.desc())
        .limit(12)
    ]
    inbox = (
        db.query(Notice).filter_by(uid=user.id, cid=g.id).filter(Notice.opens <= now())
    )
    unread_count = inbox.filter_by(read_at=None).count()
    notices = [
        dict(
            id=n.id,
            label=n.label,
            kind=n.kind,
            target=n.target,
            time=n.opens,
            unread=n.read_at is None,
        )
        for n in inbox.order_by(
            Notice.read_at.is_(None).desc(), Notice.opens.desc(), Notice.id.desc()
        ).limit(50)
    ]
    return dict(
        viewer=user.id,
        unread=unread_count,
        notices=notices,
        tasks=items,
        reports=reports,
        resources=resources,
        live=live,
        history=history,
        threads=threads,
        weekly=weeks,
        teacher=names[g.teacher],
        size=len(members),
        graph=g.graph,
        invite=g.invite if teacher else None,
        goals=GOALS,
        nodes=NODES,
        bank=BANK if teacher else [public(q) for q in BANK[:6]],
        serverTime=now(),
    )


def weekly(db, g, week):
    # Close each natural week at Monday 00:00 in the course timezone.
    end = int(datetime.fromisoformat(week).replace(tzinfo=TZ).timestamp())
    start = end - 7 * 86400
    items, students = assess(db, g, db.get(Account, g.teacher), end)

    def save(uid, data):
        if not db.query(Report).filter_by(uid=uid, cid=g.id, week=week).first():
            result = Report(uid=uid, cid=g.id, week=week, body=data)
            db.add(result)
            db.flush()
            db.add(
                Notice(
                    cid=g.id,
                    uid=uid,
                    kind="report",
                    target=result.id,
                    label="上周学习报告已生成 · " + week,
                )
            )

    for r in students:
        next_step = next((x for x in r["plan"] if not x["passed"]), None)
        errors = []
        reviewed = 0
        for t in items:
            for a in t["rows"]:
                if a["uid"] != r["uid"] or not a["grade"] or a["graded"] < start:
                    continue
                reviewed += 1
                if a["points"] < t["maximum"]:
                    errors.append(t["title"] + " · " + a["note"])
        save(
            r["uid"],
            dict(
                score=r["score"],
                lines=[
                    f"截至周末已提交 {r['complete']}/{r['total']} 项",
                    f"上周收到 {reviewed} 份批改" if reviewed else "上周暂无新测评",
                    "下一步："
                    + (NODES[next_step["node"]][0] if next_step else "综合应用"),
                    *errors[:5],
                ],
            ),
        )
    scores = [r["score"] for r in students if r["score"] is not None]
    fresh = [
        t
        for t in items
        if any(a["submitted"] and a["submitted"] >= start for a in t["rows"])
    ]
    save(
        g.teacher,
        dict(
            score=round(sum(scores) / len(scores), 1) if scores else None,
            lines=[
                f"上周有新提交的任务 {len(fresh)} 项",
                "连续两次未达标："
                + ("、".join(r["name"] for r in students if r["watch"]) or "无"),
                "有逾期未交："
                + ("、".join(r["name"] for r in students if r["missed"]) or "无"),
                *[
                    t["title"] + " · 客观题正确率 " + str(t["accuracy"]) + "%"
                    for t in fresh
                    if t["accuracy"] != None
                ][:6],
            ],
        ),
    )
