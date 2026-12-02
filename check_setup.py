import importlib, os, platform, shutil, subprocess, sys

GREEN, RED, YELLOW, RESET = "\033[92m", "\033[91m", "\033[93m", "\033[0m"
if platform.system() == "Windows":
    os.system("")  # enables colours in the Windows terminal

results = []

def check(name, ok, hint="", optional=False):
    tag = f"{GREEN}OK  {RESET}" if ok else (f"{YELLOW}WARN{RESET}" if optional else f"{RED}FAIL{RESET}")
    print(f"[{tag}] {name}" + ("" if ok else f"\n        -> {hint}"))
    if not optional:
        results.append(ok)

print("\n=== AI Governance Project - Setup Check ===\n")
print(f"System: {platform.system()} {platform.release()} | Python {platform.python_version()}\n")

# 1. Python version
v = sys.version_info
check("Python 3.12", (v.major, v.minor) == (3, 12),
      "requirements.txt needs Python 3.12 (e.g. networkx 3.7). Install it and recreate .venv.")

# 2. Disk space (information)
free = shutil.disk_usage(".").free / 1024**3
check(f"Free disk: {free:.1f} GB", free >= 2.0, "Free some disk space.", optional=True)

# 3. Python packages (aligned with requirements.txt)
packages = [
    ("pandas", "pandas"),
    ("duckdb", "DuckDB"),
    ("great_expectations", "Great Expectations"),
    ("dbt", "dbt-core / dbt-duckdb"),
    ("sklearn", "scikit-learn"),
    ("fairlearn", "fairlearn"),
    ("pytest", "pytest"),
    ("dotenv", "python-dotenv"),
]

for mod, label in packages:
    try:
        importlib.import_module(mod)
        check(f"Python package: {label}", True)
    except Exception as e:
        check(f"Python package: {label}", False, f"pip install -r requirements.txt   ({type(e).__name__}: {e})")

# 4. Command-line tools
def cmd_ok(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return out.returncode == 0, (out.stdout or out.stderr).strip().splitlines()[:1]
    except Exception as e:
        return False, [str(e)]

ok, _ = cmd_ok(["dbt", "--version"])
check("dbt CLI (dbt --version)", ok, "Activate your venv, then pip install -r requirements.txt")

ok, _ = cmd_ok(["datacontract", "--version"])
check("datacontract CLI", ok, "pip install -r requirements.txt (installs datacontract-cli[duckdb])")

ok, _ = cmd_ok(["git", "--version"])
check("Git", ok, "Install Git from git-scm.com")

# 5. Pseudonymisation key (decisions.md D8) - checked, never printed
try:
    from dotenv import dotenv_values
    has_key = bool(os.environ.get("SHOPFAST_PSEUDO_KEY") or dotenv_values(".env").get("SHOPFAST_PSEUDO_KEY"))
except Exception:
    has_key = False
check("SHOPFAST_PSEUDO_KEY set (.env)", has_key,
      "Copy .env.example to .env and paste the team key (shared outside Git, D8).")

# 6. Project files & folders
for path, label in [
    ("data/raw", "Folder data/raw"),
    ("data/processed", "Folder data/processed"),
    ("dbt/dbt_project.yml", "dbt project (dbt/dbt_project.yml)"),
]:
    check(label, os.path.exists(path), f"Make sure '{path}' is present in the repository.")

print()
if all(results):
    print(f"{GREEN}==============================\n     READY     \n=============================={RESET}")
else:
    print(f"{RED}==============================\n   NOT READY - fix the FAIL lines above\n=============================={RESET}")