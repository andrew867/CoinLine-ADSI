import base64
import io
import tarfile
import tempfile
from pathlib import Path
import unittest

from cryptography.fernet import Fernet, InvalidToken
from deploy.recovery import seal, unseal, write_private


class RecoveryTests(unittest.TestCase):
    def test_encrypted_state_and_authentication(self):
        key = Fernet.generate_key()
        entries = {name: b"synthetic-private-value" for name in
                   ("record.json", "configuration.env", "database.dump", "provider-cache.tar", "terminal.tar")}
        data = seal(entries, key)
        self.assertNotIn(b"synthetic-private-value", data)
        self.assertEqual(unseal(data, key), entries)
        with self.assertRaises(InvalidToken):
            unseal(data, Fernet.generate_key())
        authenticated = bytearray(base64.urlsafe_b64decode(data))
        authenticated[-1] ^= 1
        changed = base64.urlsafe_b64encode(authenticated)
        self.assertNotEqual(changed, data)
        with self.assertRaises(InvalidToken):
            unseal(changed, key)

    def test_authenticated_archive_path_is_still_validated(self):
        key = Fernet.generate_key()
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as target:
            item = tarfile.TarInfo("../outside")
            target.addfile(item, io.BytesIO())
        with self.assertRaisesRegex(ValueError, "inventory"):
            unseal(Fernet(key).encrypt(archive.getvalue()), key)

    def test_existing_key_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            key = Path(directory) / "key"
            write_private(key, b"original")
            with self.assertRaises(FileExistsError):
                write_private(key, b"replacement")
            self.assertEqual(key.read_bytes(), b"original")
