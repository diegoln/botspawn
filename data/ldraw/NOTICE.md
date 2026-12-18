# LDraw library files: sources and licences

This folder holds only the files the step-1 parts need, copied unchanged by
`scripts/extract_geometry.py collect`. `MANIFEST.json` lists each file with
its size and SHA-256. The exact sources are pinned in
`data/geometry/lock.json`.

## `library/`: the LDraw parts library

*   Source: the official LDraw parts library (<https://www.ldraw.org>),
    release 2026-11, from `complete.zip` (SHA-256 in `lock.json`).
*   Authors: each file's `0 Author:` line names its author(s).
*   Licence: every copied `.dat` file has a `0 !LICENSE` line. 337 are
    "Licensed under CC BY 4.0" and 10 are "Licensed under CC BY 2.0 and CC BY
    4.0". See `library/CAreadme.txt`, `library/CAlicense.txt` (CC BY 2.0) and
    `library/CAlicense4.txt` (CC BY 4.0), copied from the release.
*   `library/LDConfig.ldr` is the release's colour definition file, copied
    under the same terms.

## `shadow/`: the LDCad shadow library

*   Source: the LDCad Shadow Library by Roland Melkert and contributors
    (<https://github.com/RolandMelkert/LDCadShadowLibrary>), at the commit
    pinned in `lock.json`.
*   Licence: Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0). See
    `shadow/LICENSE.md` and `shadow/README.md`, copied from that commit.

## How this folder is distributed

These files keep their own licences above. They are not covered by the
project's GPL-3.0-or-later code licence. The geometry derived from them is
described in `data/geometry/NOTICE.md`.
