"""
Recruitee ATS scraper implementation.
"""
from typing import List, Dict, Any, Optional
import logging

from ..base import BaseJobProvider
from ...models import Job, RawJobData

logger = logging.getLogger(__name__)


class RecruiteeProvider(BaseJobProvider):
    """
    Recruitee ATS job provider.
    
    Recruitee is a collaborative hiring platform.
    """

    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """
        Fetch jobs from Recruitee API.
        
        Args:
            companies: List of company identifiers for Recruitee
            
        Returns:
            List of raw job data
        """
        raw_jobs = []
        
        if not companies:
            logger.warning("No companies provided for Recruitee scraping")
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
        
        logger.info(f"Fetching jobs from {len(companies)} Recruitee companies")
        responses = await self.http_client.fetch_multiple(requests)
        
        for i, response in enumerate(responses):
            company = companies[i]
            if response:
                # Recruitee returns offers in 'offers' field
                jobs_data = response.get('offers', [])
                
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
        Normalize Recruitee job data to standard format.
        
        Args:
            raw_job: Raw job data from Recruitee API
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
            location = self.clean_text(raw_job.get('location'))
            
            # Extract department
            department = self.clean_text(raw_job.get('department'))
            
            # Extract employment type
            position_type = raw_job.get('position', '').lower()
            job_type = None
            if 'full' in position_type or 'permanent' in position_type:
                job_type = 'full_time'
            elif 'part' in position_type:
                job_type = 'part_time'
            elif 'contract' in position_type or 'temporary' in position_type:
                job_type = 'contract'
            elif 'intern' in position_type:
                job_type = 'internship'
            
            # Determine remote policy
            remote = raw_job.get('remote', False)
            remote_option = raw_job.get('remote_option', '').lower()
            
            if remote or 'fully_remote' in remote_option:
                remote_policy = 'remote'
            elif 'hybrid' in remote_option or 'partial' in remote_option:
                remote_policy = 'hybrid'
            else:
                remote_policy = self.determine_remote_policy(location, raw_job)
            
            # Build job URL
            job_url = raw_job.get('careers_url') or raw_job.get('url')
            if not job_url:
                slug = raw_job.get('slug')
                if slug:
                    job_url = f"https://{company}.recruitee.com/o/{slug}"
            
            # Parse posted date
            posted_date = self.parse_date(
                raw_job.get('published_at') or raw_job.get('created_at')
            )
            
            # Extract salary
            salary_min = raw_job.get('min_salary')
            salary_max = raw_job.get('max_salary')
            currency = raw_job.get('salary_currency', 'USD')
            
            # Extract description
            description = self.clean_text(raw_job.get('description'))
            requirements = self.clean_text(raw_job.get('requirements'))
            
            # Extract experience level
            experience = raw_job.get('experience', '').lower()
            experience_level = None
            if 'junior' in experience or 'entry' in experience:
                experience_level = 'junior'
            elif 'senior' in experience:
                experience_level = 'senior'
            elif 'mid' in experience or 'intermediate' in experience:
                experience_level = 'mid'
            elif 'lead' in experience or 'principal' in experience:
                experience_level = 'principal'
            
            # Extract metadata
            metadata = {
                'recruitee_id': job_id,
                'slug': raw_job.get('slug'),
                'position': raw_job.get('position'),
                'remote_option': raw_job.get('remote_option'),
                'experience': raw_job.get('experience')
            }
            
            job = Job(
                id=self.generate_job_id(str(job_id)),
                provider=self.provider_name,
                company=company,
                title=title,
                department=department,
                job_type=job_type,
                experience_level=experience_level,
                location=location,
                remote_policy=remote_policy,
                description=description,
                requirements=requirements,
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
                f"Failed to normalize Recruitee job for {company}: {str(e)}", 
                exc_info=True
            )
            return None