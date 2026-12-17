"""Run against an isolated temporary database. Requires local Microsoft Edge."""

import asyncio
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "test-results"
OUT.mkdir(exist_ok=True)
sandbox = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(DATA_DIR=sandbox.name, DEMO="1", COOKIE_SECURE="0")
for key in ("DATABASE_URL", "MODEL_URL", "MODEL_KEY"):
    os.environ.pop(key, None)
from server.main import app

listener = socket.socket()
listener.bind(("127.0.0.1", 0))
url = "http://127.0.0.1:" + str(listener.getsockname()[1])
srv = uvicorn.Server(uvicorn.Config(app, log_level="error"))


def serve():
    # Use a socket selector for Edge's forced offline/online transitions on Windows.
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(srv.serve(sockets=[listener]))


worker = threading.Thread(target=serve, daemon=True)
worker.start()
deadline = time.monotonic() + 30
while not srv.started:
    if not worker.is_alive() or time.monotonic() > deadline:
        raise RuntimeError("Browser test server failed to start")
    time.sleep(0.1)
errors = []


def open_page(b, phone=False):
    p = b.new_page(
        is_mobile=phone,
        has_touch=phone,
        viewport={"width": 360, "height": 812}
        if phone
        else {"width": 1366, "height": 886},
    )
    p.set_default_timeout(10000)
    p.on("pageerror", lambda e: (errors.append(str(e)), print("ERROR", e)))
    p.on(
        "console",
        lambda e: (
            print(e.text[:180]) if e.type == "error" and "401" not in e.text else None
        ),
    )
    p.on(
        "response",
        lambda r: (
            print("HTTP", r.status, r.url, r.text()[:100])
            if r.status >= 400 and r.status != 401
            else None
        ),
    )
    p.on(
        "request",
        lambda req: (
            errors.append("Unexpected external request: " + req.url[:120])
            if req.url.startswith(("http://", "https://"))
            and not req.url.startswith(url + "/")
            else None
        ),
    )
    p.on("requestfailed", lambda req: print("failed", req.url[:120]))
    p.goto(
        url + ("/m/" if phone else "/web/"),
        wait_until="domcontentloaded",
        timeout=20000,
    )
    p.wait_for_timeout(650)
    return p


def snap(p, name):
    p.wait_for_timeout(550)
    p.mouse.move(2, 2)
    p.wait_for_timeout(250)
    p.screenshot(path=str(OUT / (name + ".png")), full_page=False)
    print(name, p.evaluate("document.body.scrollWidth"))
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")


def click(p, label):
    p.get_by_text(label, exact=True).first.click()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    print("Edge", b.version)
    s = open_page(b)
    m = open_page(b, True)
    t = open_page(b)
    snap(s, "login")
    click(s, "手机扫码访问")
    s.locator(".dialog img").wait_for()
    click(s, "关闭")
    snap(m, "mlogin")
    assert not errors, errors
    for p, name, role in [
        (s, "student", "学生端"),
        (t, "teacher", "教师端"),
        (m, "mobile", "学生端"),
    ]:
        if p == m:
            fields = p.locator(".login-form input")
            fields.nth(0).fill("13800000000")
            fields.nth(1).fill("Learn@123")
            p.locator(".login-form .large").tap()
        else:
            click(p, role)
        p.locator(".hero").wait_for()
        snap(p, name)

    def nav(p, text):
        p.locator("nav button, nav uni-button").filter(has_text=text).first.click()

    def fill(p, ph, text):
        p.get_by_placeholder(ph).first.fill(text)

    nav(s, "学习路径")
    snap(s, "path")
    click(s, "带着问题提问")
    fill(s, "写下问题", "老师，真实的零分也要去掉吗？")
    click(s, "发送")
    nav(t, "答疑讨论")
    t.locator(".inbox").get_by_text("真实的零分也要去掉吗", exact=False).first.click()
    t.locator(".chat-log").get_by_text(
        "真实的零分也要去掉吗", exact=False
    ).first.wait_for()
    fill(t, "写下问题", "真实零分要保留。使用 dropna() 只排除缺考，然后再求平均值。")
    click(t, "发送")
    s.locator(".chat-log").get_by_text("真实零分要保留", exact=False).wait_for()
    snap(t, "reply")
    click(s, "标记解决")
    snap(s, "resolved")
    # Take the student offline, then verify that the server restores the reply.
    s.context.set_offline(True)
    fill(t, "写下问题", "课后可以使用随堂自测来验证。")
    click(t, "发送")
    t.locator(".chat-log").get_by_text("随堂自测来验证", exact=False).wait_for()
    s.context.set_offline(False)
    s.locator(".chat-log").get_by_text("随堂自测来验证", exact=False).wait_for()
    s.reload(wait_until="domcontentloaded")
    nav(s, "答疑讨论")
    s.locator(".inbox button").filter(has_text="随堂自测来验证").first.click()
    s.locator(".chat-log").get_by_text("随堂自测来验证", exact=False).wait_for()
    nav(t, "互动课堂")
    t.locator(".empty select").select_option(index=1)
    click(t, "开始上课")
    nav(m, "互动课堂")
    click(m, "立即签到")
    t.get_by_text("1 / 6 已签到", exact=False).wait_for()
    click(t, "下一页")
    m.get_by_text("第 2 / 3 页", exact=False).first.wait_for()
    click(m, "这页没听懂")
    t.get_by_text("1 人有疑问", exact=False).first.wait_for()
    click(m, "收藏本页")
    t.get_by_text("1 人收藏", exact=False).first.wait_for()
    click(t, "抽签提问")
    m.get_by_text("获答者 林知夏", exact=False).first.wait_for()
    click(t, "发起抢答")
    click(m, "立即抢答")
    t.get_by_text("获答者 林知夏", exact=False).nth(1).wait_for()
    snap(m, "live-mobile")
    snap(t, "live")
    click(m, "课堂发言")
    m.locator(".compose textarea").first.fill("空值要删除吗？")
    click(m, "发送")
    t.locator(".inbox button").filter(has_text="空值要删除吗").first.click()
    fill(t, "写下问题", "保留原始记录，计算实考人数时排除空值。")
    click(t, "发送")
    m.locator(".chat-log").get_by_text("保留原始记录", exact=False).wait_for()
    # Other browsers can receive the broadcast before the sender has finished saving.
    t.wait_for_function(
        "() => document.querySelector('.compose textarea')?.value === ''"
    )
    click(t, "结束课堂")
    with t.expect_response(lambda r: r.url.endswith("/actions/end")) as end_request:
        click(t, "确认下课")
    assert end_request.value.ok
    t.locator(".history summary").first.wait_for()
    m.locator(".history summary").first.click()
    m.locator(".history").get_by_text("已收藏", exact=False).first.wait_for()
    m.locator(".history .line").filter(has_text="复习").first.tap()
    m.locator(".dialog .paper").wait_for()
    snap(m, "review")
    m.locator(".dialog .icon").click()
    nav(t, "班级学情")
    snap(t, "class")
    click(t, "布置补练")
    snap(t, "publish")
    click(t, "确认发布")
    nav(m, "作业测验")
    m.locator(".inbox-bell").first.tap()
    m.locator(".dialog .line").filter(has_text="专项补练").first.tap()
    click(m, "90")
    click(m, "s.dropna()")
    snap(m, "submission")
    click(m, "提交答卷")
    click(t, "批改")
    fill(t, "填写教师点评", "两题都答对了！继续练习分组统计，注意每个班的实考人数。")
    snap(t, "grade")
    click(t, "发布成绩与点评")
    m.get_by_text("教师点评", exact=False).first.wait_for()
    m.wait_for_timeout(2150)
    snap(m, "feedback")
    nav(s, "学习报告")
    s.get_by_text("+50 个百分点", exact=True).first.wait_for()
    snap(s, "report")
    nav(s, "首页")
    s.locator(".hero").get_by_text("分组统计与聚合", exact=True).wait_for()
    snap(s, "updated")
    nav(m, "答疑讨论")
    click(m, "班级讨论区")
    click(m, "发起讨论")
    m.locator(".compose textarea").first.fill("怎样计算各班均值？")
    click(m, "发送")
    nav(t, "答疑讨论")
    click(t, "班级讨论区")
    t.locator(".inbox").get_by_text("怎样计算各班均值？", exact=True).first.click()
    fill(t, "写下问题", "使用 groupby 后对成绩列求平均。")
    click(t, "发送")
    m.locator(".chat-log").get_by_text(
        "使用 groupby 后对成绩列求平均。", exact=True
    ).wait_for()
    snap(m, "discussion")
    nav(m, "学习路径")
    click(m, "重新诊断")
    for n, opt in enumerate([1, 0, 2, 1, 0, 2]):
        m.locator(".question").nth(n).locator(".choice").nth(opt).click()
    click(m, "生成学习路径")
    m.locator(".dialog").wait_for(state="hidden")
    nav(m, "首页")
    m.locator(".hero").get_by_text("综合应用与拓展", exact=True).wait_for()
    snap(m, "diagnosed")
    nav(s, "首页")
    s.locator(".inbox-bell").first.click()
    s.locator(".dialog .line").filter(has_text="教师已批改").first.click()
    s.get_by_text("教师点评", exact=False).first.wait_for()
    snap(s, "grade-notice")
    mobile_teacher = open_page(b, True)
    click(mobile_teacher, "教师端")
    mobile_teacher.locator(".hero").wait_for()
    nav(mobile_teacher, "班级学情")
    snap(mobile_teacher, "teacher-mobile")
    nav(mobile_teacher, "作业测验")
    click(mobile_teacher, "发布任务")
    mobile_teacher.locator(".card uni-input input").first.fill("手机端随堂练习")
    deadline_field = mobile_teacher.locator('input[type="datetime-local"]').last
    deadline_field.fill(deadline_field.input_value()[:11] + "18:30")
    click(mobile_teacher, "从题库添加")
    snap(mobile_teacher, "publish-mobile")
    click(mobile_teacher, "确认发布")
    mobile_teacher.locator(".page-title").get_by_text(
        "手机端随堂练习", exact=True
    ).wait_for()
    mobile_teacher.locator(".page-title").get_by_text("18:30", exact=False).wait_for()
    snap(mobile_teacher, "published-mobile")
    nav(m, "作业测验")
    m.get_by_text("手机端随堂练习", exact=True).first.wait_for()
    assert not errors, errors
    print("browser checks passed")
    for page in [s, m, t, mobile_teacher]:
        page.goto("about:blank")
        page.close()
    b.close()
srv.should_exit = True
worker.join(4)
