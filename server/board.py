"""Real-time exercises, student contributions and random groups for one lesson."""

from copy import deepcopy
from secrets import SystemRandom
from .actions import require, check, field, integer
from .content import NODES
from .db import LessonBoard, Attendance, now


def ended(q, t):
    return bool(q.get("stopped") or (q["until"] and q["until"] <= t))


def answer(q, p, key):
    v = field(p, key, 6 if q["choices"] else 800)
    if q["choices"]:
        check(
            all(c in "012345" and int(c) < len(q["choices"]) for c in v)
            and len(set(v)) == len(v)
            and (q["kind"] == "多选" or len(v) == 1),
            "选项无效",
        )
        return "".join(sorted(v))
    return v


def update_board(db, lesson, uid, teacher, p):
    record = db.get(LessonBoard, lesson.id)
    if not record:
        record = LessonBoard(
            lesson=lesson.id, state={"quizzes": [], "posts": [], "groups": []}
        )
        db.add(record)
    state = deepcopy(record.state)
    quizzes = state["quizzes"]
    q = quizzes[0] if quizzes else None
    t = now()
    event = p.get("event")
    signed = [a.uid for a in db.query(Attendance).filter_by(lesson=lesson.id)]
    if not teacher:
        require(uid in signed, "请先签到")
    if event == "post":
        require(not teacher)
        posts = state["posts"]
        check(sum(a["uid"] == uid for a in posts) < 10, "本节课最多投稿 10 次")
        posts.insert(
            0,
            dict(
                id=len(posts) + 1,
                uid=uid,
                text=field(p, "text", 1000),
                at=t,
                page=lesson.page,
            ),
        )
    elif event == "answer":
        require(not teacher)
        require(
            q and q["id"] == p.get("quiz") and not ended(q, t),
            "本题已收答或已切换",
            409,
        )
        require(str(uid) not in q["answers"], "已提交，请勿重复作答", 409)
        q["answers"][str(uid)] = dict(value=answer(q, p, "value"), at=t)
    else:
        require(teacher)
        if event == "sendQuiz":
            require(not q or ended(q, t), "请先结束当前答题", 409)
            kind = field(p, "kind")
            node = field(p, "node")
            check(
                kind in ("单选", "多选", "判断", "填空", "简答") and node in NODES,
                "请检查题型与知识点",
            )
            seconds = integer(p.get("seconds"), 0, 3600)
            check(seconds == 0 or seconds >= 10, "限时至少 10 秒")
            choices = []
            if kind == "判断":
                choices = ["正确", "错误"]
            elif kind in ("单选", "多选"):
                options = p.get("choices")
                check(
                    isinstance(options, list) and 2 <= len(options) <= 6,
                    "请填写 2 至 6 个选项",
                )
                choices = [field({"v": v}, "v", 180) for v in options]
                check(len(set(choices)) == len(choices), "选项不可重复")
            item = dict(
                id=len(quizzes) + 1,
                kind=kind,
                node=node,
                text=field(p, "text", 1000),
                explain=field(p, "explain", 1000, True),
                page=lesson.page,
                sent=t,
                until=t + seconds if seconds else 0,
                answers={},
                choices=choices,
            )
            item["correct"] = answer(item, p, "correct")
            quizzes.insert(0, item)
        elif event in ("stopQuiz", "extendQuiz", "revealQuiz"):
            require(q and q["id"] == p.get("quiz"), "题目已切换", 409)
            if event == "stopQuiz":
                require(not ended(q, t), "已收答", 409)
                q["stopped"] = t
            elif event == "extendQuiz":
                require(
                    not q.get("stopped") and not q.get("released") and q["until"],
                    "本题无法延时",
                    409,
                )
                q["until"] = max(t, q["until"]) + 30
            else:
                require(
                    ended(q, t) and not q.get("released"),
                    "请先收答，且不要重复公布",
                    409,
                )
                q["released"] = t
        elif event == "sharePost":
            target = integer(p.get("post"), 0, len(state["posts"]))
            state.update(share=target, anonymous=p.get("anonymous") is not False)
        elif event == "group":
            count = integer(p.get("count"), 2, min(20, len(signed)))
            SystemRandom().shuffle(signed)
            state["groups"] = [signed[i::count] for i in range(count)]
        else:
            check(False, "未知课堂操作")
    record.state = state


def board_view(b, uid, teacher, closed, names):
    quizzes = []
    for q in b.get("quizzes", []):
        answers = q["answers"]
        result = {
            k: v for k, v in q.items() if k not in ("answers", "correct", "explain")
        }
        result.update(
            ended=bool(closed or ended(q, now())),
            submitted=len(answers),
            mine=answers.get(str(uid), {}).get("value"),
        )
        if teacher or q.get("released"):
            result.update(
                correct=q["correct"],
                explain=q["explain"],
                counts=[
                    sum(str(i) in a["value"] for a in answers.values())
                    for i in range(len(q["choices"]))
                ],
                right=None
                if q["kind"] == "简答"
                else sum(a["value"] == q["correct"] for a in answers.values()),
            )
        if teacher:
            result["rows"] = [
                dict(name=names.get(int(i)), uid=int(i), **a)
                for i, a in answers.items()
            ]
        quizzes.append(result)
    posts = []
    for post in b.get("posts", []):
        owner = post["uid"]
        if teacher or owner == uid or post["id"] == b.get("share"):
            a = dict(post)
            del a["uid"]
            a.update(
                mine=uid == owner,
                name=names.get(owner)
                if teacher or not b.get("anonymous") or owner == uid
                else "匿名同学",
            )
            posts.append(a)
    groups = b.get("groups", [])
    return dict(
        quizzes=quizzes,
        posts=posts,
        groups=[[names.get(i) for i in group] for group in groups],
        myGroup=next((i for i, group in enumerate(groups, 1) if uid in group), 0),
        share=0 if closed else b.get("share", 0),
        anonymous=b.get("anonymous", True),
    )


def include_quizzes(boards, uid, cutoff, marks, evidence):
    scores = {k: [] for k in NODES}
    for b in boards:
        for q in b.get("quizzes", []):
            a = q["answers"].get(str(uid))
            k = q["node"]
            if (
                not q.get("released")
                or q["released"] >= cutoff
                or not a
                or q["kind"] == "简答"
                or (evidence.get(k) and a["at"] < evidence[k][0][0])
            ):
                continue
            if len(scores[k]) < 3:
                scores[k].append(100 if a["value"] == q["correct"] else 0)
    sources = {}
    for k, values in scores.items():
        n = len(values)
        base = "已批改任务" if evidence.get(k) else "入课诊断" if k in marks else ""
        if k in marks:
            values.append(marks[k])
        if n:
            marks[k] = round(sum(values) / len(values), 1)
        sources[k] = " + ".join(v for v in (base, f"{n} 次随堂测验" if n else "") if v)
    return sources
