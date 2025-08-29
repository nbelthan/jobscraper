"""
Job scrapers for various ATS providers and job boards.
"""
from .base import BaseJobProvider
from .ats.greenhouse import GreenhouseProvider
from .ats.lever import LeverProvider
from .ats.ashby import AshbyProvider
from .ats.workable import WorkableProvider
from .ats.recruitee import RecruiteeProvider
from .job_boards.web3career import Web3CareerProvider
from .job_boards.remoteok import RemoteOKProvider
from .job_boards.getro import GetroProvider

__all__ = [
    'BaseJobProvider',
    'GreenhouseProvider',
    'LeverProvider',
    'AshbyProvider',
    'WorkableProvider',
    'RecruiteeProvider',
    'Web3CareerProvider',
    'RemoteOKProvider',
    'GetroProvider'
]