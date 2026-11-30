<#
Instala o lancador `maxtoken` no Windows (o plugin em si e instalado pelo /plugin).

Em uma linha (PowerShell):
  irm https://raw.githubusercontent.com/carlos-dataengineer/MaxToken.IA/main/install.ps1 | iex
A partir de um clone:
  powershell -ExecutionPolicy Bypass -File install.ps1 [-DryRun]

Variaveis: PREFIX (padrao %USERPROFILE%\.local\bin), MAXTOKEN_HOME (padrao %USERPROFILE%\.maxtoken,
so no modo de uma linha), MAXTOKEN_DRY_RUN=1 (simulacao no modo de uma linha).

O que faz: clona (ou atualiza) o projeto, cria maxtoken.cmd (cmd/PowerShell) e maxtoken (Git Bash)
em PREFIX e adiciona PREFIX ao PATH do seu usuario, se ainda nao estiver.
Este arquivo usa so ASCII de proposito: o Windows PowerShell 5.1 le .ps1 sem BOM como ANSI.
#>
# Tudo dentro de uma funcao: com `irm | iex`, um `exit` fecharia a janela do PowerShell.
function Install-MaxToken {
  $ErrorActionPreference = 'Stop'
  $DryRun = ($args -contains '-DryRun') -or ($env:MAXTOKEN_DRY_RUN -eq '1')

  $RepoUrl = 'https://github.com/carlos-dataengineer/MaxToken.IA.git'
  $Dest = if ($env:PREFIX) { $env:PREFIX } else { Join-Path $HOME '.local\bin' }

  function Step([string]$text, [scriptblock]$action) {
    if ($DryRun) { Write-Host "+ $text" } else { & $action }
  }
  function Fail([string]$text) { throw $text }

  # Python 3.10+ que funcione de verdade ("python3" pode ser so o atalho da Microsoft Store)
  $Py = $null
  foreach ($cand in @(@('py', '-3'), @('python'), @('python3'))) {
    if (-not (Get-Command $cand[0] -ErrorAction SilentlyContinue)) { continue }
    $rest = @($cand | Select-Object -Skip 1)
    try {
      $exe = & $cand[0] @rest -c 'import sys; print(sys.executable) if sys.version_info >= (3, 10) else sys.exit(1)' 2>$null
      if ($LASTEXITCODE -eq 0 -and $exe) { $Py = "$exe".Trim(); break }
    } catch { }
  }
  if (-not $Py) { Fail 'Python 3.10+ nao encontrado. Instale em https://www.python.org/downloads/ e marque "Add python.exe to PATH".' }
  if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Fail 'git nao encontrado: instale em https://git-scm.com/download/win' }

  # Rodando de um clone? Senao (irm | iex), clona ou atualiza em MAXTOKEN_HOME.
  if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot 'bin\maxtoken.cmd'))) {
    $Src = $PSScriptRoot
  } else {
    $Src = if ($env:MAXTOKEN_HOME) { $env:MAXTOKEN_HOME } else { Join-Path $HOME '.maxtoken' }
    if (Test-Path (Join-Path $Src '.git')) {
      Step "git -C $Src pull --ff-only" { git -C $Src pull --ff-only; if ($LASTEXITCODE) { Fail 'git pull falhou' } }
    } else {
      Step "git clone --depth 1 $RepoUrl $Src" { git clone --depth 1 $RepoUrl $Src; if ($LASTEXITCODE) { Fail 'git clone falhou' } }
    }
  }
  $Src = $Src.TrimEnd('\')

  $cmdShim = Join-Path $Dest 'maxtoken.cmd'
  $shShim = Join-Path $Dest 'maxtoken'
  $srcPosix = $Src -replace '\\', '/'
  if ($srcPosix -match '^([A-Za-z]):/(.*)$') { $srcPosix = '/' + $Matches[1].ToLower() + '/' + $Matches[2] }

  Step "New-Item -ItemType Directory $Dest" { New-Item -ItemType Directory -Force -Path $Dest | Out-Null }
  Step "criar $cmdShim -> $Src\bin\maxtoken.cmd" {
    $oem = [System.Text.Encoding]::GetEncoding([System.Globalization.CultureInfo]::CurrentCulture.TextInfo.OEMCodePage)
    $body = "@echo off`r`ncall `"$Src\bin\maxtoken.cmd`" %*`r`nexit /b %ERRORLEVEL%`r`n"
    [System.IO.File]::WriteAllText($cmdShim, $body, $oem)
  }
  Step "criar $shShim (Git Bash) -> $srcPosix/scripts/launcher.py" {
    $body = "#!/bin/sh`nexec sh `"$srcPosix/scripts/mt-python`" `"$srcPosix/scripts/launcher.py`" `"`$@`"`n"
    [System.IO.File]::WriteAllText($shShim, $body, (New-Object System.Text.UTF8Encoding($false)))
  }

  $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
  $inPath = @(($userPath -split ';') + ($env:Path -split ';')) | Where-Object { $_ -and ($_.TrimEnd('\') -ieq $Dest.TrimEnd('\')) }
  if (-not $inPath) {
    Step "adicionar $Dest ao PATH do usuario" {
      $new = if ($userPath) { "$userPath;$Dest" } else { $Dest }
      [Environment]::SetEnvironmentVariable('Path', $new, 'User')
      $env:Path = "$env:Path;$Dest"
      Write-Host "OK $Dest adicionado ao PATH do seu usuario (abra um terminal novo para valer em todos)."
    }
  }
  if ($DryRun) { Write-Host '(simulacao: nada foi alterado)'; return }

  Write-Host "OK maxtoken instalado em $cmdShim (codigo em $Src, Python $Py)" -ForegroundColor Green
  $report = & $Py -I -X utf8 (Join-Path $Src 'scripts\install_report.py') 2>$null
  if ($LASTEXITCODE -eq 0 -and $report) { Write-Host "OK Pagina de instalacao: $report (ou rode: maxtoken report)" }
  if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
    Write-Host '! Claude Code nao encontrado: veja https://code.claude.com/docs' -ForegroundColor Yellow
  }
  Write-Host ''
  Write-Host 'Proximos passos:'
  Write-Host '  1. Instale o plugin:  claude plugin marketplace add carlos-dataengineer/MaxToken.IA'
  Write-Host '                        claude plugin install maxtoken@maxtoken-marketplace'
  Write-Host '  2. Verifique tudo:    maxtoken doctor'
  Write-Host '  3. Abra um projeto:   cd C:\caminho\do\projeto ; maxtoken'
}

try { Install-MaxToken @args } catch { Write-Host "X $($_.Exception.Message)" -ForegroundColor Red; if ($PSCommandPath) { exit 1 } }
