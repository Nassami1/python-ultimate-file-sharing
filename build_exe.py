"""Build the Windows desktop executable for TwoWay Share."""

from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent
SEPARATOR = ';' if sys.platform == 'win32' else ':'

command = [
    sys.executable, '-m', 'PyInstaller',
    '--noconfirm',
    '--clean',
    '--onefile',
    '--windowed',
    '--name', 'TwoWay-Share',
    '--add-data', f'templates{SEPARATOR}templates',
    '--collect-all', 'qrcode',
    '--collect-all', 'PIL',
    'ultimate_file_sharing.py',
]

subprocess.run(command, cwd=PROJECT_ROOT, check=True)
print(f'Build completed: {PROJECT_ROOT / "dist" / "TwoWay-Share.exe"}')