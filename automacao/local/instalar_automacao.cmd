@echo off
chcp 65001 >nul
setlocal
rem Instala a busca de vagas que roda no computador (sem o Claude). Rode com dois cliques; pode rodar de novo sem problema.
set "PASTA=%USERPROFILE%\Documents\Automacao Vagas"
set "REPO=%PASTA%\repo"
echo.
echo === 1/5  Conferindo Python e Git ===
where py >nul 2>nul || (
  echo Instalando o Python...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo Python instalado. FECHE esta janela e rode este instalador de novo.
  pause & exit /b
)
where git >nul 2>nul || (
  echo Instalando o Git...
  winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements
  echo.
  echo Git instalado. FECHE esta janela e rode este instalador de novo.
  pause & exit /b
)
echo.
echo === 2/5  Instalando as bibliotecas (playwright, requests, reportlab) ===
py -3 -m pip install --upgrade --quiet playwright requests reportlab || (echo Falhou o pip. & pause & exit /b)
echo.
echo === 3/5  Baixando o repositorio do site ===
if exist "%REPO%\.git" (
  git -C "%REPO%" pull -q
) else (
  git clone -q https://github.com/Alexsander-Ornelas/Vagas-Alexsander.git "%REPO%" || (echo Falhou o git clone. & pause & exit /b)
)
git -C "%REPO%" config user.name "Automacao Vagas"
git -C "%REPO%" config user.email "Alexsander-Ornelas@users.noreply.github.com"
echo.
echo === 4/5  Primeiro acesso (WhatsApp e Indeed) ===
echo Vai abrir o Chrome da automacao (perfil separado do seu). Leia o QR code do WhatsApp com o celular
echo e, se o Indeed mostrar uma verificacao, resolva. Depois volte aqui e aperte Enter.
py -3 "%REPO%\automacao\local\coletar_local.py" --primeira-vez
echo.
echo Agora uma rodada de teste (pode pedir para entrar no GitHub uma vez, para poder publicar)...
py -3 "%REPO%\automacao\local\coletar_local.py"
echo.
echo === 5/5  Agendando de 4 em 4 horas (00:20, 04:20, 08:20, 12:20, 16:20, 20:20) ===
for /f "delims=" %%i in ('py -3 -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"') do set "PYW=%%i"
schtasks /create /f /tn "Automacao Vagas - busca" /sc hourly /mo 4 /st 00:20 /tr "\"%PYW%\" \"%REPO%\automacao\local\coletar_local.py\"" >nul && echo Agendado. || echo Nao consegui agendar.
echo.
echo Pronto. O log fica em "%PASTA%\logs\coleta_local.log".
pause
