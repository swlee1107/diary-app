# Windows용 My Diary 원클릭 설치 스크립트
# - 바탕화면 바로가기 생성
# - 시작 메뉴 바로가기 생성

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pywPath   = Join-Path $scriptDir "diary.pyw"
$icoPath   = Join-Path $scriptDir "assets\icon.ico"

if (-not (Test-Path $pywPath)) {
    Write-Error "diary.pyw 파일을 찾을 수 없습니다: $pywPath"
}

# pythonw.exe 경로 탐색
$pythonw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $pythonw) {
    $py = (Get-Command py.exe -ErrorAction SilentlyContinue).Source
    if ($py) {
        $pythonw = $py
    } else {
        $candidates = @(
            "$env:LocalAppData\Programs\Python\Python3*\pythonw.exe",
            "$env:ProgramFiles\Python3*\pythonw.exe",
            "C:\Python3*\pythonw.exe"
        )
        foreach ($c in $candidates) {
            $found = Get-Item $c -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($found) {
                $pythonw = $found.FullName
                break
            }
        }
    }
}

if (-not $pythonw) {
    Write-Host "[오류] Python이 설치되어 있지 않거나 PATH에 등록되지 않았습니다." -ForegroundColor Red
    Write-Host "https://www.python.org/ 에서 Python을 설치해 주세요."
    exit 1
}

Write-Host "Python 인터프리터: $pythonw" -ForegroundColor Cyan

$ws = New-Object -ComObject WScript.Shell

function Create-DiaryShortcut {
    param (
        [string]$DestinationPath,
        [string]$Description
    )
    $shortcut = $ws.CreateShortcut($DestinationPath)
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = "`"$pywPath`""
    $shortcut.WorkingDirectory = $scriptDir
    if (Test-Path $icoPath) {
        $shortcut.IconLocation = "$icoPath,0"
    }
    $shortcut.Description = $Description
    $shortcut.Save()
    Write-Host "  [OK] $DestinationPath" -ForegroundColor Green
}

Write-Host "`n=== My Diary 바로가기 등록 ===" -ForegroundColor Yellow

# 1. 바탕화면
$desktopDir = [Environment]::GetFolderPath("Desktop")
if ($desktopDir -and (Test-Path $desktopDir)) {
    Create-DiaryShortcut -DestinationPath (Join-Path $desktopDir "My Diary.lnk") -Description "My Diary (일기장)"
}

# 2. 시작 메뉴
$programsDir = [Environment]::GetFolderPath("Programs")
if ($programsDir -and (Test-Path $programsDir)) {
    Create-DiaryShortcut -DestinationPath (Join-Path $programsDir "My Diary.lnk") -Description "My Diary (일기장)"
}

Write-Host "`n=== 설치 완료 ===" -ForegroundColor Cyan
Write-Host "1. 바탕화면의 [My Diary] 아이콘을 더블클릭하면 바로 실행됩니다."
Write-Host "2. 시작 메뉴 검색창에서 'My Diary'를 검색해 실행할 수도 있습니다."
