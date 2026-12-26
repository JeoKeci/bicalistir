@echo off
rem Arabanin karar dosyalarini (kalip.c, hareket.c) bilgisayar icin derler: mantik.dll
rem Visual Studio "x64 Native Tools" penceresinde calistirin
rem call "vcvars64.bat" >nul 2>nul
cd /d %~dp0
if not exist cikti mkdir cikti
cl /nologo /std:c17 /W4 /WX- /O2 /utf-8 /D_CRT_SECURE_NO_WARNINGS /LD ..\main\kalip.c ..\main\hareket.c /Fo:cikti\ /Fe:cikti\mantik.dll /link /DEF:mantik.def /NOIMPLIB
