"""
Data models for job scraping.
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class JobType(str, Enum):
    """Job type categories"""
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    TEMPORARY = "temporary"
    INTERNSHIP = "internship"
    FREELANCE = "freelance"


class ExperienceLevel(str, Enum):
    """Experience level categories"""
    ENTRY = "entry"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    STAFF = "staff"
    PRINCIPAL = "principal"
    DIRECTOR = "director"
    VP = "vp"
    C_LEVEL = "c_level"


class RemotePolicy(str, Enum):
    """Remote work policy options"""
    REMOTE = "remote"
    HYBRID = "hybrid"
    ON_SITE = "on_site"
    FLEXIBLE = "flexible"


class Job(BaseModel):
    """Normalized job posting model"""
    # Core identifiers
    id: str = Field(..., description="provider:id format, e.g. 'greenhouse:12345'")
    provider: str = Field(..., description="Source provider name")
    company: str = Field(..., description="Company name")
    
    # Job details
    title: str = Field(..., description="Job title")
    department: Optional[str] = Field(None, description="Department/team name")
    job_type: Optional[JobType] = Field(None, description="Job type (full-time, contract, etc.)")
    experience_level: Optional[ExperienceLevel] = Field(None, description="Required experience level")
    
    # Location and remote work
    location: Optional[str] = Field(None, description="Job location")
    remote_policy: Optional[str] = Field(None, description="Remote work policy")
    
    # Compensation
    salary_min: Optional[int] = Field(None, description="Minimum salary in USD")
    salary_max: Optional[int] = Field(None, description="Maximum salary in USD")
    salary_currency: Optional[str] = Field(None, description="Salary currency code")
    equity_offered: Optional[bool] = Field(None, description="Whether equity is offered")
    
    # Content
    description: Optional[str] = Field(None, description="Full job description (plain text)")
    description_html: Optional[str] = Field(None, description="Full job description (HTML)")
    requirements: Optional[str] = Field(None, description="Job requirements")
    benefits: Optional[str] = Field(None, description="Benefits and perks")
    
    # Skills and technologies
    skills: Optional[List[str]] = Field(default_factory=list, description="Required skills")
    technologies: Optional[List[str]] = Field(default_factory=list, description="Technologies mentioned")
    
    # URLs and external data
    url: str = Field(..., description="Job posting URL")
    apply_url: Optional[str] = Field(None, description="Direct application URL")
    
    # Timestamps
    posted: Optional[str] = Field(None, description="Posted date in ISO-8601 format")
    expires: Optional[str] = Field(None, description="Expiration date in ISO-8601 format")
    first_seen: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    last_seen: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    
    # Metadata
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")

    @field_validator('id')
    def validate_id_format(cls, v):
        if ':' not in v:
            raise ValueError('Job ID must be in format "provider:id"')
        return v

    @field_validator('provider')
    def validate_provider(cls, v):
        return v.lower()
    
    @field_validator('skills', 'technologies', mode='before')
    def validate_lists(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            # Split comma-separated strings
            return [item.strip() for item in v.split(',') if item.strip()]
        return v

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class RawJobData(BaseModel):
    """Raw job data from API before normalization"""
    provider: str
    raw_data: dict
    company: str
    fetched_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class ScrapingResult(BaseModel):
    """Result of a scraping operation"""
    provider: str
    company: Optional[str] = Field(None, description="Specific company if applicable")
    
    # Job counts
    total_jobs: int
    new_jobs: int = 0
    
    # Performance metrics
    duration_seconds: float
    
    # Error tracking
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    
    # Metadata
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())