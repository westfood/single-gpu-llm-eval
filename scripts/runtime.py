"""Share the mise runtime pins with GPU hosts that only have system Python."""
import argparse
import platform
import subprocess
import sys
import tomllib
from pathlib import Path

CONFIG = tomllib.loads((Path(__file__).resolve().parents[1] / "mise.toml").read_text())
TOOLS = CONFIG["tools"]
SERVING = CONFIG["vars"]["serving_python"]


def require_version(tool, actual, expected):
    if actual != expected:
        raise SystemExit(f"{tool}: expected {expected}, found {actual}. Check mise.toml and the selected environment.")


def check_uv(uv):
    version = subprocess.check_output([uv, "--version"], text=True).split()[1]
    require_version(uv, version, TOOLS["uv"])


def check_python(python, expected):
    version = subprocess.check_output(
        [python, "-I", "-c", "import platform; print(platform.python_version())"], text=True
    ).strip()
    require_version(python, version, expected)


def sync(uv, directory, lock):
    """Reuse a compatible environment without silently replacing another Python."""
    check_uv(uv)
    python = directory / "bin/python"
    if not python.is_file():
        subprocess.run([uv, "venv", "--managed-python", "--python", SERVING, directory], check=True)
    check_python(python, SERVING)
    subprocess.run([uv, "pip", "sync", "--python", python, lock], check=True)


def check_suite(root):
    check_uv(root / "runtime/uv-x86_64-unknown-linux-gnu/uv")
    check_python(root / "runtime/serving/bin/python", SERVING)
    check_python(root / "private/bundle/.venv/bin/python", TOOLS["python"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("check")
    commands.add_parser("pins")
    commands.add_parser("suite").add_argument("root", type=Path)
    commands.add_parser("gateway").add_argument("root", type=Path)
    install = commands.add_parser("sync")
    install.add_argument("uv")
    install.add_argument("directory", type=Path)
    install.add_argument("lock", type=Path)
    args = parser.parse_args()
    if args.action == "pins":
        print(TOOLS["uv"], CONFIG["vars"]["uv_linux_x86_64_sha256"], TOOLS["python"])
    elif args.action == "sync":
        sync(args.uv, args.directory, args.lock)
    elif args.action == "suite":
        check_suite(args.root)
    elif args.action == "gateway":
        check_python(args.root / "gateway/venv/bin/python", SERVING)
    else:
        require_version("Python", platform.python_version(), TOOLS["python"])
        check_uv("uv")
        print(f"Python {TOOLS['python']}, uv {TOOLS['uv']}. Serving and gateway target Python {SERVING}.",
              file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
