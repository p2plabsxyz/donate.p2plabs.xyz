#!/usr/bin/env python3
"""Checks the donation addresses before they go live.

    python3 scripts/check.py          check everything
    python3 scripts/check.py --write  make the QR codes again from index.html

For each address in index.html it checks:
- its checksum (Bitcoin bech32, Ethereum EIP-55, Filecoin blake2b), so a
  mistyped address fails here instead of on the page;
- that README.md lists the same address;
- that its QR code in static/qr/ is exactly the one made from that address,
  with the coin's logo from static/coins/ in the middle.

The QR codes use the highest error correction (H), so a scanner reads them
with the logo covering their middle.

The QR part needs segno (python3 -m pip install segno). Everything else uses
Python alone.
"""

import base64
import hashlib
import io
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# In the page's order: the id is address-<coin> in index.html, and the files
# are static/qr/<coin>.svg and static/coins/<coin>.svg.
COINS = {
    'bitcoin': 'Bitcoin address',
    'ethereum': 'Ethereum address',
    'usdc': 'USDC address on Ethereum',
    'usdt': 'USDT address on Ethereum',
    'filecoin': 'Filecoin address',
}


# Bitcoin: BIP173 bech32 and BIP350 bech32m, mainnet only.
BECH32 = 'qpzry9x8gf2tvdw0s3jn54khce6mua7l'


def bech32_polymod(values):
    gen = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]
    chk = 1
    for value in values:
        top = chk >> 25
        chk = (chk & 0x1ffffff) << 5 ^ value
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def check_bitcoin(address):
    if address != address.lower() or not address.startswith('bc1'):
        return 'not a lowercase mainnet bc1 address'
    data = [BECH32.find(c) for c in address[3:]]
    if -1 in data or len(data) < 7:
        return 'has a character bech32 does not use'
    hrp = [ord(c) >> 5 for c in 'bc'] + [0] + [ord(c) & 31 for c in 'bc']
    want = 1 if data[0] == 0 else 0x2bc830a3
    if bech32_polymod(hrp + data) != want:
        return 'checksum does not match'
    return None


# Ethereum: EIP-55 mixed case, with Keccak-256 (not the SHA3-256 in hashlib).
KECCAK_RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]
KECCAK_ROT = [
    [0, 36, 3, 41, 18],
    [1, 44, 10, 45, 2],
    [62, 6, 43, 15, 61],
    [28, 55, 25, 21, 56],
    [27, 20, 39, 8, 14],
]
MASK = (1 << 64) - 1


def rol(value, shift):
    return ((value << shift) | (value >> (64 - shift))) & MASK if shift else value


def keccak_f(a):
    for rc in KECCAK_RC:
        c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ rol(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x][y] ^= d[x]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = rol(a[x][y], KECCAK_ROT[x][y])
        for x in range(5):
            for y in range(5):
                a[x][y] = b[x][y] ^ (~b[(x + 1) % 5][y] & b[(x + 2) % 5][y])
        a[0][0] ^= rc


def keccak256(data):
    rate = 136
    state = [[0] * 5 for _ in range(5)]
    padded = bytearray(data) + b'\x01'
    while len(padded) % rate:
        padded += b'\x00'
    padded[-1] |= 0x80
    for start in range(0, len(padded), rate):
        block = padded[start:start + rate]
        for i in range(rate // 8):
            state[i % 5][i // 5] ^= int.from_bytes(block[8 * i:8 * i + 8], 'little')
        keccak_f(state)
    return b''.join(state[i % 5][i // 5].to_bytes(8, 'little') for i in range(4))


def check_ethereum(address):
    if not re.fullmatch(r'0x[0-9a-fA-F]{40}', address):
        return 'not 0x and 40 hex characters'
    body = address[2:]
    digest = keccak256(body.lower().encode()).hex()
    want = ''.join(ch.upper() if ch.isalpha() and int(digest[i], 16) >= 8 else ch.lower()
                   for i, ch in enumerate(body))
    if body != want:
        return 'EIP-55 checksum does not match (should be 0x%s)' % want
    return None


# Filecoin: an f1 (secp256k1) mainnet address, 20 bytes and a blake2b checksum.
def check_filecoin(address):
    if not re.fullmatch(r'f1[a-z2-7]{39}', address):
        return 'not a mainnet f1 address'
    raw = base64.b32decode(address[2:].upper() + '=' * (-len(address[2:]) % 8))
    payload, checksum = raw[:20], raw[20:]
    if hashlib.blake2b(b'\x01' + payload, digest_size=4).digest() != checksum:
        return 'checksum does not match'
    return None


CHECKS = {
    'bitcoin': check_bitcoin,
    'ethereum': check_ethereum,
    'usdc': check_ethereum,
    'usdt': check_ethereum,
    'filecoin': check_filecoin,
}


def page_addresses():
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    found = dict(re.findall(r'id="address-([a-z]+)">([^<]*)</code>', html))
    return {coin: found.get(coin, '').strip() for coin in COINS}


# A logo may hold shapes and nothing else: no script, link, or anything
# loaded from elsewhere.
UNSAFE_SVG = re.compile(r'<script|<foreignObject|<image|<use|href|url\(|\son[a-z]+\s*=', re.I)


def logo_inner(coin):
    text = (ROOT / 'static' / 'coins' / ('%s.svg' % coin)).read_text(encoding='utf-8')
    if UNSAFE_SVG.search(text):
        raise ValueError('static/coins/%s.svg holds more than shapes' % coin)
    match = re.fullmatch(r'\s*<svg[^>]*viewBox="0 0 64 64"[^>]*>(.*)</svg>\s*', text, re.S)
    if not match:
        raise ValueError('static/coins/%s.svg is not one 64 by 64 <svg>' % coin)
    return match.group(1)


def qr_svg(coin, address):
    import segno
    border = 4
    qr = segno.make(address, error='h', micro=False)
    out = io.BytesIO()
    qr.save(out, kind='svg', border=border, dark='#000000', light='#ffffff',
            svgclass=None, lineclass=None, omitsize=True, title=COINS[coin])
    svg = out.getvalue().decode('utf-8').rstrip()
    assert svg.endswith('</svg>')
    # A white square over the middle 9 modules or so (an odd count, so it
    # sits on the module grid), the logo inside it with a module of margin.
    modules = qr.symbol_size(border=0)[0]
    plate = int(modules * 0.24) | 1
    at = border + (modules - plate) // 2
    logo = ('<rect x="%d" y="%d" width="%d" height="%d" rx="1.5" fill="#fff"/>'
            '<svg x="%d" y="%d" width="%d" height="%d" viewBox="0 0 64 64">%s</svg>'
            % (at, at, plate, plate, at + 1, at + 1, plate - 2, plate - 2, logo_inner(coin)))
    return (svg[:-len('</svg>')] + logo + '</svg>\n').encode('utf-8')


def main():
    write = '--write' in sys.argv[1:]
    failed = []

    # The checks must catch a bad address, or a pass means nothing.
    assert keccak256(b'').hex() == 'c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470'
    assert check_ethereum('0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed') is None
    assert check_ethereum('0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAeD') is not None
    assert check_bitcoin('bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4') is None
    assert check_bitcoin('bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t5') is not None

    addresses = page_addresses()
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    for coin, address in addresses.items():
        if not address:
            failed.append('%s: no address in index.html' % coin)
            continue
        problem = CHECKS[coin](address)
        if problem:
            failed.append('%s: %s %s' % (coin, address, problem))
        if address not in readme:
            failed.append('%s: README.md does not list %s' % (coin, address))

    try:
        import segno  # noqa: F401
    except ImportError:
        failed.append('QR codes not checked: install segno (python3 -m pip install segno)')
    else:
        for coin, address in addresses.items():
            if not address:
                continue
            path = ROOT / 'static' / 'qr' / ('%s.svg' % coin)
            want = qr_svg(coin, address)
            if write:
                path.write_bytes(want)
                print('wrote', path.relative_to(ROOT))
            elif not path.exists() or path.read_bytes() != want:
                failed.append('%s: %s is not the QR code of %s (run with --write)'
                              % (coin, path.relative_to(ROOT), address))

    for line in failed:
        print('FAIL', line)
    if failed:
        sys.exit(1)
    for coin, address in addresses.items():
        print('ok  ', coin, address)


if __name__ == '__main__':
    main()
