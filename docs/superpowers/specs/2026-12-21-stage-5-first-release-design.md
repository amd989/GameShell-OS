# Stage 5: the first release

Status: approved by the owner, 2026-12-21. Project design: [2026-12-12-gameshell-os-design.md](2026-12-12-gameshell-os-design.md)
(sections Updates, Building and releasing, Order of work).

## Intent

Stages 1 to 4 made a GameShell OS that does what ClockworkOS 0.5 does, on the owner's own device, built on the owner's PC
and sent over SSH. Stage 5 makes it something other people can use: they download a card image, write it, and from
then on get updates from Settings > Update, without the owner's PC in the loop. The project design wants this before the
D.E.O.T. extras (stage 6) so people get a working 0.5 replacement sooner and the update path gets its first real use.

Success: a card written from an image GitHub built passes the full 0.5 checklist on the owner's device, and the owner
promotes that build. From then on a fix reaches every GameShell as a normal update.

## Goals

1. GitHub builds the packages and the card image on every push to `main`, runs the tests, and publishes a GitHub
   pre-release with everything a release needs.
2. Packages are served from the owner's existing repository, **packages.alejandro.md** (repo `amd989/packages`), in two
   GameShell suites: `gameshell-testing` (every build) and `gameshell` (only builds the owner promoted).
3. A card written from the image updates from `gameshell` with no setup. A file on the card switches it to testing.
4. The repository is ready to be public and the owner makes it public.
5. A guide for people coming from 0.5.
6. The full 0.5 checklist run on a card from a GitHub-built image.

## Not goals

- Anything from D.E.O.T. V2 (stage 6).
- HDMI sound (parked by the owner in stage 4b).
- An upgrade path from a 0.5 card: people write a new card, as the project design says.
- Rewriting the commit history. **Owner, 2026-12-21: "Keep my email"**: the history goes public as it is, the owner's
  name and e-mail in every commit and older notes that name the owner's games included.
- Announcing it on the forum: the owner's own step after the stage.

## Anti-goals (a failure even if it works)

- A device gets a build the owner has not tried. Nothing reaches `gameshell` except by the owner's hand; a kernel never
  without being run on the device.
- A publish to packages.alejandro.md breaks or shrinks another of the owner's projects there.
- A release missing the source the GPL and the emulators' licenses ask for, or carrying a BIOS file, a password or
  something the owner may not pass on (the Bluetooth patch file stays out).
- A GameShell left without a way back: the previous kernel is always in the suite.
- The owner's development loop (`os/deploy.sh` over SSH with the test key) stops working.

## Approaches considered

Where the packages live and how a build is promoted:

1. **GitHub Pages rebuilt from releases** (the project design's plan): every build attaches its packages to a GitHub
   release; a workflow rebuilds a signed site on Pages from two lists in the repo. Needs a new key, a GitHub secret and
   Pages turned on.
2. **A git branch of packages on Pages**: simple, but the repository grows about 100 MB per build unless the branch is
   wiped, and wiping loses old versions.
3. **The owner's packages.alejandro.md** (`amd989/packages`, Cloudflare R2): already pulls packages from each project's
   GitHub releases, signs them with the owner's key and serves them. Needs two suites and a testing/stable split.

**Picked: 3** (owner, 2026-12-21: "maybe push it there?", then "Yes, use it"). It is approach 1 already built, with the
key and hosting the owner looks after anyway, so the owner no longer has to make a key or turn on Pages. **Promote is
GitHub's pre-release tick** (owner approved): every build is a pre-release and goes to `gameshell-testing`; unticking
pre-release on a tried build sends that exact set to `gameshell`.

## How it works

### Builds on GitHub (GameShell-OS)

- One workflow on push to `main` (and by hand). It runs the same `os/build.sh` targets as the PC: tests, kernel, U-Boot,
  emulators, packages, image.
- Each part is reused when its inputs did not change (kernel by its version, each emulator by its row in
  `os/emulators/revisions.tsv`, packages by `os/versions.env`), so a usual build remakes only what changed and stays
  well under GitHub's 6-hour job limit. *(Builder's call how: Actions cache, or the previous release's assets.)*
- A green build publishes a GitHub **pre-release** tagged with a build number, carrying:
  - every package of the set, with its kernel. *(Our call, after the builder check: the way back after a bad kernel is
    the kernel the device already has, which apt keeps installed (`50gameshell`), not one in the suite. reprepro only
    adds, so kernels of earlier releases also stay in the suite; old `gs-kernel-*` names are pruned from the GameShell
    suites only by hand.)*
  - the card image (`.img.xz`) and its checksum;
  - the exact source of the kernel, U-Boot and each emulator it was built from, with console BIOS files taken out (as
    `docs/os/licenses.md` promises), and the license texts;
  - for Debian's own part of the image: the exact list of Debian packages and versions in it, and where their source is
    kept (snapshot.debian.org). *(Owner, 2026-12-21: "Point to Debian"; not Debian's source itself, which would be
    several GB per release.)* The `gs-app-*` programs we build carry their source like the emulators;
  - notes: what changed since the last release, made from the commit subjects. *(Our call.)* When a build is promoted
    the notes are made again to cover everything since the last promoted build.
- A push that changes only documents makes no release. Pre-releases are never deleted: each holds the only copy of
  the source for what it shipped. *(Our call.)*
- A pre-release says at the top of its notes that it is a testing build the owner has not tried; the README and the
  guide link only the latest full release. *(Our call: someone who picks a pre-release by hand chooses to test.)*
- Then it sends one `repository_dispatch` to `amd989/packages`, with the secret `PACKAGES_DISPATCH_TOKEN` (a
  fine-grained token that may only write to `amd989/packages`; the owner makes it).
- The build fails if the image holds a set password or a known BIOS file (the project design asks for this check; keep
  or extend the one that exists).

### packages.alejandro.md (amd989/packages)

Its changes go on a branch there for the owner to look at and merge; nothing touches its `main` directly.

- `conf/distributions`: two suites, `gameshell-testing` and `gameshell`, armhf only (our `all` packages land there
  too), same key.
- `projects/gameshell-os.json`: `amd989/GameShell-OS`, deb only, its suites.
- The publisher learns pre-releases: a pre-release goes to the project's testing suite, a full release to its stable
  suite. Other projects behave as today (they have no testing suite). The weekly reconcile does the same: latest full
  release to `gameshell`, latest pre-release to `gameshell-testing`.
- A bad promoted build is fixed forward with a new build. Ticking pre-release again on a full release does nothing.
  *(Our call: removal logic in a publisher other projects share is a risk not worth taking.)*
- Unticking pre-release must start a publish: GitHub sends a `released` event in GameShell-OS, whose workflow sends the
  dispatch.
- Cost to accept: every publish of any project restores the shared pool from R2 first; GameShell adds about 110 MB to it.

### On the GameShell

- `gs-base` carries the public half of the owner's key and an apt source for `https://packages.alejandro.md/deb`,
  suite `gameshell`, `Signed-By` that key. *(Our call: not the `alejandro-md-keyring` package, which would also add a
  source for the owner's other projects' `trixie` suite to every GameShell.)*
- **`testing.txt` on the card's first part** (as `ssh-key.txt` is today) switches the source to `gameshell-testing`;
  removing it switches back. Read at start. *(Our call: a file keeps it out of normal players' way; the owner and later
  forum volunteers use it.)* Going back to stable does not downgrade what is installed; the next stable build catches up.
- Settings > Update stays as it is (it already installs our packages and Debian's own updates together).
- `os/deploy.sh` keeps its own source and test key, so development is unchanged.
- About shows the build number.

### Ready to be public

**Order (owner, 2026-12-21: "Public first"):** this cleanup comes first, done on the PC; then the owner makes the
repository public and `main` is pushed; only then does the GitHub build start. Builds of a public repository cost no
Actions minutes, and the publisher can download the releases from the first one.


- Check the device tree's license line against the parts taken from ClockworkPi (stage 1 left this open).
- Take the names of the owner's own games out of the current documents (they stay in old commits, by the owner's
  choice).
- Check that nothing private is tracked (the owner's games, 0.5 binaries, `.superpowers/`, keys).
- The owner makes `amd989/GameShell-OS` public; the publisher needs that to download its releases.

### The guide

The README on GitHub, plus `docs/guide.md`, for someone with a GameShell and a 0.5 card:

- writing the card, first start, what is on the card's parts;
- adding games: Add games here, TinyCloud, Warehouse, where each emulator's files go, BIOS files (the player's own);
- updates, and `testing.txt`;
- SSH with `ssh-key.txt`;
- bringing your own Bluetooth patch file;
- what differs from 0.5 and why;
- licenses: the image may never be sold, and FinalBurn Neo rules out asking for donations.

### The finish line

1. The owner writes a card from a GitHub-built image (its own `testing.txt`, so the round also proves testing).
2. The full part 1 (0.5) checklist, as one list built from the stage checklists, covering only what the owner must see,
   hear or press; what a script can measure is measured over SSH.
3. The owner unticks pre-release. A second card without `testing.txt`, or the same one with it removed, updates from
   `gameshell`.

## What the owner has to do

- Make `PACKAGES_DISPATCH_TOKEN` and store it in GameShell-OS.
- Look at and merge the `amd989/packages` branch.
- Make GameShell-OS public.
- Write the card, run the checklist, untick pre-release.
- Later: untick pre-release for each build worth promoting. **Our kernel and emulators only stay current while the
  owner promotes builds.**

## Left to the builder

The workflow's file layout and job split; how parts are cached; the build number and tag format; how the source
archives are cut; the exact wording of the guide; how `testing.txt` rewrites the source; the publisher's code changes.
