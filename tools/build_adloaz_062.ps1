param([switch]$Write)
if ($args.Count -ne 0) {throw 'Unexpected argument. Use -Write to write this local build.'}
$env:PYTHONPATH='tools;work/source/analysis_packages'
$env:PYTHONIOENCODING='utf-8'
$taskPython='C:/Users/Binh/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
$taskArguments=@('tools/build_local.py',
 '--base-manifest','work/output/0.1.61-title-credit-vwf-4x-candidate/manifest.en.json',
 '--executable','work/output/0.1.62-adloaz-assets/EBOOT.BIN',
 '--executable-report','work/output/0.1.62-adloaz-assets/executable.en.json',
 '--prologue-movie','work/output/0.1.62-adloaz-assets/HPMOVE03.PMF',
 '--prologue-proof','work/output/0.1.62-adloaz-assets/HPMOVE03.PMF.en.json',
 '--prologue-proof-sha256','f88e6e885badb9cbd475ebb9b70ef2e13a5cdeae4ff24d8217bb583e71973e4e',
 '--prologue-movie-sha256','c2f6dbaa03b713c42ffad7e60c66f8664ea6d1def5bd82513fd75adb076d5946')
if ($Write) {$taskArguments+='--write'}
& $taskPython @taskArguments
exit $LASTEXITCODE
