# Tor Onion Routing

Tor is a low-latency anonymity overlay for TCP applications. A client builds a
circuit of three relays, encrypts every cell once per hop, and each relay
removes only its own layer before forwarding the rest. This repository
documents the protocol as implemented in current Tor (the 0.4.9 series,
December 2026): TLS links, fixed-size cells, `CREATE2`/`EXTEND2` circuit
construction with ntor and ntorv3, Counter Galois Onion (CGO) relay
cryptography, directory consensus, path selection, congestion control,
Conflux, and version 3 onion services.

![Tor circuit animation](images/onion-routing.gif)

*Animated diagram (1200×675, monochrome): Alice builds a three-hop circuit
through Guard, Middle and Exit; relay cells are encrypted once per hop, and
Bob receives the stream from Exit.*

## Documentation

- [Full guide (English)](docs/guide.en.md) — protocol reference: links, cells,
  circuit construction, cryptography, directory, onion services, security.
- [Полное руководство (русский)](docs/guide.ru.md)
- [README на русском](README.ru.md)

## Images

| File | Description |
|---|---|
| [`images/onion-routing.gif`](images/onion-routing.gif) | Animated circuit and relay-cell diagram (monochrome) |
| [`images/onion-routing-illustration.png`](images/onion-routing-illustration.png) · [SVG](images/onion-routing-illustration.svg) | Static cover: three-hop circuit and per-hop layers |
| [`images/onion-routing-diagram.en.png`](images/onion-routing-diagram.en.png) · [SVG](images/onion-routing-diagram.en.svg) | Technical diagram, English: cell format, relay knowledge, protocol facts |
| [`images/onion-routing-diagram.ru.png`](images/onion-routing-diagram.ru.png) · [SVG](images/onion-routing-diagram.ru.svg) | Technical diagram, Russian |
| [`images/tor-browser-icon.svg`](images/tor-browser-icon.svg) | Official Tor Browser icon, used on Alice's and Bob's monitors |

Alice's and Bob's monitors display the Tor Browser icon taken from
[Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Tor-browser-icon.svg)
(CC0), converted to monochrome for the illustrations. Tor and Tor Browser are
trademarks of The Tor Project.

## Protocol at a glance

- **Default path:** 3 relays — Guard (entry), Middle, Exit — selected from the
  directory consensus. Guards are pinned across sessions; no relay appears
  twice, and relays from the same family or /16 subnet are excluded.
- **Links:** TLS over TCP on the relay's ORPort (commonly 443 or 9001). Link
  protocol version 5 adds padding negotiation.
- **Cells:** fixed-length cells are 514 bytes on the wire: 4-byte CircID,
  1-byte command, 509-byte payload. Variable-length cells (VERSIONS, CERTS,
  AUTH_CHALLENGE, AUTHENTICATE, VPADDING) carry a 2-byte length.
- **Circuit construction:** `CREATE2`/`CREATED2` with the ntor handshake
  (Curve25519 + HMAC-SHA256) to the first hop, then `EXTEND2`/`EXTENDED2` in
  `RELAY_EARLY` cells to add Middle and Exit. Relays negotiate ntorv3
  (`Relay=4`, Curve25519 + SHA3-256) with extra handshake data for
  subprotocols such as congestion control.
- **Relay cryptography:** since Tor 0.4.9, hops negotiate Counter Galois Onion
  (CGO, proposal 359) using AES-128 and POLYVAL over the 509-byte relay
  payload. Since Tor 0.4.9.15 (October 2026) all relays in the consensus are
  required to support CGO and ntorv3 subprotocol negotiation; TAP keys have
  been removed and Tor 0.4.8 and older no longer work on the network.
- **Relay cells:** an unencrypted relay header is 11 bytes (command 1,
  Recognized 2, StreamID 2, Digest 4, Length 2), leaving up to 498 bytes of
  stream data per cell. Legacy "tor1" relay crypto used AES-128-CTR with a
  running SHA-1 digest; CGO replaces both the cipher and the digest.
- **Flow control:** circuit and stream SENDME windows, authenticated SENDMEs
  (since 0.4.1.1), and RTT-based congestion control (proposal 324) negotiable
  per hop. Conflux (proposal 329, since 0.4.8) splits traffic across two
  circuits to the same Exit.
- **Onion services v3:** 56-character `.onion` addresses derived from an
  Ed25519 identity key; descriptor stored on HSDir relays; Introduction Point
  and Rendezvous Point circuits; the joined client–service path is six hops.

## References

- [Tor specifications](https://spec.torproject.org/) — `tor-spec.txt`,
  `dir-spec.txt`, `rend-spec-v3.txt`, `guard-spec.txt`, `path-spec.txt`,
  `padding-spec.txt`, `cert-spec.txt`.
- Proposals: 271 (guard selection), 321 (happy families), 324 (congestion
  control), 327 (onion-service proof of work), 329 (Conflux), 332 (ntorv3),
  359 (Counter Galois Onion).
- [Tor Project](https://www.torproject.org/) and
  [Support Portal](https://support.torproject.org/).

## License

[MIT](LICENSE)
