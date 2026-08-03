from pathlib import Path
for name in ('_grade.py', '_inspect.py', '_inspect.out'):
    path = Path(name)
    if path.exists():
        path.unlink()
        print(f'removed {path}')
