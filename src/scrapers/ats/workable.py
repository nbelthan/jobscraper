"""
Workable ATS scraper implementation.
"""
from typing import List, Dict, Any, Optional
import logging

from ..base import BaseJobProvider
from ...models import Job, RawJobData

logger = logging.getLogger(__name__)


class WorkableProvider(BaseJobProvider):
    """
    Workable ATS job provider.
    
    Workable is a popular recruiting software and ATS.
    """

    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """
        Fetch jobs from Workable API.
        
        Args:
            companies: List of company identifiers for Workable
            
        Returns:
            List of raw job data
        """
        raw_jobs = []
        
        if not companies:
            logger.warning("No companies provided for Workable scraping")
            return raw_jobs
        
        requests = []
        for company in companies:
            url = self.config.url_template.format(company=company)
            requests.append({
                "url": url,
                "provider": self.provider_name,
                "rate_limit": self.config.rate_limit_per_minute,
                "headers": self.config.headers
            })
        
        logger.info(f"Fetching jobs from {len(companies)} Workable companies")
        responses = await self.http_client.fetch_multiple(requests)
        
        for i, response in enumerate(responses):
            company = companies[i]
            if response:
                # Workable returns jobs in 'jobs' field
                jobs_data = response.get('jobs', [])
                
                for job_data in jobs_data:
                    raw_jobs.append(RawJobData(
                        provider=self.provider_name,
                        raw_data=job_data,
                        company=company
                    ))
                    
                logger.debug(f"Fetched {len(jobs_data)} jobs from {company}")
            else:
                logger.warning(f"No jobs found for company: {company}")
        
        return raw_jobs

    def normalize_job(self, raw_job: Dict[str, Any], company: str) -> Optional[Job]:
        """
        Normalize Workable job data to standard format.
        
        Args:
            raw_job: Raw job data from Workable API
            company: Company identifier
            
        Returns:
            Normalized Job object or None if normalization fails
        """
        try:
            job_id = raw_job.get('id') or raw_job.get('shortcode')
            if not job_id:
                return None
                
            title = self.clean_text(raw_job.get('title'))
            if not title:
                return None
            
            # Extract location
            location = None
            location_obj = raw_job.get('location')
            if location_obj:
                if isinstance(location_obj, dict):
                    location_parts = []
                    if location_obj.get('city'):
                        location_parts.append(location_obj['city'])
                    if location_obj.get('region'):
                        location_parts.append(location_obj['region'])
                    if location_obj.get('country'):
                        location_parts.append(location_obj['country'])
                    location = ', '.join(location_parts)
                else:
                    location = self.clean_text(str(location_obj))
            
            # Extract department
            department = self.clean_text(raw_job.get('department'))
            
            # Extract employment type
            employment_type = raw_job.get('employment_type', '').lower()
            job_type = None
            if 'full' in employment_type:
                job_type = 'full_time'
            elif 'part' in employment_type:
                job_type = 'part_time'
            elif 'contract' in employment_type:
                job_type = 'contract'
            elif 'intern' in employment_type:
                job_type = 'internship'
            
            # Determine remote policy
            is_remote = raw_job.get('remote', False)
            workplace_type = raw_job.get('workplace_type', '').lower()
            
            if is_remote or 'remote' in workplace_type:
                remote_policy = 'remote'
            elif 'hybrid' in workplace_type:
                remote_policy = 'hybrid'
            else:
                remote_policy = self.determine_remote_policy(location, raw_job)
            
            # Build job URL
            job_url = raw_job.get('url') or raw_job.get('application_url')
            if not job_url and raw_job.get('shortcode'):
                job_url = f"https://apply.workable.com/{company}/j/{raw_job['shortcode']}"
            
            # Parse posted date
            posted_date = self.parse_date(
                raw_job.get('published_on') or raw_job.get('created_at')
            )
            
            # Extract salary
            salary_range = raw_job.get('salary')
            salary_min, salary_max, currency = self.extract_salary(salary_range)
            
            # Extract description and requirements
            description = self.clean_text(raw_job.get('description'))
            requirements = self.clean_text(raw_job.get('requirements'))
            benefits = self.clean_text(raw_job.get('benefits'))
            
            # Extract metadata
            metadata = {
                'workable_id': job_id,
                'shortcode': raw_job.get('shortcode'),
                'employment_type': raw_job.get('employment_type'),
                'workplace_type': raw_job.get('workplace_type'),
                'remote': is_remote
            }
            
            job = Job(
                id=self.generate_job_id(str(job_id)),
                provider=self.provider_name,
                company=company,
                title=title,
                department=department,
                job_type=job_type,
                location=location,
                remote_policy=remote_policy,
                description=description,
                requirements=requirements,
                benefits=benefits,
                salary_min=salary_min,
                salary_max=salary_max,
                salary_currency=currency,
                url=job_url,
                posted=posted_date,
                metadata=metadata
            )
            
            return job
            
        except Exception as e:
            logger.error(
                f"Failed to normalize Workable job for {company}: {str(e)}", 
                exc_info=True
            )
            return None