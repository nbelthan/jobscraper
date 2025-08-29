"""
Lever ATS scraper implementation.
"""
from typing import List, Dict, Any, Optional
import logging

from ..base import BaseJobProvider
from ...models import Job, RawJobData

logger = logging.getLogger(__name__)


class LeverProvider(BaseJobProvider):
    """
    Lever ATS job provider.
    
    Lever is a modern applicant tracking system with a clean API.
    API Documentation: https://github.com/lever/postings-api
    """

    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """
        Fetch jobs from Lever API.
        
        Args:
            companies: List of company identifiers for Lever
            
        Returns:
            List of raw job data
        """
        raw_jobs = []
        
        if not companies:
            logger.warning("No companies provided for Lever scraping")
            return raw_jobs
        
        requests = []
        for company in companies:
            url = self.config.url_template.format(company=company)
            requests.append({
                "url": url,
                "provider": self.provider_name,
                "rate_limit": self.config.rate_limit_per_minute
            })
        
        logger.info(f"Fetching jobs from {len(companies)} Lever companies")
        responses = await self.http_client.fetch_multiple(requests)
        
        for i, response in enumerate(responses):
            company = companies[i]
            if response:
                # Lever returns array directly or wrapped in response
                jobs_data = response if isinstance(response, list) else response.get('data', response.get('jobs', []))
                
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
        Normalize Lever job data to standard format.
        
        Args:
            raw_job: Raw job data from Lever API
            company: Company identifier
            
        Returns:
            Normalized Job object or None if normalization fails
        """
        try:
            job_id = raw_job.get('id')
            if not job_id:
                return None
                
            title = self.clean_text(raw_job.get('text') or raw_job.get('title'))
            if not title:
                return None
            
            # Extract location
            location = None
            categories = raw_job.get('categories', {})
            
            if 'location' in categories:
                location = self.clean_text(categories['location'])
            elif 'locations' in raw_job and raw_job['locations']:
                location = ', '.join(raw_job['locations'])
            
            # Extract department and team
            department = categories.get('department') or categories.get('team')
            if department:
                department = self.clean_text(department)
            
            # Extract commitment (job type)
            commitment = categories.get('commitment')
            job_type = None
            if commitment:
                commitment_lower = commitment.lower()
                if 'full' in commitment_lower:
                    job_type = 'full_time'
                elif 'part' in commitment_lower:
                    job_type = 'part_time'
                elif 'contract' in commitment_lower:
                    job_type = 'contract'
                elif 'intern' in commitment_lower:
                    job_type = 'internship'
            
            # Determine remote policy
            work_type = categories.get('worktype', '').lower()
            if 'remote' in work_type:
                remote_policy = 'remote'
            elif 'hybrid' in work_type:
                remote_policy = 'hybrid'
            else:
                remote_policy = self.determine_remote_policy(location, raw_job)
            
            # Build job URL
            hosted_url = raw_job.get('hostedUrl') or raw_job.get('applyUrl')
            if not hosted_url:
                hosted_url = f"https://jobs.lever.co/{company}/{job_id}"
            
            # Parse posted date
            posted_date = self.parse_date(
                raw_job.get('createdAt') or raw_job.get('created_at')
            )
            
            # Extract salary if available
            salary_min, salary_max, currency = self.extract_salary(
                raw_job.get('salaryRange') or categories.get('salary')
            )
            
            # Build description from lists if available
            description = None
            if 'lists' in raw_job:
                lists = raw_job['lists']
                description_parts = []
                for list_item in lists:
                    if list_item.get('text'):
                        description_parts.append(list_item['text'])
                    if list_item.get('content'):
                        description_parts.append(list_item['content'])
                if description_parts:
                    description = '\n\n'.join(description_parts)
            elif 'description' in raw_job:
                description = self.clean_text(raw_job['description'])
            
            # Extract metadata
            metadata = {
                'lever_id': job_id,
                'team': categories.get('team'),
                'commitment': commitment,
                'worktype': categories.get('worktype')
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
                salary_min=salary_min,
                salary_max=salary_max,
                salary_currency=currency,
                url=hosted_url,
                apply_url=raw_job.get('applyUrl'),
                posted=posted_date,
                metadata=metadata
            )
            
            return job
            
        except Exception as e:
            logger.error(
                f"Failed to normalize Lever job for {company}: {str(e)}", 
                exc_info=True
            )
            return None