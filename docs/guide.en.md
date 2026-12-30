# Tor: Protocol Reference

This document describes how Tor moves traffic across the network: link
connections between relays, cells, circuit construction, relay cryptography,
flow control, directory data, guard selection, and version 3 onion services.
It reflects Tor 0.4.9.x (December 2026), including the changes that removed TAP
and made Counter Galois Onion and congestion control mandatory on the live
network.

[Русская версия](guide.ru.md) · [README](../README.md)

---

## Contents

1. [Network model](#1-network-model)
2. [Link connections](#2-link-connections)
3. [Cells](#3-cells)
4. [Circuit construction](#4-circuit-construction)
5. [Relay cells and cryptography](#5-relay-cells-and-cryptography)
6. [Flow control and congestion control](#6-flow-control-and-congestion-control)
7. [Directory protocol](#7-directory-protocol)
8. [Path selection and guards](#8-path-selection-and-guards)
9. [Onion services v3](#9-onion-services-v3)
10. [Bridges and pluggable transports](#10-bridges-and-pluggable-transports)
11. [Security properties and limits](#11-security-properties-and-limits)
12. [Figures](#12-figures)
13. [References](#13-references)

---

## 1. Network model

Tor is an overlay of onion routers (ORs), each identified by a long-term
Ed25519 identity key and reachable at an ORPort, usually 443 or 9001. Clients
run an onion proxy (OP) inside the Tor process. The OP builds circuits of
relays and multiplexes TCP streams over them.

A default anonymous circuit has three hops:

- **Guard** (entry relay) — the only relay that sees the client's IP address.
  Clients keep a small, persistent set of guards instead of picking a new entry
  for every circuit.
- **Middle relay** — forwards cells between guard and exit. It sees neither the
  client's address nor the destination.
- **Exit relay** — decrypts the last layer, opens the TCP connection to the
  destination, and forwards bytes. It sees the traffic content unless the
  application uses its own end-to-end encryption such as TLS, and it does not
  see the client's IP address.

Directory authorities publish a signed consensus describing which relays are
running, their flags and bandwidth weights. Clients learn the network from the
consensus and microdescriptors rather than from any central server at runtime.
A second class of relays, bridges, is not listed in the public consensus and is
described in section 10.

Circuits are not limited to exit traffic. Directory fetches, onion service
introduction and rendezvous circuits, and single-hop connections to a
directory mirror or introduction point use the same cell and circuit machinery
with different end nodes.

## 2. Link connections

Two Tor instances communicate over a TLS connection on TCP. TLS provides
confidentiality, integrity and forward secrecy for the link; it is not the
onion encryption and is terminated at every relay.

Link protocol versions are negotiated in-band with a `VERSIONS` cell sent by
both sides immediately after the TLS handshake. Versions 1–5 are defined;
version 4 changed the circuit identifier field from 2 bytes to 4 bytes, and
version 5 added `PADDING_NEGOTIATE`. The payload of the first `VERSIONS` cell
is a list of supported version numbers.

A version 3 or later link performs responder authentication inside the Tor
protocol rather than trusting the TLS certificate alone:

1. The responder sends its TLS certificate plus a `CERTS` cell containing a
   link authentication certificate signed by its Ed25519 signing key, and an
   `Ed25519Id` certificate binding its identity.
2. The responder sends `AUTH_CHALLENGE`, a 32-byte random challenge, and
   `NETINFO` with its observed addresses and time.
3. The initiator replies with `CERTS`, then `AUTHENTICATE` using AuthType 3
   (`Ed25519-SHA256-RFC5705`). The authentication input is the `AUTH0003`
   structure, which includes the challenge, the responder's Ed25519 identity
   and signing keys, the initiator's TLS certificate digest and an RFC 5705
   exporter binding to the TLS session. AuthType 1
   (`RSA-SHA256-TLSSecret`) exists for legacy RSA identities.
4. Both sides send `NETINFO`. Mismatched clock or address information is
   logged; a relay drops the connection if the other side claims an address
   that does not match what it sees.

TLS session resumption and compression are disabled. Link connections are
kept alive with `PADDING` cells; a connection with no circuits may be dropped
after a keepalive period (five minutes by default).

## 3. Cells

All traffic on a link is carried in cells. Fixed-length cells are 514 bytes on
wire protocol v4 and v5:

| Field | Size | Notes |
|---|---|---|
| CircID | 4 bytes | 2 bytes on link protocol 1–3; 0 means no circuit |
| Command | 1 byte | cell type |
| Payload | 509 bytes | fixed, padded |

Variable-length cells add a 2-byte big-endian length after the command:
`CircID | Command | Length | Payload[Length]`. They are used for
`VERSIONS` (7), `VPADDING` (128), `CERTS` (129), `AUTH_CHALLENGE` (130),
`AUTHENTICATE` (131), and the reserved `AUTHORIZE` (132).

Fixed-length commands:

| Value | Command | Purpose |
|---|---|---|
| 0 | `PADDING` | link keepalive / padding |
| 1 | `CREATE` | legacy circuit creation (TAP) |
| 2 | `CREATED` | legacy reply |
| 3 | `RELAY` | end-to-end data and control |
| 4 | `DESTROY` | tear down a circuit |
| 5 | `CREATE_FAST` | non-forward-secret first-hop creation |
| 6 | `CREATED_FAST` | reply to `CREATE_FAST` |
| 8 | `NETINFO` | time and address exchange |
| 9 | `RELAY_EARLY` | relay cell used during circuit extension |
| 10 | `CREATE2` | extensible circuit creation |
| 11 | `CREATED2` | extensible reply |
| 12 | `PADDING_NEGOTIATE` | padding negotiation (link v5) |

Unknown command values cause the cell to be dropped. Fixed cells other than
relay cells are padded with zeros; `RELAY` and `RELAY_EARLY` payloads are
padded with random bytes so that ciphertext does not reveal cell boundaries
or data length.

## 4. Circuit construction

### 4.1 Path selection

For a normal exit circuit, the OP picks three relays from the consensus. It
never uses the same relay twice, never uses two relays in the same relay
family or the same IPv4 /16 subnet, and prefers relays with the `Fast` flag.
The first hop must be a relay flagged `Guard`; bridges can replace guards when
configured. Selection is weighted by consensus bandwidth and by the
bandwidth weights `Wgg`, `Wgm`, `Wgd`, `Wmg`, `Wmm`, `Wmd`, `Weg`, `Wem`,
`Wed` that compensate for the different roles. The exit must have the `Exit`
flag and must not have `BadExit`.

### 4.2 First hop: `CREATE2` and `CREATED2`

The OP opens a TLS connection to the guard if one does not already exist and
sends a `CREATE2` cell on a fresh circuit ID:

```
CREATE2:  HTYPE [2]  HLEN [2]  HDATA [HLEN]
           0x0002     ...       ntor client handshake
```

`HTYPE 0x0000` is the legacy TAP handshake (RSA, 1024-bit); it has been
removed from the network: since Tor 0.4.9.15 the consensus requires
`DESC_NO_TAP` and `MICRODESC_NO_TAP`, and TAP keys are no longer published.

`HTYPE 0x0002` is ntor. The client knows the guard's Ed25519 identity digest
`ID` (20 bytes in the ntor input) and its current Curve25519 onion key `B`
from the microdescriptor. It generates an ephemeral keypair `(x, X)` and
sends:

```
NODEID     ID digest of the server identity   [20]
KEYID      B, server Curve25519 public key    [32]
CLIENT_KP  X, client Curve25519 public key    [32]
```

The relay generates `(y, Y)` and computes:

```
secret_input = EXP(X,y) | EXP(X,b) | ID | B | X | Y | PROTOID
KEY_SEED     = HMAC-SHA256(t_key,  secret_input)
verify       = HMAC-SHA256(t_verify, secret_input)
auth_input   = verify | ID | B | Y | X | PROTOID | "Server"
AUTH         = HMAC-SHA256(t_mac, auth_input)
```

with `PROTOID = "ntor-curve25519-sha256-1"`. It replies in `CREATED2` with
`Y || AUTH`. The client computes the same values using `EXP(Y,x)` and
`EXP(B,x)`, checks `AUTH`, and rejects the circuit if either ECDH result is
the point at infinity. Both sides derive key material from `KEY_SEED` with
HKDF-SHA256 (KDF-RFC5869), using `m_expand` as the info string.

The first `HASH_LEN` bytes form the forward digest, the next 20 the backward
digest, followed by the 16-byte forward and backward cipher keys and a
20-byte nonce. The nonce is used as `KH` in hidden service handshakes; for
regular circuits the first 20 bytes of the expanded key material are used as
the forward digest.

ntor gives forward secrecy for circuit keys: a relay's onion key `b` can be
rotated, and old onion keys are kept for at least a week so that in-flight
extensions still work. The relay's identity key signs the descriptor that
contains `B`.

### 4.3 Extending: `EXTEND2` and `EXTENDED2`

The guard does not build the rest of the circuit itself; the OP drives every
hop. To add the middle relay, the OP sends a `RELAY_EARLY` cell whose relay
payload is a `RELAY_EXTEND2` command:

```
NSPEC [1]
  LSTYPE [1]  LSLEN [1]  LSPEC [LSLEN]   (repeated)
HTYPE [2]  HLEN [2]  HDATA [HLEN]        (the CREATE2 handshake for next hop)
```

Link specifiers describe how to reach the next relay: IPv4 address and port
(type 0), IPv6 address and port (type 1), legacy RSA identity fingerprint
(type 2), and Ed25519 identity (type 3). A relay receiving `EXTEND2` verifies
that the Ed25519 identity matches the one in the consensus if it knows it,
chooses a fresh circuit ID on its own connection to that relay, and forwards
the handshake in a `CREATE2` cell. When the next relay answers `CREATED2`,
the relay wraps that payload in a `RELAY_EXTENDED2` cell and sends it back
toward the OP. The OP repeats the procedure for the exit.

`RELAY_EARLY` cells limit circuit length. A relay that receives more than 8
outbound `RELAY_EARLY` cells on a circuit closes it, and any inbound
`RELAY_EARLY` is a protocol violation and closes the circuit immediately.
Clients must put `EXTEND`/`EXTEND2` inside `RELAY_EARLY`, and send the first
few non-first-hop relay cells that way as well to blur the circuit length.

`CREATE_FAST`/`CREATED_FAST` still exist for the first hop when the link's
TLS identity has already been authenticated, but `usecreatefast` is disabled
by default since Tor 0.3.1.1-alpha.

### 4.4 ntorv3 and subprotocols

Relays advertise protocol versions in their descriptors. `Relay=2` means ntor,
`Relay=3` adds IPv6 link specifiers, and `Relay=4` adds ntorv3 (proposal 332,
Tor 0.4.7.3-alpha and later). ntorv3 uses
`PROTOID = "ntor3-curve25519-sha3_256-1"`, SHA3-256, and a handshake that
carries an encrypted extensions block. The client can request subprotocols
and parameters in that block; the server confirms them in its reply. This is
how clients negotiate congestion control (proposal 324, `FlowCtrl`) and
relay cryptography (CGO) per hop. Since Tor 0.4.9.15 the consensus requires
`RELAY_NEGOTIATE_SUBPROTO` and `RELAY_CRYPT_CGO`, so clients may assume both
for every listed relay.

## 5. Relay cells and cryptography

### 5.1 Relay cell layout

A `RELAY` or `RELAY_EARLY` cell has the same 509-byte payload. Once decrypted
for one hop, the payload starts with an 11-byte header:

```
Relay command   [1]
Recognized      [2]   zero for the intended recipient
StreamID        [2]   zero for circuit-level commands
Digest          [4]
Length          [2]
Data            [Length]
Padding         [509 - 11 - Length]
```

`Length` may not exceed 498 bytes. StreamID is chosen by the OP and is unique
per stream on a circuit; stream 0 is reserved for circuit-level control.
Commands include `RELAY_BEGIN` (1), `RELAY_DATA` (2), `RELAY_END` (3),
`RELAY_CONNECTED` (4), `RELAY_SENDME` (5), `RELAY_EXTEND` (6),
`RELAY_EXTENDED` (7), `RELAY_TRUNCATE` (8), `RELAY_TRUNCATED` (9),
`RELAY_DROP` (10), `RELAY_RESOLVE` (11), `RELAY_RESOLVED` (12),
`RELAY_BEGIN_DIR` (13), `RELAY_EXTEND2` (14), `RELAY_EXTENDED2` (15).
Values 16–18 are reserved for UDP (proposal 339), 19–22 for Conflux
(proposal 329), 32–40 for hidden services, 41–42 for circuit padding, and
43–44 are `XON`/`XOFF` for congestion control.

### 5.2 Legacy relay crypto ("tor1")

Before CGO, each hop had two AES-128-CTR keystreams and two running digests:
`Kf`/`Df` forward and `Kb`/`Db` backward. A relay decrypting a cell XORs the
509-byte payload with its forward keystream. It then checks the `Recognized`
field (set to zero by whoever created the cell) and, if zero, recomputes the
4-byte digest as the first four bytes of the running digest over the payload
with the digest field zeroed. If the digest matches, the cell is addressed to
this hop; the payload is processed and the digest state advances. Otherwise
the cell is forwarded to the next hop, which applies its own keystream and
digest check. On the way back, relays apply their backward keystreams and
digests in the reverse order. A relay can therefore only decrypt the layer
belonging to it; every other layer remains uniform random bytes.

The relay digest in tor1 is SHA-1 for ordinary circuits. Hidden-service v3
circuits derived keys with the `HS_NTOR_KEY_EXPANSION_KDF_OUT_LEN` expansion
and used SHA3-256 digests and 256-bit AES keys for the service hop. Cell
padding is included in the digest.

### 5.3 Counter Galois Onion

Tor 0.4.9 introduced Counter Galois Onion (CGO, proposal 359) by Degabriele,
Melloni, Münch and Stam. CGO replaces the pair of AES-CTR streams and running
digests with a tweakable wide-block encryption scheme built from AES and
POLYVAL, with per-hop key material derived from the handshake. Its design
goals are better resistance to tagging and forgery attacks, better forward
secrecy, and a cleaner treatment of the relay cell as a unit. Hops negotiate
CGO through the ntorv3 subprotocol exchange; the transition completed in Tor
0.4.9.15, when authorities listed `RELAY_CRYPT_CGO` as required for relays.
Clients continue to interoperate with the older tor1 scheme only for hops
that have not negotiated CGO; on the current network that should not happen.

Encryption is still layered once per hop in the same outside-in order. The
important property is unchanged: only the guard sees the client's IP, only the
exit sees the destination, and no single relay holds keys for two hops.

## 6. Flow control and congestion control

Tor has separate windows for circuits and for streams.

Circuit-level flow control counts `RELAY_DATA` cells. Each endpoint starts
with a circuit window of 1000 cells and sends a `RELAY_SENDME` with
StreamID 0 for every 100 cells received, increasing the peer's window by 100.
Stream-level control works the same way with an initial window of 500 cells
and increments of 50, using the stream's StreamID. A sender that exhausts a
window must stop sending data until a `SENDME` arrives.

Since Tor 0.4.1.1-alpha, SENDMEs are authenticated: each carries a digest
derived from a running hash of the cells seen so far on the circuit or
stream, so a malicious hop cannot forge window updates to induce unbounded
queuing. The consensus parameters `sendme_emit_min_version` and
`sendme_accept_min_version` control which format is sent and accepted.

Fixed windows react slowly to congestion. Proposal 324 adds RTT-based
congestion control: endpoints measure round-trip time and use a congestion
window with slow start, congestion avoidance and backoff, negotiated per hop
with ntorv3 (`FlowCtrl=1`). The protocol adds `XON` and `XOFF` commands so a
receiver can pause and resume senders, and uses SENDMEs as acknowledgements
for the congestion window. On current relays this is negotiated together with
CGO.

Conflux (proposal 329, stable since 0.4.8) lets a client send traffic over two
independent circuits that end at the same exit, choosing the lower-latency
path or splitting traffic between them. The two legs are linked by
`CONFLUX_LINK`, `CONFLUX_SWITCH` and `CONFLUX_SWITCHED` relay cells (commands
19–22). Conflux is intended for performance and resilience to a single slow
circuit; it does not change the trust placed in the exit, which sees the same
traffic.

Link-level throttling and padding also exist. Relays limit how many cells
they queue per connection and drop connections that exceed limits; padding
cells hide traffic patterns at the cost of bandwidth.

## 7. Directory protocol

Directory authorities are a small set of semi-trusted servers, currently
around nine, each run by a different operator with a long-term identity key
and an offline signing key. Once per hour they exchange votes for a new
consensus. A vote contains every relay's descriptor hash, flags and measured
bandwidth, plus network parameters. The authorities run a majority voting
algorithm: each relay must be listed by a majority (or be a designated
authority relay), and flags are assigned by majority with special rules for
`Guard`, `Exit`, `BadExit`, `HSDir` and others. The resulting consensus is
signed by a majority of authorities; clients accept it only if it is signed by
enough authorities they know.

Relays upload server descriptors to authorities and directory caches. Clients
download the consensus and then the microdescriptors listed in it instead of
full descriptors. A microdescriptor carries only what clients need for path
selection and circuit building: Ed25519 identity, ntor onion key, family,
IPv4/IPv6 addresses, and exit policy summary. This keeps directory traffic
small and hides some relay details from clients.

Important consensus fields:

- **Flags**: `Authority`, `Exit`, `Fast`, `Guard`, `HSDir`, `Named`,
  `Stable`, `Running`, `Valid`, `V2Dir`, `BadExit`, `StaleDesc`.
  `Guard` is assigned to relays that are fast, stable and reachable and are
  likely to stay around; `HSDir` is assigned by a hash ring over relay
  identity and time period; `BadExit` marks exits that are believed to
  tamper with traffic.
- **Bandwidth weights**: multipliers derived from measured bandwidth that
  correct for the total bandwidth available in guard, middle and exit roles.
  `Wgg` is the weight of a guard chosen as guard, `Wgm` a guard chosen as
  middle, `Wgd` a guard chosen as exit, and similarly for `Wmg`, `Wmm`, `Wmd`,
  `Weg`, `Wem`, `Wed`.
- **Parameters**: required protocol versions, SENDME versions, shared random
  value, and other network-wide settings.

Consensus documents are valid for a limited period (typically three hours,
with new ones hourly); clients keep the last valid consensus and retry if
they cannot fetch a fresh one. Shared randomness is generated jointly by the
authorities each day and mixed into the consensus; onion service HSDir
selection and descriptors use it so that no single authority can predict or
steer where descriptors are stored.

## 8. Path selection and guards

Path selection follows `path-spec.txt`:

- A relay cannot appear twice in a circuit.
- Two relays from the same family cannot share a circuit. Families are
  declared either by listing members in `family` lines or, since proposal 321
  ("happy families"), by proving membership with a shared secret family key.
- No two relays in one circuit may be in the same IPv4 /16 subnet unless
  `EnforceDistinctSubnets` is disabled.
- Non-running or non-valid relays are avoided except where the spec permits
  them in middle or rendezvous positions.
- Relays are weighted by measured bandwidth and the position-specific
  consensus weights.

Entry guards defend against an adversary who controls a fraction `k/N` of the
network. If a client picked a fresh random entry for every circuit, the
probability that an adversary sees a given circuit would be `(k/N)^2` for a
three-hop circuit, and over `C` circuits the chance of seeing at least one
would approach 1. Instead, a client samples a small set of guards from the
consensus, tracks which guards actually work, and always uses one of a few
primary guards (three by default) for its first hop. The guard set is
persisted, confirmed after use, and rotated slowly, so an attacker must
compromise one of the client's guards rather than any relay in the network.
Guard selection follows proposal 271 and `guard-spec.txt`; it avoids guards
whose bandwidth or uptime look anomalous and filters out guards from the same
family or subnet.

## 9. Onion services v3

A version 3 onion service is reachable at a 56-character base32 `.onion`
address. The address encodes 35 bytes: a version byte (3), the 32-byte Ed25519
public identity key of the service, a 2-byte checksum and a 1-byte version
field in the display format. The service's identity private key stays offline;
it signs a time-limited signing key, which signs the descriptors and
certificates used online.

The service picks several introduction points (default 3, up to 20 in one
descriptor), builds a circuit to each, and registers itself using
`ESTABLISH_INTRO`. It then publishes a descriptor to the HSDir relays
responsible for the current time period. The descriptor lists the
introduction points, the service's short-term keys, and an encrypted inner
layer that only clients who know the address can decrypt. Descriptors rotate
each day by default and are located via a hash ring keyed by the service
identity and shared random value.

A client that wants to connect:

1. Fetches the descriptor from the responsible HSDir relays and decrypts the
   inner layer with keys derived from the `.onion` address.
2. Picks an introduction point and a rendezvous point, and builds a circuit
   to each.
3. Sends `INTRODUCE1` to the introduction point over the introduction
   circuit; the introduction point forwards it to the service. The request
   contains the rendezvous point's identity, a one-time key, and an encrypted
   handshake.
4. The service decrypts the request, builds its own circuit to the
   rendezvous point, and sends `RENDEZVOUS1` with its half of the handshake.
5. The rendezvous point joins the two three-hop circuits (`RENDEZVOUS2`).
   From then on the client and service communicate end to end through the
   joined circuit, six relay hops in total: a client-side three-hop circuit
   and a service-side three-hop circuit meeting at the rendezvous point.

End-to-end encryption between client and service uses a separate key exchange
(ntor-based, with Ed25519 authentication) inside the rendezvous handshake, so
even the rendezvous point cannot read application data. The service's
introduction points, HSDir relays and rendezvous point each learn only a
fragment of the metadata: introduction points see the client's introduction
circuit but not the rendezvous point; the rendezvous point sees two circuits
but not the service's identity; HSDirs see a descriptor but not who is
connecting.

Proof of work (proposal 327, `HiddenServicePoW`) is available to rate-limit
introduction requests under a flooding attack: the service can require
clients to solve a hash puzzle whose difficulty adapts to load. Client
authorization can require a client key, in which case unauthorized clients
cannot decrypt the descriptor inner layer.

## 10. Bridges and pluggable transports

A bridge is a relay that is not distributed in the public consensus. Users who
are blocked from reaching public relays obtain bridge addresses through a
separate channel (BridgeDB, email, or a distributed mechanism) and configure
them as entry nodes. Because bridges are not listed, a censoring middlebox
cannot simply block all known Tor IP addresses.

Often a bridge is reached through a pluggable transport: a client-side proxy
and matching server-side transport that disguise the connection as another
protocol. Common transports include obfs4 (random-looking traffic),
Snowflake (WebRTC peers), meek (domain fronting over HTTPS), and WebTunnel
(HTTPS website traffic). The Tor link protocol runs inside the transport, so
the cell and circuit layers are unchanged; only the way bytes reach the
bridge differs.

## 11. Security properties and limits

Tor aims to protect the relationship between the client's network address and
its destination, and the content of traffic in transit, against a local
network observer and a relay that is not the client's guard or exit. The
design tolerates a limited number of compromised relays as long as the
adversary does not control both ends of a circuit in a way that lets it
correlate timing and volume.

What each party sees:

- **Local network / ISP**: sees a TLS connection to a guard (or bridge
  transport). It learns that the user runs Tor, the guard's address, and
  timing and volume, unless a bridge transport hides the traffic pattern.
- **Guard**: sees the client's IP, the circuit's timing and volume, and the
  encrypted relay cells. It does not see destinations or content.
- **Middle**: sees the previous and next relays, timing and volume. It does
  not see the client, destination or content.
- **Exit**: sees the destination, timing and volume, and plaintext bytes for
  unencrypted protocols. It does not see the client's IP. HTTPS, SSH or
  other end-to-end encryption still protect content from the exit.
- **Destination**: sees the exit's IP, not the client's.

Tor does not protect against:

- a global passive adversary who can watch both the client's link and the
  exit link and correlate timing and volume;
- an adversary who controls both the guard and the exit, or who compromises
  the client's entry guard and a destination-side relay;
- application-layer leaks: cookies, accounts, browser fingerprinting, DNS
  requests made outside Tor, or an application that talks directly to the
  internet;
- traffic confirmation and website fingerprinting, which can identify pages
  from encrypted traffic patterns even without decryption;
- denial of service, and attacks on the Tor network itself such as Sybil
  relays or DDoS against authorities and exits (mitigations exist, but the
  network is not immune).

Tor also does not hide that the client is using Tor from the local network
unless a pluggable transport is used; and it provides no guarantee that a
relay will not log or tamper with traffic it handles. Relays are run by
volunteers and are not audited.

## 12. Figures

![Tor circuit animation](../images/onion-routing.gif)

*Animated: a three-hop circuit through Guard, Middle and Exit. The client
builds the circuit with `CREATE2`/`EXTEND2`; each relay removes its own layer
and forwards the relay cell. The monitors show the Tor Browser icon.*

![Technical diagram (English)](../images/onion-routing-diagram.en.png)

*Fixed cell format, what each relay knows, and protocol facts. SVG source:
[`onion-routing-diagram.en.svg`](../images/onion-routing-diagram.en.svg).*

![Cover illustration](../images/onion-routing-illustration.png)

*Static cover illustration. SVG source:
[`onion-routing-illustration.svg`](../images/onion-routing-illustration.svg).*

Russian diagram: [`onion-routing-diagram.ru.png`](../images/onion-routing-diagram.ru.png).

The Tor Browser icon on the monitors is taken from
[Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Tor-browser-icon.svg)
(CC0) and converted to monochrome. Tor and Tor Browser are trademarks of The
Tor Project, Inc.; their use here is illustrative and does not imply
endorsement.

## 13. References

- [Tor specifications](https://spec.torproject.org/): `tor-spec.txt`,
  `dir-spec.txt`, `rend-spec-v3.txt`, `guard-spec.txt`, `path-spec.txt`,
  `padding-spec.txt`, `cert-spec.txt`, `control-spec.txt`.
- Proposals: 271 (guard selection), 321 (happy families), 324 (congestion
  control), 327 (onion-service proof of work), 329 (Conflux), 332 (ntorv3),
  359 (Counter Galois Onion).
- Tor source tree and ChangeLog, release 0.4.9.18 (December 2026).
- [Tor Project](https://www.torproject.org/) and
  [Support Portal](https://support.torproject.org/).

[License](../LICENSE) · [README](../README.md)
