param([switch]$Folder)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    python -B -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
    python -B razer_mouse.py --selftest
    if ($LASTEXITCODE -ne 0) { throw 'Protocol selftest failed' }
    $format = if ($Folder) { '--onedir' } else { '--onefile' }
    $runtimeLicense = python -c "from pathlib import Path; import sys; print(Path(sys.base_prefix) / 'LICENSE.txt')"
    New-Item -ItemType Directory -Force -Path 'build' | Out-Null
    Copy-Item -LiteralPath $runtimeLicense -Destination 'build\Python-LICENSE.txt' -Force
    $pillowLicense = python -c "from importlib.metadata import distribution; d=distribution('Pillow'); print(next(d.locate_file(f) for f in d.files if f.name=='LICENSE'))"
    if ($LASTEXITCODE -ne 0) { throw 'Install requirements-build.txt before building' }
    Copy-Item -LiteralPath $pillowLicense -Destination 'build\Pillow-LICENSE.txt' -Force
    python -m PyInstaller --noconfirm $format --noconsole --noupx --name RazerMouseBattery `
        --icon "$PSScriptRoot\assets\app.ico" `
        --add-data "$PSScriptRoot\assets\app.ico:assets" --add-data "$PSScriptRoot\assets\mouse.png:assets" `
        --add-data "$PSScriptRoot\assets\models:assets\models" `
        --add-data "$PSScriptRoot\docs\product-images.md:." `
        --add-data "$PSScriptRoot\build\Pillow-LICENSE.txt:." `
        --add-data "$PSScriptRoot\LICENSE:." --add-data "$PSScriptRoot\build\Python-LICENSE.txt:." `
        --specpath build --distpath dist --workpath build .\razer_mouse.py
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
    $out = if ($Folder) { 'dist\RazerMouseBattery' } else { 'dist' }
    $exe = Join-Path $PSScriptRoot "$out\RazerMouseBattery.exe"
    # Keep test extraction in the build tree. The release uses Windows defaults.
    $beforeTemp, $beforeTmp = $env:TEMP, $env:TMP
    try {
        $env:TEMP = (New-Item -ItemType Directory -Force -Path 'build\tmp').FullName
        $env:TMP = $env:TEMP
        $check = Start-Process -FilePath $exe -ArgumentList '--selftest' -PassThru -WindowStyle Hidden
        if (-not $check.WaitForExit(30000) -or $check.ExitCode -ne 0) { throw 'EXE selftest failed' }
    } finally {
        $env:TEMP, $env:TMP = $beforeTemp, $beforeTmp
    }
    $hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  RazerMouseBattery.exe" | Set-Content -LiteralPath "$out\SHA256SUMS.txt" -Encoding ascii
    Write-Output "Built $exe ($hash)"
} finally {
    Pop-Location
}
