@echo off
title Live Captions - Setup ^& Dependency Installer
cd /d "%~dp0"

echo ===================================================================
echo     Live Captions - Easy Setup ^& Dependency Installer
echo ===================================================================
echo.

:: 1. Check if Python is installed
where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python was not found on your system!
    echo.
    echo Step-by-step fix:
    echo 1. Download Python 3.10 or 3.11 from: https://www.python.org/downloads/
    echo 2. Run the installer.
    echo 3. VERY IMPORTANT: Check the box at the bottom:
    echo    "[X] Add python.exe to PATH"
    echo 4. Complete the installation, restart this script, and you are ready!
    echo.
    pause
    exit /b 1
)

echo [OK] Python detected:
python --version
echo.

:: 2. Upgrade pip
echo [*] Updating pip package manager...
python -m pip install --upgrade pip
echo.

:: 3. Choose Hardware (GPU vs CPU)
echo -------------------------------------------------------------------
echo Select your hardware setup:
echo.
echo   [1] NVIDIA Graphics Card (RTX / GTX)  - RECOMMENDED (Ultra-fast GPU)
echo   [2] Standard CPU / Intel / AMD        - (CPU Fallback Mode)
echo.
echo -------------------------------------------------------------------
set /p choice="Enter your choice (1 or 2, then press Enter): "

if "%choice%"=="1" (
    echo.
    echo [*] Installing PyTorch with NVIDIA CUDA 12.1 acceleration...
    python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
) else (
    echo.
    echo [*] Installing PyTorch for CPU...
    python -m pip install torch torchaudio
)

echo.
echo [*] Installing remaining required libraries (faster-whisper, silero-vad, soundcard, PyQt6)...
python -m pip install -r requirements.txt

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Some packages failed to install.
    echo Please check your internet connection and try running this again.
    pause
    exit /b 1
)

echo.
echo ===================================================================
echo   [SUCCESS] Everything is installed and ready to use!
echo.
echo   To launch the program:
echo     - Double-click "start_captions.bat" (Clean floating overlay)
echo     - Or "start_debug.bat" (If you want to see technical logs)
echo ===================================================================
echo.
pause
