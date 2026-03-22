@echo off
chcp 65001 >nul
title EVE AI Test Tools
cls

echo ========================================
echo EVE AI Test Tools
echo ========================================
echo.
echo Select a tool to launch:
echo.
echo  1. Simple Test Runner (Basic GUI)
echo  2. Template Locator (OpenCV Matching GUI)
echo  3. Environment Verification
echo.
echo  0. Exit
echo.
echo ========================================
echo.

set /p choice="Enter choice (0-3): "

cd /d "%~dp0"

if "%choice%"=="1" goto simple_runner
if "%choice%"=="2" goto template_locator
if "%choice%"=="3" goto verify_env
if "%choice%"=="0" goto exit
goto invalid

:simple_runner
echo.
echo Starting Simple Test Runner...
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
start "" pythonw "gui\simple_runner.py"
echo GUI started. Check taskbar.
timeout /t 2 >nul
goto end

:template_locator
echo.
echo Starting Template Locator...
echo.
echo Directories:
echo   Templates:   %~dp0templates\
echo   Screenshots: %~dp0screenshots\
echo   Results:     %~dp0match_results\
echo.
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
start "" pythonw "gui\template_locator_gui.py"
echo GUI started. Check taskbar.
timeout /t 2 >nul
goto end

:verify_env
echo.
echo Running Environment Verification...
call "scripts\verify_all.bat"
goto end

:invalid
echo.
echo Invalid choice. Run again.
pause
goto end

:exit
echo.
echo Exiting...

:end
