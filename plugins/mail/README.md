# mail

Read, search and draft in a Gmail mailbox, from any project. **It never sends**: a draft waits in the mailbox and its
owner sends it from Gmail.

| Skill | Does |
| --- | --- |
| `/mail:mail` | lists the last messages, searches with Gmail's syntax, prints one message and leaves it unread, saves a draft |

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install mail@scouting
# restart Claude Code
```

## Configure

**The mailbox** is a connection `gmail/<name>`, taken from the first of these that names one:

1. `--account gmail/<name>`;
2. the `mail` section of `.scouting/site.json`, at the root of the project:

   ```json
   { "mail": { "account": "gmail/my-channel", "name": "My Channel" } }
   ```

   | Key | Meaning |
   | --- | --- |
   | `mail.account` | the connection of the project's mailbox |
   | `mail.name` | optional: the name shown as the sender of a draft written in that mailbox |

3. your own default, for everywhere else:
   `python3 -I scripts/ai_config.py set scouting mail --key MAIL_ACCOUNT --value gmail/me`.

**Its keys**, `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD`, are never in those files. They come from the environment, from an
`accounts` command such as [rubijn/accounts](https://github.com/rubijn/accounts) (optional, keys in the macOS
keychain), or from `~/.config/ai/gmail/<name>.json`: see [`references/config.md`](references/config.md). The password is an
[app password](https://myaccount.google.com/apppasswords), which needs two-step verification on the account. It opens
the whole mailbox: revoke it on the same page when you stop using this plugin.

## Dependencies

Python 3.11 or later, nothing else.
