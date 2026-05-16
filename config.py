from copy import deepcopy


SERVERS = [
    {
        "name": f"test-server-{i}",
        "hostname": "localhost",
        "port": 220 + i,
        "username": "root",
        "password": "root123",
    }
    for i in range(1, 6)
]


DEFAULT_TEST_CONFIG = {
    "cpu": {
        "duration_seconds": 15,
        "enabled": True,
    },
    "ram": {
        "memory_mb": 5000,
        "duration_seconds": 15,
        "enabled": True,
    },
    "disk": {
        "test_path": "/tmp",
        "duration_seconds": 5,
        "enabled": True,
    },
}


TEST_CONFIG = deepcopy(DEFAULT_TEST_CONFIG)


def get_test_config(overrides: dict | None = None) -> dict:
    """Return a copied default config plus optional CLI-style overrides."""
    config = deepcopy(DEFAULT_TEST_CONFIG)
    if overrides:
        _apply_overrides(config, overrides)
    return config


def _apply_overrides(config: dict, overrides: dict):
    """Apply CLI-style overrides onto a copied config."""
    cpu = config["cpu"]
    ram = config["ram"]
    disk = config["disk"]

    if overrides.get("cpu_duration") is not None:
        cpu["duration_seconds"] = overrides["cpu_duration"]
    if overrides.get("ram_duration") is not None:
        ram["duration_seconds"] = overrides["ram_duration"]
    if overrides.get("disk_duration") is not None:
        disk["duration_seconds"] = overrides["disk_duration"]
    if overrides.get("ram_mb") is not None:
        ram["memory_mb"] = overrides["ram_mb"]
    if overrides.get("disk_path"):
        disk["test_path"] = overrides["disk_path"]

    if overrides.get("cpu_enabled") is not None:
        cpu["enabled"] = overrides["cpu_enabled"]
    if overrides.get("ram_enabled") is not None:
        ram["enabled"] = overrides["ram_enabled"]
    if overrides.get("disk_enabled") is not None:
        disk["enabled"] = overrides["disk_enabled"]
