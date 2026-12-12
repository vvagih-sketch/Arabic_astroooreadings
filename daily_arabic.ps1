# Daily Automation Script for Arabic_astroooreadings
$arabicDir = "D:\ZODIAC CHANNEL GURU\Arabic_astroooreadings"
$zodiacDir = "D:\ZODIAC CHANNEL GURU\ZODIAC READINGS"
$python = "D:\Comfy-Desktop\ComfyUI-Installs\comfyui guru\ComfyUI\.venv\Scripts\python.exe"

# Force UTF-8 so Arabic text is not corrupted or crashing on the console
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

Set-Location $arabicDir

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "       ARABIC ASTROOOREADINGS DAILY AUTOMATION          " -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

$dateStr = Read-Host "Enter the date to process (YYYY-MM-DD) [Press Enter for today]"
if ([string]::IsNullOrWhiteSpace($dateStr)) { $dateStr = Get-Date -Format "yyyy-MM-dd" }

$timeStr = Read-Host "Enter your LOCAL time to post (HH:MM) [Press Enter for current local time]"
if ([string]::IsNullOrWhiteSpace($timeStr)) { $timeStr = Get-Date -Format "HH:mm" }

$localDateTime = [datetime]::ParseExact("$dateStr $timeStr", "yyyy-MM-dd HH:mm", $null)
$utcString = $localDateTime.ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:00Z")

Write-Host "`n[1/4] Checking English readings for $dateStr..." -ForegroundColor Yellow
$englishJson = Join-Path $zodiacDir "output\readings_$dateStr.json"
if (-not (Test-Path $englishJson)) {
    Write-Host "Missing $englishJson - run the English daily.ps1 first. Stopping." -ForegroundColor Red
    exit 1
}
Write-Host "Found: $englishJson" -ForegroundColor Gray

Write-Host "`n[2/4] Running Arabic sync and translate script..." -ForegroundColor Yellow
Set-Location $arabicDir
# UTF-8 WITHOUT BOM and without trailing newline
[System.IO.File]::WriteAllText((Join-Path $arabicDir "current_date.txt"), $dateStr, (New-Object System.Text.UTF8Encoding($false)))
& $python sync_and_translate_today.py
if ($LASTEXITCODE -ne 0) { Write-Host "Sync/Translation/Design failed. Stopping." -ForegroundColor Red; exit 1 }

$outDir = Join-Path $arabicDir "output\$dateStr"
if (-not (Test-Path $outDir)) { Write-Host "No output folder at $outDir. Stopping." -ForegroundColor Red; exit 1 }
Write-Host "Output files:" -ForegroundColor Gray
Get-ChildItem $outDir | Select-Object Name, Length | Format-Table -AutoSize

Write-Host "`n[3/4] Preparing for GitHub Schedule..." -ForegroundColor Yellow
& $python prepare.py $dateStr --repo "$arabicDir" --time "$utcString" --approve
if ($LASTEXITCODE -ne 0) { Write-Host "Prepare failed. Stopping." -ForegroundColor Red; exit 1 }

Write-Host "`n[4/4] Pushing to GitHub (Arabic_astroooreadings)..." -ForegroundColor Yellow
Set-Location $arabicDir
git add .
git commit -m "Arabic Astro auto-post for $dateStr"
if ($LASTEXITCODE -ne 0) { Write-Host "Nothing committed. Stopping." -ForegroundColor Red; exit 1 }
git pull --rebase
if ($LASTEXITCODE -ne 0) { Write-Host "Rebase failed. Stopping." -ForegroundColor Red; exit 1 }
git push
if ($LASTEXITCODE -ne 0) { Write-Host "Push failed." -ForegroundColor Red; exit 1 }

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host "SUCCESS! Arabic readings, carousels & reels generated & pushed." -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
