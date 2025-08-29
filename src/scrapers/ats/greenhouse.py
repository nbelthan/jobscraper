"""
Greenhouse ATS scraper implementation.
"""
from typing import List, Dict, Any, Optional
import logging

from ..base import BaseJobProvider
from ...models import Job, RawJobData

logger = logging.getLogger(__name__)


class GreenhouseProvider(BaseJobProvider):
    """
    Greenhouse ATS job provider.
    
    Greenhouse is a popular applicant tracking system used by many companies.
    API Documentation: https://developers.greenhouse.io/job-board.html
    """

    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """
        Fetch jobs from Greenhouse API.
        
        Args:
            companies: List of company identifiers for Greenhouse boards
            
        Returns:
            List of raw job data
        """
        raw_jobs = []
        
        if not companies:
            logger.warning("No companies provided for Greenhouse scraping")
            return raw_jobs
        
        requests = []
        for company in companies:
            url = self.config.url_template.format(company=company)
            requests.append({
                "url": url,
                "provider": self.provider_name,
                "rate_limit": self.config.rate_limit_per_minute
            })
        
        logger.info(f"Fetching jobs from {len(companies)} Greenhouse companies")
        responses = await self.http_client.fetch_multiple(requests)
        
        for i, response in enumerate(responses):
            company = companies[i]
            if response and 'jobs' in response:
                for job_data in response['jobs']:
                    raw_jobs.append(RawJobData(
                        provider=self.provider_name,
                        raw_data=job_data,
                        company=company
                    ))
                    
                logger.debug(f"Fetched {len(response['jobs'])} jobs from {company}")
            else:
                logger.warning(f"No jobs found for company: {company}")
        
        return raw_jobs

    def normalize_job(self, raw_job: Dict[str, Any], company: str) -> Optional[Job]:
        """
        Normalize Greenhouse job data to standard format.
        
        Args:
            raw_job: Raw job data from Greenhouse API
            company: Company identifier
            
        Returns:
            Normalized Job object or None if normalization fails
        """
        try:
            job_id = raw_job.get('id')
            if not job_id:
                return None
                
            title = self.clean_text(raw_job.get('title'))
            if not title:
                return None
            
            # Extract location
            location = None
            if 'location' in raw_job:
                location = self.extract_location(raw_job['location'])
            elif 'offices' in raw_job and raw_job['offices']:
                # Greenhouse uses offices array
                office_names = [
                    office.get('name', '') 
                    for office in raw_job['offices'] 
                    if office.get('name')
                ]
                location = ', '.join(office_names) if office_names else None
            
            # Extract departments
            department = None
            if 'departments' in raw_job and raw_job['departments']:
                dept_names = [
                    dept.get('name', '') 
                    for dept in raw_job['departments'] 
                    if dept.get('name')
                ]
                department = ', '.join(dept_names) if dept_names else None
                
            # Determine remote policy
            remote_policy = self.determine_remote_policy(location, raw_job)
            
            # Build job URL
            absolute_url = raw_job.get('absolute_url')
            if not absolute_url:
                # Fallback to constructing URL
                absolute_url = f"https://boards.greenhouse.io/{company}/jobs/{job_id}"
            
            # Parse posted date
            posted_date = self.parse_date(
                raw_job.get('updated_at') or raw_job.get('created_at')
            )
            
            # Extract metadata
            metadata = {
                'greenhouse_id': job_id,
                'internal_job_id': raw_job.get('internal_job_id'),
                'requisition_id': raw_job.get('requisition_id')
            }
            
            job = Job(
                id=self.generate_job_id(str(job_id)),
                provider=self.provider_name,
                company=company,
                title=title,
                department=department,
                location=location,
                remote_policy=remote_policy,
                url=absolute_url,
                posted=posted_date,
                metadata=metadata
            )
            
            return job
            
        except Exception as e:
            logger.error(
                f"Failed to normalize Greenhouse job for {company}: {str(e)}", 
                exc_info=True
            )
            return None