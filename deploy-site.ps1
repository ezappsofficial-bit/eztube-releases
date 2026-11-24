Write-Host "1. Checking changes in website folder..." -ForegroundColor Cyan
git status -s

Write-Host "2. Staging and pushing updates to GitHub..." -ForegroundColor Cyan
git add .
$Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm"
git commit -m "Update EZTube website ($Timestamp)"
git push

Write-Host "Website update pushed successfully!" -ForegroundColor Green