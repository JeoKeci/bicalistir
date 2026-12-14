@echo off
chcp 65001 >nul
title 3B arazi modeli
rem Yerel sunucuyu ayri bir pencerede acar ve modeli tarayicida gosterir.
rem Sunucu yalniz bu bilgisayardan erisilir (127.0.0.1). Sunucu penceresini kapatinca durur.
rem Model internete gitmez; yalniz three.js ve laz-perf kutuphaneleri cdn.jsdelivr.net uzerinden yuklenir
rem (laz-perf dosyalari SHA-256 ile denetlenir).
rem WebODM gorev klasorunu bu klasore "veri" adiyla koyun: veri\odm_texturing\..., veri\odm_georeferencing\...
start "3B sunucu" python -I -m http.server 8060 --bind 127.0.0.1 --directory "%~dp0."
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8060/"
