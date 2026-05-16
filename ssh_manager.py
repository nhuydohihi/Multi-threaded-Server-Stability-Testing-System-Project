import logging
import queue
import threading
import time
from typing import Dict, List, Optional

import paramiko

logging.getLogger("paramiko").addHandler(logging.NullHandler())
logging.getLogger("paramiko.transport").setLevel(logging.CRITICAL)


DEFAULT_TEST_SERVERS = [
    {
        "name": f"test-server-{i}",
        "hostname": "localhost",
        "port": 220 + i,
        "username": "root",
        "password": "root123",
    }
    for i in range(1, 6)
]


class SSHConnection:
    """Manage one SSH connection."""

    def __init__(
        self,
        hostname: str,
        username: str,
        password: Optional[str] = None,
        key_path: Optional[str] = None,
        port: int = 22,
        name: Optional[str] = None,
    ):
        self.name = name or f"{hostname}:{port}"
        self.hostname = hostname
        self.port = port
        self.username = username
        self.password = password
        self.key_path = key_path
        self.client: Optional[paramiko.SSHClient] = None
        self.is_connected = False

    @property
    def label(self) -> str:
        return f"{self.name} ({self.hostname}:{self.port})"

    def connect(self, timeout: int = 10) -> bool:
        """Open the SSH connection."""
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            connect_kwargs = {
                "hostname": self.hostname,
                "port": self.port,
                "username": self.username,
                "timeout": timeout,
                "banner_timeout": timeout,
                "auth_timeout": timeout,
            }

            if self.key_path:
                connect_kwargs["pkey"] = paramiko.RSAKey.from_private_key_file(self.key_path)
            else:
                connect_kwargs["password"] = self.password
                connect_kwargs["look_for_keys"] = False
                connect_kwargs["allow_agent"] = False

            self.client.connect(**connect_kwargs)
            self.is_connected = True
            print(f"[OK] Connected to {self.label}")
            return True
        except Exception as exc:
            self.is_connected = False
            print(f"[FAIL] Failed to connect to {self.label}: {exc}")
            return False

    def execute_command(self, command: str, timeout: int = 30) -> Dict:
        """Run a command on the remote server."""
        if not self.is_connected or not self.client:
            return {
                "success": False,
                "exit_code": None,
                "stdout": "",
                "stderr": "Not connected",
            }

        try:
            _, stdout, stderr = self.client.exec_command(command, timeout=timeout)
            exit_code = stdout.channel.recv_exit_status()
            stdout_output = stdout.read().decode("utf-8", errors="replace")
            stderr_output = stderr.read().decode("utf-8", errors="replace")

            return {
                "success": exit_code == 0,
                "exit_code": exit_code,
                "stdout": stdout_output,
                "stderr": stderr_output,
            }
        except Exception as exc:
            return {
                "success": False,
                "exit_code": None,
                "stdout": "",
                "stderr": str(exc),
            }

    def disconnect(self):
        """Close the SSH connection."""
        if self.client:
            self.client.close()
        self.is_connected = False


class MultiThreadSSHManager:
    """Run commands on multiple SSH servers at the same time."""

    def __init__(self, servers: List[Dict]):
        self.servers = servers
        self.connections: List[SSHConnection] = []

    def connect_all(self) -> List[SSHConnection]:
        """Connect to every configured server."""
        self.connections = []

        for server in self.servers:
            ssh = SSHConnection(
                name=server.get("name"),
                hostname=server["hostname"],
                port=server.get("port", 22),
                username=server["username"],
                password=server.get("password"),
                key_path=server.get("key_path"),
            )
            if ssh.connect():
                self.connections.append(ssh)

        print(f"Connected to {len(self.connections)}/{len(self.servers)} servers")
        return self.connections

    def run_test_on_all(
        self,
        test_name: str,
        test_command: str,
        timeout: int = 60,
        run_id: Optional[str] = None,
    ) -> List[Dict]:
        """Run one command on all connected servers using threads."""
        results_queue = queue.Queue()

        def run_on_server(ssh_conn: SSHConnection):
            start_time = time.time()
            result = ssh_conn.execute_command(test_command, timeout)
            end_time = time.time()

            results_queue.put(
                {
                    "server": ssh_conn.name,
                    "hostname": ssh_conn.hostname,
                    "port": ssh_conn.port,
                    "test_name": test_name,
                    "success": result["success"],
                    "exit_code": result["exit_code"],
                    "stdout": result["stdout"],
                    "stderr": result["stderr"],
                    "execution_time": end_time - start_time,
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "run_id": run_id,
                }
            )

        threads = []
        for ssh_conn in self.connections:
            thread = threading.Thread(
                target=run_on_server,
                args=(ssh_conn,),
                name=f"Thread-{ssh_conn.name}-{test_name}",
            )
            threads.append(thread)
            thread.start()
            print(f"[RUN] Started test '{test_name}' on {ssh_conn.label}")

        for thread in threads:
            thread.join()

        results = []
        while not results_queue.empty():
            results.append(results_queue.get())

        return sorted(results, key=lambda item: item["port"])

    def disconnect_all(self):
        """Close every active SSH connection."""
        for conn in self.connections:
            conn.disconnect()
        print("Disconnected from all servers")


if __name__ == "__main__":
    manager = MultiThreadSSHManager(DEFAULT_TEST_SERVERS)
    manager.connect_all()

    results = manager.run_test_on_all(
        test_name="ssh-smoke-test",
        test_command="hostname && whoami && cat /etc/os-release | head -n 1",
        timeout=15,
    )

    for result in results:
        status = "OK" if result["success"] else "FAIL"
        print(f"\n[{status}] {result['server']} localhost:{result['port']}")
        print(result["stdout"].strip())
        if result["stderr"].strip():
            print(result["stderr"].strip())

    manager.disconnect_all()
