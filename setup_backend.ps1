# PowerShell script to create backend directory structure and __init__.py files
# Run this from the root of your project

Write-Host "Setting up FastAPI backend structure..." -ForegroundColor Green

# Directories to create
$backend_dirs = @(
    "backend\app\config",
    "backend\app\core", 
    "backend\app\models",
    "backend\app\schemas",
    "backend\app\api\api_v1\endpoints",
    "backend\app\services",
    "backend\app\workers",
    "backend\app\utils",
    "backend\app\db\migrations\versions",
    "backend\tests\test_api",
    "backend\tests\test_services", 
    "backend\tests\test_utils"
)

foreach ($dir in $backend_dirs) {
    if (!(Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        Write-Host "Created: $dir" -ForegroundColor Cyan
    }
}

# Files to create
$init_files = @(
    "backend\app\__init__.py",
    "backend\app\config\__init__.py",
    "backend\app\core\__init__.py",
    "backend\app\models\__init__.py", 
    "backend\app\schemas\__init__.py",
    "backend\app\api\__init__.py",
    "backend\app\api\api_v1\__init__.py",
    "backend\app\api\api_v1\endpoints\__init__.py",
    "backend\app\services\__init__.py",
    "backend\app\workers\__init__.py",
    "backend\app\utils\__init__.py",
    "backend\app\db\__init__.py",
    "backend\tests\__init__.py"
)

foreach ($file in $init_files) {
    if (!(Test-Path $file)) {
        New-Item -ItemType File -Path $file -Force | Out-Null
        Add-Content -Path $file -Value "# $(Split-Path $file -Parent | Split-Path -Leaf) module"
        Write-Host "Created: $file" -ForegroundColor Green
    }
}

Write-Host "`nBackend structure created successfully!" -ForegroundColor Yellow
