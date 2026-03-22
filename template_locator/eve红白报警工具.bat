@echo off
if "%1"=="h" goto begin
start mshta vbscript:createobject("wscript.shell").run("""%~nx0"" h",0)(window.close)&&exit
:begin

cd /d "%~dp0"
pythonw.exe launcher.py
if errorlevel 1 (
    python.exe launcher.py
)
