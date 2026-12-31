import argparse
from pathlib import Path
import subprocess
import sys


class Unresolved(Exception):
    pass


def read_git(repo, *args, absent_ok=False):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    if absent_ok and result.returncode == 1:
        return None
    if result.returncode:
        raise Unresolved(f"Git could not read {args[0]} (exit {result.returncode}).")
    return result.stdout.decode("utf-8", errors="surrogateescape")


def values(repo, key):
    data = read_git(repo, "config", "--null", "--get-all", key, absent_ok=True)
    return [] if data is None else data.removesuffix("\0").split("\0")


def last(repo, key, default=None):
    entries = values(repo, key)
    return entries[-1] if entries else default


def destination(repo):
    head = read_git(repo, "symbolic-ref", "--quiet", "HEAD", absent_ok=True)
    if not head or not head.startswith("refs/heads/"):
        raise Unresolved("Check out a local branch first.")
    head = head.rstrip("\r\n")
    if read_git(repo, "show-ref", "--verify", "--quiet", head, absent_ok=True) is None:
        raise Unresolved("The current branch has no commits.")
    branch = head.removeprefix("refs/heads/")
    branch_key = f"branch.{branch}"
    tracking_remote = last(repo, f"{branch_key}.remote")
    merges = values(repo, f"{branch_key}.merge")
    if not tracking_remote or tracking_remote == "." or len(merges) != 1:
        raise Unresolved("A single upstream branch on a named remote is required.")
    merge = merges[0]
    if not merge.startswith("refs/heads/"):
        raise Unresolved("The upstream must be a branch under refs/heads/.")
    read_git(repo, "check-ref-format", merge)
    remote = last(repo, f"{branch_key}.pushRemote", last(repo, "remote.pushDefault", tracking_remote))
    if remote != tracking_remote:
        raise Unresolved("Separate fetch and push remotes require explicit review.")
    if remote not in read_git(repo, "remote").splitlines():
        raise Unresolved("The tracked remote is not a configured remote name.")
    if values(repo, f"remote.{remote}.push"):
        raise Unresolved("A custom push refspec requires explicit review.")
    mirror = read_git(repo, "config", "--bool", "--get", f"remote.{remote}.mirror", absent_ok=True)
    if mirror and mirror.strip() == "true":
        raise Unresolved("A mirror can update multiple refs.")
    mode = last(repo, "push.default", "simple")
    if mode in ("upstream", "tracking"):
        return remote, merge
    if mode == "current" or (mode == "simple" and merge == head):
        return remote, head
    if mode == "simple":
        raise Unresolved("In simple mode Git refuses differently named local and upstream branches.")
    raise Unresolved(f"push.default={mode!r} does not select a supported single branch.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Print or compare the branch destination of a plain Git push, offline.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Git working tree (default: current directory)")
    parser.add_argument("--expect", nargs=2, metavar=("REMOTE", "BRANCH"),
                        help="compare the destination with this remote name and short branch name")
    args = parser.parse_args(argv)
    try:
        remote, ref = destination(args.repo)
    except (OSError, Unresolved) as error:
        print(f"Unresolved: {error}", file=sys.stderr)
        return 2
    print(f"{remote} {ref}")
    if args.expect and (remote, ref) != (args.expect[0], "refs/heads/" + args.expect[1]):
        print(f"Mismatch: expected {args.expect[0]} refs/heads/{args.expect[1]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
