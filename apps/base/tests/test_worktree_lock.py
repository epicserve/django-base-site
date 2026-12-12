"""
scripts/worktree setup, run in several worktrees at once, gives each its own ports.

Setups take turns choosing ports under a lock. The lock's weak spot is a waiter that is slow between reading who holds
it and acting on what it read, which on a loaded CI runner is a normal event: by then the holder may have finished and
the lock may belong to another setup, so deleting "the stale lock" would let two setups choose the same ports. These
tests run the real script in throwaway worktrees of a throwaway repository and slow down only the commands that read
the lock (a `cat` or `readlink` of the lock's path), so that window is wide enough to hit every time.

The slow-read test also makes `mkdir` succeed when the directory is already there. uutils' mkdir, on Ubuntu 26.04
runners, can do that to two callers racing for the same path, so nothing in the lock may count on mkdir to let only one
through.
"""

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from django.conf import settings

import pytest

GIT = shutil.which("git")
REQUIRES_GIT = pytest.mark.skipif(GIT is None, reason="scripts/worktree needs git")

# How long each read of the lock takes, and how many setups run at once. Against the lock this replaced, 6 setups with
# a 0.2s read failed in all but 1 of 20 trials.
SLOW_READ_SECONDS = 0.2
SETUPS = 6
ROUNDS = 3


def _env(home: Path, path_prefix: Path | None = None) -> dict[str, str]:
    # Without GIT_* a test run from a git hook (pre-commit) would work on that hook's repository, and without a
    # throwaway HOME and global config the commit would be signed with the developer's key.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(HOME=str(home), GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    if path_prefix is not None:
        env["PATH"] = f"{path_prefix}{os.pathsep}{env['PATH']}"
    return env


def _git(cwd: Path, *args: str, env: dict[str, str]) -> None:
    subprocess.run(  # noqa: S603 (git, with arguments this file chose)
        [str(GIT), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=cwd,
        env=env,
        check=True,
        capture_output=True,
    )


def _make_shim(bin_dir: Path, name: str, body: str) -> None:
    shim = bin_dir / name
    shim.write_text(f"#!/bin/sh\n{body}\n")
    shim.chmod(0o755)


def _host_ports(worktree: Path) -> list[str]:
    env_file = worktree / ".env"
    if not env_file.exists():
        return []
    return [line.split("=", 1)[1] for line in env_file.read_text().splitlines() if line.startswith("HOST_PORT_")]


@REQUIRES_GIT
class TestWorktreeSetupLock:
    @pytest.fixture(autouse=True)
    def _repo(self, tmp_path):
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.env = _env(self.home)
        self.repo = tmp_path / "repo"
        (self.repo / "scripts").mkdir(parents=True)
        shutil.copy(settings.BASE_DIR / "scripts" / "worktree", self.repo / "scripts" / "worktree")
        shutil.copy(settings.BASE_DIR / "compose.yml", self.repo / "compose.yml")
        (self.repo / ".env").write_text("SECRET_KEY=test\n")
        (self.repo / ".gitignore").write_text(".env\n")
        _git(self.repo, "init", "-q", "-b", "main", env=self.env)
        _git(self.repo, "add", "-A", env=self.env)
        _git(self.repo, "commit", "-q", "-m", "Initial commit", env=self.env)

        # A docker that always fails, as in the Template workflow: setup skips the volume copy and only chooses ports.
        self.bin_dir = tmp_path / "bin"
        self.bin_dir.mkdir()
        _make_shim(self.bin_dir, "docker", "exit 1")
        self.tmp_path = tmp_path

    def _add_worktrees(self, count: int, prefix: str) -> list[Path]:
        paths = [self.tmp_path / f"{prefix}-{i}" for i in range(count)]
        for path in paths:
            _git(self.repo, "worktree", "add", "-q", str(path), "-b", path.name, env=self.env)
        return paths

    def _start_setup(self, worktree: Path, env: dict[str, str]) -> subprocess.Popen:
        return subprocess.Popen(  # noqa: S603 (the script this repository ships, in a throwaway worktree)
            [str(worktree / "scripts" / "worktree"), "setup"],
            cwd=worktree,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

    def test_setups_at_once_get_different_ports_even_when_reading_the_lock_is_slow(self):
        env = _env(self.home, self.bin_dir)
        # Wait after printing what the lock says (who holds it), before the caller acts on it.
        for command in ("cat", "readlink"):
            real = shutil.which(command)
            body = "\n".join(
                [
                    f'{real} "$@"',
                    "status=$?",
                    f'case "$*" in *worktree-setup.lock*) sleep {SLOW_READ_SECONDS};; esac',
                    "exit $status",
                ]
            )
            _make_shim(self.bin_dir, command, body)
        # As uutils' mkdir can when two calls race: succeed although the directory exists.
        _make_shim(self.bin_dir, "mkdir", f'exec {shutil.which("mkdir")} -p "$@"')

        for round_number in range(ROUNDS):
            worktrees = self._add_worktrees(SETUPS, f"round{round_number}")
            processes = [self._start_setup(worktree, env) for worktree in worktrees]
            outputs = [process.communicate(timeout=120)[0] for process in processes]

            for worktree, process, output in zip(worktrees, processes, outputs, strict=True):
                assert process.returncode == 0, f"{worktree.name}: {output}"
                assert _host_ports(worktree), f"{worktree.name} wrote no ports: {output}"
            ports = [port for worktree in worktrees for port in _host_ports(worktree)]
            assert sorted(ports) == sorted(set(ports)), f"round {round_number}: worktrees share ports {sorted(ports)}"

            for worktree in worktrees:
                _git(self.repo, "worktree", "remove", "--force", str(worktree), env=self.env)

    def test_a_lock_left_by_a_dead_setup_is_cleared_and_a_live_one_is_waited_for(self):
        env = _env(self.home, self.bin_dir)
        (worktree,) = self._add_worktrees(1, "waiter")
        lock = self.repo / ".git" / "worktree-setup.lock"

        # The holder is a live process, so the setup has to wait for it.
        holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            lock.symlink_to(f"{holder.pid}.12345")
            process = self._start_setup(worktree, env)
            time.sleep(1)
            assert process.poll() is None, "setup didn't wait for the setup that holds the lock"
            assert not (worktree / ".env").exists()

            # Once the holder dies, its lock is stale: the setup clears it, says so, and goes on.
            holder.send_signal(signal.SIGKILL)
            holder.wait()
            output = process.communicate(timeout=30)[0]
        finally:
            holder.kill()
            holder.wait()

        assert process.returncode == 0, output
        assert "Cleared a lock left by a setup that didn't finish" in output
        assert _host_ports(worktree)
        assert not lock.is_symlink(), "setup left its lock behind"
        assert list(lock.parent.glob("worktree-setup.lock*")) == []
