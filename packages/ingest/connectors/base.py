from collections.abc import Iterator
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel


class RawRecord(dict[str, Any]):
    pass


class Connector(Protocol):
    source_key: str

    def fetch(self, since: datetime) -> Iterator[RawRecord]: ...

    def normalize(self, raw: RawRecord) -> list[BaseModel]: ...
