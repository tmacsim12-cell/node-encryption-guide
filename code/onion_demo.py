#!/usr/bin/env python3
"""
onion_demo.py — учебная демонстрация луковой маршрутизации (onion routing)
на реальных криптографических примитивах.

Что происходит:
  1. У каждого релея (Guard, Middle, Exit) есть пара ключей X25519.
  2. Алиса строит цепочку (circuit) из трёх релеев и «заворачивает» сообщение
     в три слоя шифрования (ChaCha20-Poly1305).
  3. Каждый релей снимает ТОЛЬКО свой слой (расшифровывает своим приватным
     ключом), узнаёт адрес следующего прыжка и передаёт пакет дальше.
  4. Exit снимает последний слой и видит открытый текст для Боба.

Важно: это упрощённая учебная модель. Настоящий Tor использует
сертификаты узлов, протокол CREATE/EXTEND, аутентификацию и многое другое.

Зависимости:
  pip install cryptography
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

INFO = "\033[36m"      # голубой  — служебная информация
OK = "\033[32m"        # зелёный  — успех
WARN = "\033[33m"      # жёлтый   — внимание
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def derive_key(shared_secret: bytes) -> bytes:
    """Из общего секрета выводим 32-байтовый ключ для ChaCha20-Poly1305."""
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"onion-demo-hop-key-v1",
    ).derive(shared_secret)


def short(data: bytes, n: int = 8) -> str:
    """Короткая hex-запись байтов для вывода в консоль."""
    return data[:n].hex() + "…"


# ---------------------------------------------------------------------------
# Релей (узел сети)
# ---------------------------------------------------------------------------

@dataclass
class Relay:
    name: str
    private_key: X25519PrivateKey = field(default_factory=X25519PrivateKey.generate)

    @property
    def public_key(self) -> X25519PublicKey:
        return self.private_key.public_key()

    @property
    def public_bytes(self) -> bytes:
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )

    def peel(self, packet: bytes) -> Optional[bytes]:
        """
        Релей пытается снять свой слой.

        Формат пакета: [одноразовый публичный ключ отправителя (32 байта)]
                       [nonce (12 байт)]
                       [шифротекст + тег аутентификации (16 байт)]
        Возвращает расшифрованное содержимое или None, если пакет не для
        этого релея (или повреждён).
        """
        if len(packet) < 32 + 12 + 16:
            return None
        eph_pub_bytes, nonce, ciphertext = packet[:32], packet[32:44], packet[44:]
        try:
            eph_pub = X25519PublicKey.from_public_bytes(eph_pub_bytes)
            shared = self.private_key.exchange(eph_pub)
            key = derive_key(shared)
            return ChaCha20Poly1305(key).decrypt(nonce, ciphertext, None)
        except Exception:
            return None


# ---------------------------------------------------------------------------
# Отправитель (Алиса)
# ---------------------------------------------------------------------------

def wrap_layer(relay: Relay, inner: bytes, next_hop: Optional[str]) -> bytes:
    """
    Заворачивает `inner` в один слой шифрования, адресованный `relay`.

    Внутри слоя лежит: next_hop (адрес следующего узла или получателя)
                       + полезная нагрузка (следующий слой).
    """
    eph_priv = X25519PrivateKey.generate()
    shared = eph_priv.exchange(relay.public_key)
    key = derive_key(shared)

    eph_pub_bytes = eph_priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    nonce = os.urandom(12)

    hop_info = (next_hop or "").encode() + b"\x00" + inner
    ciphertext = ChaCha20Poly1305(key).encrypt(nonce, hop_info, None)
    return eph_pub_bytes + nonce + ciphertext


def build_onion(
    message: bytes,
    path: list[Relay],
    receiver_name: str,
) -> bytes:
    """
    Строит многослойный «лук»: Exit -> Middle -> Guard.
    Внутри каждого слоя лежит адрес следующего прыжка и вложенный слой.
    """
    payload = message
    # Заворачиваем с конца маршрута к началу.
    for i in range(len(path) - 1, -1, -1):
        relay = path[i]
        next_hop = path[i + 1].name if i + 1 < len(path) else receiver_name
        payload = wrap_layer(relay, payload, next_hop)
    return payload


# ---------------------------------------------------------------------------
# Сеть: пересылка пакета по цепочке
# ---------------------------------------------------------------------------

def route(
    packet: bytes,
    network: dict[str, Relay],
    sender_name: str = "Alice",
) -> tuple[bytes, list[str]]:
    """
    Имитирует пересылку пакета по сети.
    Возвращает (итоговый_пакет_у_получателя, журнал_событий).
    """
    log: list[str] = []
    node_name = "Guard"
    current = packet
    step = 0

    while True:
        step += 1
        relay = network[node_name]
        log.append(
            f"{INFO}[{step}] Узел {BOLD}{relay.name}{RESET}{INFO} получил пакет "
            f"{short(current, 16)} ({len(current)} байт){RESET}"
        )

        peeled = relay.peel(current)
        if peeled is None:
            log.append(
                f"{WARN}[{step}] {relay.name}: не удалось снять слой — "
                f"пакет не для этого узла или повреждён. Пакет отброшен.{RESET}"
            )
            return b"", log

        next_name_bytes, inner = peeled.split(b"\x00", 1)
        next_name = next_name_bytes.decode()

        log.append(
            f"{OK}[{step}] {relay.name} снял свой слой. "
            f"Следующий прыжок: {BOLD}{next_name}{RESET}{OK}. "
            f"Внутри осталось {len(inner)} байт, начало: {short(inner, 12)}{RESET}"
        )

        if next_name in network:
            node_name = next_name
            current = inner
            continue

        # Дошли до получателя (не релей).
        log.append(
            f"{OK}[{step}] Пакет доставлен получателю {BOLD}{next_name}{RESET}{OK} "
            f"в открытом виде: {inner.decode(errors='replace')!r}{RESET}"
        )
        return inner, log


# ---------------------------------------------------------------------------
# Сценарии
# ---------------------------------------------------------------------------

def banner() -> None:
    print(f"{BOLD}{'=' * 72}{RESET}")
    print(f"{BOLD}  ЛУКОВАЯ МАРШРУТИЗАЦИЯ: демонстрация шифрования через ноды{RESET}")
    print(f"{BOLD}{'=' * 72}{RESET}\n")


def scenario_basic() -> None:
    guard, middle, exit_node = Relay("Guard"), Relay("Middle"), Relay("Exit")
    network = {r.name: r for r in (guard, middle, exit_node)}
    message = "Привет, Боб! Это секретное сообщение через луковую сеть.".encode()

    print(f"{BOLD}Сценарий 1. Обычная доставка{RESET}\n")
    print("Публичные ключи релеев (их знают все):")
    for r in (guard, middle, exit_node):
        print(f"  {r.name:7s} pub = {r.public_bytes.hex()[:32]}…")
    print()

    onion = build_onion(message, [guard, middle, exit_node], "Bob")
    print(f"Алиса построила «лук»: {len(onion)} байт, начало: {short(onion, 24)}")
    print(f"{DIM}Структура (снаружи внутрь): Guard( Middle( Exit( Bob + текст ) ) ){RESET}\n")

    _, log = route(onion, network)
    for line in log:
        print(line)
    print()


def scenario_tamper() -> None:
    guard, middle, exit_node = Relay("Guard"), Relay("Middle"), Relay("Exit")
    network = {r.name: r for r in (guard, middle, exit_node)}
    message = b"Tamper test"

    print(f"{BOLD}Сценарий 2. Подмена байта в пакете (целостность){RESET}\n")
    onion = bytearray(build_onion(message, [guard, middle, exit_node], "Bob"))
    onion[-1] ^= 0x01  # меняем один бит в шифротексте

    _, log = route(bytes(onion), network)
    for line in log:
        print(line)
    print()

    print(f"{DIM}ChaCha20-Poly1305 — аутентифицированное шифрование: любое изменение "
          f"пакета обнаруживается по тегу аутентификации, и узел отбрасывает пакет.{RESET}\n")


def scenario_wrong_node() -> None:
    """Пакет, адресованный Guard, пытается открыть посторонний узел."""
    guard, middle, exit_node = Relay("Guard"), Relay("Middle"), Relay("Exit")
    rogue = Relay("Rogue")

    print(f"{BOLD}Сценарий 3. Посторонний узел не может прочитать чужой слой{RESET}\n")
    onion = build_onion(b"secret", [guard, middle, exit_node], "Bob")
    result = rogue.peel(onion)
    print(f"{WARN}Rogue пытается снять внешний слой: "
          f"{'успех' if result is not None else 'не удалось (ожидаемо)'}{RESET}")
    print(f"{DIM}Без приватного ключа Guard расшифровать внешний слой невозможно.{RESET}\n")


def main() -> None:
    banner()
    scenario_basic()
    scenario_tamper()
    scenario_wrong_node()


if __name__ == "__main__":
    main()
