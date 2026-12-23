"""The frozen Peer Finder ranking, imported from the research code that tested it, not copied."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "research"))
import peer_rank  # noqa: E402
