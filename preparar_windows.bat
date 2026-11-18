@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Aplicando migraciones y creando db.sqlite3...
py manage.py migrate
if errorlevel 1 goto error

echo [2/3] Creando o actualizando usuario de prueba...
py manage.py seed
if errorlevel 1 goto error

echo [3/3] Preparacion terminada.
echo.
echo Usuario: maestro.demo
echo Correo: maestro@altiro.local
echo Contrasena: AlTiro-demo-123!
echo.
echo Iniciando servidor en http://127.0.0.1:8000/
py manage.py runserver
exit /b 0

:error
echo.
echo Ocurrio un error. Verifica que Python y Django esten instalados.
pause
exit /b 1
