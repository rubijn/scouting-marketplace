# Changelog — mail

## 0.1.1

- A missing key: the message now gives the `accounts connect <service>/<name>` command when `accounts` is installed, before the
  file to fill in.

## 0.1.0

- New plugin, new skill `mail`: list, search, read and draft in a Gmail mailbox over IMAP. No command sends.
- The mailbox is named by `--account gmail/<name>`, by the `mail` section of `.scouting/site.json`, or by the user
  setting `MAIL_ACCOUNT`. Its keys come from the environment, an `accounts` command or the file of the service.
