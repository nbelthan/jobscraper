"""
Job Scraper Toolkit - A unified Python library for scraping job postings from multiple ATS providers and job boards.
"""

from .scrapers import (
    GreenhouseProvider,
    LeverProvider,
    AshbyProvider,
    WorkableProvider,
    RecruiteeProvider,
    Web3CareerProvider,
    RemoteOKProvider,
    GetroProvider
)
from .models import Job, RawJobData
from .utils.http_client import AsyncHttpClient
from .utils.config import ProviderConfig, ConfigManager

__version__ = "1.0.0"

__all__ = [
    # Scrapers
    'GreenhouseProvider',
    'LeverProvider',
    'AshbyProvider',
    'WorkableProvider',
    'RecruiteeProvider',
    'Web3CareerProvider',
    'RemoteOKProvider',
    'GetroProvider',
    # Models
    'Job',
    'RawJobData',
    # Utils
    'AsyncHttpClient',
    'ProviderConfig',
    'ConfigManager'
]