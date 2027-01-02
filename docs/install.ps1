# Installs Retake on Windows: https://github.com/nodetool-ai/retake
#
#   irm https://nodetool-ai.github.io/retake/install.ps1 | iex
#
# Download the verified desktop release. Use RETAKE_INSTALL=source for a local build.
param([switch]$Rebuild, [switch]$FromSource, [switch]$NoLink)
& {
    $ErrorActionPreference = 'Stop'
    $version = '0.0.29'
    $repo = if ($env:RETAKE_REPO) { $env:RETAKE_REPO } else { 'https://github.com/nodetool-ai/retake.git' }

    function Run([string]$what, [scriptblock]$command) {
        & $command
        if ($LASTEXITCODE -ne 0) { throw "retake: $what failed" }
    }

    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'retake: Retake needs Windows 10 or 11 on x86-64.' }
    function Install-Binary([string]$destination) {
        if (Test-Path -LiteralPath $destination) {
            throw "retake: $destination already exists. Set RETAKE_DIR to a new folder for a side-by-side upgrade."
        }
        $base = 'https://github.com/nodetool-ai/retake/releases'
        if ($env:RETAKE_VERSION) { $base += "/download/$env:RETAKE_VERSION" } else { $base += '/latest/download' }
        if ($env:RETAKE_RELEASE_URL) { $base = $env:RETAKE_RELEASE_URL }
        $file = 'Retake-windows-x64.zip'
        $tmp = Join-Path (Split-Path -Parent $destination) ".retake-$([guid]::NewGuid())"
        New-Item -ItemType Directory -Path $tmp -Force | Out-Null
        try {
            $ProgressPreference = "SilentlyContinue"
        Write-Host "Downloading $file"
            foreach ($part in @('SHA256SUMS', $file)) {
                Invoke-WebRequest -UseBasicParsing -Uri "$base/$part" -OutFile (Join-Path $tmp $part)
            }
            $lines = @(Get-Content (Join-Path $tmp 'SHA256SUMS') | Where-Object { $_ -cmatch '^([a-f0-9]{64})  Retake-windows-x64\.zip$' })
            $archive = Join-Path $tmp $file
            if ($lines.Count -ne 1 -or (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $lines[0].Substring(0,64)) {
                throw "retake: Wrong or missing checksum for $file."
            }
            Expand-Archive -LiteralPath $archive -DestinationPath $tmp
            $folder = Join-Path $tmp 'Retake'
            foreach ($program in @('retake.exe', 'retake-app.exe', 'renderers\starter\render.exe')) {
                if (!(Test-Path -LiteralPath "$folder\build\$program" -PathType Leaf)) { throw "Incomplete release: $program" }
            }
            [IO.Directory]::Move($folder, $destination)
            try { Run 'binary check' { & "$destination\build\retake.exe" help | Out-Null } }
            catch { throw "Verified files remain in $destination. This release is unsigned. If Windows blocked launch, review Windows Security or contact your administrator. See README.md. $_" }
        } finally { Remove-Item -LiteralPath $tmp -Recurse -Force }
    }

    $dir = if ($env:RETAKE_DIR) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($env:RETAKE_DIR) } else { Join-Path $HOME 'retake' }
    if (!$Rebuild -and !$FromSource -and $env:RETAKE_INSTALL -ne 'source') {
        Install-Binary $dir
    } else {
        if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'retake: Install Git first: winget install Git.Git' }
        # Accept an extracted LLVM distribution without changing the user's PATH.
        $clangBin = $null
        if (-not (Get-Command clang.exe -CommandType Application -ErrorAction SilentlyContinue)) {
            foreach ($candidate in @("$env:ProgramFiles\LLVM\bin", "$env:LOCALAPPDATA\Programs\LLVM\bin")) {
                if (Test-Path -LiteralPath (Join-Path $candidate 'clang.exe') -PathType Leaf) {
                    $clangBin = $candidate
                    break
                }
            }
            if (-not $clangBin) {
                throw 'retake: Install Clang with winget install LLVM.LLVM or extract the Windows x64 clang+llvm archive from https://github.com/llvm/llvm-project/releases to %LOCALAPPDATA%\Programs\LLVM so bin\clang.exe is inside it.'
            }
        }
        $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
        if (-not (Test-Path $vswhere) -or -not (& $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)) {
            throw 'retake: Install the Visual Studio Build Tools with the workload "Desktop development with C++" first.'
        }

        $oldPath = $env:Path
        try {
            if ($clangBin) {
                Write-Host "Using Clang in $clangBin"
                $env:Path = "$clangBin;$oldPath"
            }
            $blood = "$env:LOCALAPPDATA\Programs\Blood\bin\blood.exe"
            $have = if (Test-Path $blood) { (& $blood --version | Select-Object -First 1) } else { '' }
            if ($have -notmatch [regex]::Escape("blood $version")) {
                Write-Host "Installing the Blood compiler $version"
                $script = Join-Path ([IO.Path]::GetTempPath()) "blood-install-$([guid]::NewGuid()).ps1"
                Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/anomalyco/blood/v$version/tools/install/install.ps1" -OutFile $script
                try {
                    Run 'the Blood installer' { powershell -NoProfile -ExecutionPolicy Bypass -File $script -Version $version }
                } finally { Remove-Item $script -ErrorAction SilentlyContinue }
            }

            $dir = if ($env:RETAKE_DIR) { $env:RETAKE_DIR } else { Join-Path $HOME 'retake' }
            $here = (Get-Location).Path
            if ($Rebuild -or (-not $env:RETAKE_DIR -and (Test-Path 'cli\main.blood') -and (Test-Path 'docs\install.ps1'))) {
                $dir = $here
                Write-Host "Using this copy: $dir"
            } elseif (Test-Path (Join-Path $dir '.git')) {
                Write-Host "Updating $dir"
                Run 'the update (your changes are safe; commit or move them, then run this again)' { git -C $dir pull --quiet --ff-only }
            } elseif (Test-Path $dir) {
                throw "retake: $dir exists and is not Retake. Set RETAKE_DIR to another folder."
            } else {
                Write-Host "Downloading Retake to $dir"
                Run 'the download' { git clone --quiet --depth 1 $repo $dir }
            }

            Write-Host 'Building (some minutes the first time)'
            $hadBloodCpu = Test-Path Env:BLOOD_CPU
            $prevBloodCpu = $env:BLOOD_CPU
            Push-Location $dir
            try {
                if ([string]::IsNullOrWhiteSpace($env:BLOOD_CPU)) { $env:BLOOD_CPU = 'native' }
                New-Item -ItemType Directory -Force build | Out-Null
                Run 'the package download' { & $blood pkg fetch | Out-Null }
                Run 'the build of retake' { & $blood build --release retake.cli.main -o build/retake.new.exe }
                Run 'the build of the window' { & $blood build --release retake.app.main -o build/retake-app.new.exe }
                # Windows permits renaming a running executable, but not overwriting it.
                foreach ($name in @('retake-app', 'retake')) {
                    $live = "build/$name.exe"
                    $old = "build/$name.previous.exe"
                    if (Test-Path $old) { Remove-Item -LiteralPath $old }
                    if (Test-Path $live) { Move-Item -LiteralPath $live -Destination $old }
                    try { Move-Item -LiteralPath "build/$name.new.exe" -Destination $live }
                    catch {
                        if (Test-Path $old) { Move-Item -LiteralPath $old -Destination $live }
                        throw
                    }
                }
            } finally {
                if ($hadBloodCpu) { $env:BLOOD_CPU = $prevBloodCpu } else { Remove-Item Env:BLOOD_CPU -ErrorAction SilentlyContinue }
                Pop-Location
            }
        } finally {
            if ($clangBin) { $env:Path = $oldPath }
        }

    }
    if ($Rebuild -or $NoLink) { return }
    Write-Host 'Linking the skill'
    $folders = @("$HOME\.agents\skills")
    if (Test-Path "$HOME\.claude") { $folders += "$HOME\.claude\skills" }
    foreach ($skills in $folders) {
        $link = Join-Path $skills 'retake'
        New-Item -ItemType Directory -Force $skills | Out-Null
        $old = Get-Item $link -Force -ErrorAction SilentlyContinue
        if ($old -and -not $old.LinkType) { Write-Host "  $link is a folder of yours. I left it alone."; continue }
        if ($old) { [IO.Directory]::Delete($link) }
        New-Item -ItemType Junction -Path $link -Target $dir | Out-Null
        Write-Host "  $link"
    }

    Write-Host ''
    Write-Host "Retake is ready. It is in $dir"
    Write-Host 'Start a new agent session and say: open Retake'
}
