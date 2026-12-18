"""Functional integration tests. No shared production data."""

import os
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

store = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(DATA_DIR=store.name, DEMO="1", COOKIE_SECURE="0")
for name in ("DATABASE_URL", "MODEL_KEY", "MODEL_URL"):
    os.environ.pop(name, None)
from server.content import BANK, GRAPH, order, plan
from server.db import Grade, Session, now
from server.main import app, run_reports

API = "/api/v1"
C = API + "/classes/1"


def client(number, pwd="Learn@123"):
    c = TestClient(app)
    r = c.post(API + "/auth/login", json=dict(identifier=number, password=pwd))
    assert r.status_code == 200, r.text
    c.headers["x-csrf-token"] = r.json()["csrf"]
    return c


def act(c, op, data=None, status=200, key=None):
    r = c.post(
        C + "/actions/" + op,
        json={} if data is None else data,
        headers={"Idempotency-Key": key or uuid.uuid4().hex},
    )
    assert r.status_code == status, r.text
    return r.json()


def state(c):
    return c.get(C + "/state").json()


@pytest.fixture(scope="module", autouse=True)
def context():
    global s, t, b, admin
    with TestClient(app):
        s = client("2026001")
        t = client("T1001", "Teach@123")
        b = client("2026002")
        admin = client("admin", "Admin@123")
        yield


def test_login_identifiers():
    m = client("13800000000")
    assert m.get(API + "/auth/me").json() == s.get(API + "/auth/me").json()
    assert m.post(API + "/auth/logout").status_code == 204
    assert m.get(API + "/auth/me").status_code == 401
    assert s.get(API + "/auth/me").is_success


def test_wechat_disabled():
    assert not s.get(API + "/auth/capabilities").json()["wechat"]
    assert s.post(API + "/auth/wechat/exchange").status_code == 501


def test_activation_binding_and_revocation():
    path = API + "/admin"
    data = dict(role="student", cid=1, name="零号", number="00123")
    added = admin.post(path + "/add", json=data).json()
    payload = dict(studentNo="00123", password="Test123456", code=added["code"])
    assert s.post(API + "/auth/activate", json=payload).is_success
    assert s.post(API + "/auth/activate", json=payload).status_code == 422
    a = client("00123", "Test123456")
    uid = a.get(API + "/auth/me").json()["id"]
    link = path + f"/users/{uid}/phone"
    assert (
        admin.put(link, json=dict(proofId="X1", phone="13800000001")).status_code == 409
    )
    assert admin.put(link, json=dict(proofId="X1", phone="13900001234")).is_success
    assert a.get(API + "/auth/me").status_code == 401
    a = client("13900001234", "Test123456")
    assert not a.get(API + "/auth/me").json()["classes"]
    assert a.get(C + "/state").status_code == 403
    code = admin.post(path + f"/users/{uid}/reset-code", json={}).json()["code"]
    assert a.post(
        API + "/auth/reset",
        json=dict(studentNo="00123", code=code, newPassword="New123456"),
    ).is_success
    assert a.get(API + "/auth/me").status_code == 401


def test_goal_and_diagnosis():
    act(b, "diagnose", dict(goal="chart", answers=[1, 0, 2, 0, 0, 2], rev=0))
    r = state(b)["reports"][0]
    assert [p["node"] for p in r["plan"] if not p["passed"]] == ["clean"]
    act(b, "goal", dict(goal="group", rev=1))
    act(b, "goal", dict(goal="chart", rev=1), 409)
    assert state(b)["reports"][0]["plan"][-1]["node"] == "group"
    assert state(s)["reports"][0]["marks"]["clean"] == 50


def test_graph_and_order():
    graph = {**GRAPH, "syntax": ["chart"]}
    act(t, "graph", dict(graph=graph), 422)
    assert state(s)["graph"] == GRAPH
    assert len(order(GRAPH, None, {})) == 6
    assert plan(GRAPH, "clean", {"clean": 60})[-1]["passed"]


def test_read_conflict():
    a = state(s)["resources"][0]
    data = dict(asset=a["id"], page=2, rev=0)
    act(s, "reading", data)
    act(s, "reading", dict(data, page=1), 409)
    assert state(s)["resources"][0]["page"] == 2


def test_live_private_message():
    with s.websocket_connect(API + "/ws/1") as ws:
        assert ws.receive_text() == "refresh"
        tid = act(s, "ask", dict(scope="private", text="缺考", context="讲义第 2 页"))[
            "thread"
        ]
        assert ws.receive_text() == "refresh"
        assert not any(x["id"] == tid for x in state(b)["threads"])
        act(b, "reply", dict(thread=tid, text="越权"), 403)
        assert s.post(C + "/assist", json=dict(thread=tid)).is_success
        assert state(s)["threads"][0]["messages"][-1]["ai"]
        r = act(t, "reply", dict(thread=tid, text="排除缺考"))
        act(s, "seen", dict(thread=tid, last=r["message"]))
        assert state(t)["threads"][0]["delivered"] == r["message"]
        act(s, "resolve", dict(thread=tid, last=r["message"]))
        assert state(t)["threads"][0]["resolved"]
        act(s, "reply", dict(thread=tid, text="还想问一下"))
        assert not state(t)["threads"][0]["resolved"]


def test_discussion():
    tid = act(s, "ask", dict(scope="discussion", text="分组"))["thread"]
    act(b, "reply", dict(thread=tid, text="groupby"))
    act(t, "pin", dict(thread=tid))
    act(t, "close", dict(thread=tid))
    act(s, "reply", dict(thread=tid, text="再问"), 409)
    act(t, "close", dict(thread=tid))
    act(s, "reply", dict(thread=tid, text="再问"))


def test_attendance_draw_race():
    act(t, "start", dict(title="测试课堂", minutes=10, checkin="qr"))
    live = state(s)["live"]
    data = dict(lesson=live["id"], prompt="抢答题")
    assert "signCode" not in live and "roster" not in live
    code = state(t)["live"]["signCode"]
    qr = C + "/lesson-qr?lesson=" + str(live["id"])
    assert t.get(qr).headers["content-type"] == "image/png"
    assert s.get(qr).status_code == 403
    act(s, "sign", data, 403)
    act(s, "sign", dict(data, code="INVALID"), 403)
    act(s, "stopCheckin", data, 403)
    act(t, "stopCheckin", data)
    act(s, "sign", dict(data, code=code), 409)
    act(t, "reopenCheckin", data)
    act(s, "sign", dict(data, code=code), 403)
    code = state(t)["live"]["signCode"]
    for user in [s, b, s]:
        act(user, "sign", dict(data, code=code.lower()))
    assert len([r for r in state(t)["live"]["roster"] if r["at"]]) == 2
    assert state(t)["live"]["signs"] == 2
    act(t, "poll", dict(data, question="进度如何", options=["跟得上", "请慢些"]))
    poll = state(s)["live"]["polls"][0]
    vote = dict(data, poll=poll["id"], choice=0)
    act(s, "vote", vote)
    act(s, "vote", vote, 409)
    act(b, "finishPoll", vote, 403)
    assert state(t)["live"]["polls"][0]["counts"] == [1, 0]
    assert "votes" not in state(b)["live"]["polls"][0]
    act(t, "finishPoll", vote)
    act(b, "vote", vote, 409)
    for _ in range(2):
        act(t, "draw", data)
    assert len({a["winner"] for a in state(t)["live"]["activities"]}) == 2
    act(t, "draw", data, 422)
    act(t, "race", data)
    aid = state(s)["live"]["activities"][0]["id"]

    def buzz(c):
        return c.post(
            C + "/actions/buzz",
            json=dict(data, activity=aid),
            headers={"Idempotency-Key": uuid.uuid4().hex},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(buzz, [s, b])) == [200, 409]
    act(t, "end", data)
    assert not state(s)["live"]
    assert t.get(qr).status_code == 409
    act(s, "sign", dict(data, code=code), 409)


def test_presentation_upload_and_sync():
    jpg = b"\xff\xd8\xffx\xff\xd9"

    def put(user, data=jpg):
        return user.post(
            C + "/upload", files={"file": ("page.jpg", data, "image/jpeg")}
        )

    assert put(s).status_code == 422
    assert put(t, b"wrong").status_code == 422
    pages = [put(t).json()["file"] for _ in range(2)]
    url = C + "/files/" + pages[0]
    assert s.get(url).status_code == 403
    doc = dict(node="clean", title="计算均值", slides=pages)
    assert (
        t.post(C + "/resources", json=dict(doc, slides=pages * 150)).status_code == 200
    )
    assert (
        t.post(
            C + "/resources", json=dict(doc, slides=pages * 150 + pages[:1])
        ).status_code
        == 422
    )
    assert (
        t.post(C + "/resources", json=dict(doc, slides=["../abc.jpg"])).status_code
        == 422
    )
    rid = t.post(C + "/resources", json=doc).json()["id"]
    assert s.get(url).headers["content-type"] == "image/jpeg"
    act(t, "start", dict(title="按页投放"))
    lesson = state(t)["live"]["id"]
    params = dict(lesson=lesson, asset=rid)
    act(b, "project", params, 403)
    act(t, "project", params)
    act(t, "page", dict(lesson=lesson, page=2))
    assert state(s)["live"]["page"] == 2
    act(t, "page", dict(lesson=lesson, page=3), 422)
    act(t, "end", params)
    assert state(s)["history"][0]["asset"] == rid


def test_assignment_grade_feedback():
    form = dict(
        kind="补练",
        questions=[BANK[3], BANK[6]],
        title="个人",
        uid=3,
        retry=True,
        deadline=now() + 3600,
    )
    act(s, "publish", form, 403)
    task = act(t, "publish", form)["task"]
    assert not any(v["id"] == task for v in state(b)["tasks"])
    assert "correct" not in state(s)["tasks"][0]["questions"][0]
    act(b, "submit", dict(task=task, answers=[1, 1]), 403)
    act(s, "draft", dict(task=task, answers=[0, None]))
    old = act(s, "submit", dict(task=task, answers=[0, None]))
    assert state(t)["tasks"][0]["accuracy"] == 0
    data = dict(task=task, answers=[1, 1], version=1)
    sub = act(s, "submit", data, key="retry")
    assert sub == act(s, "submit", data, key="retry")
    act(s, "submit", dict(data, answers=[0, 0]), 409, key="retry")
    act(t, "grade", dict(submission=old["submission"], scores=[0, 0], note="旧"), 409)
    assert state(t)["tasks"][0]["accuracy"] == 100
    grade = act(
        t,
        "grade",
        dict(submission=sub["submission"], scores=[0, 0], note="保留真实零分"),
    )
    result = state(s)
    assert result["tasks"][0]["rows"][0]["points"] == 20
    assert result["reports"][0]["marks"]["clean"] == 100
    assert result["reports"][0]["change"]["clean"] == 50
    assert result["reports"][0]["watch"] == []
    act(
        t,
        "grade",
        dict(
            submission=sub["submission"],
            scores=[10, 10],
            note="更正",
            grade=grade["grade"],
        ),
    )
    with Session() as db:
        assert db.query(Grade).filter_by(submission=sub["submission"]).count() == 2


def test_permissions_and_reports():
    assert admin.get(C + "/state").status_code == 403
    assert s.get(API + "/export/1").status_code == 403
    assert t.get(API + "/export/1").content[:2] == b"PK"
    run_reports()
    assert len(state(s)["weekly"]) == 1
    assert "连续两次" in str(state(t)["weekly"]) and "连续两次" not in str(
        state(s)["weekly"]
    )


def test_teaching_slide_feedback_and_history():
    res = next(a for a in state(t)["resources"] if not a.get("slides"))
    act(t, "start", dict(title="同步课堂", minutes=10, asset=res["id"]))
    lid = state(s)["live"]["id"]
    act(t, "page", dict(lesson=lid, page=2))
    assert state(s)["live"]["page"] == 2
    params = dict(lesson=lid, page=2, kind="puzzled", on=True)
    act(s, "mark", params)
    act(s, "mark", params)
    act(s, "mark", dict(params, kind="saved"))
    assert not state(b)["live"]["flags"]
    assert state(t)["live"]["flags"] == [dict(page=2, puzzled=1, saved=1)]
    act(t, "mark", params, 403)
    act(s, "mark", dict(params, page=4), 422)
    question = act(
        s, "ask", dict(scope="class", text="这一页能再举个例子吗？", lesson=lid)
    )
    act(t, "reply", dict(thread=question["thread"], text="看第二行的空值处理"))
    act(t, "end", dict(lesson=lid))
    history = state(s)["history"][0]
    assert history["questions"] == [question["thread"]]
    assert history["flags"][0]["saved"] == 1
    assert not state(b)["history"][0]["flags"]
    act(s, "reply", dict(thread=question["thread"], text="课后发言"), 409)
    act(s, "mark", params, 409)


def test_mobile_entry_and_self_test():
    assert s.get(API + "/health").json()["ok"]
    assert (
        s.get(
            "/", headers={"user-agent": "iPhone Mobile"}, follow_redirects=False
        ).headers["location"]
        == "/m/"
    )
    assert s.get("/", follow_redirects=False).headers["location"] == "/web/"
    assert s.get(API + "/mobile-qr").content.startswith(b"\x89PNG")
    assert s.get(C + "/qr").status_code == 403
    assert t.get(C + "/qr").content.startswith(b"\x89PNG")
    assert "correct" not in s.get(C + "/practice/clean").json()
    assert s.post(C + "/practice/clean", json={"answer": 1}).json()["correct"]


def test_targeted_notices_have_account_bound_read_state():
    data = dict(
        title="定向通知示例",
        kind="作业",
        questions=[BANK[2]],
        deadline=now() + 3600,
        uid=3,
    )
    task = act(t, "publish", data, key="private-assignment")["task"]
    act(t, "publish", data, key="private-assignment")

    def notices(c):
        return [
            v
            for v in state(c)["notices"]
            if v["kind"] == "task" and v["target"] == task
        ]

    assert len(notices(s)) == 1 and notices(s)[0]["unread"]
    assert not notices(b)
    item = notices(s)[0]["id"]
    assert act(b, "read", dict(id=item))["count"] == 0
    assert act(s, "read", dict(id=item))["count"] == 1
    assert not notices(client("13800000000"))[0]["unread"]
    sub = act(s, "submit", dict(task=task, answers=[2]))
    assert "已提交" in notices(t)[0]["label"]
    act(t, "grade", dict(submission=sub["submission"], scores=[10], note="很好"))
    assert "已批改" in notices(s)[0]["label"]
    assert not notices(b)
    act(t, "publish", dict(data, title="尚未开放", opens=now() + 600))
    assert all("尚未开放" not in v["label"] for v in state(s)["notices"])


def test_private_notices_and_teacher_initiated_message():
    r = act(
        t, "ask", dict(uid=3, scope="private", context="课后辅导", text="有什么问题吗")
    )
    tid = r["thread"]

    def visible(c):
        return [
            n
            for n in state(c)["notices"]
            if n["target"] == tid and n["kind"] == "thread"
        ]

    assert visible(s)[0]["unread"] and not visible(b)
    act(s, "seen", dict(thread=tid, last=r["message"]))
    assert not visible(s)[0]["unread"]
    act(s, "reply", dict(thread=tid, text="想复习分组统计"))
    assert visible(t)[0]["unread"] and not visible(b)


def test_quiz_release_adaptation_and_moderation():
    act(t, "start", dict(title="课堂练习"))
    a = dict(lesson=state(t)["live"]["id"])
    initial = state(s)["reports"][0]
    question = dict(
        a,
        event="sendQuiz",
        kind="多选",
        node="syntax",
        text="哪些是整数？",
        choices=["1", "1.5", "2"],
        correct="02",
        explain="整型",
        seconds=60,
    )
    act(t, "session", question)
    answer = dict(a, event="answer", quiz=1, value="20")
    act(s, "session", answer, 403)
    for user in [s, b]:
        act(user, "sign", a)
    act(s, "session", question, 403)
    act(t, "session", question, 409)
    act(s, "session", dict(answer, value="55"), 422)
    act(s, "session", answer)
    act(s, "session", answer, 409)
    q = state(s)["live"]["board"]["quizzes"][0]
    assert q["mine"] == "02" and not set(q).intersection(
        ["correct", "explain", "counts", "rows", "answers", "right"]
    )
    assert state(t)["live"]["board"]["quizzes"][0]["counts"] == [1, 0, 1]
    result = dict(a, event="revealQuiz", quiz=1)
    act(t, "session", result, 409)
    act(t, "session", dict(result, event="extendQuiz"))
    act(t, "session", dict(result, event="stopQuiz"))
    act(b, "session", answer, 409)
    assert state(s)["reports"][0]["marks"] == initial["marks"]
    act(t, "session", result)
    r = state(s)["reports"][0]
    assert "1 次随堂测验" in r["sources"]["syntax"] and initial["score"] == r["score"]
    assert "随堂测验" not in state(b)["reports"][0]["sources"]["syntax"]
    assert "rows" not in state(b)["live"]["board"]["quizzes"][0]
    act(t, "session", dict(a, event="group", count=2))
    assert {state(c)["live"]["board"]["myGroup"] for c in [s, b]} == {1, 2}
    act(s, "session", dict(a, event="post", text="解法"))
    assert not state(b)["live"]["board"]["posts"]
    act(t, "session", dict(a, event="sharePost", post=1, anonymous=True))
    post = state(b)["live"]["board"]["posts"][0]
    assert "uid" not in post and post["name"] == "匿名同学"
    act(t, "session", dict(a, event="sharePost", post=0))
    assert not state(b)["live"]["board"]["posts"]
    for i, (kind, correct, value) in enumerate(
        [
            ("简答", "参考", "说明"),
            ("判断", "0", "1"),
            ("填空", "abc", "abc"),
            ("单选", "0", "1"),
        ],
        2,
    ):
        act(t, "session", dict(question, kind=kind, correct=correct, seconds=0))
        act(s, "session", dict(answer, quiz=i, value=value))
        act(t, "session", dict(result, quiz=i, event="stopQuiz"))
        act(t, "session", dict(result, quiz=i))
        if i == 2:
            assert state(s)["reports"][0]["marks"] == r["marks"]
    act(t, "end", a)
    h = state(s)["history"][0]["board"]
    assert (
        len(h["quizzes"]) == 5
        and h["quizzes"][0]["right"] == 0
        and h["quizzes"][3]["right"] is None
    )
    r = state(s)["reports"][0]
    assert (
        "3 次随堂测验" in r["sources"]["syntax"]
        and r["marks"]["syntax"] < 60
        and not r["plan"][0]["passed"]
    )
    assert r["score"] == initial["score"]


def test_web_and_mobile_assets(monkeypatch):
    import re

    from server.db import ROOT

    monkeypatch.setenv("CLASSROOM_PUBLIC_URL", "http://192.168.1.25:8137")
    assert s.get(API + "/health").json() == {
        "ok": True,
        "version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
    }
    assert (
        s.get(API + "/auth/capabilities").json()["mobileUrl"]
        == "http://192.168.1.25:8137/m/"
    )
    assert s.get(API + "/mobile-qr").content.startswith(b"\x89PNG")
    for agent, route in [("Windows", "/web/"), ("iPhone", "/m/"), ("Android", "/m/")]:
        page = s.get("/", headers={"user-agent": agent})
        assert page.url.path == route and page.is_success
        scripts = re.findall(r'<script[^>]+src="([^"]+)"', page.text)
        assert scripts
        for js in scripts:
            assert js.startswith(route) and s.get(js).is_success
