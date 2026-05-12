@echo off
chcp 936 >nul
echo ================================
echo   Link Peek - Build
echo ================================
echo.

echo [1/2] Cleaning old build...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
echo       Done.
echo.

echo [2/2] Building...
pyinstaller build.spec --noconfirm

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ================================
    echo   Build OK!
    echo ================================
) else (
    echo.
    echo ================================
    echo   Build FAILED!
    echo ================================
)

pause