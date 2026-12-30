# Луковая маршрутизация Tor

Tor — низколатентная анонимная оверлейная сеть для TCP-приложений. Клиент
строит цепь из трёх релеев, шифрует каждую ячейку для каждого шага, а каждый
релей снимает только свой слой и передаёт остаток дальше. В репозитории
описан протокол в том виде, в каком он реализован в актуальном Tor (ветка
0.4.9, декабрь 2026): TLS-соединения, ячейки фиксированного размера, сборка
цепи через `CREATE2`/`EXTEND2` с ntor и ntorv3, relay-шифрование Counter
Galois Onion (CGO), консенсус директорий, выбор пути, управление перегрузкой,
Conflux и onion-сервисы версии 3.

![Анимация цепи Tor](images/onion-routing.gif)

*Анимированная схема (1200×675, монохром): Алиса строит трёхшаговую цепь
через Guard, Middle и Exit; relay-ячейки шифруются на каждый шаг, Боб
получает поток от Exit.*

## Документация

- [Полное руководство (русский)](docs/guide.ru.md) — справочник по протоколу:
  каналы, ячейки, сборка цепи, криптография, директории, onion-сервисы,
  безопасность.
- [Full guide (English)](docs/guide.en.md)
- [README in English](README.md)

## Изображения

| Файл | Описание |
|---|---|
| [`images/onion-routing.gif`](images/onion-routing.gif) | Анимированная схема цепи и relay-ячеек (монохром) |
| [`images/onion-routing-illustration.png`](images/onion-routing-illustration.png) · [SVG](images/onion-routing-illustration.svg) | Статичная обложка: трёхшаговая цепь и слои на каждом шаге |
| [`images/onion-routing-diagram.en.png`](images/onion-routing-diagram.en.png) · [SVG](images/onion-routing-diagram.en.svg) | Техническая схема на английском: формат ячейки, знания релеев, факты протокола |
| [`images/onion-routing-diagram.ru.png`](images/onion-routing-diagram.ru.png) · [SVG](images/onion-routing-diagram.ru.svg) | Техническая схема на русском |
| [`images/tor-browser-icon.svg`](images/tor-browser-icon.svg) | Официальная иконка Tor Browser на мониторах Алисы и Боба |

На мониторах Алисы и Боба используется иконка Tor Browser с
[Викисклада](https://commons.wikimedia.org/wiki/File:Tor-browser-icon.svg)
(CC0), переведённая в монохром для иллюстраций. Tor и Tor Browser —
товарные знаки The Tor Project.

## Протокол кратко

- **Путь по умолчанию:** 3 релея — Guard (входной), Middle, Exit — выбираются
  по консенсусу директорий. Guard закрепляется за клиентом на длительное
  время; один релей не встречается в цепи дважды, релеи одной семьи и одной
  подсети /16 исключаются.
- **Каналы:** TLS поверх TCP на ORPort релея (обычно 443 или 9001). Протокол
  канала версии 5 добавляет согласование padding'а.
- **Ячейки:** фиксированная ячейка занимает в канале 514 байт: CircID 4 байта,
  команда 1 байт, payload 509 байт. Ячейки переменной длины (VERSIONS, CERTS,
  AUTH_CHALLENGE, AUTHENTICATE, VPADDING) несут 2-байтовое поле длины.
- **Сборка цепи:** `CREATE2`/`CREATED2` с handshake ntor (Curve25519 +
  HMAC-SHA256) для первого шага, затем `EXTEND2`/`EXTENDED2` в ячейках
  `RELAY_EARLY` для Middle и Exit. Релеи согласуют ntorv3 (`Relay=4`,
  Curve25519 + SHA3-256) с дополнительными данными handshake для
  субпротоколов вроде управления перегрузкой.
- **Relay-шифрование:** начиная с Tor 0.4.9 шаги согласуют Counter Galois
  Onion (CGO, proposal 359) на AES-128 и POLYVAL для 509-байтового
  relay-payload. С Tor 0.4.9.15 (октябрь 2026) все релеи в консенсусе обязаны
  поддерживать CGO и согласование субпротоколов ntorv3; TAP-ключи удалены, а
  Tor 0.4.8 и старше больше не работают в сети.
- **Relay-ячейки:** открытый заголовок relay-ячейки — 11 байт (команда 1,
  Recognized 2, StreamID 2, Digest 4, Length 2), на данные потока остаётся до
  498 байт на ячейку. Устаревшее relay-шифрование "tor1" использовало
  AES-128-CTR и скользящий SHA-1 digest; CGO заменяет и шифр, и digest.
- **Управление потоком:** окна SENDME для цепи и потока, аутентифицированные
  SENDME (с 0.4.1.1) и RTT-ориентированное управление перегрузкой
  (proposal 324), согласуемое на каждом шаге. Conflux (proposal 329, с 0.4.8)
  распределяет трафик по двум цепям до одного Exit.
- **Onion-сервисы v3:** 56-символьные адреса `.onion` на основе ключа Ed25519;
  дескриптор хранится на релеях HSDir; цепи к Introduction Point и
  Rendezvous Point; итоговый путь клиент–сервис состоит из шести шагов.

## Источники

- [Спецификации Tor](https://spec.torproject.org/) — `tor-spec.txt`,
  `dir-spec.txt`, `rend-spec-v3.txt`, `guard-spec.txt`, `path-spec.txt`,
  `padding-spec.txt`, `cert-spec.txt`.
- Proposals: 271 (выбор guard-узлов), 321 (happy families), 324 (управление
  перегрузкой), 327 (proof of work для onion-сервисов), 329 (Conflux),
  332 (ntorv3), 359 (Counter Galois Onion).
- [Tor Project](https://www.torproject.org/) и
  [Support Portal](https://support.torproject.org/).

## Лицензия

[MIT](LICENSE)
