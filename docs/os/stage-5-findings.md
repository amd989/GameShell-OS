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
- **Cloudflare keeps a "not found" for a long time.** Our release check asked for every package just before it was
  published, so the site went on saying "not found" for files that were there, and the publisher's own last check
  failed. It lasts longer than the four hours the site's headers name: more than five hours were seen, and it ended only
  when the owner cleared the 24 addresses in Cloudflare. A HEAD request looks right all the while; only a real download
  shows it. The check now reads the suites' indexes, which Cloudflare does not keep.
- Cloudflare answers Python's default name (`Python-urllib`) with 403, so the check gives a name of its own.

## Build 5, the first update

There is no build 4: its run was stopped before the release job.

- The kernel and the emulators were reused: 29 minutes from push to release instead of 35 (tests 6.2, the last job 22.5).
- After Cloudflare was cleared, all 27 packages of `gameshell-testing` were downloaded from the public address, and each
  is byte for byte the release's.
- The owner's GameShell went from build 3 to build 5 through Settings > Update: three packages (`gs-base` 0.3.9,
  `gs-launcher` 0.3.22, `gs-release` 5), 101 seconds, nothing left half installed, no failed service. The menu started
  itself again; a restart of the GameShell is asked for only after a new kernel.
- The first start on build 5: 23.5 seconds, the menu's program begins 3 seconds in, the games part is there, no failed
  service. The five TinyCloud folders open from Windows, and the owner's short round (names in Settings, Update, a ROM
  through `Add games here`, three games with sound, a theme, music) passed.

## Build 5 made public

The owner unticked pre-release on 22 December 2026 at 21:19 UTC. `promote.yml` took 16 seconds: it wrote the notes of
everything so far and told packages.alejandro.md, whose run passed whole, its check of Cloudflare too. `gameshell` was
signed at 21:21 and holds the release's 27 packages and the site's keyring; all 28 were downloaded and match.
`/releases/latest` is `b5`.

The owner's GameShell, without `testing.txt` and restarted, reads the suite `gameshell` without a warning and has
nothing to install.
