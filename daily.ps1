# Daily Automation Script for Arabic_astroooreadings
$arabicDir = "D:\ZODIAC CHANNEL GURU\Arabic_astroooreadings"
$zodiacDir = "D:\ZODIAC CHANNEL GURU\ZODIAC READINGS"
$python = "D:\Comfy-Desktop\ComfyUI-Installs\comfyui guru\ComfyUI\.venv\Scripts\python.exe"

Set-Location $arabicDir

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "       ARABIC ASTROOOREADINGS DAILY AUTOMATION          " -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

# Ask for Date
$dateStr = Read-Host "Enter the date to process (YYYY-MM-DD) [Press Enter for today]"
if ([string]::IsNullOrWhiteSpace($dateStr)) { $dateStr = Get-Date -Format "yyyy-MM-dd" }

# Ask for Time (UTC)
$timeStr = Read-Host "Enter your LOCAL time to post (HH:MM) [Press Enter for current local time]"
if ([string]::IsNullOrWhiteSpace($timeStr)) { $timeStr = Get-Date -Format "HH:mm" }

$localDateTime = [datetime]::ParseExact("$dateStr $timeStr", "yyyy-MM-dd HH:mm", $null)
$utcDateTime = $localDateTime.ToUniversalTime()
$utcString = $utcDateTime.ToString("yyyy-MM-ddTHH:mm:00Z")

Write-Host "`n[1/4] Running ZODIAC READINGS writer.py for $dateStr..." -ForegroundColor Yellow
Set-Location $zodiacDir
& $python writer.py $dateStr
if ($LASTEXITCODE -ne 0) { Write-Host "Zodiac writer failed. Stopping." -ForegroundColor Red; Set-Location $arabicDir; break }

Write-Host "`n[2/4] Running Arabic sync and translate script..." -ForegroundColor Yellow
Set-Location $arabicDir
$dateStr | Out-File -Encoding utf8 (Join-Path $arabicDir "current_date.txt")
& $python sync_and_translate_today.py
if ($LASTEXITCODE -ne 0) { Write-Host "Sync/Translation/Design failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[3/4] Preparing for GitHub Schedule..." -ForegroundColor Yellow
& $python prepare.py $dateStr --repo "$arabicDir" --time "$utcString" --approve
if ($LASTEXITCODE -ne 0) { Write-Host "Prepare failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[4/4] Pushing to GitHub (Arabic_astroooreadings)..." -ForegroundColor Yellow
git add .
git commit -m "Arabic Astro auto-post for $dateStr"
git pull --rebase
git push

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host "SUCCESS! Arabic readings, carousels & reels generated & pushed." -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
