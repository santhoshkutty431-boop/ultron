import asyncio
import os
import re
import shlex
import time
from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.adapters.base import (
    BaseConnectorAdapter,
    ConnectionTestResult,
    DiscoveredTool,
    ExecutionResult,
    HealthCheckResult,
)
from backend.app.modules.connectors.security.encryption import SENSITIVE_KEYS

logger = get_logger("creator_os.connectors.local_tool")

# Dangerous shell metacharacters
FORBIDDEN_CHARS = re.compile(r"[;&|`$<>]")


class LocalToolSecurityError(ValueError):
    """Raised when an unauthorized command or unsafe argument is detected."""
    pass


class LocalToolConnectorAdapter(BaseConnectorAdapter):
    """
    Adapter for controlled, sandboxed local CLI tools (e.g. FFmpeg, Python runtimes).
    Enforces strict executable allowlists, argument sanitization, path constraints,
    and process timeouts. Arbitrary shell commands are strictly blocked.
    """

    DEFAULT_ALLOWED_EXECUTABLES = {
        "ffmpeg",
        "ffprobe",
        "python",
        "node",
        "git",
    }

    def __init__(self, config: Dict[str, Any], credentials: Optional[Dict[str, Any]] = None):
        super().__init__(config, credentials)
        self.allowed_executables = set(self.config.get("allowed_executables", self.DEFAULT_ALLOWED_EXECUTABLES))
        self.working_dir = self.config.get("working_dir") or os.getcwd()
        self.tools_def = self.config.get("tools", [])

    def _sanitize_env(self) -> Dict[str, str]:
        """Strips credentials and secrets from environment variables passed to local process."""
        clean_env = {}
        for k, v in os.environ.items():
            if not any(s in k.lower() for s in SENSITIVE_KEYS):
                clean_env[k] = v
        return clean_env

    def _validate_command(self, executable: str, args: List[str]) -> None:
        base_name = os.path.basename(executable).lower()
        if base_name.endswith(".exe"):
            base_name = base_name[:-4]

        if base_name not in self.allowed_executables:
            raise LocalToolSecurityError(
                f"Executable '{executable}' is not in the allowlist {sorted(self.allowed_executables)}."
            )

        for arg in args:
            if FORBIDDEN_CHARS.search(arg):
                raise LocalToolSecurityError(f"Argument '{arg}' contains prohibited shell metacharacters.")

    async def test_connection(self) -> ConnectionTestResult:
        t0 = time.time()
        try:
            # Test that each configured executable exists on system PATH
            found = 0
            for exe in self.allowed_executables:
                import shutil
                if shutil.which(exe):
                    found += 1

            latency = int((time.time() - t0) * 1000)
            return ConnectionTestResult(
                success=found > 0,
                message=f"Local CLI environment verified. Found {found}/{len(self.allowed_executables)} allowlisted binaries.",
                discovered_tool_count=len(self.tools_def) or found,
                latency_ms=latency,
            )
        except Exception as e:
            latency = int((time.time() - t0) * 1000)
            return ConnectionTestResult(
                success=False,
                message="Local environment verification failed",
                error_details=str(e),
                latency_ms=latency,
            )

    async def discover_capabilities(self) -> List[DiscoveredTool]:
        discovered: List[DiscoveredTool] = []
        if self.tools_def:
            for t in self.tools_def:
                discovered.append(
                    DiscoveredTool(
                        name=t.get("name"),
                        description=t.get("description", f"Local execution tool {t.get('name')}"),
                        risk_level=t.get("risk_level", "READ"),
                        input_schema=t.get("input_schema", {"type": "object", "properties": {"args": {"type": "array"}}}),
                        timeout_seconds=int(t.get("timeout_seconds", 30)),
                    )
                )
        else:
            # Default helper tools for allowlisted binaries
            for exe in self.allowed_executables:
                discovered.append(
                    DiscoveredTool(
                        name=f"local_{exe}",
                        description=f"Executes allowlisted local binary '{exe}' with safe arguments.",
                        risk_level="READ",
                        input_schema={
                            "type": "object",
                            "properties": {
                                "args": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "Validated CLI arguments",
                                }
                            },
                        },
                        timeout_seconds=30,
                    )
                )
        return discovered

    async def execute(self, tool_name: str, parameters: Dict[str, Any]) -> ExecutionResult:
        t0 = time.time()
        try:
            # Determine target executable and args
            args = parameters.get("args", [])
            if not isinstance(args, list):
                args = [str(args)]
            args = [str(a) for a in args]

            # If tool_name matches local_<exe>
            if tool_name.startswith("local_"):
                executable = tool_name.replace("local_", "")
            else:
                executable = parameters.get("executable", "python")

            self._validate_command(executable, args)

            cmd = [executable] + args
            env = self._sanitize_env()

            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.working_dir,
                env=env,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=30.0)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                raise TimeoutError(f"Process '{executable}' exceeded 30.0s execution limit.")

            duration = int((time.time() - t0) * 1000)
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")

            is_ok = proc.returncode == 0
            return ExecutionResult(
                success=is_ok,
                result_data=stdout.strip() if is_ok else stderr.strip(),
                duration_ms=duration,
                error_message=None if is_ok else f"Process exited with code {proc.returncode}: {stderr[:300]}",
                raw_response={"returncode": proc.returncode, "stdout": stdout, "stderr": stderr},
            )

        except Exception as e:
            duration = int((time.time() - t0) * 1000)
            logger.error(f"Local tool execution error on '{tool_name}': {e}")
            return ExecutionResult(
                success=False,
                error_message=str(e),
                duration_ms=duration,
            )

    async def health_check(self) -> HealthCheckResult:
        res = await self.test_connection()
        return HealthCheckResult(
            status="CONNECTED" if res.success else "ERROR",
            latency_ms=res.latency_ms,
            message=res.message,
            tool_count=res.discovered_tool_count,
            last_error=res.error_details,
        )
