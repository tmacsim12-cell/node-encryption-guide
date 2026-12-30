# Onion Routing — Encryption Through Nodes

[![English](https://img.shields.io/badge/lang-English-22d3ee)](#) [![Русский](https://img.shields.io/badge/lang-Русский-a78bfa)](README.ru.md)

An educational kit for students of networking and cryptography: **how Tor-style onion routing works**, explained from scratch.

You get accurate diagrams, an interactive browser visualization, a runnable Python demo built on real cryptographic primitives, and a full bilingual guide that explains every term.

![Onion routing animation](images/onion-routing.gif)

*Animated monochrome illustration (1200×675, 10.6 s): Alice's message travels through three relays, each peeling one layer. Static cover and detailed diagrams: see the table below.*

> **Main idea in one sentence:** Alice wraps her message in three encryption layers — one for each relay — and every relay can peel only its own layer, learning nothing but the next hop.

## What is inside

| Path | What it is |
|---|---|
| [`docs/guide.en.md`](docs/guide.en.md) | Full tutorial in English: glossary, step-by-step walkthrough, code review, security notes, exercises |
| [`docs/guide.ru.md`](docs/guide.ru.md) | Полное руководство на русском: глоссарий, пошаговый разбор, код, безопасность, упражнения |
| [`code/interactive/index.html`](code/interactive/index.html) | Interactive visualization (single file, no dependencies) — RU / EN toggle |
| [`code/onion_demo.py`](code/onion_demo.py) | Python simulation using X25519 + HKDF + ChaCha20-Poly1305 |
| [`code/generate_diagram.py`](code/generate_diagram.py) | Generates all SVG/PNG diagrams from code |
| [`images/onion-routing.gif`](images/onion-routing.gif) | Animated monochrome illustration: packet journey, layer peeling, Tor-icon monitors |
| [`code/generate_gif.py`](code/generate_gif.py) | Builds the GIF from SVG frames (needs `rsvg-convert` and Pillow) |
| [`images/onion-routing-illustration.png`](images/onion-routing-illustration.png) | Static cover illustration: 3 layers → 2 → 1 → plaintext |
| [`images/onion-routing-diagram.en.png`](images/onion-routing-diagram.en.png) | Detailed technical diagram (English) |
| [`images/onion-routing-diagram.ru.png`](images/onion-routing-diagram.ru.png) | Detailed technical diagram (Russian) |

## Quick start

### 1. Interactive visualization (nothing to install)

Open [`code/interactive/index.html`](code/interactive/index.html) in any modern browser. Press **Next step** or **Auto play** and watch the packet travel from Alice through Guard, Middle and Exit to Bob; each relay peels exactly one layer.

### 2. Python demo (real cryptography)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python code/onion_demo.py
```

The script shows: public keys of three relays, onion assembly (3 layers), layer-by-layer peeling with packet sizes, integrity check (a tampered packet is rejected), and a rogue node failing to open Guard's layer.

### 3. Regenerate the diagrams

```bash
python3 code/generate_diagram.py
```

Only the Python standard library is required. PNG export uses `rsvg-convert` if it is installed (SVG files are always produced).

### 4. Rebuild the animated GIF

```bash
python3 code/generate_gif.py            # build images/onion-routing.gif
python3 code/generate_gif.py --preview  # save test frames to /tmp
```

Requires `rsvg-convert` and Pillow (`pip install pillow`). All visuals are monochrome (black / white / grey, no neon), and Alice's and Bob's monitors display the Tor icon.

## How it works in 30 seconds

```
Alice                       Guard                    Middle                    Exit                     Bob
  │  G( M( E( msg ) ) )  →   │  M( E( msg ) )   →    │  E( msg )        →      │  msg               →     │
  │  encrypts 3 layers       │  peels layer 1        │  peels layer 2          │  peels layer 3           │  reads msg
  │  knows: all + text       │  knows: prev + Middle │  knows: prev + Exit     │  knows: prev + Bob+text  │  thinks sender = Exit
```

- **Guard** knows the sender (Alice) and the next hop (Middle), but not the destination or the text.
- **Middle** knows only its neighbours: Guard and Exit.
- **Exit** sees the plaintext and the receiver (Bob), but not Alice.
- **No single relay** sees both who sent the message and what it says.

## Documentation

- 🇬🇧 **[Full guide (English)](docs/guide.en.md)**
- 🇷🇺 **[Полное руководство (Russian)](docs/guide.ru.md)**
- 🇷🇺 [README на русском](README.ru.md)

## Security note

This repository is an **educational model**, not a replacement for Tor. It demonstrates the core idea of layered encryption; real Tor adds node certificates, the `CREATE`/`EXTEND` handshake, fixed three-hop circuits, guard rotation, directory authorities, congestion control and much more. See the “Security” section of the guide for what onion routing does and does not protect against.

## License

[MIT](LICENSE)
