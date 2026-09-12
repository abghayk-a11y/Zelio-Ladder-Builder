"""ZelioSoft2 .zm2 container codec (reversed from Zelio2.exe V5.4.3, IhmProjetDoc save path).

file = header(L) || lzma_alone(plain) with first 14 bytes XOR mac[14..1] || mac
mac  = blake2b-256(key=MAC_KEY, header || lzma_alone(plain))
header = 38 check bytes + 128..255 random pad; content-independent, so a captured one is reused.
"""
import hashlib
import lzma

MAC_KEY = bytes.fromhex("33f412ab554ab4e149f2801b18b4aaded4e77a10d73e0d3b00498fe9c7879606")
_XOR_LEN = 14
_LZMA_FILTERS = [{"id": lzma.FILTER_LZMA1, "dict_size": 1 << 24, "lc": 3, "lp": 0, "pb": 2}]


def _mac(data: bytes) -> bytes:
    return hashlib.blake2b(data, key=MAC_KEY, digest_size=32).digest()


def _xor_head(body: bytearray, mac: bytes) -> None:
    for i in range(_XOR_LEN):
        body[i] ^= mac[_XOR_LEN - i]


def split(data: bytes) -> tuple[bytes, bytes]:
    """Return (header, lzma_stream). Header length is found by MAC check, not guessed."""
    mac = data[-32:]
    for hlen in range(38 + 128, 38 + 256):
        body = bytearray(data[hlen:-32])
        _xor_head(body, mac)
        if _mac(data[:hlen] + body) == mac:
            return data[:hlen], bytes(body)
    raise ValueError("not a valid .zm2 (MAC mismatch for every header length)")


def decode(data: bytes) -> bytes:
    return lzma.decompress(split(data)[1], format=lzma.FORMAT_ALONE)


def encode(plain: bytes, header: bytes) -> bytes:
    # size field stays 0xFF..FF (unknown) + end marker; LZMA SDK decoders accept that form
    stream = bytearray(lzma.compress(plain, format=lzma.FORMAT_ALONE, filters=_LZMA_FILTERS))
    mac = _mac(header + stream)
    _xor_head(stream, mac)
    return header + bytes(stream) + mac


if __name__ == "__main__":
    import sys

    src = open(sys.argv[1], "rb").read()
    hdr, _ = split(src)
    plain = decode(src)
    again = encode(plain, hdr)
    assert decode(again) == plain
    assert split(again)[0] == hdr
    print(f"ok: header={len(hdr)} plain={len(plain)} out={len(again)}")
    if len(sys.argv) > 2:
        open(sys.argv[2], "wb").write(again)
