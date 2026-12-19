$ErrorActionPreference = "Stop"
foreach ($item in "cong","dai-quan-sat") {
    ffmpeg -loglevel error -y -i "$PSScriptRoot/$item.png" -vf "scale=1600:900:flags=lanczos" -c:v libwebp -quality 94 "$PSScriptRoot/$item.webp"
    if ($LASTEXITCODE) { throw $item }
}
