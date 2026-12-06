@echo off
cd /d "%~dp0"
if not exist originals mkdir originals
where py >/dev/null 2>/dev/null && (set PY=py) || (set PY=python)
%PY% -m pip install pillow pillow-heif rawpy imageio-ffmpeg
if errorlevel 1 goto end
%PY% prepare_media.py
:end
pause
