"""Build and check the desktop app and MCP server for the host platform."""

import json
import platform
import queue
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import threading
from importlib.metadata import distributions
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
DIST = PROJECT / "dist"
PRODUCT = "Personal Fitness Connector"
ARCHIVE_PREFIX = "Personal-Fitness-Connector"
LICENSE_PREFIXES = ("license", "copying", "notice", "copyright", "authors")


def copy_notices(destination: Path) -> None:
    shutil.copy2(PROJECT / "LICENSE", destination / "LICENSE")
    notices = destination / "Third-Party Notices"
    notices.mkdir(exist_ok=True)
    for distribution in distributions():
        for entry in distribution.files or ():
            if entry.is_absolute() or ".." in entry.parts:
                continue
            info = next((part for part in entry.parts if part.endswith(".dist-info")), None)
            if info is None:
                continue
            tail = entry.parts[entry.parts.index(info) + 1:]
            if "licenses" in tail or entry.name.lower().startswith(LICENSE_PREFIXES):
                target = notices.joinpath(info, *tail)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(distribution.locate_file(entry), target)

    stdlib = Path(sysconfig.get_path("stdlib"))
    base = Path(sys.base_prefix)
    for source in (stdlib / "LICENSE.txt", base / "LICENSE.txt"):
        if source.is_file():
            shutil.copy2(source, notices / "Python-LICENSE.txt")
            break

    # Python's distributors put the Tk license alongside its demo resources.
    for tcl_dir in (base / "lib", base / "tcl"):
        for source in sorted(tcl_dir.glob("tk*/demos/license.terms")):
            shutil.copy2(source, notices / "Tk-LICENSE.txt")


def freeze(entry_point: str, name: str, workspace: Path, *, gui: bool) -> None:
    backend = "macOS" if sys.platform == "darwin" else "Windows"
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--noupx",
        "--onedir" if gui else "--onefile",
        "--windowed" if gui else "--console",
        "--name", name,
        "--specpath", str(workspace),
        "--workpath", str(workspace / "work"),
        "--distpath", str(workspace / "dist"),
        "--add-data", f"{PROJECT / 'endpoints.json'}:.",
        "--hidden-import", f"keyring.backends.{backend}",
        "--copy-metadata", "keyring",
        "--copy-metadata", "mcp",
    ]
    if sys.platform == "darwin":
        command.extend(["--target-arch", platform.machine()])
        if gui:
            command.extend(["--osx-bundle-identifier", "org.personalfitness.connector"])
    subprocess.run([*command, str(PROJECT / entry_point)], cwd=PROJECT, check=True)


def check_mcp(executable: Path) -> None:
    messages = queue.Queue()
    with subprocess.Popen(
        [str(executable)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        encoding="utf-8", bufsize=1,
    ) as process:
        def read_messages() -> None:
            for line in process.stdout:
                messages.put(line)
            messages.put(None)

        def send(message: dict) -> None:
            process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            process.stdin.flush()

        def receive(request_id: int) -> dict:
            try:
                response_line = messages.get(timeout=30)
            except queue.Empty as error:
                raise RuntimeError("The bundled MCP server did not respond.") from error
            if response_line is None:
                raise RuntimeError("The bundled MCP server exited before responding.")
            response = json.loads(response_line)
            if response.get("id") != request_id or "result" not in response:
                raise RuntimeError("The bundled MCP server returned an unexpected response.")
            return response["result"]

        reader = threading.Thread(target=read_messages, daemon=True)
        reader.start()
        try:
            send({"id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "desktop-build", "version": "1"},
            }})
            receive(1)
            send({"method": "notifications/initialized"})
            send({"id": 2, "method": "tools/list"})
            tool_names = [tool["name"].lower() for tool in receive(2)["tools"]]
            for source in ("garmin", "strava"):
                if not any(source in name for name in tool_names):
                    raise RuntimeError(f"The bundled MCP server has no {source} tools.")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            reader.join(timeout=5)


def archive_macos(workspace: Path, archive: Path) -> None:
    bundle = workspace / "dist" / f"{PRODUCT}.app"
    executables = bundle / "Contents" / "MacOS"
    helper = executables / "fitness-mcp"
    shutil.copy2(workspace / "dist" / helper.name, helper)
    copy_notices(bundle / "Contents" / "Resources")
    subprocess.run(["codesign", "--force", "--sign", "-", str(bundle)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(bundle)], check=True)
    check_mcp(helper)
    subprocess.run([str(executables / PRODUCT), "--smoke-test"], check=True, timeout=45)
    subprocess.run([
        "ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(bundle), str(archive),
    ], check=True)


def archive_windows(workspace: Path, archive: Path) -> None:
    binaries = workspace / "dist"
    folder = binaries / PRODUCT
    helper = folder / "fitness-mcp.exe"
    shutil.copy2(binaries / helper.name, helper)
    copy_notices(folder)
    check_mcp(helper)
    subprocess.run([str(folder / f"{PRODUCT}.exe"), "--smoke-test"], check=True, timeout=45)
    shutil.make_archive(str(archive.with_suffix("")), "zip", binaries, PRODUCT)


def main() -> None:
    if sys.platform not in {"darwin", "win32"}:
        raise SystemExit("Build on macOS or Windows with Python 3.12 and Tk.")
    machine = platform.machine().lower()
    architecture = {"arm64": "arm64", "amd64": "x64", "x86_64": "x64"}.get(machine)
    if not architecture or (sys.platform == "win32" and architecture != "x64"):
        raise SystemExit(f"Unsupported build architecture {machine}.")

    platform_name = "macos" if sys.platform == "darwin" else "windows"
    DIST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fitness-desktop-") as directory:
        workspace = Path(directory)
        filename = f"{ARCHIVE_PREFIX}-{platform_name}-{architecture}.zip"
        archive = workspace / filename
        freeze("mcp_server.py", "fitness-mcp", workspace, gui=False)
        freeze("desktop_ui.py", PRODUCT, workspace, gui=True)
        if platform_name == "macos":
            archive_macos(workspace, archive)
        else:
            archive_windows(workspace, archive)
        output = DIST / filename
        shutil.copy2(archive, output)
    print(output)


if __name__ == "__main__":
    main()
