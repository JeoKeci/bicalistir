@echo off
rem Sensor suruculerini (goz.c, duyular.c) sahte I2C hattiyla dener.
rem Visual Studio "x64 Native Tools" penceresinde calistirin
rem call "vcvars64.bat" >nul 2>nul
cd /d %~dp0
if not exist cikti mkdir cikti
cl /nologo /std:c17 /W3 /O2 /utf-8 /D_CRT_SECURE_NO_WARNINGS suruculer_dene.c ..\main\goz.c ..\main\duyular.c /Fo:cikti\ /Fe:cikti\suruculer.exe || exit /b 1
for %%s in (soguk sicak eski sicak_tek bozuk91 solsuz ters egik 6500) do cikti\suruculer.exe %%s
