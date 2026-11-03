from pathlib import Path
from typing import Optional

import yaml


def load_yaml_config(config_path: str) -> dict:
    with open(config_path, 'r') as f:
        return yaml.safe_load(f) or {}


def save_yaml_config(config_path: str, data: dict):
    with open(config_path, 'w') as f:
        yaml.dump(data, f)


def find_video_zone_config(video_source: str) -> Optional[str]:
    """<video>.zones.yaml next to a video file, the pattern used in test_videos/."""
    video_zone_config_path = Path(video_source).with_suffix(".zones.yaml")
    return str(video_zone_config_path) if video_zone_config_path.is_file() else None
