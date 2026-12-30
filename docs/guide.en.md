# Onion Routing: Encryption Through Nodes

*A study guide to onion routing for students and newcomers to network security and cryptography.*

[Русская версия](guide.ru.md) · [README](../README.md)

---

## Contents

1. [Who this guide is for](#1-who-this-guide-is-for)
2. [The core idea](#2-the-core-idea)
3. [Illustration and technical diagram](#3-illustration-and-technical-diagram)
4. [Glossary](#4-glossary)
5. [How it works step by step](#5-how-it-works-step-by-step)
6. [Code walkthrough](#6-code-walkthrough)
7. [Security: what is protected and what is not](#7-security-what-is-protected-and-what-is-not)
8. [Self-check exercises](#8-self-check-exercises)
9. [Further reading](#9-further-reading)

---

## 1. Who this guide is for

This guide is written for students and self-learners who:

- know what a byte, an IP address, a client and a server are;
- **do not** need any prior cryptography knowledge — every term is explained from scratch;
- want to understand how the Tor anonymity network works and why “encryption through a chain of nodes” works.

After reading it you will be able to explain the “Alice → Guard → Middle → Exit → Bob” scheme, read and run the demo code, and understand which threats onion routing protects against and which it does not.

---

## 2. The core idea

Imagine Alice wants to send Bob the note “Hi, Bob!” but does not want anyone to know **who** sent it or **what** it says. She puts the note into three envelopes:

1. an envelope for **Exit** (the exit relay) — containing the note for Bob;
2. an envelope for **Middle** (the middle relay) — containing the envelope for Exit;
3. an envelope for **Guard** (the guard relay) — containing the envelope for Middle.

Alice sends the outermost envelope to Guard. Each node can open **only its own envelope**, reads the address of the next hop, and forwards the rest:

```
Alice                Guard                Middle                Exit                 Bob
  │  G(M(E(text)))   →  │  M(E(text))      →   │  E(text)         →   │  text            →   │
  │  encrypts 3 layers  │  peels Guard layer  │  peels Middle layer  │  peels Exit layer    │  reads text
```

This “nesting doll” of encrypted layers is called an **onion**. Hence the name — **onion routing**.

**Key properties:**

| Property | What it means |
|---|---|
| Confidentiality | Intermediate relays cannot read the message content |
| Sender anonymity | Exit and Bob do not know that the real sender is Alice |
| Receiver anonymity | Guard and Middle do not know that the receiver is Bob |
| Separation of knowledge | No single relay knows both “who” and “what” |

> **Note:** onion routing protects not only content but also **metadata** (who talks to whom and when) — more precisely, it prevents any *single* node from assembling the full picture. It cannot eliminate metadata completely (see section 7).

---

## 3. Illustration and technical diagram

![Animation: packet journey through the nodes](../images/onion-routing.gif)

*Animation (monochrome, 10.6 s): Alice wraps the message in three layers, the packet travels through Guard, Middle and Exit, each relay peels its own layer, Bob receives the text. Alice's and Bob's monitors display the Tor icon.*

![Illustration: 3 layers → 2 → 1 → plaintext](../images/onion-routing-illustration.png)

*Static cover: Alice, Guard, Middle, Exit, Bob and the state of the onion at every stage.*

![Technical diagram](../images/onion-routing-diagram.en.png)

*Technical diagram (English): what each participant knows, the packet layout, and the nesting `G( M( E( message ) ) )`.*

Vector originals for slides/printing: [`onion-routing-illustration.svg`](../images/onion-routing-illustration.svg), [`onion-routing-diagram.en.svg`](../images/onion-routing-diagram.en.svg), [`onion-routing-diagram.ru.svg`](../images/onion-routing-diagram.ru.svg).

Legend used in the diagrams (everything is monochrome): layer 1 — white outline (Guard), layer 2 — light-grey outline (Middle), layer 3 — grey outline (Exit), a separate outline with text — plaintext. The sender's and receiver's monitors display the Tor icon.

---

## 4. Glossary

### 4.1. Network and participants

| Term | Definition |
|---|---|
| **Node** | A device or program connected to a network. Here: a participant that relays packets. |
| **Relay** | A node that receives an encrypted packet, peels its own layer and forwards the rest. Relays do not know the full route. |
| **Sender** | The party that creates the message and builds the onion. In examples — **Alice**. |
| **Recipient** | The party the message is addressed to. In examples — **Bob**. |
| **Hop** | One transfer of a packet from one node to the next. Three relays = three hops (plus delivery to the recipient). |
| **Circuit** | A pre-selected route of several relays used for all packets of a session. In our example: Guard → Middle → Exit. |
| **Guard node** (entry node) | The first relay in the circuit. It sees the sender and the next hop, but not the recipient or the text. |
| **Middle relay** | The second relay. It only knows its neighbours (Guard and Exit). |
| **Exit relay** | The last relay. It peels the final layer and sees the plaintext and the recipient. |
| **Onion proxy** | The client program on the user's computer that builds the onion and talks to the network (e.g. Tor Browser). |
| **Directory authorities** | Services publishing the list of known relays and their public keys. In the educational model this role is played by a simple public-key distribution. |

### 4.2. Cryptography

| Term | Definition |
|---|---|
| **Cryptography** | The science and practice of protecting information with mathematical transformations (encryption, authentication, signatures). |
| **Encryption / decryption** | Converting plaintext into unreadable ciphertext using a key and an algorithm, and back. |
| **Plaintext** | The original, readable data (“Hi, Bob!”). |
| **Ciphertext** | The output of encryption — bytes from which the text cannot be recovered without the key. |
| **Key** | A secret (or public) value that controls encryption. |
| **Key pair** | Two related keys: a **private** key (secret, known only to the owner) and a **public** key (can be shared with anyone). Whatever is encrypted with the public key can only be decrypted with the matching private key. |
| **Symmetric encryption** | Encryption where the same secret key is used for encryption and decryption. Fast; example — ChaCha20-Poly1305. |
| **Asymmetric encryption** | A scheme with a key pair (public/private). Onion routing uses its **key exchange** part (X25519) so that the parties obtain a shared secret. |
| **Hybrid encryption** | A combination: asymmetric key exchange (X25519) + a fast symmetric cipher (ChaCha20-Poly1305). This is how our demo code, TLS and Tor all work. |
| **Key exchange** | A protocol that lets two parties obtain a shared secret over a public channel. |
| **Shared secret** | The same secret value computed by both parties from their own keys; the encryption key is derived from it. |
| **X25519** | The Elliptic Curve Diffie–Hellman key-exchange algorithm on Curve25519. Keys are 32 bytes; standardised in RFC 7748. In the demo each relay has an X25519 pair. |
| **Ephemeral key** | A temporary key pair generated for one layer/session and then destroyed. It provides **forward secrecy**: compromising a long-term key does not reveal past sessions. In the code Alice generates a new ephemeral key for every layer. |
| **KDF / HKDF** | Key derivation function: turns a shared secret into a key of the required length (in the code — HKDF-SHA256, 32 bytes). |
| **Nonce** | A “number used once” (12 bytes in the code). Reusing a nonce with the same key breaks the cipher's security. |
| **AEAD** | Authenticated Encryption with Associated Data: guarantees not only confidentiality but also **integrity** — any modification of the ciphertext is detected. |
| **Authentication tag** | A short code (16 bytes in ChaCha20-Poly1305) attached to the ciphertext and verified during decryption. A tag mismatch means the packet was tampered with or corrupted. |
| **ChaCha20-Poly1305** | The ChaCha20 stream cipher combined with the Poly1305 authenticator; an AEAD standard, RFC 8439. Used in TLS, WireGuard and Tor-like systems. |
| **Encryption layer** | One “envelope” of the onion, encrypted with a specific relay's key. |
| **Onion** | The nested structure of several encryption layers: `G( M( E( message ) ) )`. |
| **Encapsulation** | Wrapping one message inside another (layer inside layer). Each relay unwraps one level. |
| **Packet** | A unit of data sent over the network. In the demo: `[ephemeral public key 32 B][nonce 12 B][ciphertext + 16 B tag]`. |
| **Header** | The service part of a packet visible to the network (in our model — the ephemeral key and nonce of a layer). |
| **Payload** | The content the packet carries: here, the next-hop address and the inner layer. |
| **Node authentication** | Verifying that a node really is who it claims to be (in real Tor — via node certificates/signatures; absent in the educational model). |
| **End-to-end encryption (E2EE)** | Encryption between sender and recipient so that even the Exit cannot read the data (e.g. HTTPS or Signal). |

### 4.3. Security and privacy

| Term | Definition |
|---|---|
| **Confidentiality** | Data content is inaccessible to outsiders. |
| **Anonymity** | Hiding who exactly performs an action (e.g. who sent a message). |
| **Metadata** | Data *about* a communication: who talks to whom, when, how much, how often. Often as sensitive as the content. |
| **Traffic analysis** | Studying metadata (packet sizes, timing, directions) to reveal information. |
| **Traffic correlation attack** | Matching traffic at the entrance and the exit of the network by timing/volume to link sender and receiver. |
| **Global passive adversary** | An attacker who sees all traffic in the network at once. Onion routing does **not** fully protect against one that can correlate entrance and exit. |
| **Malicious exit** | An exit relay controlled by an attacker. It sees plaintext unless the application uses end-to-end encryption. |
| **Sybil attack** | Creating many fake nodes to capture a large share of the network (e.g. both ends of a circuit). |
| **Guard discovery** | An attack that identifies the victim's guard relay in order to deanonymise them later. |
| **Forward secrecy** | The property that leaking a long-term key does not reveal previously recorded sessions (achieved with ephemeral keys). |

---

## 5. How it works step by step

### 5.1. Setup

1. Every relay has an **X25519 key pair** (private and public). The public keys of Guard, Middle and Exit are known to Alice (in real Tor they are published by the directory authorities).
2. Alice chooses the circuit **Guard → Middle → Exit** and knows the recipient — **Bob**.

### 5.2. Building the onion (on Alice's side)

Alice wraps the message **from the end of the route to the beginning**:

1. Generates an **ephemeral key pair for Exit**, computes the shared secret `X25519(ephemeral_private, Exit_public)`, derives a key with HKDF and encrypts `"Bob\0Hi, Bob!"` → **layer 3 — Exit**.
2. For **Middle**: a new ephemeral key, a shared secret with Middle's public key, HKDF, encrypts `"Exit\0<Exit_layer>"` → **layer 2 — Middle**.
3. For **Guard**: a new ephemeral key, a shared secret with Guard, HKDF, encrypts `"Middle\0<Middle_layer>"` → **layer 1 — Guard**.

Result: `G( M( E( Bob\0Hi, Bob! ) ) )`. From the outside only Guard's layer is visible.

### 5.3. Packet journey

| Step | Who | What happens | What is left inside | What this participant knows |
|---|---|---|---|---|
| 0 | **Alice** | Encrypts the message in 3 layers | `G(M(E(Hi, Bob!)))` | Full route, text, recipient |
| 1 | **Guard** | Receives 302 bytes, peels **layer 1 (outer)** with its private key, reads `Middle\0…`, forwards | `M(E(Hi, Bob!))` — 235 bytes | Came from Alice; next is Middle. **Does not know:** Exit, Bob, text |
| 2 | **Middle** | Receives 235 bytes, peels **layer 2 (middle)**, reads `Exit\0…` | `E(Hi, Bob!)` — 170 bytes | Came from Guard; next is Exit. **Does not know:** Alice, Bob, text |
| 3 | **Exit** | Receives 170 bytes, peels **layer 3 (final)**, sees `Bob\0Hi, Bob!` | `Hi, Bob!` — 106 bytes | Came from Middle; recipient Bob; text. **Does not know:** Alice |
| 4 | **Bob** | Receives plaintext from Exit | — | Believes the sender is Exit; Alice stays hidden |

> **Why the size shrinks:** each layer adds its own header (32 B ephemeral key + 12 B nonce + 16 B tag) and a service byte for the next-hop address. 302 → 235 → 170 → 106 bytes — exactly what you see in the interactive visualization and in the Python script output.

### 5.4. What a single relay sees

```text
Packet arriving at a relay:
┌──────────────────────┬──────────────┬─────────────────────────────────────┐
│ ephemeral public key │    nonce     │  ciphertext + authentication tag    │
│        32 bytes      │   12 bytes   │  (inside: next_hop + inner layer)   │
└──────────────────────┴──────────────┴─────────────────────────────────────┘
```

The relay tries to decrypt the packet with its private key. If the authentication tag matches, the layer is its own and inside it finds the next-hop address and the inner layer. If not, the packet is not addressed to it (or is corrupted) and it is dropped.

---

## 6. Code walkthrough

### 6.1. Repository layout

```text
node-encryption-guide/
├── README.md / README.ru.md          — short overview (EN / RU)
├── docs/
│   ├── guide.en.md                   — this guide
│   └── guide.ru.md                   — Russian guide
├── images/
│   ├── onion-routing.gif             — animated monochrome illustration
│   ├── onion-routing-illustration.svg/.png
│   ├── onion-routing-diagram.en.svg/.png
│   └── onion-routing-diagram.ru.svg/.png
└── code/
    ├── onion_demo.py                 — console demo (real cryptography)
    ├── generate_diagram.py           — static diagram generator
    ├── generate_gif.py               — animated GIF generator
    └── interactive/index.html        — interactive browser visualization
```

### 6.2. `code/onion_demo.py` — real cryptography

**Dependency:** `cryptography` (`pip install -r requirements.txt`). Uses `X25519PrivateKey`, `X25519PublicKey`, `HKDF(SHA-256)` and `ChaCha20Poly1305`.

| Function / class | Purpose |
|---|---|
| `derive_key(shared_secret)` | Derives a 32-byte key from the shared secret via HKDF-SHA256. |
| `class Relay` | A relay: holds an X25519 pair; `peel(packet)` tries to remove its layer. |
| `Relay.peel(packet)` | Parses `[eph_pub 32][nonce 12][ciphertext+tag]`, computes the shared secret, decrypts. Returns `None` on tag failure. |
| `wrap_layer(relay, inner, next_hop)` | Wraps `inner` in one layer: generates an ephemeral key, encrypts `next_hop + "\0" + inner`, returns the packet. |
| `build_onion(message, path, receiver_name)` | Builds the onion from the end of the route to the beginning: Exit → Middle → Guard. |
| `route(packet, network)` | Simulates forwarding: each node peels a layer until the packet reaches the recipient. Returns the final data and an event log. |
| `scenario_basic()` | Normal delivery: 3 layers → 2 → 1 → plaintext. |
| `scenario_tamper()` | Flipping one byte in the ciphertext → Guard drops the packet (AEAD integrity check). |
| `scenario_wrong_node()` | A rogue node `Rogue` tries to peel the outer layer → fails without Guard's private key. |

Run:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python code/onion_demo.py
```

Sample output (translated):

```text
[1] Node Guard received packet ade79beeab7db244… (302 bytes)
[1] Guard peeled its layer. Next hop: Middle. 235 bytes left, beginning: 901a41951f5d0b35…
[2] Node Middle received packet 901a41951f5d0b35… (235 bytes)
[2] Middle peeled its layer. Next hop: Exit. 170 bytes left, beginning: 54046738763457d2…
[3] Node Exit received packet 54046738763457d2… (170 bytes)
[3] Exit peeled its layer. Next hop: Bob. 106 bytes left, beginning: …
[3] Packet delivered to Bob in plaintext: 'Hi, Bob! This is a secret message through the onion network.'
```

### 6.3. `code/interactive/index.html` — interactive visualization

A single self-contained file: open it in any modern browser; no install or internet needed.

- **Next step** — run one script step (encrypt, travel, peel, deliver).
- **Auto play / Pause** — play the whole scenario automatically.
- **Reset** — start over.
- **Speed** — animation speed multiplier.
- **EN / RU** — switch interface and explanations language.
- The left panel shows what the current participant does, knows and does **not** know; the right panel is an event log with packet sizes (302 → 235 → 170 → 106 bytes).

How the code works: the `SEQUENCE` array describes the steps (`encrypt`, `travel`, `peel`, `deliver`); `runStep()` performs a step and updates the DOM; layers are nested `div` elements (`.shell.guard`, `.shell.middle`, `.shell.exit`) around the message pill. The lengths in the log are illustrative; real encryption is shown by `onion_demo.py`.

### 6.4. `code/generate_diagram.py` — diagrams from code

Generates `images/onion-routing-diagram.en.svg`, `onion-routing-diagram.ru.svg` and `onion-routing-illustration.svg`; if `rsvg-convert` is installed, it also exports PNGs. Run: `python3 code/generate_diagram.py`. Requires only the Python standard library (plus `rsvg-convert` for PNG). All diagrams are monochrome: layers differ by grey shade and padlock labels, Alice's and Bob's monitors contain the Tor icon, and relays are drawn as server racks.

### 6.5. `code/generate_gif.py` — animated GIF illustration

Builds `images/onion-routing.gif` (1200×675, 10.6 s, 12.5 fps, grayscale only). Every frame is drawn as SVG by `frame_svg(t)`, rasterised with `rsvg-convert` and assembled by Pillow into a GIF with a fixed grey palette (no flicker). Run: `python3 code/generate_gif.py`; save test frames to `/tmp`: `python3 code/generate_gif.py --preview`. Requires `rsvg-convert` and Pillow (`pip install pillow`).

---

## 7. Security: what is protected and what is not

### 7.1. What onion routing protects against

| Threat | Protected? | Explanation |
|---|---|---|
| ISP / Wi-Fi sees where you connect | Partially | It only sees the first node (Guard), not the final website or the content. Real Tor with bridges/obfs4 also hides the fact that Tor is used. |
| Intermediate relays read the content | Yes | Each relay sees only its own layer; plaintext is available only at Exit. |
| One relay learns both sender and receiver | Yes | Guard knows the sender but not the receiver; Exit knows the receiver but not the sender. |
| The destination website learns your IP | Yes | The site sees the Exit's IP, not yours. |
| Packet tampering in transit | Yes (AEAD) | Changing ciphertext breaks the authentication tag; the node drops the packet. |
| Fake layer / rogue node | Yes | Without the addressee's private key the layer cannot be opened. |

### 7.2. What it does NOT protect against

| Threat | Explanation |
|---|---|
| **Malicious Exit** | Exit sees plaintext unless the application uses end-to-end encryption (HTTPS, Signal). In Tor an Exit can read/modify plain HTTP traffic — always use HTTPS. |
| **Traffic correlation** | An adversary who sees traffic both at the entrance (near you) and at the exit (near the site) can link flows by timing and volume. |
| **Global passive adversary** | Someone who sees the whole network can often statistically link sender and receiver — an open problem of anonymous networks. |
| **Sybil attack / capturing both ends** | If the attacker controls both Guard and Exit, anonymity breaks. Tor mitigates this with node-selection constraints and guard rotation. |
| **Guard discovery** | Long-term observation of the entry node can help deanonymisation; Tor pins a guard node for a long period to make this harder. |
| **Application-level leaks** | Cookies, logging into accounts, banners, plugins, etc. reveal you regardless of the onion network. |
| **Active attacker on your device** | If your computer is compromised, no channel encryption will help. |

### 7.3. How the educational model differs from real Tor

- No node certificates or authentication; anyone could impersonate a relay.
- No `CREATE`/`EXTEND` protocol: Alice encrypts layers for all three nodes herself instead of extending the circuit hop by hop.
- No real network, queues, fixed-size cells (512 bytes in Tor) or timing-leak defences.
- The circuit always has three nodes; Tor also uses three by default but has guard nodes, bridges, etc.
- Forward secrecy in the model is only partial: relays' long-term keys stay fixed for the scenario.

---

## 8. Self-check exercises

1. **Why can't Guard read the message “Hi, Bob!”?**
2. **What does Middle learn from the packet?**
3. **Which participants (Alice, Guard, Middle, Exit, Bob) know the recipient — Bob?**
4. **Why does Alice wrap layers in the order Exit → Middle → Guard and not the other way round?**
5. **What happens if Guard and Exit are the same attacker?**
6. **Why do we need a nonce, and what happens if the same nonce is reused with the same key twice?**
7. **What role does the authentication tag play in ChaCha20-Poly1305?**
8. **Why is HTTPS to the website recommended even with perfect onion routing?**
9. **In `onion_demo.py`, swap Guard and Exit in `scenario_basic()` — what changes?**
10. **Why does the packet size in the demo shrink from 302 to 106 bytes?**

<details>
<summary>Answers</summary>

1. The message sits inside the Middle and Exit layers; Guard can only peel the outer layer (for which it holds the private half of the key). Inside the outer layer there is only the address of Middle and the next ciphertext.
2. That the packet came from Guard, that the next hop is Exit, and that it is time to peel the layer addressed to Middle. The text and Alice's identity are not available to it.
3. Alice (she builds the route), Exit (it sees `Bob\0…`), Bob himself (he receives the message), and partly anyone who saw the traffic from Exit to Bob. Guard and Middle do not know.
4. The message must first be wrapped in the innermost layer (for the last node — Exit), then wrapped in the Middle layer and finally in the outer Guard layer, so that Guard receives a parcel addressed to it.
5. Anonymity breaks: the attacker sees both the sender (as Guard) and the recipient plus text (as Exit). In real Tor this is a key threat mitigated by guard nodes and selection constraints.
6. The nonce makes encryption of every message unique even with the same key. Reusing a nonce with the same key in a stream AEAD cipher reveals the XOR of plaintexts and breaks integrity — never reuse a key/nonce pair.
7. The tag lets the receiver verify that the ciphertext was not modified and was produced by the key holder; if a byte is flipped, decryption fails and the node drops the packet (scenario 2).
8. Exit sees plaintext unless the application encrypts it itself. HTTPS/Signal provide end-to-end encryption, leaving Exit with only the fact that you connected to the site.
9. If you swap `guard` and `exit_node` in `path`, Alice builds the circuit with a different first/last node; participants swap roles: the former Exit becomes first and no longer sees the text, while the former Guard becomes last. Delivery and the log change accordingly.
10. Each layer adds a 32-byte ephemeral public key, a 12-byte nonce, a 16-byte tag and a service separator/address; when a layer is peeled, that service part is removed together with it.

</details>

---

## 9. Further reading

- D. Chaum. *Untraceable Electronic Mail, Return Addresses, and Digital Pseudonyms* (1981) — the idea of anonymous forwarding through a chain.
- M. Reed, P. Goldschlag, D. Morris. *Anonymous Connections and Onion Routing* (1998) — the original onion routing paper.
- R. Dingledine, N. Mathewson, P. Syverson. *Tor: The Second-Generation Onion Router* (2004) — the Tor architecture.
- RFC 7748 — *Elliptic Curves for Security* (X25519).
- RFC 8439 — *ChaCha20 and Poly1305 for IETF Protocols*.
- Tor Project: [specifications](https://spec.torproject.org/) and [documentation](https://community.torproject.org/).
- J.-P. Aumasson. *Serious Cryptography* — for a general understanding of AEAD and key exchange.
