"""Data models for agent memory system."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List


@dataclass
class Task:
    """Task representation."""
    id: str
    description: str
    status: str
    agent_id: Optional[str] = None
    project: Optional[str] = None
    task_type: Optional[str] = None
    priority: int = 0
    created_at: Optional[datetime] = None


@dataclass
class Execution:
    """Execution record."""
    task_id: str
    agent_id: str
    status: str
    duration_min: Optional[int] = None
    solution_summary: Optional[str] = None
    error_message: Optional[str] = None
    reference_task: Optional[str] = None
    confidence: Optional[float] = None
    predicted_duration: Optional[int] = None
    techniques: Optional[List[str]] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class AgentStats:
    """Agent performance statistics."""
    agent_id: str
    task_type: str
    total_tasks: int
    successes: int
    failures: int
    timeouts: int
    avg_duration: float
    success_rate: float
    last_updated: datetime


@dataclass
class SimilarTask:
    """Similar task result from semantic search."""
    task_id: str
    description: str
    similarity: float
    agent_id: str
    status: str
    duration_min: int
    solution_summary: Optional[str]
    techniques: List[str]
