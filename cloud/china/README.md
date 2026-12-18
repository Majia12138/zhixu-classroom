# 知序课堂 · 腾讯云免费体验部署

这个版本供小班测试。仅使用单个上海 CloudBase PostgreSQL 环境、HTTP 云函数和默认网关。电脑和手机使用同一个 HTTPS 根地址，服务端直接返回相应网页，也可访问 /web/ 或 /m/。接口位于同一域名的 /api/v1/，登录使用学号或手机号加密码。

## 开通前

在[腾讯云控制台](https://tcb.cloud.tencent.com/dev)完成账号实名认证、服务条款与服务角色授权。核对套餐显示免费体验版、应付 0 元且未开启自动续费或按量付费。任何一项不确定时暂停。不要运行 tcb env create。检查[体验版额度](https://cloud.tencent.com/document/product/876/127357)与[默认域名限制](https://docs.cloudbase.net/service/alias)。默认域名会出现访问确认页，仅可供开发测试。配额耗尽、活动到期、环境回收或访问风控都可能中断服务。请勿导入真实学生数据。

## 从 1.4.0 更新到 1.5.0

国内版随堂测验、投稿和分组保存在既有课堂数据中，旧课堂默认没有相关记录。路径分数按现有成绩与答题记录计算。沿用现有数据库、登录密钥和手机入口，无需重新执行建表或初始化。核对版本后重新构建、验证并发布同名函数，授课前师生刷新电脑网页，手机新互动通过本节课的签到码进入。

## 从 1.3.1 更新到 1.4.0

先在已配置的环境执行 `schema.sql` 中的 `CREATE OR REPLACE FUNCTION public.zhixu_classroom` 与对应授权语句，在事务中为已存在的数据库函数增加 `heads` 分支，用于批量确认课件页已上传。此版本无须重新建表、重新初始化账号或更换服务端密钥。构建并发布同名的 HTTP 云函数，保留原环境变量。课件照片按页存入现有私有附件表。原手机入口沿用 1.3.1 的静态文件。

## 离线验证与打包

在 Windows 项目根目录运行以下命令。需要 Node.js 24、项目的 Python 虚拟环境和已构建的双端页面。

```powershell
npm.cmd ci --prefix cloud
npm.cmd ci --prefix cloud/china --ignore-scripts
npm.cmd test --prefix cloud/china
npm.cmd test --prefix cloud
```

腾讯云版测试通过本地 HTTP 请求访问实际打包文件，使用 PGlite 执行数据库脚本，用本地函数替代腾讯云网关。原站测试使用内存 SQLite。测试过程无需云账号，不能代替真机联网验收。构建仅将两端网页、课程、服务端代码打入 test-results/cn-release/functions/zhixu，不会上传本机数据库或账号文件。

## 发布到新环境

1. 用腾讯云 CloudBase CLI 登录，核对环境 ID、上海地域、体验版状态、按量付费和续费设置。确认环境空闲、网关根路径未占用，记录 HTTP 网关根路径路由预检返回的域名。云函数 V2 使用最低规格 0.5 核 1 GB。
2. 在目标环境的 PostgreSQL SQL 编辑器执行 schema.sql。表保存在独立的 zhixu 模式下，只有服务端角色可调用受限数据库函数。不要把服务端密钥放到客户端或仓库。
3. 在 Windows 项目根目录运行下列命令，输入实际环境 ID 和网关地址。生成的激活码使用当前 Windows 账号加密保存。发布配置只包含摘要和域名，不含明文激活码。

```powershell
$id = Read-Host 'CloudBase 环境 ID'
$origin = Read-Host '网关 HTTPS 地址，末尾不加斜杠'
.\cloud\china\configure.ps1 -EnvId $id -Origin $origin
Push-Location test-results/cn-release
try {
    tcb fn deploy zhixu --httpFn -e $id
} finally { Pop-Location }
```

4. 如果发布进程已从安全存储读入 ZHIXU_SERVER_SECRET，配置脚本会生成 CloudBase CLI 的环境变量占位符，仅由部署进程注入。否则在云函数配置中打开 [API Key 设置](https://docs.cloudbase.net/cloud-function/v2/env-vars)，仅给该函数注入本环境服务端 API Key。运行时读取 TCB_ENV 和 CLOUDBASE_APIKEY。检查函数配置中保留 ZHIXU_ORIGIN 和 ZHIXU_ACTIVATION_B64。配置 HTTP 网关根路径 / 到 zhixu，透传路径。首次创建路由前使用 `tcb gateway route add -e $id --path / --target function:zhixu --path-transmission --dry-run` 核对域名，确认后去掉 --dry-run 创建。网页入口需要公开访问，课堂接口由应用检查 Cookie、CSRF 令牌和班级权限。
5. 确认 /api/v1/health 返回 ok 为 true，检查 /web/、/m/ 和根地址的设备适配。在原 Windows 账号中运行 `.\cloud\china\configure.ps1 -EnvId $id -Show` 私下查看一次性激活码。全新环境中的 admin、T1001 和 2026001 在首次激活时分别设置新密码。已配置的国内演示站可运行项目根目录的 `查看国内站账号.cmd`，显示已激活的演示登录资料与其余账号的初始激活码。不要截图分享完整凭证表。原公网版和本地版的数据、密码独立。
6. 用电脑和切到蜂窝网络的手机分别登录教师和学生账号。核对私聊、抽签、抢答、作业提交、反馈及重登后的数据。未经这一步不能宣称手机实际可用。

体验版每个附件限 2 MB，单份课堂压缩记录上限约 1.85 MB。附件保存在 PostgreSQL 私有表中。期间应查看控制台资源点余额及到期日期。清除测试环境前，先保存所需数据并核实环境 ID。
