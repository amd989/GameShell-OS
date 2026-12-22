# Stage 5: the first release, Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** GitHub builds GameShell OS and publishes it, packages.alejandro.md serves it in a testing and a stable suite, a
freshly written card updates from there, and the owner promotes the first stable build after the full 0.5 checklist.

**Architecture:** Two repositories. GameShell-OS gets a release package (`gs-release`: build number and the owner's
public key), a card-side switch between the two suites in `gs-setup`, small release scripts under `os/release/`, and two
GitHub workflows (build on push, publish on promote). `amd989/packages` gets two suites, a project entry and a publisher
that sends a pre-release to the project's testing suite. Parts already built (kernel, each emulator) are reused from the
previous release when their inputs did not change.

**Tech Stack:** bash, Python 3 (pytest in the tools container), Debian packaging, GitHub Actions, reprepro, `gh`.

**Spec:** `docs/superpowers/specs/2026-12-21-stage-5-first-release-design.md` (approved 2026-12-21). Project design:
`docs/superpowers/specs/2026-12-12-gameshell-os-design.md`.

## Global Constraints

- Suites: `gameshell-testing` (every build) and `gameshell` (promoted builds), at `https://packages.alejandro.md/deb`.
- Signing key fingerprint: `7802971A833983DD60CD4C1F68A66E3B0EA6F825` (the owner's existing key; public half from
  `https://packages.alejandro.md/gpg.key`).
- Promote is unticking GitHub's pre-release tick. Nothing reaches `gameshell` any other way.
- `testing.txt` on the card's first part (`/boot`) switches a GameShell to `gameshell-testing`; read at start.
- Cards do not install `alejandro-md-keyring`.
- Each release carries every package of the set with its kernel, the image and checksum, the sources of kernel, U-Boot,
  emulators and `gs-app-*`, the list of Debian packages pointing to snapshot.debian.org, the license texts, and notes.
- Pre-releases are never deleted; a push changing only documents makes no release; a pre-release's notes start by
  saying it is an untried testing build.
- `amd989/packages` is changed only on a branch for the owner to merge; other projects' behavior stays as it is.
- Order: Tasks 1 to 7 on the PC; then the owner makes GameShell-OS public and says to push (Task 8); then GitHub builds.
- No push, no secret, no change on GitHub without the owner's word at that step. The owner's email stays in the history.
- Never commit the owner's games, 0.5 binaries, `BCM4343A0.hcd`, keys, or `.superpowers/`.
- No em dashes anywhere. Conventional commits.

## Review Focus

1. A development GameShell that has `os/deploy.sh`'s local source must not also get the online source (two sources with
   the same versions and different files): Task 3 `test_a_local_source_from_deploy_keeps_the_online_one_away`.
2. The first GitHub build has no earlier release to reuse from: everything is built, nothing fails on the missing
   manifest: Task 4 `test_without_an_earlier_release_everything_is_built`.
3. Another project's pre-release keeps going to that project's suites as today: Task 6
   `another project's pre-release keeps its suites` in `tools/test-resolve-targets.sh`.
4. A promoted build older than the newest pre-release must not pull `gameshell-testing` back: the weekly reconcile
   publishes the newest pre-release to testing only when it is newer than the latest full release, and the full
   release goes to stable: Task 6 `reconcile keeps the newer pre-release in testing`.
5. `testing.txt` empty, or written by Windows with a different case (vfat): it still counts: Task 3
   `test_testing_txt_counts_however_it_was_written`.

---

## Part A: on the PC

### Task 1: Ready to be public

**Files:**
- Create: `os/release/check-public.sh`, `docs/os/stage-5-decisions.md`
- Modify: documents under `docs/os/` and `README.md` that name the owner's own commercial games
- Test: `os/tests/test_release.py`

**Interfaces:**
- Produces: `check-public.sh` reads a file list on stdin (as `git ls-files` prints it), prints each refused path with
  its reason, exits 1 if any. Refuses: `.superpowers/`; ROM and disc endings
  (`.gba .gb .gbc .nes .sfc .smc .md .gen .smd .32x .gg .col .lnx .n64 .z64 .v64 .pbp .iso .cue .chd .bin .rom .p8 .p8.png .tic`
  outside `os/tests/` and `os/emulators/`); `*.hcd`; private keys (`*.pem`, `id_rsa*`, `id_ed25519*` not ending in
  `.pub`, `*secret*`); `os/out/`.

- [ ] **Step 1: Write the failing tests** in `os/tests/test_release.py` (run the script with `subprocess`, `SRC / "release/check-public.sh"`):
  - `test_a_clean_list_passes`: `["README.md", "os/build.sh", "os/tests/data/cart.p8.png"]` exits 0.
  - `test_private_things_are_refused`: each of `[".superpowers/sdd/x.md", "games/Zelda.gba", "os/base/BCM4343A0.hcd", "keys/id_ed25519", "os/out/a.deb"]` alone exits 1 and its path is in stdout; `keys/id_ed25519.pub` alone exits 0.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_release.py`. Expected: FAIL, the script does not exist.
- [ ] **Step 3:** Write `check-public.sh` (POSIX sh, `case` on each line).
- [ ] **Step 4:** Same command. Expected: PASS. Then run it for real: `git ls-files | sh os/release/check-public.sh`. Expected: exit 0; anything refused is removed from the index (`git rm --cached`), never deleted from disk, and named in the decisions document.
- [ ] **Step 5: The owner's games out of the current documents.** `grep -rniE "zelda|mario|pokemon|sonic|metroid|castlevania|final fantasy|street fighter|tekken|crash|spyro|doom" README.md docs/os os/README.md` and read the stage findings' timing tables: replace each commercial title the owner owns with what it stands for ("a GBA game", "a PlayStation game"). Homebrew and free games stay named (Cave Story, Tyrian, Planet-Busters, the Warehouse games, du-pk, Cat at home). Old commits keep them (owner, 2026-12-21).
- [ ] **Step 6: The device tree license line.** Both `os/kernel/dts/*.dts` say `(GPL-2.0+ OR MIT)`. Find which parts came from ClockworkPi (header comments and `git log` of the files) and the license of that origin; mainline sunxi device trees are `(GPL-2.0+ OR MIT)`. Write the finding as decision 1 of `docs/os/stage-5-decisions.md` (format of `stage-4b-warehouse-decisions.md`). If an origin is GPL-2.0 only, change the line to `GPL-2.0+` and say so.
- [ ] **Step 7: Commit** `fix(release): nothing private in the tracked files` (script, test) and `docs: the owner's games out of the current documents, device tree license checked`.

### Task 2: `gs-release`: the build number and the key

**Files:**
- Create: `os/release/package.sh`, `os/release/alejandro-md.asc` (the public key, downloaded once from `https://packages.alejandro.md/gpg.key`)
- Modify: `os/build.sh` (target `packages` also runs `sh /src/release/package.sh`; `run` passes `-e GS_BUILD`), `os/versions.env` (`RELEASE_BUILD=0`), `os/base/build.sh` (Depends adds `gs-release`), `os/image/build.sh` (copies `gs-release_*_all.deb` with the others), `os/launcher/gslauncher/pages/about.py`, `os/tools/Dockerfile` (adds `gnupg` if missing)
- Test: `os/tests/test_release.py`, `os/tests/test_launcher_settings.py`, `os/tests/test_image.py`

**Interfaces:**
- Produces: package `gs-release`, `Version: ${GS_BUILD:-$RELEASE_BUILD}`, `Architecture: all`, holding
  `/usr/share/gameshell/build` (the build number and a newline) and `/usr/share/keyrings/gameshell.gpg` (dearmored
  `alejandro-md.asc`). `about.facts(root, kernel, launcher)` adds `("Build:", n)` after `("Launcher:", ...)` when
  `root/usr/share/gameshell/build` holds a number other than `0`.

- [ ] **Step 1: Failing tests.**
  - `test_release.py::test_the_key_is_the_owners`: `gpg --show-keys --with-colons SRC/release/alejandro-md.asc` has an `fpr` line ending in `7802971A833983DD60CD4C1F68A66E3B0EA6F825`.
  - `test_release.py::test_gs_release_carries_the_build_and_the_key(tmp_path)`: run `package.sh` with `GS_BUILD=42` and an output folder in `tmp_path`; `dpkg-deb -f` gives `Version: 42`, `Package: gs-release`; `dpkg-deb -c` lists `./usr/share/gameshell/build` and `./usr/share/keyrings/gameshell.gpg`.
  - `test_launcher_settings.py::test_about_shows_the_build(tmp_path)`: with `usr/share/gameshell/build` = `"42\n"`, `dict(about.facts(...))["Build:"] == "42"`; with `"0\n"` there is no `"Build:"`.
  - `test_image.py::test_the_release_package_and_its_key_are_there(root)`: `root/usr/share/keyrings/gameshell.gpg` exists and `root/usr/share/gameshell/build` exists.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_release.py /src/tests/test_launcher_settings.py`. Expected: the three new tests FAIL (the image test is skipped without an image).
- [ ] **Step 3:** Download the key once (`curl -fsSL https://packages.alejandro.md/gpg.key -o os/release/alejandro-md.asc`), write `package.sh` (args: output folder, default `/out/packages`), wire the other files.
- [ ] **Step 4:** Same tests PASS. `bash os/build.sh packages` makes `os/out/packages/gs-release_0_all.deb`.
- [ ] **Step 5: Commit** `feat(release): gs-release carries the build number and the update key`.

### Task 3: The card knows where its updates come from

**Files:**
- Modify: `os/base/gsbase/setup.py`, `os/versions.env` (`BASE_VERSION`), `os/image/README-CARD.txt` (one paragraph on `testing.txt`)
- Test: `os/tests/test_setup.py`

**Interfaces:**
- Consumes: `/usr/share/keyrings/gameshell.gpg` from Task 2.
- Produces: `setup.apt_source(boot: Path, apt_dir: Path) -> str | None`: writes `apt_dir/gameshell-online.sources`
  when it differs, removes it when `apt_dir/gameshell.sources` (deploy's local source) exists; returns the suite
  written or `None`. `apply(boot, nm_dir, home, run, apt_dir=Path("/etc/apt/sources.list.d"))` calls it. The file:

  ```
  Types: deb
  URIs: https://packages.alejandro.md/deb
  Suites: gameshell
  Components: main
  Signed-By: /usr/share/keyrings/gameshell.gpg
  ```

  with `Suites: gameshell-testing` when `boot` has a file whose name is `testing.txt` in any case.

- [ ] **Step 1: Failing tests** in `test_setup.py`:
  - `test_a_new_card_updates_from_stable(tmp_path)`: empty boot; the file's text equals the block above; returns `"gameshell"`.
  - `test_testing_txt_switches_to_testing_and_back(tmp_path)`: with `testing.txt` the file says `Suites: gameshell-testing`; after removing it and running again, `Suites: gameshell`.
  - `test_testing_txt_counts_however_it_was_written(tmp_path)`: an empty `TESTING.TXT` gives testing.
  - `test_a_local_source_from_deploy_keeps_the_online_one_away(tmp_path)`: with `gameshell.sources` in `apt_dir` and an old `gameshell-online.sources`, the online file is gone and it returns `None`.
  - `test_the_source_is_not_rewritten_when_it_is_the_same(tmp_path)`: second run leaves the file's `st_mtime_ns` unchanged.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_setup.py`. Expected: the five FAIL (`apt_source` missing).
- [ ] **Step 3:** Implement; raise `BASE_VERSION`.
- [ ] **Step 4:** Same command PASS; whole suite PASS.
- [ ] **Step 5: Commit** `feat(base): a card updates from packages.alejandro.md, testing.txt switches to testing`.

### Task 4: Release scripts: what to rebuild, sources, Debian's list, notes

**Files:**
- Create: `os/release/plan.py`, `os/release/notes.sh`, `os/release/sources.sh`
- Modify: `os/image/build.sh` (writes `/out/debian-packages.txt`), `os/build.sh` (target `sources` runs `sh /src/release/sources.sh`)
- Test: `os/tests/test_release.py`

**Interfaces:**
- Produces:
  - `plan.inputs(src: Path) -> dict[str, str]`: one sha256 per part. Parts: `kernel` (the `KERNEL_*` lines of
    `versions.env` and every file under `kernel/`), and each name in `emulators/sources.tsv` and `emulators/apps.tsv`
    (its rows there, its `revisions.tsv` row, `recipes/<name>.sh`, `patches/<name>/*`, and the shared
    `emulators/{build.sh,fetch.sh,load.c,armhf.cmake,Dockerfile}`). Files are hashed by path and content, sorted.
  - `plan.to_build(now: dict, before: dict) -> list[str]`: parts whose hash differs or is missing in `before`, sorted.
  - `plan.read_manifest(text: str) -> dict[str, str]` and `plan.manifest(hashes: dict, assets: dict[str, list[str]]) -> str`:
    lines `part<TAB>hash<TAB>asset,asset`.
  - Command line: `python3 plan.py inputs <src>` prints the manifest without assets; `python3 plan.py build <src> <previous-manifest-or-missing>` prints a JSON list of parts to build.
  - `notes.sh [--testing]` reads commit subjects on stdin, prints markdown: a first line `**Testing build, not tried by the owner yet.**` with `--testing`; sections `New` (`feat`), `Fixed` (`fix`), `Other` (`perf`, `build`, `revert`); `docs`, `test`, `chore` and merge subjects left out; each line the subject without its type prefix.
  - `sources.sh`: puts the kernel and U-Boot upstream archives (from `/work`) and `gs-kernel-patches-<KERNEL_REVISION>.tar.xz` (`os/kernel` minus build output) into `/out/sources/`. Emulator and app sources are already there from `fetch.sh`.
  - `/out/debian-packages.txt`: `name version source source-version` for every installed package that is not ours (`gs-*`), sorted, after a first line `Source of each: https://snapshot.debian.org/package/<source>/<source-version>/`.

- [ ] **Step 1: Failing tests** in `test_release.py` (import `plan` from `SRC / "release"` via `sys.path`):
  - `test_every_emulator_and_app_is_a_part`: `plan.inputs(SRC)` has `kernel` and every first column of `sources.tsv` and `apps.tsv`.
  - `test_a_changed_recipe_rebuilds_only_its_emulator(tmp_path)`: copy `SRC` to `tmp_path`, change `emulators/recipes/gpsp.sh`; `to_build(after, before) == ["gpsp"]`.
  - `test_a_changed_kernel_patch_rebuilds_the_kernel(tmp_path)`: change a file under `kernel/`; result `["kernel"]`.
  - `test_without_an_earlier_release_everything_is_built`: `to_build(now, {}) == sorted(now)`.
  - `test_the_manifest_reads_back`: `read_manifest(manifest(h, a)) == h`.
  - `test_notes_group_the_commits`: input `feat(warehouse): x\nfix(games): y\ndocs: z\nMerge branch 'a'\n` with `--testing` prints the testing line, `New` with `- x`, `Fixed` with `- y`, and no `z`, no `Merge`.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_release.py`. Expected: the new tests FAIL.
- [ ] **Step 3:** Implement `plan.py`, `notes.sh`, `sources.sh`, the Debian list in `image/build.sh` (`chroot $R dpkg-query -W -f '${Package} ${Version} ${source:Package} ${source:Version}\n'`).
- [ ] **Step 4:** Tests PASS. `bash os/build.sh sources` leaves the two upstream archives and the patches archive in `os/out/sources/`.
- [ ] **Step 5: Commit** `feat(release): what to rebuild, the sources, Debian's list and the notes of a release`.

### Task 5: The GitHub workflows

**Files:**
- Create: `.github/workflows/build.yml`, `.github/workflows/promote.yml`
- Modify: `os/tools/Dockerfile` (adds `python3-yaml`), `os/README.md` (how releases are made)
- Test: `os/tests/test_release.py` (reads the workflows from `/src/../.github`: add `-v "$HERE/../.github:/github:ro"` to `run` in `os/build.sh`)

**Interfaces:**
- Consumes: Task 4's commands; secret `PACKAGES_DISPATCH_TOKEN`.
- Produces: `build.yml`
  - `on: push` to `main` with `paths-ignore: ["docs/**", "**/*.md"]`, and `workflow_dispatch`. `permissions: contents: write`. `concurrency: build`.
  - Jobs: `test` (`os/build.sh test`, and `git ls-files | sh os/release/check-public.sh`); `plan` (latest release of any kind via `gh release list --limit 1 --json tagName`, its `manifest.tsv` if present, `plan.py build`; outputs `kernel` true/false and `emulators` as a JSON list); `kernel` (if needed: `os/build.sh kernel`, uploads `gs-kernel*.deb`); `emulators` (matrix over the list, `fail-fast: false`, `os/build.sh emulators <name>` with `GS_VOLUME=gs-work-<name>`, uploads its debs and its source); `release` (needs all; downloads the new artifacts and, for reused parts, the previous release's assets named in its manifest; `GS_BUILD=${{ github.run_number }}`; `os/build.sh uboot packages sources image`, the image tests; writes `manifest.tsv`; packs `licenses.tar.xz` from `LICENSES/` and `docs/os/licenses.md`; notes from `git log --format=%s <previous tag>..HEAD | sh os/release/notes.sh --testing`; `gh release create b<run_number> --prerelease` with every `.deb`, the image and its checksum, `os/out/sources/*`, `debian-packages.txt`, `manifest.tsv`, `licenses.tar.xz`; then the dispatch, as in `amd989/packages`' README, `event_type=publish`, `repo`, `tag`).
- `promote.yml`: `on: release: types: [released]`; notes again from the last earlier full release's tag (`gh release list --exclude-pre-releases`) to this tag without `--testing`, `gh release edit --notes-file`; then the same dispatch.

- [ ] **Step 1: Failing tests** in `test_release.py` (load with `yaml.safe_load`; mind that YAML reads `on` as `True`):
  - `test_documents_alone_make_no_release`: build.yml's push trigger has branches `["main"]` and `paths-ignore` with `docs/**` and `**/*.md`.
  - `test_every_build_is_a_prerelease_then_published`: the `release` job's run text contains `--prerelease`, `manifest.tsv`, `debian-packages.txt`, `notes.sh --testing` and `repos/amd989/packages/dispatches`.
  - `test_emulators_build_side_by_side`: the `emulators` job has a matrix from `needs.plan.outputs.emulators` and `fail-fast: false`.
  - `test_promoting_publishes_to_stable`: promote.yml's trigger is `release` with types `["released"]`, its steps call `notes.sh` without `--testing` and dispatch.
- [ ] **Step 2:** `bash os/build.sh test /src/tests/test_release.py`. Expected: the four FAIL (no workflows).
- [ ] **Step 3:** Write both workflows. Check them with `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:latest` (a public image; ask the owner first if it may be pulled). Expected: no findings.
- [ ] **Step 4:** Tests PASS; whole suite PASS.
- [ ] **Step 5: Commit** `ci: GitHub builds every push into a pre-release and publishes promoted builds`.

### Task 6: GameShell suites in amd989/packages (on a branch there)

Work in a separate worktree so the owner's own branch in `X:\src\packages` stays as it is:
`git -C /x/src/packages fetch && git -C /x/src/packages worktree add ../packages-gameshell -b feat/gameshell origin/main`.

**Files (in `X:\src\packages-gameshell`):**
- Modify: `conf/distributions` (two entries, `Codename: gameshell-testing` and `Codename: gameshell`, `Architectures: armhf`, the same Origin, Label, Components and SignWith), `.github/workflows/publish.yaml` (the "Resolve what to publish" step calls the new script; the keyring loop takes `map(.suites[], (.testing_suites // [])[])`), `README.md` (a "Testing suites" paragraph)
- Create: `projects/gameshell-os.json` (`{"name": "gameshell-os", "repo": "amd989/GameShell-OS", "suites": ["gameshell"], "testing_suites": ["gameshell-testing"], "formats": ["deb"]}`), `tools/resolve-targets.sh`, `tools/test-resolve-targets.sh`

**Interfaces:**
- Produces: `resolve-targets.sh <repo-or-empty> <tag-or-empty>` prints `targets.jsonl` lines `{name, repo, suites, formats, tag}` as today, reading `projects/*.json`, calling `${GH:-gh}`. Rules:
  - a project without `testing_suites`: exactly as today;
  - a named tag of a project with `testing_suites`: `gh release view <tag> -R <repo> --json isPrerelease`; a pre-release gets `suites` = its `testing_suites`;
  - no tag (reconcile, or a dispatch without one): the latest full release with the project's `suites`, plus, if the newest pre-release (`gh release list -R <repo> --limit 20 --json tagName,isPrerelease,publishedAt`) is newer than that full release, one more line with that tag and `testing_suites`;
  - an unregistered repo: error, as today.

- [ ] **Step 1: Failing tests** in `tools/test-resolve-targets.sh` (plain sh; a fake `gh` script in a temp folder answering from files; prints `ok - <name>` or `not ok - <name>`; exits 1 on any failure):
  - `another project's pre-release keeps its suites`: `amd989/InfraFi` with a tag → its three suites.
  - `a gameshell pre-release goes to testing`: tag `b7` with `isPrerelease: true` → `["gameshell-testing"]`.
  - `a gameshell release goes to stable`: `isPrerelease: false` → `["gameshell"]`.
  - `reconcile keeps the newer pre-release in testing`: full `b5`, pre-release `b7` newer → two lines, `b5` to `gameshell`, `b7` to `gameshell-testing`.
  - `reconcile with no newer pre-release publishes stable only`: full `b7`, pre-release `b5` older → one line.
  - `an unregistered repo is refused`: exit status not 0.
- [ ] **Step 2:** `sh tools/test-resolve-targets.sh`. Expected: `not ok` lines, the script does not exist.
- [ ] **Step 3:** Write the script with `jq`; replace the step's inline resolution with a call to it; wire the keyring loop.
- [ ] **Step 4:** `sh tools/test-resolve-targets.sh`: all `ok`. `reprepro -b . --confdir conf export --help >/dev/null` not needed; check `conf/distributions` parses: `docker run --rm -v "$PWD:/r" -w /r debian:trixie sh -c 'apt-get -qq update && apt-get -qq install -y reprepro >/dev/null && mkdir -p /tmp/db && reprepro -b /tmp --confdir /r/conf --dbdir /tmp/db --outdir /tmp/out check'` exits 0 (signing is not exercised).
- [ ] **Step 5: Commit** in that worktree: `feat(publish): gameshell suites; a pre-release of a project with testing suites goes to them`.
- [ ] **Step 6: Ask the owner** before pushing the branch `feat/gameshell` to `amd989/packages` (it is public and serves the owner's other projects). Push only on a yes; the owner merges.

### Task 7: The guide, the README and the checklist

**Files:**
- Create: `docs/guide.md`, `docs/os/stage-5-checklist.md`
- Modify: `README.md`
- Test: `os/tests/test_release.py` (reads `/docs` as `os/build.sh` already mounts it)

**Interfaces:**
- Produces: `docs/guide.md` with these sections, in this order and with these headings: `Write the card`, `First start`, `Add games`, `BIOS files`, `Updates`, `Testing builds`, `SSH`, `Bluetooth`, `What differs from 0.5`, `Licenses`. The README says what it is, links the latest full release (`https://github.com/amd989/GameShell-OS/releases/latest`), the guide, the design and the licenses; it no longer says "Not ready yet".
- `docs/os/stage-5-checklist.md`: the whole 0.5 feature list (project design, "Feature list, part 1") as owner checks, each one line, grouped like the design; what the earlier stage checklists already proved on the device and what a script can measure over SSH are marked "measured" and not asked again.

- [ ] **Step 1: Failing tests:**
  - `test_the_guide_has_its_sections`: each heading above appears as `## <heading>` in `/docs/guide.md`, in order.
  - `test_the_guide_says_never_sold`: `/docs/guide.md` contains `never be sold` and `testing.txt` and `ssh-key.txt`.
  - `test_the_checklist_covers_part_1`: every `- ` item line under "Feature list, part 1" in the project design names a word that appears in the checklist (by the item's first bold or first three words; keep the matcher simple and list exceptions in the test).
- [ ] **Step 2:** Run them. Expected: FAIL (files missing).
- [ ] **Step 3:** Write the guide (plain, short sentences; for someone who has used 0.5), the README, the checklist.
- [ ] **Step 4:** Tests PASS; whole suite PASS.
- [ ] **Step 5: Commit** `docs: the guide, the README for the first release, and the full 0.5 checklist`.

## Part B: with the owner

### Task 8: Public, pushed, the first GitHub build

- [ ] **Step 1:** Tell the owner what is ready and ask them to: make `amd989/GameShell-OS` public; create the fine-grained token `PACKAGES_DISPATCH_TOKEN` (read and write on `amd989/packages` only) and store it as a secret of GameShell-OS; merge `feat/gameshell` in `amd989/packages`. Wait for each.
- [ ] **Step 2:** On the owner's word, merge `feat/release` into local `main` (signed) and push `main` to `origin`. The old `origin/main` is an ancestor, so this is a normal push, no force.
- [ ] **Step 3:** Watch the first build (`gh run watch`). Expected: a pre-release `b<n>` with every asset of the Global Constraints, and a `publish` run in `amd989/packages` that puts the packages into `gameshell-testing` (`curl -fsS https://packages.alejandro.md/deb/dists/gameshell-testing/Release` names the suite). A failure is debugged on a branch with a test where one can be written, fixed, merged and pushed on the owner's word.
- [ ] **Step 4:** Write `docs/os/stage-5-findings.md` as it goes (build times per job, asset sizes, what failed).

### Task 9: The finish line on the device

- [ ] **Step 1:** The owner writes a card from the pre-release's image, with `testing.txt` on its first part (and `ssh-key.txt` so the round can be measured). Measure over SSH: `gs-card`, the launcher, `apt-get update` against `gameshell-testing` with no warning, `gs-update check` saying up to date, About's build number.
- [ ] **Step 2:** A second build (any small change, pushed on the owner's word) reaches that card through Settings > Update.
- [ ] **Step 3:** The owner runs `docs/os/stage-5-checklist.md`; failures are fixed as in Task 8.
- [ ] **Step 4:** The owner unticks pre-release on the build they tried. Expected: `promote.yml` rewrites the notes and dispatches; `gameshell`'s `Release` lists the packages; with `testing.txt` removed and the GameShell restarted, `apt-get update` reads `gameshell` and finds nothing newer.
- [ ] **Step 5:** Finish `docs/os/stage-5-findings.md` and `stage-5-decisions.md`; commit `docs: what was found with the first release`.
