# Installs the program IN THE FOLDER THIS FILE IS IN. Nothing is written anywhere else: no folder in the user
# profile, no pip cache, no desktop shortcut. The shop data lives in billing\backup of this folder.
#
# Older copies of the program (e.g. C:\Users\<you>\BoonBilling made by versions 1.6 - 2.0, or earlier unzipped
# folders on the Desktop / in Downloads / next to this folder) are cleaned up - but only AFTER the new copy is
# installed and their data has been moved into this folder, verified, and kept as a zip in upgrade-copies.
param(
    [string]$UserRoot = $env:USERPROFILE,   # where old copies are looked for (Desktop, Downloads, Documents, BoonBilling)
    [switch]$Test                           # developer test: port 5071, touches only things under $UserRoot, no autostart
)
$ErrorActionPreference = 'Stop'
$OIC = [StringComparison]::OrdinalIgnoreCase
$here = (Resolve-Path (Split-Path -Parent $MyInvocation.MyCommand.Path)).Path.TrimEnd('\')
if (-not $Test -and ($here -like "$env:TEMP\*" -or $here -match '\\Temp\d+_.*\.zip\\')) {
    throw 'This is a temporary folder (the zip file was opened but not unzipped). Right-click the zip, choose Extract All, then run install.bat from the unzipped folder.'
}
$port = 5000; if ($Test) { $port = 5071 }
$newVer = (Get-Content (Join-Path $here 'billing\VERSION.txt') -TotalCount 1).Trim()
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$shortcutName = -join [char[]](0x0E42,0x0E1B,0x0E23,0x0E41,0x0E01,0x0E23,0x0E21,0x0E17,0x0E33,0x0E1A,0x0E34,0x0E25)  # Thai: program for making bills
function Step($t) { Write-Host ''; Write-Host "== $t" -ForegroundColor Cyan }
function Same($a, $b) { (Resolve-Path $a).Path.TrimEnd('\') -eq (Resolve-Path $b).Path.TrimEnd('\') }
function Find-Data($root) {   # the data folder of an install: "backup" now, "output" in older versions
    foreach ($n in 'backup', 'output') { $d = Join-Path $root "billing\$n"; if (Test-Path $d) { return $d } }
    return $null
}
function Has-Data($d) {       # real shop data (not just a log file)
    if (-not $d) { return $false }
    foreach ($f in 'bill_index.csv', 'ledger.csv', 'users.json') { if (Test-Path (Join-Path $d $f)) { return $true } }
    return $false
}
function Newest($d) {
    $f = Get-ChildItem $d -Recurse -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($f) { return $f.LastWriteTime } else { return [datetime]::MinValue }
}
function Ver($folder) {       # version number of an install folder (0.0 if it has none)
    try { return [version](((Get-Content (Join-Path $folder 'billing\VERSION.txt') -TotalCount 1) -split ' ')[0]) } catch { return [version]'0.0' }
}

Write-Host "Billing program setup - version $newVer" -ForegroundColor Green
Write-Host "Installing in this folder: $here"

# ---- Python ----
Step 'Checking Python'
$pyExe = $null; $pyArgs = @()
foreach ($c in @(@('py', '-3'), @('python'))) {
    if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { continue }
    $a = @($c | Select-Object -Skip 1)
    try { $v = & $c[0] @a -c 'import sys;print(sys.version_info[0]*100+sys.version_info[1])' 2>$null } catch { $v = 0 }
    if ([int]("0$v".Trim()) -ge 310) { $pyExe = $c[0]; $pyArgs = $a; break }
}
if (-not $pyExe) { throw 'Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ (tick "Add python.exe to PATH") and run install.bat again.' }
Write-Host "Using: $pyExe $pyArgs"

# ---- private Python environment + packages (inside this folder; a failure here changes nothing else) ----
Step 'Installing packages (internet needed)'
$venvPy = Join-Path $here '.venv\Scripts\python.exe'
if (Test-Path $venvPy) {      # an environment that was moved / broken is rebuilt
    & $venvPy -c 'import sys' 2>$null
    if ($LASTEXITCODE) { Remove-Item (Join-Path $here '.venv') -Recurse -Force }
}
if (-not (Test-Path $venvPy)) {
    & $pyExe @pyArgs -m venv (Join-Path $here '.venv')
    if ($LASTEXITCODE -or -not (Test-Path $venvPy)) { throw 'Could not create the Python environment.' }
}
& $venvPy -m pip install -q --disable-pip-version-check --no-cache-dir -r (Join-Path $here 'requirements.txt')
if ($LASTEXITCODE) { throw 'Package install failed (check the internet connection) - nothing was changed, run install.bat again.' }

# ---- Thai font for the PDF (copied from Windows into this folder) ----
$fonts = Join-Path $here 'billing\fonts'
New-Item -ItemType Directory -Force $fonts | Out-Null
foreach ($f in 'tahoma.ttf', 'tahomabd.ttf') {
    $s = Join-Path $env:WINDIR "Fonts\$f"
    if (Test-Path $s) { Copy-Item $s $fonts -Force } else { throw "Font $f not found in $env:WINDIR\Fonts - copy it into $fonts by hand." }
}

# ---- find older copies ----
Step 'Looking for older versions'
$newVerNum = Ver $here
$old = New-Object System.Collections.ArrayList
$newer = @()
function Add-Old($folder) {
    if (-not $folder -or -not (Test-Path -LiteralPath $folder)) { return }
    $f = (Resolve-Path -LiteralPath $folder).Path.TrimEnd('\')
    if ($f -eq $here -or $here.StartsWith("$f\", $OIC) -or $f.StartsWith("$here\", $OIC)) { return }   # never this folder, its parents or children
    if (-not (Test-Path (Join-Path $f 'billing\serve.py'))) { return }                                  # must really be this program
    if (Test-Path (Join-Path $f '.git')) { return }                                                     # never a development folder
    if ($old -contains $f) { return }
    if ((Ver $f) -gt $newVerNum) { $script:newer += $f; return }                                        # never delete a NEWER version
    [void]$old.Add($f)
}
$namePat = '^(BillingBRP|BillingStarter|BoonBilling)'
$skipDirs = @('Windows', 'Program Files', 'Program Files (x86)', 'ProgramData', '$Recycle.Bin', 'System Volume Information', 'Recovery', 'AppData')
function Find-OldUnder($root, $depth) {   # folders named like this program, up to $depth levels below $root
    $level = @(Get-Item -LiteralPath $root -ErrorAction SilentlyContinue)
    for ($d = 1; $d -le $depth -and $level.Count; $d++) {
        $next = @()
        foreach ($dir in $level) {
            foreach ($c in @(Get-ChildItem -LiteralPath $dir.FullName -Directory -ErrorAction SilentlyContinue)) {
                if ($c.Name -match $namePat) { Add-Old $c.FullName } elseif ($skipDirs -notcontains $c.Name) { $next += $c }
            }
        }
        $level = $next
    }
}
# two levels deep, because "Extract All" puts the program inside a folder named after the zip
$up = Split-Path $here
$searchRoots = @(@($up, 1), @((Split-Path $up), 2), @($UserRoot, 2), @("$UserRoot\Desktop", 2), @("$UserRoot\Downloads", 2), @("$UserRoot\Documents", 2))
if (-not $Test) {
    $searchRoots += , @([Environment]::GetFolderPath('Desktop'), 2)
    foreach ($dr in ([IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'Fixed' -and $_.IsReady })) { $searchRoots += , @($dr.RootDirectory.FullName, 2) }
}
foreach ($sr in $searchRoots) { if ($sr[0] -and (Test-Path -LiteralPath $sr[0])) { Find-OldUnder $sr[0] $sr[1] } }
$procs = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match 'serve\.py' })
if ($Test) { $procs = @($procs | Where-Object { $_.ExecutablePath -like "$UserRoot\*" }) }
foreach ($p in $procs) {      # a copy that is running from some other folder
    if ($p.ExecutablePath -match '\\\.venv\\Scripts\\pythonw?\.exe$') { Add-Old (Split-Path (Split-Path (Split-Path $p.ExecutablePath))) }
}
if ($old.Count) { $old | ForEach-Object { Write-Host "Found: $_" } } else { Write-Host 'No older copies - this is a new install.' }
$newer | ForEach-Object { Write-Host "Left alone (it is a NEWER version): $_" -ForegroundColor Yellow }

# ---- stop running copies ----
Step 'Stopping the program if it is running'
$procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1

# ---- the shop data: billing\backup in THIS folder ----
Step 'Shop data'
$dst = Join-Path $here 'billing\backup'
$legacy = Join-Path $here 'billing\output'
if ((Test-Path $legacy) -and -not (Test-Path $dst)) { Rename-Item $legacy 'backup'; Write-Host 'Renamed the data folder "output" to "backup".' }
$ownHas = Has-Data $dst
$cands = @()
foreach ($o in $old) {
    $d = Find-Data $o
    if (Has-Data $d) { $cands += [pscustomobject]@{ Owner = $o; Path = $d; Time = (Newest $d) } }
}
New-Item -ItemType Directory -Force (Join-Path $here 'upgrade-copies') | Out-Null
$i = 0
foreach ($c in $cands) {      # every old copy that is about to disappear is first saved as a zip, inside this folder
    $i++
    $zip = Join-Path $here ("upgrade-copies\data-from-" + (Split-Path $c.Owner -Leaf) + "-$stamp-$i.zip")
    Compress-Archive -Path (Join-Path $c.Path '*') -DestinationPath $zip
    Write-Host "Saved a zip copy: $zip"
}
if ($cands.Count -and -not $ownHas) {
    $best = $cands | Sort-Object Time -Descending | Select-Object -First 1   # the most recently used data is the live data
    New-Item -ItemType Directory -Force $dst | Out-Null
    Copy-Item (Join-Path $best.Path '*') $dst -Recurse -Force
    $nSrc = (Get-ChildItem $best.Path -Recurse -File).Count; $nDst = (Get-ChildItem $dst -Recurse -File).Count
    if ($nDst -lt $nSrc) { throw "Copying the data was incomplete ($nDst of $nSrc files). The old copies were NOT touched." }
    Write-Host "Data moved into this folder from: $($best.Path)  ($nDst files)"
} elseif ($cands.Count) {
    Write-Host 'This folder already has data - it was kept. The data of the older copies is saved as zip files (see above).'
} elseif (-not $ownHas) {
    Write-Host 'No data yet - the program starts empty.'
} else {
    Write-Host 'Kept the data already in this folder.'
}

# ---- keep the shop settings (PromptPay ID, shop name ...) from the older copy ----
$cfgPath = Join-Path $here 'billing\config.json'
if (-not (Test-Path (Join-Path $here '.installed'))) {          # first time in this folder
    $srcCfg = $old | ForEach-Object { Join-Path $_ 'billing\config.json' } | Where-Object { Test-Path $_ } |
        Sort-Object { (Get-Item $_).LastWriteTime } -Descending | Select-Object -First 1
    if ($srcCfg) {
        $oldCfg = Get-Content $srcCfg -Raw -Encoding UTF8 | ConvertFrom-Json
        $new = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($p in $oldCfg.PSObject.Properties) { $new | Add-Member -NotePropertyName $p.Name -NotePropertyValue $p.Value -Force }
        [IO.File]::WriteAllText($cfgPath, ($new | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding $false))
        Write-Host 'Kept the settings from the older config.json'
    }
}

# ---- shortcut (inside this folder - drag it to the desktop yourself if you want one there) ----
Step 'Shortcut'
try {
    $ico = Join-Path $here 'billing\assets\app.ico'
    & $venvPy -c "from PIL import Image; im=Image.open(r'$here\billing\assets\logo.png').convert('RGBA'); s=max(im.size); bg=Image.new('RGBA',(s,s),(255,255,255,255)); bg.paste(im,((s-im.width)//2,(s-im.height)//2),im); bg.save(r'$ico',sizes=[(256,256),(64,64),(48,48),(32,32),(16,16)])"
    # WScript.Shell cannot save a file whose name has Thai letters on a PC whose system code page is not Thai,
    # so the shortcut is saved with a plain name first and then renamed (Rename-Item handles Unicode).
    $tmp = Join-Path $here 'Open-Billing.lnk'
    $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut($tmp)
    $lnk.TargetPath = Join-Path $here 'run.bat'; $lnk.WorkingDirectory = $here; $lnk.WindowStyle = 7
    if (Test-Path $ico) { $lnk.IconLocation = $ico }
    $lnk.Save()
    $thai = Join-Path $here "$shortcutName.lnk"
    if (Test-Path -LiteralPath $thai) { Remove-Item -LiteralPath $thai -Force }
    try { Rename-Item -LiteralPath $tmp -NewName "$shortcutName.lnk"; Write-Host "Created: $thai" }
    catch { Write-Host "Created: $tmp" }
} catch {
    Write-Host "Could not create the shortcut ($($_.Exception.Message)) - open the program with run.bat instead." -ForegroundColor Yellow
}

# ---- clean up the older copies (their data is already safe in this folder) ----
$removed = @()
if ($old.Count) {
    Step 'Cleaning up older versions'
    foreach ($o in $old) {
        foreach ($sub in 'backups', 'upgrade-copies') {       # zips the older installer made: keep them, inside this folder
            $zd = Join-Path $o $sub
            if (Test-Path $zd) {
                Get-ChildItem $zd -Filter *.zip -ErrorAction SilentlyContinue | ForEach-Object {
                    Move-Item $_.FullName (Join-Path $here ("upgrade-copies\from-" + (Split-Path $o -Leaf) + "-" + $_.Name)) -Force
                }
            }
        }
        $gone = $false
        for ($try = 0; $try -lt 3 -and -not $gone; $try++) {
            try { Remove-Item -LiteralPath $o -Recurse -Force -ErrorAction Stop; $gone = $true } catch { Start-Sleep -Seconds 2 }
        }
        if ($gone) {
            Write-Host "Removed: $o"; $removed += $o
            $wrap = Split-Path $o              # the empty folder "Extract All" made around it
            if ((Split-Path $wrap -Leaf) -match '^the_final_billing_zip' -and -not (Get-ChildItem -LiteralPath $wrap -Force -ErrorAction SilentlyContinue)) {
                Remove-Item -LiteralPath $wrap -Force; Write-Host "Removed the empty folder: $wrap"
            }
        }
        else { Write-Host "Could not remove everything in $o - delete that folder by hand (your data is already safe)." -ForegroundColor Yellow }
    }
    # desktop shortcuts that pointed into the removed folders (read with Shell.Application, which handles Thai names)
    $desks = @("$UserRoot\Desktop")
    if (-not $Test) { $desks = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('CommonDesktopDirectory')) }
    $app = New-Object -ComObject Shell.Application
    foreach ($dk in ($desks | Where-Object { $_ -and (Test-Path $_) })) {
        $ns = $app.Namespace($dk)
        foreach ($f in (Get-ChildItem $dk -Filter *.lnk -ErrorAction SilentlyContinue)) {
            try {
                $l = $ns.ParseName($f.Name).GetLink; $hit = $false
                foreach ($r in $removed) { if ("$($l.Path)".StartsWith("$r\", $OIC) -or "$($l.WorkingDirectory)".StartsWith($r, $OIC)) { $hit = $true } }
                if ($hit) { Remove-Item -LiteralPath $f.FullName -Force; Write-Host "Removed an old shortcut: $($f.Name)" }
            } catch { }   # a shortcut that cannot be read is simply left alone
        }
    }
}

# ---- setup zips of OLDER versions (program files only, no data) so the wrong version cannot be installed again ----
$zipRoots = @($up, (Split-Path $up), "$UserRoot\Desktop", "$UserRoot\Downloads", "$UserRoot\Documents")
if (-not $Test) { $zipRoots += [Environment]::GetFolderPath('Desktop') }
foreach ($zr in ($zipRoots | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique)) {
    foreach ($z in @(Get-ChildItem -LiteralPath $zr -File -Filter 'the_final_billing_zip*.zip' -ErrorAction SilentlyContinue)) {
        $m = [regex]::Match($z.Name, '^the_final_billing_zip(?:_v([\d.]+))?\.zip$')
        if (-not $m.Success) { continue }
        $zv = [version]'0.0'
        if ($m.Groups[1].Success) { try { $zv = [version]$m.Groups[1].Value } catch { } }
        if ($zv -lt $newVerNum) {
            try { Remove-Item -LiteralPath $z.FullName -Force -ErrorAction Stop; Write-Host "Removed an old setup zip: $($z.FullName)" } catch { }
        }
    }
}

# ---- done ----
Set-Content (Join-Path $here '.installed') $newVer -Encoding ascii
$bills = 0; $idx = Join-Path $dst 'bill_index.csv'
if (Test-Path $idx) { $bills = [Math]::Max(0, @(Get-Content $idx -Encoding UTF8 | Where-Object { $_.Trim() }).Count - 1) }
Step 'Done'
Write-Host "Version $newVer is installed in this folder: $here" -ForegroundColor Green
Write-Host "Bills in the data: $bills"
Write-Host "Your data is in:   $dst   (copy this folder to keep a backup)"
Write-Host "Zip copies of older data (if any): $here\upgrade-copies"
if ($Test) { return }
Write-Host 'Starting the program...'
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here 'billing\start.ps1')
