# User guide
NEXUS runs in a terminal. `nexus COMMAND --help` explains every command.
Put quotes around paths that contain spaces.

## See what is using space
`nexus analyze ~/Documents`, or `nexus scan DIR --export files.csv`.

## Check whether files changed
`nexus integrity create DIR`, later again, then `nexus integrity list` and
`nexus integrity compare 1 2`. A change you did not make deserves a look.

## Find duplicates
`nexus duplicates scan DIR`. NEXUS never deletes; review before removing anything.

## Back up
Create a destination folder, ideally on another drive, then
`nexus backup create DIR --to DEST` and `nexus backup verify ID`.
"complete" means every regular file was copied; links are skipped and counted.

## Restore
`nexus restore ID --to FOLDER --dry-run`, then without --dry-run.
Differing files are kept unless you use --overwrite and type yes.

## Automate
`nexus jobs add ...` then leave `nexus jobs start` running. Stop with Ctrl+C.

## Where NEXUS keeps data
~/.nexus: database, log, reports. It is not inside your backups, so copy it with
`nexus db backup FILE`. Without the database NEXUS cannot list or restore backups,
but your files remain readable in each backup's data folder.
