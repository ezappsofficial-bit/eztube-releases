param(
    [string]$Message = "Update EZTube website with optimized assets"
)

$ErrorActionPreference = "Stop"

Write-Host "==> 1. Optimizing screenshots & images (WebP quality 84%)..." -ForegroundColor Cyan
python scripts/optimize_images.py

Write-Host "`n==> 2. Checking git status..." -ForegroundColor Cyan
git add -A
$pending = git status --porcelain
if ($pending) {
    git commit -m $Message
} else {
    Write-Host "No new changes to commit." -ForegroundColor Yellow
}

Write-Host "`n==> 3. Pushing to origin/main (GitHub Pages deploy)..." -ForegroundColor Cyan
git push origin main

Write-Host "`nDone! GitHub Pages will rebuild https://eztube.ezappx.com within ~30-60 seconds." -ForegroundColor Green
