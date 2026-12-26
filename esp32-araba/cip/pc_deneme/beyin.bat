@echo off
rem Arabadaki dil modeli kodunu (anla.c, llama2.c, kalip.c) bilgisayar icin derler: cikti\beyin_dene.exe
rem Visual Studio "x64 Native Tools" penceresinde calistirin
rem call "vcvars64.bat" >nul 2>nul
cd /d %~dp0
if not exist cikti mkdir cikti
cl /nologo /std:c17 /W3 /O2 /utf-8 /D_CRT_SECURE_NO_WARNINGS /Isahte_idf beyin_dene.c ..\main\anla.c ..\main\llama2.c ..\main\kalip.c /Fo:cikti\ /Fe:cikti\beyin_dene.exe
