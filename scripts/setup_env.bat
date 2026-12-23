@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."

echo ============================================
echo   大豆荚计数 - 环境安装 (一次性)
echo ============================================
echo 需要 Python 3.10+ (本机用 3.14 验证) 和 NVIDIA 驱动 550+。
echo.

if exist ".venv" (
  echo [提示] .venv 已存在。若要重建，请先删除 .venv 目录。
  pause
  exit /b 1
)

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] 找不到 python，请先安装 Python 并加入 PATH。
  pause
  exit /b 1
)

echo [1/4] 创建虚拟环境 .venv ...
python -m venv .venv
if errorlevel 1 goto :fail

echo [2/4] 升级 pip ...
".venv\Scripts\python.exe" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 goto :fail

echo [3/4] 安装 PyTorch (CUDA 12.6) ... 约 2.5GB，请耐心等待
".venv\Scripts\python.exe" -m pip install torch==2.9.1 torchvision --index-url https://download.pytorch.org/whl/cu126
if errorlevel 1 goto :fail

echo [4/4] 安装其余依赖 ...
".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 goto :fail

echo.
echo 校验 GPU ...
".venv\Scripts\python.exe" -c "import torch;print('torch',torch.__version__,'cuda',torch.version.cuda,'available',torch.cuda.is_available());print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'no gpu')"
echo.
echo 完成。接下来： scripts\prepare.py  ->  scripts\train.py  ->  scripts\evaluate.py  ->  run_gui.bat
pause
exit /b 0

:fail
echo.
echo [ERROR] 安装失败，请检查网络（国内建议使用镜像）后重试。
pause
exit /b 1
