"""mail.py on a made-up mailbox: the server is a fake, nothing leaves the machine."""
import contextlib
import email
import email.policy
import importlib.util
import io
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "mail.py"
spec = importlib.util.spec_from_file_location("mail_script", P)
mail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mail)

PASSWORD = "abcd efgh ijkl mnop"
PLAIN = b"From: Ann <ann@example.com>\r\nTo: me@example.com\r\nSubject: Hello\r\n\r\nYour code is 123.\r\n"
HTML = (b"From: shop@example.com\r\nSubject: Confirm\r\nContent-Type: text/html; charset=utf-8\r\n\r\n"
        b"<style>p{color:red}</style><p>Hi&nbsp;you</p><a href=\"https://example.com/ok?a=1&amp;b=2\">Confirm</a>")


class Server:
    """The part of IMAP4_SSL that mail.py uses."""
    messages, seen, log = {b"1": PLAIN, b"2": HTML}, {b"1"}, []

    def __init__(self, host, timeout=None):
        self.literal = None

    def login(self, address, password):
        Server.log.append(("login", address, password))
        if password != PASSWORD.replace(" ", ""):
            raise mail.imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    def shutdown(self): pass
    def logout(self): pass

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\All \\HasNoChildren) "/" "[Gmail]/Tous les messages"',
                      b'(\\Drafts \\HasNoChildren) "/" "[Gmail]/Brouillons"']

    def select(self, folder, readonly=False):
        Server.log.append(("select", folder, readonly))
        return ("OK" if "INBOX" in folder or "Gmail" in folder else "NO"), [b""]

    def uid(self, command, *args):
        Server.log.append((command, *args, self.literal))
        if command == "search":
            found = [u for u in self.messages if args[-1] != "UNSEEN" or u not in self.seen]
            return "OK", [b" ".join(found)]
        key = args[0] if isinstance(args[0], bytes) else args[0].encode()
        if key not in self.messages:
            return "OK", [None]
        flags = b"\\Seen" if key in self.seen else b""
        return "OK", [(key + b" (FLAGS (" + flags + b") BODY[] {9}", self.messages[key]), b")"]

    def append(self, folder, flags, date, data):
        Server.log.append(("append", folder, flags, data))
        return "OK", [b""]


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name).resolve()
        self.home, self.project = self.dir / "ai", self.dir / "project"
        (self.home / "gmail").mkdir(parents=True)
        self.project.mkdir()
        for name in ("me", "my-channel"):
            self.key(name, f"{name}@example.com")
        env = {"AI_CONFIG_HOME": str(self.home), "AI_ACCOUNTS": "off", "PATH": os.environ["PATH"], "HOME": str(self.dir)}
        Server.log = []
        for patch in (mock.patch.dict(os.environ, env, clear=True), mock.patch.object(mail.imaplib, "IMAP4_SSL", Server)):
            patch.start()
            self.addCleanup(patch.stop)
        old = os.getcwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, old)

    def key(self, name, address, password=PASSWORD):
        path = self.home / "gmail" / f"{name}.json"
        path.write_text(json.dumps({"GMAIL_ADDRESS": address, "GMAIL_APP_PASSWORD": password}))
        path.chmod(0o600)

    def site(self, **section):
        (self.project / ".scouting").mkdir(exist_ok=True)
        (self.project / ".scouting" / "site.json").write_text(json.dumps({"mail": section}))

    def run_mail(self, *argv, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch("sys.stdin", io.StringIO(stdin)):
            code = mail.main(list(argv))
        self.assertNotIn(PASSWORD.replace(" ", ""), out.getvalue() + err.getvalue())
        self.assertNotIn(PASSWORD, out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def draft(self):
        data = next(entry[3] for entry in Server.log if entry[0] == "append")
        return email.message_from_bytes(data, policy=email.policy.default)

    # --- which mailbox

    def test_no_mailbox_is_a_missing_setting(self):
        code, _, err = self.run_mail("list")
        self.assertEqual((code, Server.log), (3, []))
        self.assertIn("--account", err)

    def test_the_order_argument_project_setting(self):
        (self.home / "scouting" / "mail").mkdir(parents=True)
        (self.home / "scouting" / "mail" / "config.json").write_text('{"MAIL_ACCOUNT": "gmail/me"}')
        self.assertIn("gmail/me,", self.run_mail("which")[1])
        self.site(account="gmail/my-channel")
        self.assertIn("gmail/my-channel,", self.run_mail("which")[1])
        self.assertIn("gmail/other,", self.run_mail("--account", "gmail/other", "which")[1])
        self.assertEqual(Server.log, [])

    def test_the_project_is_found_from_a_folder_inside_it(self):
        self.site(account="gmail/my-channel")
        (self.project / "a" / "b").mkdir(parents=True)
        os.chdir(self.project / "a" / "b")
        self.assertIn("gmail/my-channel,", self.run_mail("which")[1])

    def test_another_service_or_a_path_is_refused(self):
        for bad in ("me", "zernio/me", "gmail/../me"):
            self.assertEqual(self.run_mail("--account", bad, "list")[0], 3, bad)

    def test_unknown_connection_creates_no_file(self):
        code, _, err = self.run_mail("--account", "gmail/nobody", "list")
        self.assertEqual(code, 3)
        self.assertFalse((self.home / "gmail" / "nobody.json").exists())

    def test_the_mailbox_really_used_is_said(self):
        self.assertIn("Mailbox: me@example.com (gmail/me)", self.run_mail("--account", "gmail/me", "list")[1])
        with mock.patch.dict(os.environ, {"GMAIL_ADDRESS": "env@example.com", "GMAIL_APP_PASSWORD": PASSWORD}):
            self.assertIn("Mailbox: env@example.com (the environment)", self.run_mail("--account", "gmail/me", "list")[1])

    def test_half_a_key_in_the_environment_is_refused(self):
        with mock.patch.dict(os.environ, {"GMAIL_ADDRESS": "env@example.com"}):
            self.assertEqual(self.run_mail("--account", "gmail/me", "list")[0], 3)
        self.assertEqual(Server.log, [])

    def test_refused_password(self):
        self.key("me", "me@example.com", "wrong")
        code, _, err = self.run_mail("--account", "gmail/me", "list")
        self.assertEqual(code, 1)
        self.assertIn("refused", err)

    # --- reading

    def test_list_newest_first_and_unread(self):
        lines = self.run_mail("--account", "gmail/me", "list")[1].splitlines()
        self.assertTrue(lines[1].startswith("*       2") and lines[2].startswith("        1"), lines)
        self.assertNotIn("Hello", self.run_mail("--account", "gmail/me", "list", "--unread")[1])

    def test_reading_never_changes_the_mailbox(self):
        for argv in (("list",), ("search", "x"), ("read", "2")):
            self.run_mail("--account", "gmail/me", *argv)
        self.assertTrue(all(entry[2] is True for entry in Server.log if entry[0] == "select"))
        fetched = [entry[2] for entry in Server.log if entry[0] == "fetch"]
        self.assertTrue(fetched and all("BODY.PEEK[" in f and "BODY[" not in f for f in fetched))

    def test_search_passes_the_query_as_a_literal(self):
        self.run_mail("--account", "gmail/me", "search", 'subject:"été" x', "--folder", "all")
        self.assertIn(("select", '"[Gmail]/Tous les messages"', True), Server.log)
        self.assertEqual(next(e for e in Server.log if e[0] == "search")[-1], 'subject:"été" x'.encode())

    def test_read_html_keeps_the_link(self):
        out = self.run_mail("--account", "gmail/me", "read", "2")[1]
        self.assertIn("Hi you", out)
        self.assertIn("https://example.com/ok?a=1&b=2", out)
        self.assertNotIn("color", out)

    def test_unknown_message_and_folder(self):
        self.assertEqual(self.run_mail("--account", "gmail/me", "read", "9")[0], 1)
        self.assertEqual(self.run_mail("--account", "gmail/me", "list", "--folder", "Nowhere")[0], 1)

    # --- drafts

    def test_draft_in_the_project_mailbox_carries_its_name(self):
        self.site(account="gmail/my-channel", name="Ma Chaîne")
        code, out, _ = self.run_mail("draft", "--to", "ann@example.com", "--subject", "Été", "--body", "-", stdin="Bonjour,\n\nà bientôt\n")
        self.assertEqual(code, 0)
        self.assertIn("Nothing was sent", out)
        msg = self.draft()
        self.assertEqual((msg["From"], msg["To"], msg["Subject"]), ("Ma Chaîne <my-channel@example.com>", "ann@example.com", "Été"))
        self.assertEqual(msg.get_content(), "Bonjour,\n\nà bientôt\n")

    def test_the_project_name_never_signs_another_mailbox(self):
        self.site(account="gmail/my-channel", name="Ma Chaîne")
        self.run_mail("--account", "gmail/me", "draft", "--to", "a@example.com", "--subject", "s", "--body", "b")
        self.assertEqual(self.draft()["From"], "me@example.com")

    def test_empty_text_or_broken_header_saves_nothing(self):
        for argv in (("--subject", "s", "--body", " "), ("--subject", "s\nBcc: x@example.com", "--body", "b")):
            self.assertEqual(self.run_mail("--account", "gmail/me", "draft", "--to", "a@example.com", *argv)[0], 1)
        self.assertFalse([e for e in Server.log if e[0] == "append"])

    def test_nothing_can_send(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            mail.main(["--account", "gmail/me", "send", "--to", "a@example.com", "--subject", "s", "--body", "b"])
        self.assertNotIn("smtp", P.read_text(encoding="utf-8").lower())


if __name__ == "__main__":
    unittest.main()
