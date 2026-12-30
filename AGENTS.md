This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).

Write no new comments, `///` included. Put a reason in a name, a test name or a decision record in `docs/adr`.
`scripts/comments.sh check` enforces this. Existing comments are counted per file in `comment-baseline.json`, which only goes down: after deleting some, run `scripts/comments.sh baseline`; after renaming a file, move its entry by hand.
Before editing a file, read the decision records that govern it: `grep -l '<file>' docs/adr/*.md`. If you change a rule one records, update it in the same PR.
