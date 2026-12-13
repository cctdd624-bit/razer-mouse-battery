$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    & .\build.ps1
    & .\build.ps1 -Folder
    $folder = 'dist\RazerMouseBattery'
    Copy-Item -LiteralPath 'LICENSE', 'README.md', 'README.ru.md', 'CHANGELOG.md' -Destination $folder
    Copy-Item -LiteralPath 'docs' -Destination $folder -Recurse -Force
    $zip = 'dist\RazerMouseBattery-folder-x64.zip'
    Compress-Archive -LiteralPath $folder -DestinationPath $zip -Force
    $sums = foreach ($asset in @('dist\RazerMouseBattery.exe', $zip)) {
        $hash = (Get-FileHash -LiteralPath $asset -Algorithm SHA256).Hash.ToLowerInvariant()
        "$hash  $(Split-Path -Leaf $asset)"
    }
    $sums | Set-Content -LiteralPath 'dist\SHA256SUMS.txt' -Encoding ascii
    $sums
} finally {
    Pop-Location
}
