param([string]$Pptx, [string]$OutDir, [int]$Width = 1600)
# Renders every slide of $Pptx to PNG with PowerPoint (read-only, no window). Used for visual QA.
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $OutDir | Out-Null
Get-ChildItem $OutDir -Filter 'slide-*.png' | Remove-Item -Force
$app = New-Object -ComObject PowerPoint.Application
try {
    $pres = $app.Presentations.Open((Resolve-Path $Pptx).Path, $true, $false, $false)   # ReadOnly, Untitled=false, WithWindow=false
    $h = [int]($Width * $pres.PageSetup.SlideHeight / $pres.PageSetup.SlideWidth)
    foreach ($s in $pres.Slides) { $s.Export((Join-Path $OutDir ('slide-{0:D2}.png' -f $s.SlideIndex)), 'PNG', $Width, $h) }
    Write-Output "rendered $($pres.Slides.Count) slides"
    $pres.Close()
} finally {
    if ($app.Presentations.Count -eq 0) { $app.Quit() }
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
