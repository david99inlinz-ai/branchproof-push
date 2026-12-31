# Branchproof Push

When `my-fix` tracks `origin/review-42`, which branch will receive your next push? Branchproof reads local Git configuration and prints the remote name and full destination ref. In a script, an expected destination turns that preview into an assertion.

## Check a branch

With Python 3.9+ and Git on your path, run the script from a working tree or pass `--repo`. The checker reads local configuration and refs. It does not contact a remote or change tracking settings.

```console
$ python branchproof_push.py --repo ../work --expect origin review-42
origin refs/heads/review-42
```

For an attached branch with a single upstream on the same named remote, the checker supports `push.default=upstream`, its alias `tracking`, `current`, and `simple` (the Git default). It checks the branch destination of a plain push, independent of network availability or whether the server will accept an update.

| Exit | Meaning |
| --- | --- |
| 0 | Destination resolved and any expectation matched. |
| 1 | Destination resolved but differed from the expected remote or short branch name. |
| 2 | Git could not resolve a supported single destination, or the arguments were invalid. |

Custom push refspecs, mirroring, multiple merge targets, separate push remotes, detached HEAD and first publication return exit 2. Explicit command-line push arguments, endpoint permissions, tags and server policies are outside the preview.

## Orca patch

[Orca issue #96113](https://github.com/stablyai/orca/issues/96113) reports a Push action that creates a same-name branch and changes tracking when the tracked review branch has a different name. [qiushi-dev's existing upstream PR #96114](https://github.com/stablyai/orca/pull/96114) proposes a fix. The separate patch in this project addresses the same report and is scoped to [Orca revision `3bc7b5c`](https://github.com/stablyai/orca/commit/3bc7b5cc6d3617039bcfbe88c6dba581359c6f34).

When `push.default` explicitly selects the upstream, the patch allows a differently named review branch on the tracked `origin`. It preserves Orca's existing checks for recorded base branches, default branches and a remote named `upstream`. When a same-name branch also exists, the effective-upstream selection compares the configured push destination with the tracked branch before falling back to that same-name branch.

From a clean checkout of the pinned Orca revision, using the actual path to this project:

```sh
git apply --check /path/to/branchproof-push/patches/orca-upstream-target.patch
git apply /path/to/branchproof-push/patches/orca-upstream-target.patch
```

To remove this patch from the checkout, use `git apply -R --check` followed by `git apply -R` with the same patch path. Check whether your Orca version already includes an upstream fix before applying it.

## Verify locally

```sh
python -B -m unittest discover -s tests -v
```

For the optional Orca integration test, set `ORCA_SOURCE` to the absolute path of your reviewed checkout and rerun the same command with Node.js 24 available. The integration test imports the actual TypeScript push resolver from that checkout. It reproduces the bad resolution on the pinned, unpatched code and passes after applying the patch. All test pushes use disposable local bare repositories and Git's file transport. The integration test covers branch resolution and Git's resulting ref and tracking updates. Desktop UI, sync orchestration and status rendering were not exercised.

| Observed in the two local repositories | Unpatched Orca | Patched Orca |
| --- | --- | --- |
| `origin/review-42` receives the commit | No | Yes |
| A new `origin/my-fix` appears | Yes | No |
| Upstream after push | `origin/my-fix` | `origin/review-42` |

## License

Branchproof Push is available under the [MIT license](LICENSE). The patch contains context from Orca, copyright 2026 Lovecast Inc., distributed under [Orca's MIT license](LICENSE.orca). Branchproof Push is an independent command-line tool and patch package.
