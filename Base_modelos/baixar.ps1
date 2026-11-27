# Baixa os projetos originais usados como base do MaxToken.IA (Windows / PowerShell),
# exatamente no commit do manifesto.tsv, sem alteração. Uso: .\baixar.ps1 [pasta ...]
$ErrorActionPreference = "Stop"
$Base = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git não encontrado: instale em https://git-scm.com" }
$Done = Join-Path $Base ".baixados"
$doneLines = @(); if (Test-Path $Done) { $doneLines = Get-Content $Done }
foreach ($line in Get-Content (Join-Path $Base "manifesto.tsv")) {
  if ($line -match '^\s*(#|$)') { continue }
  $name, $url, $sha, $lic = $line -split "`t"
  if ($args.Count -gt 0 -and $args -notcontains $name) { continue }
  $dest = Join-Path $Base $name
  if (($doneLines -contains "$name $sha") -and (Test-Path $dest)) { Write-Host "OK $name já está no commit $($sha.Substring(0,10))"; continue }
  Write-Host "> $name ($lic) @ $($sha.Substring(0,10))"
  $tmp = Join-Path ([IO.Path]::GetTempPath()) ("mt-" + [guid]::NewGuid())
  git init -q $tmp | Out-Null
  git -C $tmp fetch -q --depth 1 $url $sha
  $got = (git -C $tmp rev-parse FETCH_HEAD).Trim()
  if ($got -ne $sha) { throw "${name}: commit recebido $got difere do manifesto" }
  if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
  New-Item -ItemType Directory -Path $dest | Out-Null
  $zip = "$tmp.zip"
  git -C $tmp archive --format=zip -o $zip $sha
  Expand-Archive -Path $zip -DestinationPath $dest
  Remove-Item -Recurse -Force $tmp, $zip
  $doneLines = @($doneLines | Where-Object { $_ -notlike "$name *" }) + "$name $sha"
  Set-Content -Path $Done -Value $doneLines
  Write-Host "   OK $((Get-ChildItem -Recurse -File $dest).Count) arquivos em $dest"
}
