# Inventory data: source and terms

`45544-45560.json` is derived from Rebrickable's catalog data
(<https://rebrickable.com>). The data is sourced from Rebrickable.

## The kit: `45544-45560.json`

The owner's kit: LEGO MINDSTORMS EV3 Education Core Set 45544 and the
Expansion Set 45560, plus the IR Beacon 45508, the IR Sensor 45509 and one
extra Medium Motor.

*   Files: `inventories.csv.gz`, `inventory_parts.csv.gz` and `parts.csv.gz`
    from Rebrickable's public downloads page
    (<https://rebrickable.com/downloads/>). They were fetched from
    `https://cdn.rebrickable.com/media/downloads/` with no sign-in.
*   Downloaded: 2026-12-17.
*   SHA-256:
    *   `inventories.csv.gz`:
        `d6940d9c38f66e199d2ec311b5db8eb60ad0265a8638f7a962f1108e70820087`
    *   `inventory_parts.csv.gz`:
        `6b81701ff50907356639b01e32ace11519768a4e7ac98d84a0f0884335850db8`
    *   `parts.csv.gz`:
        `f2dc9e524c3a10bef698f4c4c15bde48a5f56f728daa730558c762e3e46c38a0`
*   Sets, each at its latest inventory version in those files:
    *   45544-1, version 2: 102 lines, 547 parts;
    *   45560-1, version 1: 133 lines, 856 parts;
    *   45508-1, version 1: 1 part (72156, the IR Beacon);
    *   45509-1, version 1: 1 part (95654, the IR Sensor).
*   Not from Rebrickable: one Medium Motor 99455, bought separately. Its line
    is added by hand.
*   Processing: `scripts/import_31313.py --set <set>` imported each set,
    leaving out spare parts and summing each part's count over all colours.
    The four sets and the extra motor were then summed into one list:
    171 lines, 1406 parts. The CSV files are not committed.

## `31313.json`: the old seed

`31313.json` is the earlier seed inventory for the retail set 31313, written
from memory. It does not come from Rebrickable, and the owner's kit is not
31313.

## Terms

From Rebrickable's Terms of Service, as read on 2026-12-17:

*   **5.1 API Usage.** Rebrickable's catalog data "may be used for any
    purpose, including commercial, no licensing/payments required", provided
    there is "a statement that the data is sourced from Rebrickable". The
    terms name the Downloads page, updated daily, as Rebrickable's preferred
    way to obtain this data. The first paragraph of this file is that
    statement.
*   **5.3 Scrapers/Bots.** Automated downloading is allowed only through the
    API and the Downloads page. This import uses only the Downloads page
    files.
*   **5.4 AI.** "No Rebrickable content may be used in the training of
    AI/Machine Learning models of any kind." This data must not go into any
    training or fine-tuning set. Giving the inventory to a model as input
    when it designs a robot is not training.
*   The data has no MOC content (terms 5.1) and no images (terms 5.2).

Part and set numbers and names refer to LEGO® products. LEGO® is a
trademark of the LEGO Group, which does not sponsor or endorse this project.
