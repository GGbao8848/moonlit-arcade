@echo off
setlocal
pushd "%~dp0" || (
  echo Cannot open the game folder.
  pause
  exit /b 1
)
where uv >nul 2>&1 || (
  echo uv was not found. Add your existing uv installation to Windows PATH,
  echo then double-click play.cmd again. Nothing was installed.
  popd
  pause
  exit /b 1
)
uv run --offline --no-python-downloads --no-env-file python launch_game.py
set "GAME_EXIT=%errorlevel%"
popd
if not "%GAME_EXIT%"=="0" (
  echo If uv could not find Python, make an installed Python 3.10 or newer visible to uv.
  pause
)
exit /b %GAME_EXIT%
