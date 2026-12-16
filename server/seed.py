import os
import secrets

from argon2 import PasswordHasher

from .actions import add, grade_for, write
from .content import BANK, GRAPH, NODES, question
from .db import (
    Account,
    Assigned,
    Base,
    Course,
    Grade,
    Group,
    Identifier,
    Member,
    Resource,
    Session,
    Submission,
    Task,
    engine,
    now,
)

hasher = PasswordHasher()
DEMO = os.getenv("DEMO", "1") == "1"


def account(db, name, number, role, password=None, phone=None):
    a = add(
        db,
        Account(
            name=name,
            role=role,
            password_hash=hasher.hash(password) if password else None,
        ),
    )
    db.add(Identifier(uid=a.id, kind="school", value=number))
    if phone:
        db.add(Identifier(uid=a.id, kind="phone", value=phone))
    return a


def setup_class(db, course, teacher, name, term):
    g = add(
        db,
        Group(
            name=name,
            teacher=teacher,
            course=course,
            term=term,
            invite=secrets.token_hex(4).upper(),
            graph=GRAPH,
        ),
    )
    for k, (title, _, aim, body, sample, tip) in NODES.items():
        db.add(
            Resource(
                cid=g.id,
                node=k,
                title=title + " · 课程讲义",
                author=teacher,
                body=aim
                + "\n\n"
                + body
                + "\n---\n示例代码\n\n"
                + sample
                + "\n---\n要点回顾\n\n"
                + tip,
            )
        )
    return g


def init():
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        if db.query(Account).count():
            return
        course = add(
            db,
            Course(
                title="Python 编程与数据分析基础", code="PY101", credits=3, hours=48
            ),
        )
        if not DEMO:
            if len(os.getenv("ADMIN_PASSWORD", "")) < 12:
                raise RuntimeError("请先设置 ADMIN_PASSWORD（至少12位）")
            account(db, "系统管理员", "admin", "admin", os.environ["ADMIN_PASSWORD"])
            return
        teacher = account(db, "陈老师", "T1001", "teacher", "Teach@123")
        account(db, "教务管理员", "admin", "admin", "Admin@123")
        g = setup_class(db, course.id, teacher.id, "数据科学 01 班", "2026 秋季")
        g.invite = "PY2026"
        students = []
        for i, name in enumerate(
            ["林知夏", "周明远", "许宁", "陆晨", "沈安", "方思雨"]
        ):
            s = account(
                db,
                name,
                str(2026001 + i),
                "student",
                "Learn@123",
                "1380000000" + str(i),
            )
            students.append(s)
            db.add(
                Member(
                    cid=g.id,
                    uid=s.id,
                    goal="group" if i != 1 else None,
                    joined=True,
                    diagnosis={
                        "syntax": 100,
                        "list": 100,
                        "read": 100,
                        "clean": 0,
                        "group": 0,
                        "chart": 0,
                    }
                    if i != 1
                    else None,
                )
            )
        db.flush()
        for j, title in enumerate(
            ["表格读取与预处理", "缺失值处理随堂测验", "班级成绩统计实践"]
        ):
            qs = [
                [BANK[2], BANK[3]],
                [BANK[3], BANK[6]],
                [
                    BANK[7],
                    question(
                        "group",
                        "写出分组统计各班实考均分的 Python 代码，并解释如何处理缺考。",
                        [],
                        None,
                        "按班级分组，对有效成绩列求平均。",
                        20,
                    ),
                ],
            ][j]
            start = now() - (8 - j * 4) * 86400 - 3600
            t = add(
                db,
                Task(
                    cid=g.id,
                    title=title,
                    kind=["作业", "测验", "作业"][j],
                    questions=qs,
                    instructions="请独立作答，并检查提交内容。",
                    opens=start,
                    created=start,
                    deadline=start + 3 * 86400,
                    retry=j == 2,
                ),
            )
            for i, s in enumerate(students):
                a = add(db, Assigned(task=t.id, uid=s.id))
                if i == 1 or (j == 2 and i != 2) or (i == 5 and j == 1):
                    continue
                ans = (
                    [2, 0 if i in (0, 3) else 1]
                    if j == 0
                    else [0 if i in (0, 3, 4) else 1, 1 if i != 3 else 2]
                    if j == 1
                    else [2, "df.groupby('班级')['成绩'].mean() 会忽略空值。"]
                )
                sub = add(
                    db,
                    Submission(
                        assigned=a.id, answers=ans, created=start + 600, version=1
                    ),
                )
                if j != 2:
                    scores = grade_for(qs, ans)
                    db.add(
                        Grade(
                            submission=sub.id,
                            scores=scores,
                            note="注意区分缺考和零分，再试一次均值计算。"
                            if 0 in scores
                            else "思路清晰，可以继续分组统计。",
                            author=teacher.id,
                            created=start + 1200,
                        )
                    )
        threads = {}
        for i, scope, text in [
            (0, "private", "老师，缺考填成零分为什么会拉低平均分？"),
            (2, "discussion", "如何在分组统计时同时看到实考人数和均分？"),
            (3, "private", "老师，dropna 会把真实的零分也删掉吗？"),
        ]:
            threads[i] = write(
                db,
                g,
                students[i],
                "ask",
                dict(
                    text=text,
                    scope=scope,
                    context="数据清洗与缺失值" if i != 2 else "分组统计与聚合",
                ),
            )
        write(
            db,
            g,
            teacher,
            "reply",
            dict(
                thread=threads[0]["thread"],
                text="两人实考时总分除以 2，填零后变成除以 3。试着用 dropna() 保留真实零分，再比较结果。",
            ),
        )
