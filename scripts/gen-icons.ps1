Add-Type -AssemblyName System.Drawing

function New-Icon($size, $path) {
    $bmp = New-Object System.Drawing.Bitmap $size, $size
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::FromArgb(26, 26, 46))
    $brush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(68, 102, 255))
    $g.FillEllipse($brush, $size*0.1, $size*0.1, $size*0.8, $size*0.8)
    $whiteBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::White)
    $micW = [int]($size * 0.18)
    $micH = [int]($size * 0.28)
    $micX = [int](($size - $micW) / 2)
    $micY = [int](($size - $micH) / 2 - $size * 0.05)
    $g.FillEllipse($whiteBrush, $micX, $micY, $micW, $micH)
    $g.Dispose()
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    Write-Host "Created $path"
}

$dir = Join-Path $PSScriptRoot "../public/icons"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
New-Icon 192 (Join-Path $dir "icon-192.png")
New-Icon 512 (Join-Path $dir "icon-512.png")
