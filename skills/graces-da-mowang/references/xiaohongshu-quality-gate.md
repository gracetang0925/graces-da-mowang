# Xiaohongshu publish-package quality gate

Apply this gate before a Xiaohongshu package is called publish-ready or a publish action is requested. A missing item means the output is a draft; do not request approval to publish it.

Before opening or entering content in a browser, save the approved package as JSON and run the deterministic validator:

```bash
python3 skills/graces-da-mowang/scripts/weekly_report.py validate-post --input <package.json>
```

Exit `0` with `"verified": true` is required before browser entry. Exit `2` means stop and correct every reported validation error. The validator requires a non-empty title, hook, full body, CTA, five to eight non-empty tags, and at least one ordered image. The exact hook must occur within the first three non-empty body lines. Each image needs a unique contiguous positive order starting at 1, a role, a path, and a valid rights classification.

## State 1: Approved package

Present the exact title, full body, exact ordered tags, ordered image list and count, CTA, and rights. Every image must use one of `user_owned`, `original`, `ai_generated`, `official_media`, `public_domain`, or `open_license`. Official-media, public-domain, and open-licence assets also require a verifiable HTTP(S) source URL.

Unknown-rights online images fail the gate. Replace them, obtain documented authorization, or use a correctly classified asset before proceeding. Do not use a rights label to imply ownership or a licence that has not been verified, and do not copy a competitor's protected text or assets.

Obtain explicit human approval for this exact content version, account, requested action, image order, and scheduled time (if any). Any subsequent content or asset change returns the package to this state and requires fresh validation and approval.

## State 2: Pre-click comparison

After populating the publish page, read the page title, full body, tags, and image count and order. Compare every page-visible value with the approved package: exact title, full body including CTA, exact ordered tags, and every ordered image. Also confirm the selected account and requested action.

If any field is empty, missing, reordered, or mismatched, stop before the final publish button. Do not repair and publish silently; return to State 1 when the approved version would change.

## State 3: Post-publish read-only verification

Open the resulting post read-only and verify its URL or ID, visible title, full body, tags, image count and order, account, and timestamp. Compare every visible field with the approved package and the intended account. Record the verification time separately from the platform's visible publication timestamp.

Do not report publication success when any required field is unavailable, empty, reordered, or mismatched. Report the post as unverified and identify the missing or mismatched fields without editing, deleting, hiding, or republishing it. If no publishing tool is configured, state only that the validated package is ready for the user to publish manually; never claim it was published.
