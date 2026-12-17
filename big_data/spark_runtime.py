"""Shared, bounded local Spark configuration for the standalone ML environment."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import json
from dataclasses import dataclass
from pathlib import Path

from pyspark.sql import SparkSession


@dataclass(frozen=True)
class SparkRuntimeInfo:
    java_home: str
    java_version: str
    python_executable: str
    python_version: str
    pyspark_version: str


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _discover_jdk21() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        adoptium_root = Path(local_app_data) / "Programs" / "EclipseAdoptium"
        direct = adoptium_root / "jdk-21"
        if (direct / "bin" / "java.exe").is_file():
            return direct.resolve()
        if adoptium_root.is_dir():
            matches = sorted(adoptium_root.glob("jdk-21*"))
            for candidate in matches:
                if (candidate / "bin" / "java.exe").is_file():
                    return candidate.resolve()

    configured_home = os.environ.get("JAVA_HOME")
    if configured_home:
        candidate = Path(configured_home).expanduser().resolve()
        if (candidate / "bin" / "java.exe").is_file() or (candidate / "bin" / "java").is_file():
            return candidate

    java_on_path = shutil.which("java")
    if java_on_path:
        candidate = Path(java_on_path).resolve().parent.parent
        return candidate
    raise RuntimeError(
        "JDK 21 was not found. Set JAVA_HOME for this PowerShell process to a JDK 21 folder."
    )


def configure_spark_runtime() -> SparkRuntimeInfo:
    """Select JDK 21 and the local ML interpreter, then verify both without global changes."""
    java_home = _discover_jdk21()
    java = java_home / "bin" / ("java.exe" if os.name == "nt" else "java")
    if not java.is_file():
        raise RuntimeError(f"JAVA_HOME does not contain a Java executable: {java_home}")

    env = os.environ.copy()
    env["JAVA_HOME"] = str(java_home)
    java_bin = str(java_home / "bin")
    env["PATH"] = java_bin + os.pathsep + env.get("PATH", "")
    result = subprocess.run([str(java), "-version"], capture_output=True, text=True, env=env)
    java_text = result.stdout + result.stderr
    match = re.search(r'version\s+"?(\d+)(?:\.|\")', java_text)
    if result.returncode != 0 or not match:
        raise RuntimeError(f"Could not verify Java runtime at {java}: {java_text.strip()}")
    java_major = int(match.group(1))
    if java_major != 21:
        raise RuntimeError(
            f"This project targets JDK 21, but JAVA_HOME resolves to Java {java_major}: {java_home}"
        )

    root = _project_root()
    ml_python = root / (".venv-ml/Scripts/python.exe" if os.name == "nt" else ".venv-ml/bin/python")
    python_executable = Path(os.environ.get("PYSPARK_PYTHON", str(ml_python if ml_python.is_file() else sys.executable)))
    python_executable = python_executable.expanduser().resolve()
    if not python_executable.is_file():
        raise RuntimeError(f"PySpark Python worker executable does not exist: {python_executable}")

    # Use the same project interpreter for driver and workers, matching PySpark's
    # Windows launch requirements and avoiding accidental use of system Python.
    os.environ["JAVA_HOME"] = str(java_home)
    os.environ["PATH"] = env["PATH"]
    os.environ["PYSPARK_PYTHON"] = str(python_executable)
    os.environ["PYSPARK_DRIVER_PYTHON"] = str(python_executable)
    local_dir = root / "data" / "processed" / ".spark-tmp"
    local_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("SPARK_LOCAL_DIRS", str(local_dir.resolve()))

    python_probe = subprocess.run(
        [
            str(python_executable),
            "-c",
            "import json,sys,pyspark; print(json.dumps({'executable':sys.executable,'version':'.'.join(map(str,sys.version_info[:3])),'pyspark':pyspark.__version__}))",
        ],
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )
    if python_probe.returncode != 0:
        raise RuntimeError(
            "Could not verify the configured PySpark Python interpreter: "
            + python_probe.stderr.strip()
        )
    python_info = json.loads(python_probe.stdout.strip().splitlines()[-1])
    python_major_minor = tuple(int(part) for part in python_info["version"].split(".")[:2])
    if python_major_minor < (3, 11):
        raise RuntimeError(f"PySpark 4.3.0 requires Python 3.11+, got {python_info['version']}")

    return SparkRuntimeInfo(
        java_home=str(java_home),
        java_version=java_text.strip().splitlines()[0],
        python_executable=python_info["executable"],
        python_version=python_info["version"],
        pyspark_version=python_info["pyspark"],
    )


def create_local_spark(app_name: str, *, local_dir: str | Path | None = None) -> SparkSession:
    """Create a small local[2] Spark session; never touches the Vibly database."""
    runtime = configure_spark_runtime()
    if local_dir is None:
        local_dir = Path(__file__).resolve().parents[1] / "data" / "processed" / ".spark-tmp"
    local_dir = Path(local_dir).resolve()
    local_dir.mkdir(parents=True, exist_ok=True)
    # Spark's local master consumes this process-scoped setting, avoiding a
    # spark.local.dir override warning and keeping scratch data in the ignored
    # workspace data area.
    os.environ["SPARK_LOCAL_DIRS"] = str(local_dir)

    return (
        SparkSession.builder.master("local[2]")
        .appName(app_name)
        .config("spark.driver.memory", "2g")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.default.parallelism", "2")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.sql.warehouse.dir", (local_dir / "warehouse").as_uri())
        .config("spark.pyspark.python", runtime.python_executable)
        .config("spark.pyspark.driver.python", runtime.python_executable)
        .getOrCreate()
    )
