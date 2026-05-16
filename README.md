# Server Stability Test System

This project runs CPU, RAM, and Disk I/O checks on multiple Linux servers over SSH and exports the results as log files, JSON reports, and CSV reports.

It also includes a log monitor that watches the generated log file in real time, matches alert patterns, stores alert history in SQLite, and shows per-run monitor statistics.

## What This Project Does

- Connects to multiple test servers over SSH
- Runs CPU, RAM, and Disk I/O tests in parallel
- Parses command output into pass/fail results
- Exports JSON and CSV reports
- Writes timestamped log files
- Monitors logs and classifies alerts as `CRITICAL`, `ERROR`, `WARNING`, or `INFO`
- Includes unit tests for parser logic

## Current Test Environment

The project is currently configured for five local Docker Ubuntu containers:

- `test-server-1` on `localhost:221`
- `test-server-2` on `localhost:222`
- `test-server-3` on `localhost:223`
- `test-server-4` on `localhost:224`
- `test-server-5` on `localhost:225`

Default SSH credentials:

- Username: `root`
- Password: `root123`

## Project Structure

```text
TEST/
|-- config.py
|-- Dockerfile.test-server
|-- logger.py
|-- main.py
|-- README.md
|-- requirements.txt
|-- result_collector.py
|-- run_full_system.py
|-- ssh_manager.py
|-- start_monitor.py
|-- data/
|-- logs/
|-- reports/
|-- log_monitor/
|   |-- alert_manager.py
|   |-- config.py
|   |-- database.py
|   |-- monitor.py
|   `-- pattern_matcher.py
|-- test_modules/
|   |-- cpu_test.py
|   |-- disk_test.py
|   `-- ram_test.py
`-- unit_tests/
    |-- test_cpu_test.py
    |-- test_disk_test.py
    `-- test_ram_test.py
```

## Requirements

- Python 3.10+
- Docker Desktop
- Five Ubuntu containers with SSH enabled
- `stress-ng` installed inside the containers

Install Python dependencies:

```bash
pip install -r requirements.txt
```

Current dependencies:

```text
paramiko>=3.4,<6.0
cryptography>=42.0,<47.0
```

## Docker Setup

This repository includes `Dockerfile.test-server`, which builds a reusable test image with:

- `openssh-server`
- `stress-ng`
- `root/root123`
- `sshd` as the main container process

Create the Docker image:

```bash
docker build -t test-server-image -f Dockerfile.test-server .
```

Create five Ubuntu test containers with `1GB RAM + 1GB swap`:

```bash
for i in 1 2 3 4 5; do
  port=$((220 + i))
  docker run -d \
    --name "test-server-$i" \
    --hostname "test-server-$i" \
    --restart unless-stopped \
    --memory="1g" \
    --memory-swap="2g" \
    -p "${port}:22" \
    test-server-image
done
```

PowerShell equivalent:

```powershell
1..5 | ForEach-Object {
  $i = $_
  $port = 220 + $i

  docker run -d `
    --name "test-server-$i" `
    --hostname "test-server-$i" `
    --restart unless-stopped `
    --memory="1g" `
    --memory-swap="2g" `
    -p "${port}:22" `
    test-server-image
}
```

Check running containers:

```bash
docker ps
```

Test SSH manually:

```bash
ssh root@127.0.0.1 -p 221
```

## Configuration

Main configuration lives in `config.py`.

The project uses a default base config and supports CLI overrides, so you do not need to edit `config.py` every time you want to change RAM size, durations, or enable or disable a test.

Example server structure:

```python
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
```

Current default test configuration:

```python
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
```

Important note:

- The default RAM config is intentionally aggressive for fail-demo behavior.
- If your containers only have about `1GB RAM + 1GB swap`, the default RAM test is expected to fail.
- If you want a passing RAM test on that setup, use a smaller override such as `--ram-mb 256` or `--ram-mb 512`.

To disable a test, use CLI flags such as `--cpu-off`, `--ram-off`, or `--disk-off`.

## How To Run

Run the server stability test only:

```bash
python main.py
```

Run the full system with the default configuration:

```bash
python run_full_system.py
```

Run with a smaller RAM allocation:

```bash
python run_full_system.py --ram-mb 512
```

Run a faster demo:

```bash
python run_full_system.py --cpu-duration 5 --ram-duration 5 --disk-duration 3 --ram-mb 256
```

Run with CLI overrides:

```bash
python run_full_system.py --ram-mb 256 --disk-off
python run_full_system.py --cpu-duration 10 --ram-duration 10 --disk-duration 3
python run_full_system.py --cpu-off --ram-on --disk-on --ram-mb 512
```

Run the log monitor separately:

```bash
python start_monitor.py
```

## What `run_full_system.py` Does

`run_full_system.py` combines:

- Server stability testing
- Log monitoring

It supports CLI overrides such as:

- `--ram-mb 256`
- `--cpu-duration 10`
- `--ram-duration 10`
- `--disk-duration 3`
- `--disk-path /tmp`
- `--cpu-off`
- `--ram-off`
- `--disk-off`
- `--cpu-on`
- `--ram-on`
- `--disk-on`

Flow:

1. Create a new timestamped log file
2. Start the log monitor for that exact file
3. Run CPU, RAM, and Disk tests
4. Export JSON and CSV reports
5. Show monitor statistics for the current run only

If no servers can be reached over SSH, the command exits with a non-zero status code.

## Example Output

Typical successful sections:

```text
Connected to 5/5 servers
STEP 1: Running pre-checks on all servers
STEP 2: Running CPU Stability Test
STEP 3: Running RAM Stability Test
STEP 4: Running Disk I/O Test
STEP 5: Generating Final Report
```

Typical RAM info output now includes swap:

```text
[INFO] test-server-1 - total=1024MB, available=1014MB, swap_total=1024MB, swap_used=1MB, swap_free=1022MB
```

If `memory_mb` is too high on purpose, RAM test output may look like:

```text
[FAILED] test-server-1 - allocated=5000MB
ERROR - RAM_Test test-server-1: FAILED, allocated=5000MB
```

## Outputs

Each run may create:

- a timestamped log file in `logs/`
- a JSON report in `reports/`
- a CSV report in `reports/`
- alert records in `data/alert_history.db`

Examples:

```text
logs/test_20260515_232703.log
reports/report_20260515_232703.json
reports/report_20260515_232703.csv
data/alert_history.db
```

## Reports

`ResultCollector` summarizes:

- total tests
- passed tests
- failed tests
- pass rate
- per-server statistics
- total duration

JSON report:

- good for automation and inspection

CSV report:

- good for spreadsheet review

## Log Monitor

The log monitor:

- watches a log file in real time
- matches alert patterns using regex
- stores alert history in SQLite
- prints alerts to the console

Alert levels:

- `CRITICAL`
- `ERROR`
- `WARNING`
- `INFO`

Monitor statistics shown at the end of `run_full_system.py` are scoped to the current monitor session, not accumulated from older runs.

## Alert Configuration

Alert pattern configuration lives in `log_monitor/config.py`.

It includes:

- regex patterns for each severity
- SQLite DB path
- cooldown for repeated alerts

## Unit Tests

Unit tests live in `unit_tests/`.

Run all unit tests:

```bash
python -m unittest discover -s unit_tests -p "test_*.py"
```

Run individual test files:

```bash
python -m unittest unit_tests.test_ram_test
python -m unittest unit_tests.test_cpu_test
python -m unittest unit_tests.test_disk_test
```

What these tests cover:

- RAM parser success and fail cases
- RAM info parsing with cgroup-aware limits
- CPU parser for `stress-ng` output
- CPU parser for fallback output
- Disk parser success and error cases

These are unit tests for parser logic only.

They do not:

- open SSH connections
- run Docker commands
- execute `stress-ng` for real

## Troubleshooting

If containers are stopped:

```bash
docker start test-server-1 test-server-2 test-server-3 test-server-4 test-server-5
```

If SSH is still not working, check that the image was created from `Dockerfile.test-server` and that the container command is running `sshd`.

If `stress-ng` is missing:

```bash
docker exec test-server-1 bash -lc "command -v stress-ng"
```

If unit tests cannot be imported:

- make sure you are in the project root directory
- use `unit_tests`, not `tests`

Correct:

```bash
python -m unittest unit_tests.test_cpu_test
```

Incorrect:

```bash
python -m unittest tests.test_cpu_test
```

## Notes

- The project uses threads to run remote commands in parallel.
- Log files are timestamped automatically by `logger.py`.
- RAM info parsing is container-aware and prefers cgroup limits when available.
- The monitor stores alert history in SQLite even though final statistics are shown per run.
- `root/root123` is fine for local Docker labs, but should not be reused in real environments.
