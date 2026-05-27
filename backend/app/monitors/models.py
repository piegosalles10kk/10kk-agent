import enum
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship

from app.database import Base


class LogSource(str, enum.Enum):
    docker = "docker"
    ssh = "ssh"
    shell = "shell"


class MonitorStatus(str, enum.Enum):
    active = "active"
    paused = "paused"
    error = "error"


class Monitor(Base):
    __tablename__ = "monitors"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=True)
    log_source = Column(String, nullable=False)
    connection_config = Column(Text, nullable=False)  # JSON: {container, command, host_id, tail}
    interval_seconds = Column(Integer, default=300)
    alert_team_id = Column(String, ForeignKey("teams.id"), nullable=True)
    status = Column(String, default=MonitorStatus.active)
    last_run_at = Column(DateTime, nullable=True)
    last_anomaly = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project = relationship("Project", back_populates="monitors")
    runs = relationship("MonitorRun", back_populates="monitor", cascade="all, delete-orphan")


class MonitorRun(Base):
    __tablename__ = "monitor_runs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    monitor_id = Column(String, ForeignKey("monitors.id"), nullable=False)
    ran_at = Column(DateTime, server_default=func.now())
    log_snippet = Column(Text, nullable=True)
    anomalies_found = Column(Boolean, default=False)
    analysis = Column(Text, nullable=True)
    alerted = Column(Boolean, default=False)

    monitor = relationship("Monitor", back_populates="runs")
