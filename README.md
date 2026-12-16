# 知序课堂

面向《Python 编程与数据分析基础》的师生互动平台。电脑网页使用 Vue 3、TypeScript、Element Plus，手机网页使用 uni-app H5。两端共用 FastAPI、SQLAlchemy 和 WebSocket。

## 在 Windows 上运行

1. 安装 Python 3.13（含 py 启动器）。双击 `start.cmd`。首次运行会创建独立虚拟环境并联网安装依赖。仓库随附构建好的双端静态文件，直接体验无需安装 Node。
2. 电脑访问 [电脑端](http://127.0.0.1:8137/web/)，在登录页点击“手机扫码访问”。手机连接同一可信 Wi-Fi，扫描二维码或输入启动窗口中的局域网地址。授课过程中保持启动窗口打开。再次双击启动脚本可重新打开网页。结束时按 Ctrl+C 或双击 `stop.cmd`。更换 Wi-Fi 后，停止并重启服务，再用手机扫描新二维码。
3. 单机测试可以用普通窗口登录教师，再用 InPrivate 或无痕窗口打开 [手机端](http://127.0.0.1:8137/m/) 登录学生。同一浏览器配置下的普通标签共享登录态。
4. 手机无法访问时，确认电脑和手机可在同一网络互访。多网卡时可在项目根目录执行 `.venv\Scripts\python.exe run.py --lan 192.168.1.10`，将示例地址换为电脑当前 Wi-Fi 地址。不要在手机上填写 127.0.0.1。

仅本机运行可使用 `.venv\Scripts\python.exe run.py`。默认端口为 8137，可传 `--port 其他端口号`。局域网模式额外绑定选定的内网网卡，不修改防火墙设置。启动时只接受本机已有的私网地址。手机端为浏览器网页，本仓库没有发布微信小程序。

## 体验师生互动

仅在演示模式使用下列虚构账号。学号与已绑定手机号对应同一学生。

| 身份 | 账号 | 密码 |
| --- | --- | --- |
| 陈老师 | T1001 | Teach@123 |
| 林知夏（含学习记录） | 2026001 或 13800000000 | Learn@123 |
| 周明远（可从首次诊断开始） | 2026002 | Learn@123 |
| 教务管理员 | admin | Admin@123 |

- 学生选择目标，完成六道诊断题。系统按先修关系、最近正式成绩和诊断结果推荐路径，60% 为达标线。看讲义或自测时可带着上下文直接给教师发消息。
- 教师在互动课堂选择同步讲义后开课。学生签到、查看同步页面、收藏或标记疑问。教师按本轮签到名单抽签或发起限时抢答。下课后双方可查课堂记录。
- 点击页面上方的铃铛打开站内通知。教师主动联系学生、定向补练、发布点评，学生可从手机通知直接打开对应对话或任务。私聊和补练只对相关师生可见。
- 教师在班级学情查看未交名单、连续两次未达标的知识点和各任务正确率，可联系学生或布置个人补练。学生作答，教师核对分值并发布点评。学生查看错题、追问原因，再回到更新后的路径。
- 教务端先建教师、再建教学班，并单独登记或批量导入学生。XLSX 列依次为学号、姓名、班级编号。学号列设为文本以保留前导零。先用激活码设置密码，再在学生端按邀请码确认加入班级。手机号由管理员验明身份后绑定。
- 微信登录预留接口保持关闭。课程助手默认匹配本地讲义，答疑仍留给教师。可通过服务器环境变量 MODEL_URL、MODEL_KEY、MODEL_NAME 选择兼容的聊天服务，仅发送预置课程资料。

## 配置与开发

- Python 依赖见 `requirements.txt`，测试工具和开发机上的完整版本见 `requirements-lock.txt`。前端开发使用 Node 22 或 24。修改前端后运行 `build.cmd`，按两份 npm 锁文件安装依赖、检查类型并构建两端。移动端复用 web/src 中的 Vue 业务组件和样式。正式构建由 FastAPI 同源提供两个入口以及 /api/v1 接口。
- 默认演示数据保存在 data 目录。演示账号和快捷登录仅限可信测试网络，勿使用真实学生资料。非演示环境需在首次启动前设置 DEMO=0 和至少 12 位的 ADMIN_PASSWORD。务必使用独立空库及独立文件目录。非演示默认目录为 data-production。使用生产数据库时设置 DATABASE_URL 为 `postgresql+psycopg://user:password@host/database`。DATA_DIR 指向持久化文件目录，禁止加入 Git。
- 如需部署，配置反向代理 HTTPS / WSS、COOKIE_SECURE=1 和 CLASSROOM_PUBLIC_URL（外部根地址）。目前使用单服务进程内的 WebSocket 连接表。不要启用多个 worker。render.yaml 仅供演示，默认临时磁盘不适合保存正式数据。
- `GET /api/v1/health` 检查数据库连接与版本。接口定义在 `server/main.py`，课堂命令在 `server/actions.py`，角色数据视图见 `server/views.py`，课程内容与路径算法见 `server/content.py`。打开 [接口清单](http://127.0.0.1:8137/docs) 可查看本地接口。
- 运行测试前安装 `requirements-lock.txt` 并确保本机安装 Microsoft Edge。执行以下命令。测试自动建临时数据库，浏览器截图与运行记录留在 test-results 目录。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_platform.py
.\.venv\Scripts\python.exe -X utf8 -u tests/browser.py
```

## 版本管理

GitHub 的 main 分支保存每个已完成版本及对应的前端构建文件。每次发布核对 git status、测试结果和远程提交号。不要提交本机数据库、虚拟环境、上传附件、运行日志或密钥。
