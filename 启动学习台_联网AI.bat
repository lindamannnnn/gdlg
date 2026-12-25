@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY="
set "CHK=%TEMP%\ky_py_ver.txt"

call :trypy
call :trypython

call :try "%USERPROFILE%\anaconda3\python.exe"
call :try "%USERPROFILE%\Anaconda3\python.exe"
call :try "%USERPROFILE%\miniconda3\python.exe"
call :try "%USERPROFILE%\Miniconda3\python.exe"
call :try "%LOCALAPPDATA%\anaconda3\python.exe"
call :try "%LOCALAPPDATA%\miniconda3\python.exe"
call :try "C://ProgramData//Anaconda3//python.exe"
call :try "C://ProgramData//miniconda3//python.exe"
call :try "D://Anaconda3//python.exe"
call :try "D://miniconda3//python.exe"
call :try "D://Pycharm//ANA1//python.exe"

call :scanwb
call :trydir "%LOCALAPPDATA%\Programs\Python"
call :trydir "%ProgramFiles%\Python"
call :try "C://Python313//python.exe"
call :try "C://Python312//python.exe"
call :try "C://Python311//python.exe"
call :try "C://Python310//python.exe"

if not defined PY goto nopy

echo.
echo 正在启动考研学习台（联网 AI 模式）……
%PY% "AI代理.py"
if errorlevel 1 pause
exit /b 0


:try
if defined PY goto :eof
if not exist "%~1" goto :eof
"%~1" -c "import sys;print(sys.version_info[0])" >"%CHK%" 2>nul
set "V="
set /p V=<"%CHK%" 2>nul
if "%V%"=="3" set PY="%~1"
goto :eof


:trypy
if defined PY goto :eof
py -3 -c "import sys;print(sys.version_info[0])" >"%CHK%" 2>nul
set "V="
set /p V=<"%CHK%" 2>nul
if "%V%"=="3" set "PY=py -3"
goto :eof


:trypython
if defined PY goto :eof
where python >"%CHK%" 2>nul
if errorlevel 1 goto :eof
findstr /i "WindowsApps" "%CHK%" >nul
if not errorlevel 1 goto :eof
call :try python
goto :eof


:scanwb
if defined PY goto :eof
if not exist "%USERPROFILE%\.workbuddy\binaries\python\versions" goto :eof
for /d %%D in ("%USERPROFILE%\.workbuddy\binaries\python\versions\*") do call :scanone "%%~fD"
goto :eof


:trydir
if defined PY goto :eof
if not exist "%~1" goto :eof
for /d %%D in ("%~1\Python3*") do call :scanone "%%~fD"
goto :eof


:scanone
if defined PY goto :eof
if exist "%~1\python.exe" call :try "%~1\python.exe"
goto :eof


:nopy
echo.
echo   [错误] 没有找到可用的 Python 3（联网 AI 模式需要）
echo.
echo   已经试过：py -3、PATH 里的 python、WorkBuddy 自带的 Python、
echo   以及几个常见安装目录，都没有找到能运行的 Python 3。
echo.
echo   也可以不装 Python：直接双击 考研学习台.html 使用浏览器直连模式。
echo.
echo   解决办法：
echo     1. 打开 https://www.python.org/downloads/ 下载安装 Python 3
echo     2. 安装时务必勾选 "Add Python to PATH"
echo     3. 装完关掉这个窗口，重新双击本文件
echo.
pause
exit /b 1
