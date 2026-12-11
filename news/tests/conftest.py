"""news/ modules import each other by plain name (they run as scripts from news/): put news/ first on the path."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
