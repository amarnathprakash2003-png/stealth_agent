import json
from datetime import datetime
from pathlib import Path


class RunLogger:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.log_file = Path("logs") / f"{run_id}.jsonl"
        self.log_file.parent.mkdir(exist_ok=True)

    def write(self, step: str, message: str):
        data = {
            "time": datetime.now().isoformat(),
            "run_id": self.run_id,
            "step": step,
            "message": message,
        }

        with self.log_file.open("a", encoding="utf-8") as file:
            file.write(json.dumps(data) + "\n")