"""The stack's shape: configuration, and what each piece will become.

Planned resources (ARCHITECTURE.md, "Deployment"): a PostgreSQL database, the API's container service, the static
web build on a CDN, and an object store for audio and video (S3 or Cloudflare R2). Only the configuration is real
today; each resource arrives with its provider package once the hosting decision is made.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

import pulumi

DEFAULT_BUCKET = "free-english-media"


class StorageProvider(StrEnum):
    NONE = "none"
    S3 = "s3"
    R2 = "r2"


class ConfigSource(Protocol):
    def get(self, key: str) -> str | None: ...


@dataclass(frozen=True, slots=True)
class StackConfig:
    storage_provider: StorageProvider = StorageProvider.NONE
    media_bucket: str = DEFAULT_BUCKET

    @classmethod
    def from_pulumi(cls, config: ConfigSource) -> StackConfig:
        provider = config.get("storageProvider") or StorageProvider.NONE.value
        try:
            storage = StorageProvider(provider)
        except ValueError:
            raise ValueError(f"storageProvider must be one of {[p.value for p in StorageProvider]}, got {provider!r}")
        return cls(storage_provider=storage, media_bucket=config.get("mediaBucket") or DEFAULT_BUCKET)


def build(config: StackConfig) -> None:
    """Declare the stack. With no storage provider it only exports the configuration."""
    if config.storage_provider is not StorageProvider.NONE:
        raise NotImplementedError(f"the {config.storage_provider} media store is not written yet (pending decision)")
    pulumi.export("storageProvider", config.storage_provider.value)
    pulumi.export("mediaBucket", config.media_bucket)
