# Security
## Safeguards
Sources are only read. Manifests are checked against a hash in the database and
for unsafe paths. Restore refuses links in the target path, verifies each file
before placing it, and replaces files only with --overwrite plus confirmation.
Nothing of the user's is deleted.

## Threat assumptions and limits
- The user account and NEXUS database are trusted.
- Another process swapping folders for links during a restore is not fully prevented.
- Backups are not encrypted. Permissions and extended attributes are not preserved;
  new restored files are readable by the owner only.
- A backup on the same disk does not protect against disk failure.
- Folders are not synced after renames, so a power cut can lose a just-written file.
  Run `backup verify` after any crash.
- Windows lacks O_NOFOLLOW, and Windows behaviour is untested.
