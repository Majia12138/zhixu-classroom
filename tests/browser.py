"""Run against an isolated temporary database. Requires local Microsoft Edge."""

import asyncio
import os
import socket
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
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


def sample_deck():
    # Minimal two-page OOXML fixture. Only the isolated browser test uploads it.
    path = OUT / "sample.pptx"
    ns = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with ZipFile(path, "w", ZIP_DEFLATED) as z:
        # Large uncompressed dummy media entry must never be sent or decoded.
        z.writestr("ppt/media/lecture.mp4", bytes(35 * 1024 * 1024), compress_type=0)
        z.writestr(
            "ppt/presentation.xml",
            f'<p:presentation {ns}><p:sldIdLst><p:sldId id="256" r:id="rId1"/><p:sldId id="257" r:id="rId2"/></p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/></p:presentation>',
        )
        z.writestr(
            "ppt/_rels/presentation.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(
                f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
                for i in [1, 2]
            )
            + "</Relationships>",
        )
        for i, color in enumerate(["DFEFFF", "FFEBD2"], 1):
            z.writestr(
                f"ppt/slides/slide{i}.xml",
                f'<p:sld {ns}><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></p:bgPr></p:bg><p:spTree><p:sp><p:nvSpPr><p:cNvPr id="2" name="Test"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="600000" y="900000"/><a:ext cx="10000000" cy="1800000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/><a:p><a:r><a:rPr sz="3600"/><a:t>数据可视化 · {i}</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>',
            )
    return path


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

    assert s.locator(".route-track button").count() == 6
    s.locator(".route-sheet summary").click()
    s.locator(".route-sheet").get_by_text("未答不计", exact=False).wait_for()
    nav(s, "学习路径")
    snap(s, "path")
    for goal, size, result in [("clean", 4, 1), ("chart", 6, 2), ("group", 5, 0)]:
        click(s, "调整目标")
        s.locator(".dialog select").select_option(goal)
        assert s.locator(".goal-preview span").count() == size
        click(s, "生成学习路径")
        s.locator(".veil").wait_for(state="hidden")
        assert s.locator(".split .step").count() == size
        s.get_by_text("目标实训", exact=False).first.click()
        lab = s.locator(".goal-lab")
        assert lab.locator("a").nth(1).get_attribute("download") == goal + ".py"
        lab.locator(".choice").nth(result).click()
        lab.get_by_text("回答正确", exact=True).wait_for()
        if goal == "group":
            s.wait_for_timeout(3400)
            snap(s, "goal-lab")
        s.get_by_label("关闭实训").click()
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
    snap(t, "ready")
    click(t, "试用折线图课例")
    snap(t, "setup")
    click(t, "开始上课")
    nav(s, "互动课堂")
    t.locator(".codebox img").wait_for()
    t.get_by_role("button", name="放大签到码").click()
    t.wait_for_function(
        "() => document.querySelector('.large-code')?.naturalWidth > 100"
    )
    old_code = t.locator(".sign-code").inner_text()
    click(t, "提前结束签到")
    click(t, "开启 5 分钟补签")
    t.locator(".large-code").wait_for()
    assert t.locator(".sign-code").inner_text() != old_code
    t.get_by_label("关闭签到窗口").click()
    url_for_sign = t.locator(".codebox").get_attribute("data-checkin")
    assert url_for_sign.startswith(url + "/web/?checkin=")
    m.goto(url_for_sign)
    click(m, "确认签到并进入课堂")
    t.get_by_text("1 / 6 已签到", exact=False).first.wait_for()
    click(t, "查看名单")
    t.locator(".roll-list").get_by_text("林知夏", exact=False).first.wait_for()
    t.get_by_label("关闭签到窗口").click()
    t.get_by_role("button", name="下一页").click()
    s.locator(".deck-controls").get_by_text("2 / 3").wait_for()
    click(s, "这页没听懂")
    t.get_by_text("1 人有疑问", exact=False).first.wait_for()
    click(s, "收藏本页")
    t.get_by_text("1 人收藏", exact=False).first.wait_for()
    s.locator(".send-line textarea").fill("老师，为什么下午四点是高峰？")
    s.locator(".send-line button").click()
    t.locator(".bubble").filter(has_text="老师，为什么下午四点是高峰").wait_for()
    click(t, "回复")
    t.locator(".send-line textarea").fill(
        "可能和下课时间有关。我们还需要哪些数据来验证？"
    )
    t.locator(".send-line button").click()
    s.locator(".bubble").filter(has_text="可能和下课时间有关").wait_for()
    t.get_by_role("button", name="上一页").click()
    t.locator(".stage .trend").wait_for()
    s.locator(".stage .trend").wait_for()
    click(s, "这页没听懂")
    t.get_by_text("1 人有疑问", exact=False).first.wait_for()
    t.evaluate("window.scrollTo(0,0)")
    snap(t, "live")
    snap(s, "student-live")
    t.set_viewport_size({"width": 1024, "height": 768})
    snap(t, "compact")
    t.set_viewport_size({"width": 1366, "height": 886})
    click(t, "抽签提问")
    fill(t, "输入课堂提问", "空值怎么处理？")
    click(t, "开始抽签")
    s.get_by_text("获答者 林知夏", exact=False).first.wait_for()
    t.locator(".veil").wait_for(state="hidden")
    click(t, "发起抢答")
    fill(t, "输入课堂提问", "这组数据均值是多少？")
    click(t, "开始抢答")
    click(s, "立即抢答")
    t.get_by_text("限时抢答 · 获答者 林知夏", exact=False).first.wait_for()
    click(t, "课堂投票")
    click(t, "发布投票")
    s.get_by_text("参与投票", exact=False).first.click()
    s.locator(".dialog .choice").first.click()
    t.get_by_text("投票进行中 · 1 票", exact=False).first.click()
    click(t, "结束投票")
    t.locator(".veil").wait_for(state="hidden")
    with t.expect_response(lambda r: r.url.endswith("/actions/page")) as next_request:
        t.get_by_role("button", name="下一页").click()
    assert next_request.value.ok
    m.locator(".deck-controls").get_by_text("2 / 3").wait_for()
    m.goto(url + "/m/")
    nav(m, "互动课堂")
    m.get_by_text("第 2 / 3 页", exact=False).first.wait_for()
    snap(m, "live-mobile")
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
    t.evaluate("""() => {
      const read=Blob.prototype.arrayBuffer
      window.largestRead=0
      Blob.prototype.arrayBuffer=function(){
        window.largestRead=Math.max(window.largestRead,this.size)
        return read.call(this)
      }
    }""")
    t.locator(".picker input").set_input_files(sample_deck())
    t.locator(".deck-preview img").wait_for()
    assert t.evaluate("window.largestRead < 1048576")
    assert "35.0 MB" in t.locator(".deck-preview").inner_text()
    t.get_by_label("预览下一页").click()
    t.locator('.deck-sheet img[alt="预览第 2 页"]').wait_for()
    snap(t, "large-deck")
    click(t, "上传并选用")
    t.locator(".preview-slot .slide-photo img").wait_for()
    click(t, "开始上课")
    s.locator(".attendance input").fill(t.locator(".sign-code").inner_text())
    click(s, "立即签到")
    t.get_by_text("1 / 6 已签到", exact=False).first.wait_for()

    def photo(n):
        el = s.locator(f'.stage img[alt*="第 {n} 页"]')
        el.wait_for()
        s.wait_for_function(
            "() => document.querySelector('.stage img')?.naturalWidth===1440"
        )
        return el.get_attribute("src")

    first = photo(1)
    t.get_by_role("button", name="下一页").click()
    assert photo(2) != first
    s.get_by_role("button", name="上一页").click()
    assert photo(1) == first
    click(s, "跟随教师")
    photo(2)
    click(t, "缩略图")
    assert t.locator(".thumb").count() == 2
    click(t, "关闭缩略图")
    click(t, "全屏")
    t.locator(".room-tools.floating").get_by_text("随堂测验").click()
    t.get_by_label("随堂题库").select_option("0")
    click(t, "发送题目")
    s.locator(".quiz-choice").nth(1).click()
    click(s, "提交答案")
    s.get_by_text("已提交，等待老师公布答案").wait_for()
    t.get_by_text("1 / 1 人已交").wait_for()
    assert not s.locator(".quiz-choice.right").count()
    click(t, "加时 30 秒")
    click(t, "结束答题")
    snap(t, "quiz-live")
    click(t, "公布答案")
    s.locator(".quiz-result").get_by_text("回答正确", exact=False).wait_for()
    snap(s, "quiz-student")
    click(s, "返回课堂")
    click(t, "继续授课")
    click(t, "退出全屏")
    click(t, "批注")
    t.locator(".ink-layer").click()
    assert t.locator("polyline[vector-effect]").count()
    click(t, "结束批注")
    snap(t, "ppt")
    click(t, "随堂测验")
    t.get_by_text("再发一题").wait_for()
    t.get_by_label("关闭测验").click()
    s.locator(".room-tools").get_by_text("投稿").click()
    fill(s, "提交解题过程或 Python 代码", "print(7 // 2)")
    click(s, "提交给老师")
    s.get_by_text("print(7 // 2)", exact=True).wait_for()
    s.get_by_label("关闭互动").click()
    t.locator(".room-tools").get_by_text("投稿").click()
    click(t, "匿名投屏")
    s.locator(".class-projection").get_by_text("匿名同学", exact=False).wait_for()
    click(t, "结束投屏")
    click(t, "结束课堂")
    click(t, "确认下课")
    t.locator(".lesson-setup").wait_for()
    s.locator(".studio").wait_for(state="hidden")
    s.locator(".history summary").first.click()
    s.locator(".history .quiz-result").get_by_text(
        "回答正确", exact=False
    ).first.wait_for()
    click(s, "查看学习建议")
    s.locator(".route-tip").get_by_text("1 次随堂测验", exact=False).first.wait_for()
    snap(s, "evidence")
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
