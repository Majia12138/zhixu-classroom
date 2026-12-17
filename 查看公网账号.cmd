@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo 知序课堂  https://zhixu-classroom.hospitablemug128.chatgpt.site/
echo 仅可在创建站点的 Windows 账户下查看。请勿分享整张表。
echo.
if not exist "data\online-logins.xml" goto missing
if not exist "data\online-activation.xml" goto missing
echo 已激活账号和初始密码，直接登录
echo 教师 T1001     学生 2026001
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $map=Import-Clixml -LiteralPath 'data\online-logins.xml'; foreach($key in $map.Keys){Write-Host ('{0,-12} {1}' -f $key,[Net.NetworkCredential]::new('', $map[$key]).Password)}"
echo.
echo 其他账号和一次性激活码，点击网页上的“首次激活”自行设置密码
echo admin 为教务管理员，其余为学生。请将每个学生自己的激活码单独发给本人。
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $codes=Import-Clixml -LiteralPath 'data\online-activation.xml'; foreach($key in $codes.Keys){if($key -notin 'T1001','2026001'){Write-Host ('{0,-12} {1}' -f $key,[Net.NetworkCredential]::new('', $codes[$key]).Password)}}"
echo.
echo 初始激活码有效期为 30 天。用过的激活码、重置后的旧密码不能再次使用。
goto done
:missing
echo 本机没有找到已加密的初始账号资料。
:done
pause
