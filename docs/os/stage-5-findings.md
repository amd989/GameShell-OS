# Stage 5, the first release: what was found and measured

GitHub's machines (`ubuntu-latest`), 22 December 2026. Choices made on the way are in the
[decisions](stage-5-decisions.md).

## The first build on GitHub

It took three tries. Each stopped before anything was published.

| Run | What happened | What was done |
| --- | --- | --- |
| 1 | 27 tests failed. Our programs did not start: committed from Windows, none was marked executable in git, and Windows and Docker on it show every file as executable. The boot script's tests found no U-Boot to run in: here it was left from stage 1 | Marked in git, and `check-modes.sh` refuses it from now on. U-Boot is built before the tests |
| 2 | 23 of the emulators' tests failed: they need built emulators, and ran before the build | They run in the last job, with all the others, before publishing |
| 3 | Everything passed; the pre-release `b3` | |

The packages were right all along: their builds set the permissions themselves. Before run 2 the last job was rehearsed
here on a Linux disk with empty build folders; it was the first time no test skipped (1218 and 191 passed).

| Job | Minutes |
| --- | --- |
| Tests | 5.7 |
| Kernel | 10 |
| The 20 emulators and programs, side by side | 3.9 to 9.7 each |
| Packages, sources, image, all tests again (1220 and 191), release | 18.2 |

About 35 minutes from push to release with nothing to reuse. The release has 56 files; the image is 594 MB.

## packages.alejandro.md

- The 27 packages of `b3` are in `gameshell-testing`, each byte for byte the release's; `gameshell` has none of them,
  and the other suites are as before.
- An armhf Debian 13 with `gs-release` and the source `gs-setup` writes reads both suites without a warning, and with
  `testing.txt` sees `gs-base`, `gs-kernel` and `gs-release` 3.
- **Cloudflare keeps a "not found" for four hours.** Our release check asked for every package just before it was
  published, so for four hours the site said "not found" for files that were there, and the publisher's own last check
  failed. The check now reads the suites' indexes, which Cloudflare does not keep.
- Cloudflare answers Python's default name (`Python-urllib`) with 403, so the check gives a name of its own.
