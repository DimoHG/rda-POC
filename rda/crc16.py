"""CRC16-CCITT implementation for Redis cluster slot calculation."""


def _crc16_ccitt(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return crc


def key_slot(key: str) -> int:
    """Compute the Redis cluster hash slot for a key.

    Handles {hashtag} extraction per the Redis spec.
    """
    k = key.encode("utf-8")
    start = k.find(b"{")
    if start != -1:
        end = k.find(b"}", start + 1)
        if end != -1 and end != start + 1:
            k = k[start + 1 : end]
    return _crc16_ccitt(k) % 16384
