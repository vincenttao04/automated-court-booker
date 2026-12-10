# Standard Library
import json


def load_config():
    """Loads configuration data for the app from the local config.json file."""

    try:
        with open("config.json", "r") as config_file:  # "r" -> read mode
            print("loading config from local file")

            return json.load(config_file)
    except FileNotFoundError:
        raise RuntimeError("LOAD CONFIG FAILED: config.json not found")
    except json.JSONDecodeError as e:
        raise RuntimeError(f"LOAD CONFIG FAILED: invalid JSON in config.json - {e}")
