import sys
from pathlib import Path

# Permite "import mdm" ao rodar os testes a partir da pasta do projeto
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
