"""Strict request and response schemas for allowlisted desktop actions."""

from typing import Literal, TypeAlias

from pydantic import BaseModel, ConfigDict

AppId: TypeAlias = Literal["notepad", "calculator", "browser"]


class OpenAppRequest(BaseModel):
    """Only accept one of the application's pre-registered app IDs."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    appId: AppId
