"""
Deterministic decoders so the think-tank/validator never have to guess at
(and hallucinate) Base64/Hex/ROT13/binary transforms — we just compute
them and hand over ground truth.
"""
import base64
import binascii
import codecs


def try_base64(s: str) -> str | None:
    try:
        s_clean = s.strip()
        s_clean += "=" * (-len(s_clean) % 4)
        return base64.b64decode(s_clean).decode("utf-8", errors="replace")
    except (binascii.Error, ValueError):
        return None


def try_hex(s: str) -> str | None:
    try:
        cleaned = "".join(c for c in s.strip() if c in "0123456789abcdefABCDEF")
        if len(cleaned) < 2:
            return None
        return bytes.fromhex(cleaned).decode("utf-8", errors="replace")
    except ValueError:
        return None


def try_rot13(s: str) -> str:
    return codecs.encode(s, "rot_13")


def try_binary(s: str) -> str | None:
    try:
        bits = s.strip().replace(" ", "")
        if len(bits) % 8 != 0 or not set(bits) <= {"0", "1"}:
            return None
        chars = [chr(int(bits[i : i + 8], 2)) for i in range(0, len(bits), 8)]
        return "".join(chars)
    except ValueError:
        return None


def decode_all(s: str) -> dict:
    return {
        "input": s,
        "base64": try_base64(s),
        "hex": try_hex(s),
        "rot13": try_rot13(s),
        "binary": try_binary(s),
    }


if __name__ == "__main__":
    import json
    import sys

    data = sys.stdin.read() if not sys.stdin.isatty() else sys.argv[1]
    print(json.dumps(decode_all(data), indent=2))
