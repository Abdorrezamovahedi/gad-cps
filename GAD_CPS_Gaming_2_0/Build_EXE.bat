@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Gad Cps - EXE Builder
set "PYTHONUTF8=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"

echo ============================================================
echo                 Gad Cps - EXE Builder
echo ============================================================
echo.
echo This builder creates one standalone Windows EXE.
echo It does NOT use a virtual environment.
echo.

call :BUILD
set "BUILD_RESULT=%ERRORLEVEL%"
echo.
if "%BUILD_RESULT%"=="0" (
    echo ============================================================
    echo BUILD SUCCESSFUL
    echo Output file: "%CD%\Gad Cps.exe"
    echo Copy only this EXE to the target Windows computer.
    echo ============================================================
) else (
    echo ============================================================
    echo BUILD FAILED. Error code: %BUILD_RESULT%
    echo Read the error message above. No new EXE was produced.
    echo ============================================================
)
echo.
echo Press any key to close this window.
pause >nul
exit /b %BUILD_RESULT%

:BUILD
if not exist "main.py" (
    echo ERROR: main.py was not found. Extract the complete ZIP first.
    exit /b 10
)
if not exist "iconapp\gadcpsicon.png" (
    echo ERROR: iconapp\gadcpsicon.png was not found.
    exit /b 11
)

REM Remove an old output first so a failed run cannot leave a misleading EXE.
if exist "Gad Cps.exe" del /q "Gad Cps.exe"
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
if exist "Gad Cps.spec" del /q "Gad Cps.spec"

set "PYTHON=py -3"
py -3 --version >nul 2>&1
if errorlevel 1 set "PYTHON=python"
%PYTHON% --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python was not found. Install 64-bit Python 3.10 or newer.
    exit /b 12
)

echo [1/5] Checking Python version...
%PYTHON% -c "import sys; print('Python:', sys.version.split()[0]); sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
    echo ERROR: Python 3.10 or newer is required.
    exit /b 13
)

echo.
echo [2/5] Checking pip and Tkinter...
%PYTHON% -m pip --version
if errorlevel 1 (
    echo pip is missing. Trying to enable pip...
    %PYTHON% -m ensurepip --upgrade
    if errorlevel 1 (
        echo ERROR: Could not enable pip for this Python installation.
        exit /b 14
    )
)
%PYTHON% -c "import tkinter; print('Tkinter: OK')"
if errorlevel 1 (
    echo ERROR: Tkinter is missing from this Python installation.
    echo Reinstall Python and include the Tcl/Tk component.
    exit /b 15
)

echo.
echo [3/5] Installing required packages into the Python used for building...
echo The packages are PyInstaller, Pillow, arabic-reshaper, and python-bidi.
%PYTHON% -m pip install --upgrade PyInstaller Pillow arabic-reshaper python-bidi
if errorlevel 1 (
    echo ERROR: Package installation failed. Check your internet connection and try again.
    exit /b 16
)
%PYTHON% -c "import PyInstaller, PIL, arabic_reshaper, bidi; print('PyInstaller:', PyInstaller.__version__); print('Pillow:', PIL.__version__); print('Persian text packages: OK')"
if errorlevel 1 (
    echo ERROR: One or more required packages cannot be imported.
    exit /b 17
)

echo.
echo [4/5] Creating the Windows icon from your PNG image...
%PYTHON% make_windows_icon.py
if errorlevel 1 (
    echo ERROR: Could not create iconapp\gadcpsicon.ico.
    exit /b 18
)
if not exist "iconapp\gadcpsicon.ico" (
    echo ERROR: The ICO file was not created.
    exit /b 19
)

echo.
echo [5/5] Building the standalone one-file Windows application...
echo This step may take several minutes. Please do not close this window.
REM Use absolute asset paths. PyInstaller stores the spec file in the build folder,
REM and relative --add-data paths can otherwise be resolved from that folder.
set "ICON_PNG=%CD%\iconapp\gadcpsicon.png"
set "ICON_ICO=%CD%\iconapp\gadcpsicon.ico"
if not exist "%ICON_PNG%" (
    echo ERROR: Icon PNG not found: "%ICON_PNG%"
    exit /b 24
)
if not exist "%ICON_ICO%" (
    echo ERROR: Icon ICO not found: "%ICON_ICO%"
    exit /b 25
)
%PYTHON% -m PyInstaller --noconfirm --clean --onefile --windowed --name "Gad Cps" --icon "%ICON_ICO%" --collect-all arabic_reshaper --collect-all bidi --add-data "%ICON_PNG%;iconapp" --distpath "dist" --workpath "build\work" --specpath "build" "main.py"
if errorlevel 1 (
    echo ERROR: PyInstaller could not build the EXE.
    exit /b 20
)
if not exist "dist\Gad Cps.exe" (
    echo ERROR: PyInstaller finished but dist\Gad Cps.exe is missing.
    exit /b 21
)
copy /b /y "dist\Gad Cps.exe" "Gad Cps.exe" >nul
if errorlevel 1 (
    echo ERROR: Could not copy the finished EXE to the project folder.
    exit /b 22
)
if not exist "Gad Cps.exe" (
    echo ERROR: The final EXE was not found.
    exit /b 23
)
exit /b 0
