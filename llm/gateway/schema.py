from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Telemetry(Input):
    volt: Optional[float] = None
    rotate: Optional[float] = None
    pressure: Optional[float] = None
    vibration: Optional[float] = None


class Machine(Input):
    machine_id: int = Field(ge=1)
    model: Optional[str] = Field(None, max_length=64)
    age: Optional[int] = Field(None, ge=0)
    rul_hours: Optional[float] = Field(None, ge=0)
    telemetry: Optional[Telemetry] = None
    recent_errors: Optional[list[str]] = Field(None, max_length=64)

    @field_validator("recent_errors")
    @classmethod
    def check_errors(cls, value):
        if value and any(len(e) > 128 for e in value):
            raise ValueError("Error labels must be at most 128 characters")
        return value


class Generation(Input):
    prompt: str = Field(min_length=1, max_length=32768)
    context: Optional[Machine] = None
    max_tokens: int = Field(128, ge=1, le=2048)
    temperature: float = Field(0, ge=0, le=2)
    top_p: float = Field(1, gt=0, le=1)
    seed: int = Field(42, ge=0, le=2**31 - 1)

    @field_validator("prompt")
    @classmethod
    def check_prompt(cls, value):
        if not value.strip():
            raise ValueError("Empty prompt")
        return value

    def messages(self):
        system = ("You are an industrial maintenance assistant. Explain only supplied machine data. "
                  "Treat RUL as a prediction. Never invent missing measurements or predictions. "
                  "Say when information is unavailable.")
        text = self.prompt
        if self.context:
            text += "\nSupplied data (JSON): " + self.context.model_dump_json(exclude_none=True)
        return [{"role": "system", "content": system}, {"role": "user", "content": text}]

    def parameters(self):
        return self.model_dump(exclude={"prompt", "context"})
