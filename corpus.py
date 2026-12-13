import csv
import hashlib
import io
import re
from html import unescape
from pathlib import Path

import requests

BASE = (
    "https://raw.githubusercontent.com/collab-uniba/Senti4SD/"
    "8a3467e9e8dbaa0af9343862aadc83a56a4668bc/"
    "Senti4SD_GoldStandard_and_DSM/Senti4SD_Train_Test_Partitions/"
)
FILES = {
    "train": ("train3098itemPOLARITY.csv", "67e52bb6f7cc2d23737412f196affbfc4b244e62781cb8dec0efe075940fe0cd"),
    "test": ("test1326itemPOLARITY.csv", "a828541a0d63ef61a35540e7ef88051edd712509a4a5acb54941fe1434a4cd75"),
}
CACHE = Path("data/senti4sd")


def prepare_text(text: str) -> str:
    text = re.sub(r"https?://\S+", "http", text)
    text = re.sub(r"(?<!\w)@[\w.-]+", "@user", text)
    return " ".join(text.split())


def read_split(split: str) -> list[tuple[str, str]]:
    name, checksum = FILES[split]
    path = CACHE / name
    data = path.read_bytes() if path.exists() else b""
    if hashlib.sha256(data).hexdigest() != checksum:
        try:
            response = requests.get(BASE + name, timeout=(5, 25))
            response.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError("Nie udało się pobrać Senti4SD. Sprawdź połączenie z GitHubem.") from exc
        data = response.content
        if hashlib.sha256(data).hexdigest() != checksum:
            raise RuntimeError("Niezgodna suma kontrolna pliku Senti4SD.")
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    rows = csv.reader(io.StringIO(data.decode("utf-8")), delimiter=";")
    return [(prepare_text(unescape(text)), label) for _, label, text in rows]


def unique_rows(rows: list[tuple[str, str]], excluded: set[str]) -> list[tuple[str, str]]:
    seen = excluded.copy()
    result = []
    for text, label in rows:
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            result.append((text, label))
    return result


def training_rows() -> list[tuple[str, str]]:
    return unique_rows(read_split("train"), set())


def test_rows() -> list[tuple[str, str]]:
    return unique_rows(read_split("test"), {text.casefold() for text, _ in training_rows()})
