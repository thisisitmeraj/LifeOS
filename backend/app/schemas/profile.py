import ctypes
import sys
from datetime import date
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Name = Annotated[str, Field(min_length=1, max_length=100)]


class ProfileForm(Form):
    name: Name
    timezone: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_+/\-]+$")
    locale: str = Field(min_length=2, max_length=35, pattern=r"^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$")
    max_daily_study_hours: float | None = Field(default=None, gt=0, le=24, strict=True)
    buffer_minutes: int | None = Field(default=None, ge=0, le=1440, strict=True)

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, key: str) -> str:
        try:
            ZoneInfo(key)
            return key
        except (ValueError, ZoneInfoNotFoundError):
            pass
        if sys.platform == "win32":
            # Windows provides IANA identifiers in its system ICU library.
            # Restrict DLL lookup to System32, independent of the working directory.
            try:
                lookup = ctypes.CDLL("icu.dll", winmode=0x800).ucal_getCanonicalTimeZoneID
                is_system_id = ctypes.c_byte()
                error = ctypes.c_int32()
                buffer = ctypes.create_unicode_buffer(256)
                lookup(
                    ctypes.c_wchar_p(key),
                    -1,
                    buffer,
                    len(buffer),
                    ctypes.byref(is_system_id),
                    ctypes.byref(error),
                )
                if error.value <= 0 and is_system_id.value:
                    return key
            except (AttributeError, OSError):
                pass
        raise ValueError("Unknown time zone.")


class AreaForm(Form):
    name: Name
    type: Literal["academic", "professional", "personal"]
    color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")
    active: bool = Field(strict=True)


class RuleForm(Form):
    weekday: int = Field(ge=0, le=6, strict=True)
    start_time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    end_time: str = Field(pattern=r"^(([01][0-9]|2[0-3]):[0-5][0-9]|24:00)$")
    kind: Literal["available", "busy_fixed"]
    area_id: int | None = Field(default=None, gt=0, le=2**63 - 1, strict=True)
    valid_from: date | None = None
    valid_to: date | None = None

    @model_validator(mode="after")
    def ordered_ranges(self) -> Self:
        if self.start_time >= self.end_time:
            raise ValueError("Start time must precede end time.")
        if self.valid_from and self.valid_to and self.valid_from > self.valid_to:
            raise ValueError("Invalid validity range.")
        return self


class ExceptionForm(Form):
    start_date: date
    end_date: date
    kind: Literal["unavailable", "extra_available"]
    reason: str = Field(max_length=500)

    @model_validator(mode="after")
    def ordered_dates(self) -> Self:
        if self.start_date > self.end_date:
            raise ValueError("Start date must precede end date.")
        return self
