"""Verify that a real local Spark job executes and returns the expected result."""

from __future__ import annotations

import json
import os
import re


def _worker_runtime(_value: int) -> tuple[str, str, str]:
    import pyspark
    import sys

    version = ".".join(str(part) for part in sys.version_info[:3])
    return sys.executable, version, pyspark.__version__


def main() -> int:
    # Delay importing PySpark so this executable's *_test.py filename does not
    # break collection in the separate application/backend environment.
    try:
        from big_data.spark_runtime import configure_spark_runtime, create_local_spark
    except ModuleNotFoundError:  # direct file execution sets sys.path to big_data/
        from spark_runtime import configure_spark_runtime, create_local_spark

    runtime = configure_spark_runtime()
    spark = create_local_spark("Vibly-Day9-Spark-Smoke")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        actual_jvm_version = spark.sparkContext._jvm.java.lang.System.getProperty("java.version")
        if not re.match(r"21(?:\.|$)", actual_jvm_version):
            raise AssertionError(f"Spark JVM is Java {actual_jvm_version}; expected Java 21")

        worker_executable, worker_version, worker_pyspark = (
            spark.sparkContext.parallelize([0], 1).map(_worker_runtime).first()
        )
        if os.path.normcase(os.path.realpath(worker_executable)) != os.path.normcase(
            os.path.realpath(runtime.python_executable)
        ):
            raise AssertionError(
                f"Spark worker used {worker_executable}; expected {runtime.python_executable}"
            )
        if worker_pyspark != runtime.pyspark_version:
            raise AssertionError(
                f"Spark worker PySpark {worker_pyspark}; expected {runtime.pyspark_version}"
            )

        rows = [
            ("c001", "positive", True, 3),
            ("c002", "negative", True, 1),
            ("c003", "positive", False, 2),
            ("c004", "neutral", True, 2),
            ("c005", "positive", True, 1),
        ]
        frame = spark.createDataFrame(rows, ["comment_id", "label", "usable", "tokens"])
        frame.printSchema()
        result_rows = (
            frame.where("usable = true AND tokens >= 2")
            .groupBy("label")
            .count()
            .orderBy("label")
            .collect()
        )
        result = {row["label"]: row["count"] for row in result_rows}
        expected = {"neutral": 1, "positive": 1}
        if result != expected:
            raise AssertionError(f"Spark result mismatch: expected {expected}, got {result}")
        print(
            "Verified Spark runtime:",
            json.dumps(
                {
                    "java_home": runtime.java_home,
                    "java_version": runtime.java_version,
                    "actual_jvm_version": actual_jvm_version,
                    "worker_python": worker_executable,
                    "worker_python_version": worker_version,
                    "worker_pyspark_version": worker_pyspark,
                },
                sort_keys=True,
            ),
        )
        print("Spark smoke result:", json.dumps(result, sort_keys=True))
        print("Spark smoke test passed; local Spark job executed and result matched.")
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
