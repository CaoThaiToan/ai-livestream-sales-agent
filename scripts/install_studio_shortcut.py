"""Install an Ubuntu application entry for this checkout and interpreter."""
from pathlib import Path
import sys


def install(directory):
    scripts = Path(__file__).resolve().parent
    template = (scripts / 'kol-studio.desktop').read_text(encoding='utf8')
    python = sys.executable.replace('%', '%%')
    if any(c in python for c in '"\\$\x60\n') or '\n' in str(scripts.parent):
        raise ValueError('Unsupported desktop entry path')
    entry = template.replace('@PYTHON@', python).replace('@ROOT@', str(scripts.parent))
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / 'kol-studio.desktop'
    target.write_text(entry, encoding='utf8')
    return target


if __name__ == '__main__':
    print(install(Path.home() / '.local/share/applications'))
