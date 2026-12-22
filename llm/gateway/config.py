import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from .prompts import identity


@dataclass(frozen=True)
class Profile:
    model: str
    revision: str
    filename: str
    sha256: str
    license: str
    second_filename: Optional[str] = None
    second_sha256: Optional[str] = None

    @property
    def path(self):
        return Path("llm/models") / self.filename


PROFILES = {}
for line in (Path(__file__).parents[1] / "profiles.tsv").read_text().splitlines():
    name, *fields = line.split("\t")
    PROFILES[name] = Profile(*fields)
DEFAULT = PROFILES["0.5b"]
MODEL_PATH = DEFAULT.path
BUILD = "b11429"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    backend: str = "http://127.0.0.1:18081"
    model: str = DEFAULT.model
    revision: str = DEFAULT.revision
    sha256: str = DEFAULT.sha256
    quantization: str = "Q4_K_M"
    threads: int = Field(2, ge=1, le=256)
    context: int = Field(2048, ge=256, le=131072)
    slots: int = Field(1, ge=1, le=16)
    timeout: float = Field(180, gt=0, le=3600)
    metrics: Path = Path("benchmarks/results/llm/events.jsonl")
    # Only supply a PID if the server is in the same host PID namespace.
    pid: Optional[int] = Field(None, gt=0)
    api_key: Optional[SecretStr] = Field(None, min_length=24)
    nats_enabled: bool = False
    cache_prompt: bool = False
    prompt_profile: Literal["generic", "industrial"] = "generic"
    hardware: Optional[str] = None

    @classmethod
    def for_profile(cls, name, **kwargs):
        if name not in PROFILES:
            raise ValueError("Unknown LLM_PROFILE. Select 0.5b, 3b or 7b.")
        p = PROFILES[name]
        return cls(model=p.model, revision=p.revision, sha256=p.sha256, **kwargs)

    @classmethod
    def from_env(cls):
        values = {key: os.environ["LLM_" + key.upper()] for key in cls.model_fields
                  if "LLM_" + key.upper() in os.environ}
        if "LLM_PROFILE" in os.environ:
            if {"model", "revision", "sha256", "quantization"}.intersection(values):
                raise ValueError("Clear manual model overrides before selecting a profile")
            return cls.for_profile(os.environ["LLM_PROFILE"], **values)
        return cls(**values)

    @model_validator(mode="after")
    def check(self):
        url = urlsplit(self.backend)
        if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
                or url.query or url.fragment or url.path not in ("", "/") or url.port == 0):
            raise ValueError("Set LLM_BACKEND to an HTTP origin without credentials")
        if self.context % (256 * self.slots):
            raise ValueError("Use a multiple of 256 tokens per slot")
        if not re.fullmatch("[a-f0-9]{64}", self.sha256):
            raise ValueError("Expected a SHA-256 digest")
        for p in PROFILES.values():
            pinned = (self.model, self.revision, self.quantization) == (p.model, p.revision, "Q4_K_M")
            if pinned != (self.sha256 == p.sha256):
                raise ValueError("Check the model ID, revision, quantization and digest together")
        return self

    @property
    def alias(self):
        return f"sha-{self.sha256}-t{self.threads}-c{self.context}-p{self.slots}"

    def metadata(self):
        metadata = dict(**identity(self.prompt_profile), model=self.model, revision=self.revision, quantization=self.quantization,
                    sha256=self.sha256, threads=self.threads, threads_batch=self.threads,
                    context=self.context, slots=self.slots, context_per_slot=self.context // self.slots,
                    runtime=BUILD, batch=512, ubatch=256, gpu_layers=0, cache_prompt=self.cache_prompt,
                    hardware=self.hardware)
        for profile in PROFILES.values():
            if profile.sha256 == self.sha256 and profile.second_sha256:
                metadata["second_sha256"] = profile.second_sha256
        return metadata
