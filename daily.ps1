# Daily Automation Script for Arabic_astroooreadings
$arabicDir = "D:\ZODIAC CHANNEL GURU\Arabic_astroooreadings"
$zodiacDir = "D:\ZODIAC CHANNEL GURU\ZODIAC READINGS"
$python = "D:\Comfy-Desktop\ComfyUI-Installs\comfyui guru\ComfyUI\.venv\Scripts\python.exe"

Set-Location $arabicDir

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "       ARABIC ASTROOOREADINGS DAILY AUTOMATION   " -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

# Ask for Date
$dateStr = Read-Host "Enter the date to generate (YYYY-MM-DD) [Press Enter for today]"
if ([string]::IsNullOrWhiteSpace($dateStr)) { $dateStr = Get-Date -Format "yyyy-MM-dd" }

# Ask for Time (UTC)
$timeStr = Read-Host "Enter your LOCAL time to post (HH:MM) [Press Enter for current local time]"
if ([string]::IsNullOrWhiteSpace($timeStr)) { $timeStr = Get-Date -Format "HH:mm" }

$localDateTime = [datetime]::ParseExact("$dateStr $timeStr", "yyyy-MM-dd HH:mm", $null)
$utcDateTime = $localDateTime.ToUniversalTime()
$utcString = $utcDateTime.ToString("yyyy-MM-ddTHH:mm:00Z")

Write-Host "`n[1/6] Generating English readings in ZODIAC READINGS..." -ForegroundColor Yellow
Set-Location $zodiacDir
& $python writer.py $dateStr
if ($LASTEXITCODE -ne 0) { Write-Host "Zodiac writer failed. Stopping." -ForegroundColor Red; Set-Location $arabicDir; break }

Write-Host "`n[2/6] Copying readings JSON to Arabic_astroooreadings..." -ForegroundColor Yellow
Set-Location $arabicDir
$srcJson = Join-Path $zodiacDir "output\readings_$dateStr.json"
$dstDir = Join-Path $arabicDir "output\$dateStr"
$dstJson = Join-Path $arabicDir "output\readings_$dateStr.json"
New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
Copy-Item -Path $srcJson -Destination $dstJson -Force

Write-Host "`n[3/6] Translating readings into Arabic..." -ForegroundColor Yellow
& $python translate_reading.py $dstJson
if ($LASTEXITCODE -ne 0) { Write-Host "Translation failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[4/6] Rendering Arabic Carousels & Reels..." -ForegroundColor Yellow
& $python designer.py $dateStr
& $python reels.py $dateStr
& $python reel_maker.py $dateStr

Write-Host "`n[5/6] Preparing for GitHub Schedule..." -ForegroundColor Yellow
& $python prepare.py $dateStr --repo "$arabicDir" --time "$utcString" --approve
if ($LASTEXITCODE -ne 0) { Write-Host "Prepare failed. Stopping." -ForegroundColor Red; break }

Write-Host "`n[6/6] Pushing to GitHub (Arabic_astroooreadings)..." -ForegroundColor Yellow
git add .
git commit -m "Arabic Astro auto-post for $dateStr"
git pull --rebase
git push

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host "SUCCESS! Arabic readings, carousels & reels generated & pushed." -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
