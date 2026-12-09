"""Delete old agent logs. Run from the backend folder: python scripts/purge_agent_logs.py"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.services import agent_log_service

if __name__ == "__main__":
    print(f"Deleted {agent_log_service.purge_old()} old log rows")