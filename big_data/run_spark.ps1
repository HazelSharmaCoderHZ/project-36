param(
    [ValidateSet("Smoke", "Pipeline", "Ingest", "Day11", "Day12", "Tests")]
    [string]$Task = "Smoke",
    [string]$OutputPath,
    [string]$InputPath,
    [string]$MetadataPath,
    [string]$SocialInputPath,
    [string]$ModelPath,
    [int]$Seed = 36
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$mlPython = Join-Path $repoRoot ".venv-ml\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $mlPython -PathType Leaf)) {
    throw "The existing ML interpreter was not found at $mlPython. Create .venv-ml with Python 3.11 before running Spark."
}
$previousSparkEnvironment = @{
    JAVA_HOME = $env:JAVA_HOME
    Path = $env:Path
    PYSPARK_PYTHON = $env:PYSPARK_PYTHON
    PYSPARK_DRIVER_PYTHON = $env:PYSPARK_DRIVER_PYTHON
    SPARK_LOCAL_DIRS = $env:SPARK_LOCAL_DIRS
}

# Prefer the per-user Temurin 21 path, then another installed Temurin 21 folder.
# All environment changes below affect this PowerShell process only.
$adoptiumRoot = Join-Path $env:LOCALAPPDATA "Programs\EclipseAdoptium"
$jdkCandidates = @()
$jdkCandidates += Join-Path $adoptiumRoot "jdk-21"
if (Test-Path -LiteralPath $adoptiumRoot -PathType Container) {
    $jdkCandidates += Get-ChildItem -LiteralPath $adoptiumRoot -Directory -Filter "jdk-21*" |
        ForEach-Object { $_.FullName }
}
if ($env:JAVA_HOME) { $jdkCandidates += $env:JAVA_HOME }

$javaHome = $null
foreach ($candidate in ($jdkCandidates | Select-Object -Unique)) {
    $candidateJava = Join-Path $candidate "bin\java.exe"
    $candidateJavac = Join-Path $candidate "bin\javac.exe"
    if (-not (Test-Path -LiteralPath $candidateJava -PathType Leaf) -or -not (Test-Path -LiteralPath $candidateJavac -PathType Leaf)) { continue }
    $candidateJavacVersion = (& $candidateJavac -version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -eq 0 -and $candidateJavacVersion -match '^javac 21(?:\.|$)') {
        $javaHome = (Resolve-Path -LiteralPath $candidate).Path
        break
    }
}
if (-not $javaHome) {
    throw "JDK 21 was not found. Install a JDK 21 ZIP under $adoptiumRoot or set JAVA_HOME to an installed JDK 21 for this session."
}

$taskExitCode = 1
try {
    $env:JAVA_HOME = $javaHome
    $env:Path = "$javaHome\bin;$env:Path"
    $env:PYSPARK_PYTHON = (Resolve-Path -LiteralPath $mlPython).Path
    $env:PYSPARK_DRIVER_PYTHON = $env:PYSPARK_PYTHON
    $env:SPARK_LOCAL_DIRS = Join-Path $repoRoot "data\processed\.spark-tmp"

    $javacExe = Join-Path $javaHome "bin\javac.exe"
    $javacVersion = (& $javacExe -version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $javacVersion -notmatch '^javac 21(?:\.|$)') {
        throw "JDK 21 compiler verification failed: $javacVersion"
    }

    $pythonInfo = & $mlPython -c "import json,sys,pyspark; print(json.dumps({'executable':sys.executable,'version':'.'.join(map(str,sys.version_info[:3])),'pyspark':pyspark.__version__}))"
    if ($LASTEXITCODE -ne 0) { throw "Could not import PySpark from the existing ML environment." }
    $runtimeInfo = & $mlPython -c "import dataclasses,json,sys; sys.path.insert(0,sys.argv[1]); from big_data.spark_runtime import configure_spark_runtime; print(json.dumps(dataclasses.asdict(configure_spark_runtime())))" $repoRoot
    if ($LASTEXITCODE -ne 0) { throw "JDK 21 or the PySpark runtime interpreter failed verification." }
    Write-Host "JAVA_HOME=$javaHome"
    Write-Host $javacVersion
    Write-Host "PySpark worker/driver=$pythonInfo"
    Write-Host "Verified Java runtime and Python environment=$runtimeInfo"

    Push-Location $repoRoot
    try {
        switch ($Task) {
            "Smoke" {
                & $mlPython "big_data\spark_smoke_test.py"
            }
            "Pipeline" {
                if ($OutputPath) {
                    & $mlPython -m big_data.synthetic_comment_pipeline --output $OutputPath
                } else {
                    & $mlPython -m big_data.synthetic_comment_pipeline
                }
            }
            "Ingest" {
                if (-not $InputPath -or -not $MetadataPath -or -not $OutputPath) {
                    throw "Ingest requires -InputPath, -MetadataPath, and -OutputPath. It processes local data only and does not download a corpus."
                }
                & $mlPython -m big_data.dataset_ingestion --input $InputPath --metadata $MetadataPath --output $OutputPath
            }
            "Day11" {
                $day11Args = @("--seed", "$Seed")
                if ($InputPath) { $day11Args += @("--input", $InputPath) }
                if ($SocialInputPath) { $day11Args += @("--social-input", $SocialInputPath) }
                if ($OutputPath) { $day11Args += @("--output", $OutputPath) }
                if ($ModelPath) { $day11Args += @("--model-dir", $ModelPath) }
                & $mlPython -m ml.sentiment_baseline @day11Args
            }
            "Day12" {
                & $mlPython -m big_data.sentiment_spark_benchmark
            }
            "Tests" {
                & $mlPython -m unittest discover -s tests_ml -v
            }
        }
        $taskExitCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
} finally {
    foreach ($name in $previousSparkEnvironment.Keys) {
        $value = $previousSparkEnvironment[$name]
        if ($null -eq $value) {
            Remove-Item -Path "Env:$name" -ErrorAction SilentlyContinue
        } else {
            Set-Item -Path "Env:$name" -Value $value
        }
    }
}
exit $taskExitCode
