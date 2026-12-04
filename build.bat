@echo off
rem Builds launcher\build\Release\Krondor.exe (64-bit). Needs Visual Studio 2022 with the C++ desktop tools.
rem The icon is the game icon from the GOG installer (tools\build.py extracts it to scratch\gog_extract).
setlocal
set "CMAKE=%ProgramFiles%\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
if not exist "%CMAKE%" set CMAKE=cmake
cd /d "%~dp0"
if not exist launcher\build mkdir launcher\build
for %%f in (scratch\gog_extract\app\goggame-*.ico) do copy /y "%%f" launcher\build\krondor.ico >nul
if not exist launcher\build\CMakeCache.txt (
    "%CMAKE%" -S launcher -B launcher\build -A x64 || exit /b 1
)
"%CMAKE%" --build launcher\build --config Release -- /m /v:minimal || exit /b 1
echo launcher\build\Release\Krondor.exe
