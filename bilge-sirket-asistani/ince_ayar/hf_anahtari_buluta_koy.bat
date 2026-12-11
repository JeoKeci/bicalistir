@echo off
rem Hugging Face anahtarini Google Cloud'daki gizli anahtar deposuna koyar. Anahtar ekrana yazilmaz.
chcp 65001 >nul
"C:\Program Files\Git\bin\bash.exe" "%~dp0hf_anahtari_buluta_koy.sh"
echo.
pause
