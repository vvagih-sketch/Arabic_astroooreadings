# Daily Automation Script for Zodiac Channel Guru
$projectDir = "D:\ZODIAC CHANNEL GURU\ZODIAC READINGS"
$repoDir = "D:\ZODIAC CHANNEL GURU\zodiac-media"
$python = "D:\Comfy-Desktop\ComfyUI-Installs\comfyui guru\ComfyUI\.venv\Scripts\python.exe"

Set-Location $projectDir

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "       ZODIAC DAILY AUTOMATION           " -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

# Ask for Date
$dateStr = Read-Host "Enter the date to generate (YYYY-MM-DD) [Press Enter for today]"
if ([string]::IsNullOrWhiteSpace($dateStr)) { $dateStr = Get-Date -Format "yyyy-MM-dd" }

# Ask for LOCAL Time
$timeStr = Read-Host "Enter your LOCAL time to post (HH:MM) [Press Enter to post immediately]"
if ([string]::IsNullOrWhiteSpace($timeStr)) { $timeStr = Get-Date -Format "HH:mm" }

# Convert LOCAL time to UTC for GitHub
$localDateTime = [datetime]::ParseExact("$dateStr $timeStr", "yyyy-MM-dd HH:mm", $null)
$utcDateTime = $localDateTime.ToUniversalTime()
$utcString = $utcDateTime.ToString("yyyy-MM-ddTHH:mm:00Z")

Write-Host "`nTarget Post Time: $timeStr (Local) -> $utcString (UTC)" -ForegroundColor Cyan

# Sync with GitHub FIRST to prevent push conflicts
Write-Host "`n[0/6] Syncing with GitHub..." -ForegroundColor Yellow
Set-Location $repoDir
git fetch origin
git reset --hard origin/main
Set-Location $projectDir

Write-Host "`n[1/6] Generating text with Qwen..." -ForegroundColor Yellow
& $python writer.py $dateStr
if ($LASTEXITCODE -ne 0) { Write-Host "Writer failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[2/6] Sending Telegram broadcasts..." -ForegroundColor Yellow
& $python broadcast.py $dateStr
if ($LASTEXITCODE -ne 0) { Write-Host "Telegram broadcast failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[3/6] Generating Carousel Images..." -ForegroundColor Yellow
& $python designer.py $dateStr
if ($LASTEXITCODE -ne 0) { Write-Host "Designer failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[4/6] Generating Reel Video..." -ForegroundColor Yellow
& $python reels.py $dateStr
if ($LASTEXITCODE -ne 0) { Write-Host "Reels failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[5/6] Preparing files for GitHub..." -ForegroundColor Yellow
& $python prepare.py $dateStr --repo "$repoDir" --time "$utcString" --approve
if ($LASTEXITCODE -ne 0) { Write-Host "Prepare failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[6/6] Pushing to GitHub..." -ForegroundColor Yellow
Set-Location $repoDir
git add .
git commit -m "Daily auto-post for $dateStr"
git pull --rebase
git push

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host "SUCCESS! Pushed to GitHub." -ForegroundColor Green
Write-Host "Check the Actions tab in 2 minutes." -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
Set-Location $projectDir
