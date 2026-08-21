# Xiaohongshu publish-package quality gate

Apply this gate before a Xiaohongshu package is called publish-ready or a publish action is requested. A missing item means the output is a draft; do not request approval to publish it.

## Required package

- A final title and the first three body lines as a clear hook.
- The complete final body and exactly one CTA.
- Five to eight relevant tags.
- Image order, with a short role for each image or slide.
- A rights classification for every image: `user_owned`, `original`, `ai_generated`, `official_media`, `public_domain`, or `open_license`. Include a source URL where applicable.
- An exact content version for approval: title, body, CTA, tags, and ordered image list must be the version that would be published.

Unknown-rights online images fail the gate. Replace them, obtain documented authorization, or use a correctly classified asset before proceeding. Do not use a rights label to imply ownership or a licence that has not been verified.

## Approval and verification

Before the user clicks or an authorized publishing integration writes, read back the exact account, exact approved version, format and image order, scheduled time (if any), and requested action. Obtain explicit approval for that exact version.

After a publishing tool reports success, perform read-only verification of the published post and report the returned URL or identifier, visible title, and verification time. If no publishing tool is configured, state that the package is ready for the user to publish manually; never claim it was published.
