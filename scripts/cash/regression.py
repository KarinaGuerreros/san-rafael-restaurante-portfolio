"""Ejecutar las pruebas existentes sin sustituir capturas de módulos anteriores."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'kitchen'))
import test_kitchen as kitchen


def run(stack, tmp, key):
    if sys.argv[1:] == ['cocina']:
        with patch.object(kitchen, 'ROOT', tmp), patch.dict('os.environ', API_ONLY='1'):
            kitchen.test(stack, tmp, key)
    else:
        with patch.object(kitchen.previous, 'ROOT', tmp):
            kitchen.regressions(stack, tmp, key)


if __name__ == '__main__':
    with patch.object(kitchen.previous, 'test', run):
        kitchen.previous.main()
