param([string]$In, [string]$OutDocx, [string]$OutPdf)
# Opens the built report in Word (no window), refreshes every field (CONTENTS, LIST OF FIGURES, LIST OF TABLES,
# page references), saves a clean .docx (Word drops unused media) and exports a PDF for checking.
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open((Resolve-Path $In).Path, $false, $false, $false)
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Fields.Update() | Out-Null
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.SaveAs2([System.IO.Path]::GetFullPath($OutDocx), 16)          # wdFormatDocumentDefault
    $doc.ExportAsFixedFormat([System.IO.Path]::GetFullPath($OutPdf), 17)  # wdExportFormatPDF
    "pages: " + $doc.ComputeStatistics(2) + "  words: " + $doc.ComputeStatistics(0)
    $doc.Close($false)
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
