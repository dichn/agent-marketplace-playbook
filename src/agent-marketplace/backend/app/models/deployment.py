"""Deployment management schemas — PRD section 3.3.4.2."""
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class DeploymentStatus(str, Enum):
    RUNNING = "Running"
    STOPPED = "Stopped"
    ERROR = "Error"
    PENDING = "Pending"
    UNKNOWN = "Unknown"


class DeploymentSummary(BaseModel):
    id: str
    name: str
    agent_id: str = Field(alias="agentId")
    agent_display_name: str = Field(alias="agentDisplayName")
    owner: str
    namespace: str
    status: DeploymentStatus
    url: str | None = None
    created_at: datetime | None = Field(default=None, alias="createdAt")
    replicas: int = 0
    ready_replicas: int = Field(default=0, alias="readyReplicas")

    model_config = {"populate_by_name": True}


class CreateDeploymentRequest(BaseModel):
    agent_id: str = Field(alias="agentId")
    name: str | None = None
    env: dict[str, str] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class DeploymentAction(str, Enum):
    STOP = "stop"
    RESTART = "restart"


class PatchDeploymentRequest(BaseModel):
    action: DeploymentAction
