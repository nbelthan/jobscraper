"""
Base class for all job scrapers.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
import re

from ..models import Job, RawJobData
from ..utils.http_client import AsyncHttpClient
from ..utils.config import ProviderConfig

logger = logging.getLogger(__name__)


class BaseJobProvider(ABC):
    """Base class for job providers/scrapers"""
    
    def __init__(self, config: ProviderConfig, http_client: AsyncHttpClient):
        self.config = config
        self.http_client = http_client
        self.provider_name = config.name.lower()

    @abstractmethod
    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """Fetch raw job data from the provider"""
        pass

    @abstractmethod
    def normalize_job(self, raw_job: Dict[str, Any], company: str) -> Optional[Job]:
        """Normalize raw job data to standard Job model"""
        pass

    async def scrape_jobs(
        self, 
        companies: Optional[List[str]] = None, 
        fetch_descriptions: bool = False
    ) -> List[Job]:
        """Main scraping method - fetch and normalize jobs"""
        logger.info(f"Starting job scrape for {self.provider_name} (fetch_descriptions={fetch_descriptions})")
        
        try:
            # Fetch raw data
            raw_jobs = await self.fetch_jobs(companies)
            logger.info(f"Fetched {len(raw_jobs)} raw jobs from {self.provider_name}")
            
            # Normalize jobs
            normalized_jobs = []
            for raw_job in raw_jobs:
                try:
                    job = self.normalize_job(raw_job.raw_data, raw_job.company)
                    if job and fetch_descriptions:
                        # Fetch full description if requested
                        description_html = await self.fetch_job_description(job.url)
                        if description_html:
                            job.description_html = description_html
                    
                    if job:
                        normalized_jobs.append(job)
                except Exception as e:
                    logger.warning(
                        f"Failed to normalize job from {self.provider_name}: {str(e)}", 
                        exc_info=True
                    )
            
            logger.info(
                f"Normalized {len(normalized_jobs)}/{len(raw_jobs)} jobs from {self.provider_name}"
            )
            
            return normalized_jobs
            
        except Exception as e:
            logger.error(f"Job scraping failed for {self.provider_name}: {str(e)}", exc_info=True)
            raise

    def generate_job_id(self, provider_job_id: str) -> str:
        """Generate standardized job ID"""
        return f"{self.provider_name}:{provider_job_id}"

    async def fetch_job_description(self, job_url: str) -> Optional[str]:
        """Fetch full job description HTML from job URL"""
        try:
            logger.debug(f"Fetching job description from {job_url}")
            html_content = await self.http_client.fetch_html(job_url, self.provider_name)
            
            if html_content:
                # Extract job description from HTML - this is a basic implementation
                # Providers can override this method for more specific extraction
                description_html = self._extract_description_from_html(html_content)
                return description_html
                
        except Exception as e:
            logger.warning(f"Failed to fetch job description from {job_url}: {str(e)}")
        
        return None

    def _extract_description_from_html(self, html_content: str) -> Optional[str]:
        """Extract job description from HTML content - basic implementation"""
        if not html_content:
            return None
            
        # Remove script and style elements
        html_content = re.sub(r'<script[^>]*>.*?</script>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
        html_content = re.sub(r'<style[^>]*>.*?</style>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
        
        # Remove comments
        html_content = re.sub(r'<!--.*?-->', '', html_content, flags=re.DOTALL)
        
        # Look for common job description containers
        description_patterns = [
            r'<div[^>]*class="[^"]*job-description[^"]*"[^>]*>(.*?)</div>',
            r'<div[^>]*class="[^"]*description[^"]*"[^>]*>(.*?)</div>',
            r'<section[^>]*class="[^"]*job-description[^"]*"[^>]*>(.*?)</section>',
            r'<div[^>]*id="[^"]*job-description[^"]*"[^>]*>(.*?)</div>',
        ]
        
        for pattern in description_patterns:
            match = re.search(pattern, html_content, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        # If no specific container found, return a reasonable portion of the HTML
        return html_content[:10000] if len(html_content) > 10000 else html_content

    def parse_date(self, date_str: Optional[str]) -> Optional[str]:
        """Parse date string to ISO format"""
        if not date_str:
            return None
            
        try:
            # Common date formats to try
            formats = [
                "%Y-%m-%dT%H:%M:%S.%fZ",  # ISO with microseconds
                "%Y-%m-%dT%H:%M:%SZ",     # ISO without microseconds
                "%Y-%m-%dT%H:%M:%S",      # ISO without timezone
                "%Y-%m-%d",               # Date only
                "%m/%d/%Y",               # US format
                "%d/%m/%Y",               # EU format
            ]
            
            for fmt in formats:
                try:
                    dt = datetime.strptime(date_str, fmt)
                    return dt.isoformat()
                except ValueError:
                    continue
                    
            logger.warning(f"Could not parse date: {date_str}")
            return None
            
        except Exception as e:
            logger.warning(f"Date parsing error: {str(e)}")
            return None

    def clean_text(self, text: Optional[str]) -> Optional[str]:
        """Clean and normalize text fields"""
        if not text:
            return None
            
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Remove non-printable characters
        text = ''.join(char for char in text if char.isprintable() or char.isspace())
        
        return text if text else None

    def extract_location(self, location_data: Any) -> Optional[str]:
        """Extract location string from various data formats"""
        if not location_data:
            return None
            
        if isinstance(location_data, str):
            return self.clean_text(location_data)
            
        if isinstance(location_data, dict):
            # Try common location fields
            for field in ['name', 'city', 'location', 'office']:
                if field in location_data and location_data[field]:
                    return self.clean_text(str(location_data[field]))
                    
        if isinstance(location_data, list) and location_data:
            # Take first location if multiple
            return self.extract_location(location_data[0])
            
        return None

    def determine_remote_policy(self, location: Optional[str], job_data: Dict[str, Any] = None) -> str:
        """Determine remote work policy based on location string and job data"""
        if not location:
            return "on_site"  # Default to on-site if no location info
        
        location_lower = location.lower()
        
        # Check for remote indicators
        remote_terms = ["remote", "anywhere", "worldwide", "work from home", "wfh", "distributed"]
        if any(term in location_lower for term in remote_terms):
            return "remote"
        
        # Check for hybrid indicators
        hybrid_terms = ["hybrid", "flexible", "remote-friendly", "partial remote"]
        if any(term in location_lower for term in hybrid_terms):
            return "hybrid"
        
        # Default to on-site for specific locations
        return "on_site"

    def extract_salary(self, salary_data: Any) -> tuple[Optional[int], Optional[int], Optional[str]]:
        """Extract salary information from various formats"""
        salary_min = None
        salary_max = None
        currency = "USD"  # Default currency
        
        if not salary_data:
            return salary_min, salary_max, currency
        
        if isinstance(salary_data, dict):
            # Try common salary fields
            salary_min = salary_data.get('min') or salary_data.get('minimum')
            salary_max = salary_data.get('max') or salary_data.get('maximum')
            currency = salary_data.get('currency', 'USD')
        
        elif isinstance(salary_data, str):
            # Try to parse salary range from string
            # Examples: "$100k-$150k", "100000-150000", "$100,000 - $150,000"
            salary_str = salary_data.replace(',', '').replace('$', '')
            
            # Look for range pattern
            range_match = re.search(r'(\d+)k?\s*[-–]\s*(\d+)k?', salary_str, re.IGNORECASE)
            if range_match:
                min_val = range_match.group(1)
                max_val = range_match.group(2)
                
                # Handle 'k' notation
                if 'k' in salary_data.lower():
                    salary_min = int(min_val) * 1000
                    salary_max = int(max_val) * 1000
                else:
                    salary_min = int(min_val)
                    salary_max = int(max_val)
        
        return salary_min, salary_max, currency