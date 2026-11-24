import pytest

from open_english_infra.stack import StackConfig, StorageProvider, build


class FakeConfig(dict):
    def get(self, key, default=None):
        return super().get(key, default)


def test_defaults_to_no_storage():
    config = StackConfig.from_pulumi(FakeConfig())
    assert config.storage_provider is StorageProvider.NONE
    assert config.media_bucket == "open-english-media"


def test_reads_provider_and_bucket():
    config = StackConfig.from_pulumi(FakeConfig(storageProvider="r2", mediaBucket="oe-audio"))
    assert config == StackConfig(StorageProvider.R2, "oe-audio")


def test_rejects_unknown_provider():
    with pytest.raises(ValueError, match="storageProvider"):
        StackConfig.from_pulumi(FakeConfig(storageProvider="gcs"))


def test_real_storage_is_not_written_yet():
    with pytest.raises(NotImplementedError):
        build(StackConfig(StorageProvider.S3))
