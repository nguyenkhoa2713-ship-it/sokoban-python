"""Đóng gói thành file chạy độc lập (Windows .exe / macOS .app / Linux) bằng PyInstaller.

    pip install pyinstaller pygame
    python build_exe.py
Kết quả nằm trong thư mục dist/.  Phải chạy trên đúng hệ điều hành mà bạn muốn tạo file.
"""
import subprocess
import sys

cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
       "--name", "Sokoban", "main.py"]
print(" ".join(cmd))
sys.exit(subprocess.call(cmd))
