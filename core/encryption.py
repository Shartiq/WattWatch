import base64
import hashlib

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding

class StationEncryption:
    def __init__(self, auth_key):
        self._key = base64.b64decode(auth_key, validate=True)

        if len(self._key) != 16:
            raise ValueError("Invalid key length. Expected 16 bytes.")

    def generate_token(self, nonce: str) -> str:
        data = self._key.hex() + ";" + nonce
        return hashlib.sha256(data.encode()).hexdigest()

    def encrypt(self, data: bytes, iv: bytes) -> bytes:
        if len(iv) != 16:
            raise ValueError("Invalid IV length. Expected 16 bytes.")

        padder = padding.PKCS7(128).padder()
        padded_data = padder.update(data) + padder.finalize()

        cipher = Cipher(
            algorithms.AES(self._key),
            modes.CBC(iv)
        )

        encryptor = cipher.encryptor()
        return encryptor.update(padded_data) + encryptor.finalize()

    def decrypt(self, data: bytes, iv: bytes) -> bytes:
        if len(iv) != 16:
            raise ValueError("Invalid IV length. Expected 16 bytes.")

        cipher = Cipher(
            algorithms.AES(self._key),
            modes.CBC(iv)
        )

        decryptor = cipher.decryptor()
        decrypted_data = decryptor.update(data) + decryptor.finalize()

        unpadder = padding.PKCS7(128).unpadder()
        return unpadder.update(decrypted_data) + unpadder.finalize()