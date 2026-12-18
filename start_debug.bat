@echo off
:: Live Captions - Lanzador Modo Depuracion (Con Consola y Logs Detallados)
title Live Captions - MODO DEBUG (Consola Activa)
cd /d "%~dp0"

echo ===================================================================
echo   Live Captions - Modo Depuracion (Logs Activos en Consola)
echo   Presiona Ctrl+C o cierra la ventana para detener.
echo ===================================================================
echo.

python main.py --debug

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Ocurrio un error al ejecutar la aplicacion.
    pause
)
