@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo 知序课堂 · 腾讯云国内体验站
echo 仅可在部署时使用的 Windows 账户下查看。请勿分享整张表。
echo.
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $p='test-results/cn-release/cloudbaserc.json'; if(!(Test-Path -LiteralPath $p)){Write-Host '未找到腾讯云部署配置。请在部署电脑上运行。';exit 1}; $cfg=Get-Content -Raw -Encoding UTF8 -LiteralPath $p | ConvertFrom-Json; if($cfg.envId -notmatch '^[a-z0-9-]+$'){throw 'Invalid environment'}; $base='data/cloudbase-'+$cfg.envId; $c=Import-Clixml -LiteralPath ($base+'.xml'); $a=@{}; if(Test-Path -LiteralPath ($base+'-logins.xml')){$a=Import-Clixml -LiteralPath ($base+'-logins.xml')}; Write-Host ('国内网址  '+$cfg.functions[0].envVariables.ZHIXU_ORIGIN+'/'); if($a.Count){Write-Host ''; Write-Host '已激活演示账号和初始密码，改密后以新密码为准'; foreach($n in ($a.Keys | Sort-Object -Descending)){Write-Host ('{0,-12} {1}' -f $n,[Net.NetworkCredential]::new('', $a[$n]).Password)}}; Write-Host ''; Write-Host '其他账号请点首次激活，以下是初始一次性激活码'; foreach($n in ($c.Keys | Sort-Object)){if(!$a.ContainsKey($n)){Write-Host ('{0,-12} {1}' -f $n,[Net.NetworkCredential]::new('', $c[$n]).Password)}}"
echo.
echo T1001 为教师，2026001 至 2026006 为学生，admin 为教务管理员。
echo 激活码仅在数据库初始化后 30 天内有效，已使用或已重置的凭证作废。
pause
