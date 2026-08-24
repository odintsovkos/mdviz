@echo off
rem Запуск карты объектов 1С: поднимает локальный сервер и открывает браузер.
rem Устанавливать пакет не нужно — модуль берётся из src рядом с этим файлом.

chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
set "PYTHONIOENCODING=utf-8"

rem py.exe (Python Launcher) идёт со штатным установщиком и надёжнее, чем PATH.
where py >nul 2>nul && (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul && (
        py -3 -m mdviz.serve %*
        goto :done
    )
)

where python >nul 2>nul && (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul && (
        python -m mdviz.serve %*
        goto :done
    )
)

echo.
echo   Не найден Python 3.11 или новее.
echo   Установите его с https://www.python.org/downloads/ и повторите запуск.
echo.
pause
exit /b 1

:done
endlocal
