# donate.p2plabs.xyz

The donation page of [P2P Labs](https://p2plabs.xyz): https://donate.p2plabs.xyz

## Addresses

| Coin | Network | Address |
| --- | --- | --- |
| Bitcoin (BTC) | Bitcoin | `bc1qd5pw3mmf9gadmhyj372natn4ydc96vz6j69rk5` |
| Ethereum (ETH) | Ethereum mainnet | `0x4175D9e207d46bf07aC03F8157da4fFe20054Edf` |
| USD Coin (USDC) | ERC-20 on Ethereum mainnet | `0x4175D9e207d46bf07aC03F8157da4fFe20054Edf` |
| Tether (USDT) | ERC-20 on Ethereum mainnet | `0x4175D9e207d46bf07aC03F8157da4fFe20054Edf` |
| Filecoin (FIL) | Filecoin | `f1rkkegzx532ankfcmfhvqt46aoyksfysb57nvcxq` |

## Changing an address

Change it in `index.html` and in the table above, then make the QR codes again and check them:

```bash
python3 -m pip install --require-hashes -r scripts/requirements.txt
python3 scripts/check.py --write
python3 scripts/check.py
```

## Hosting

GitHub Pages serves `main` at donate.p2plabs.xyz. Every push to `main` also publishes the page to [Distributed Press](https://distributed.press), which needs the `DISTRIBUTED_PRESS_TOKEN` secret.

Based on Hypha's [distributed-uncensorable-frontend](https://github.com/hyphacoop/distributed-uncensorable-frontend) (MIT).
