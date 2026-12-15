$compiler = 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
if (!(Test-Path $compiler)) {
  choco install innosetup --yes --no-progress
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
