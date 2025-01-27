from dataclasses import dataclass

from enum import Enum
from typing import Optional


class ValidationStatus(Enum):
    SUCCESS = "success"
    FAILURE = "failure"


@dataclass
class BlueSkyIngestionValidationResult:
    status: ValidationStatus
    reason: Optional[str] = None
