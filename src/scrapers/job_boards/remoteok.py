"""
RemoteOK job board scraper implementation.
"""
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime

from ..base import BaseJobProvider
from ...models import Job, RawJobData

logger = logging.getLogger(__name__)


class RemoteOKProvider(BaseJobProvider):
    """
    RemoteOK job board provider.
    
    RemoteOK is a popular remote job board with many tech positions.
    API Documentation: https://remoteok.io/api
    """

    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """
        Fetch jobs from RemoteOK API.
        
        Args:
            companies: Not used for RemoteOK (fetches all jobs)
            
        Returns:
            List of raw job data
        """
        raw_jobs = []
        
        # RemoteOK doesn't require company list - it returns all jobs
        url = self.config.url_template
        
        logger.info("Fetching jobs from RemoteOK")
        
        try:
            response = await self.http_client.fetch_json(
                url=url,
                provider=self.provider_name,
                rate_limit=self.config.rate_limit_per_minute,
                headers=self.config.headers
            )
            
            if response:
                # RemoteOK returns array of jobs (first item is metadata)
                if isinstance(response, list):
                    # Skip the first item if it's metadata
                    jobs_data = response[1:] if len(response) > 1 and 'id' not in response[0] else response
                else:
                    jobs_data = []
                
                for job_data in jobs_data:
                    # Skip if not a valid job object
                    if not isinstance(job_data, dict) or 'id' not in job_data:
                        continue
                    
                    company_name = job_data.get('company', 'Unknown')
                    
                    raw_jobs.append(RawJobData(
                        provider=self.provider_name,
                        raw_data=job_data,
                        company=company_name
                    ))
                
                logger.info(f"Fetched {len(raw_jobs)} jobs from RemoteOK")
            else:
                logger.warning("No jobs found on RemoteOK")
                
        except Exception as e:
            logger.error(f"Failed to fetch jobs from RemoteOK: {str(e)}")
        
        return raw_jobs

    def normalize_job(self, raw_job: Dict[str, Any], company: str) -> Optional[Job]:
        """
        Normalize RemoteOK job data to standard format.
        
        Args:
            raw_job: Raw job data from RemoteOK API
            company: Company name
            
        Returns:
            Normalized Job object or None if normalization fails
        """
        try:
            job_id = raw_job.get('id')
            if not job_id:
                return None
                
            title = self.clean_text(raw_job.get('position'))
            if not title:
                return None
            
            # Extract company
            company = raw_job.get('company', company)
            
            # Extract location (RemoteOK jobs are typically remote)
            location = raw_job.get('location', 'Remote')
            
            # All RemoteOK jobs are remote by definition
            remote_policy = 'remote'
            
            # Extract tags for department/skills
            tags = raw_job.get('tags', [])
            
            # Determine department from tags
            department = None
            for tag in tags:
                tag_lower = tag.lower() if isinstance(tag, str) else ''
                if any(dept in tag_lower for dept in ['engineering', 'dev', 'product', 'design', 'marketing']):
                    department = tag
                    break
            
            # Build job URL
            job_url = raw_job.get('url') or raw_job.get('apply_url')
            if not job_url:
                slug = raw_job.get('slug')
                if slug:
                    job_url = f"https://remoteok.io/remote-jobs/{slug}"
            
            # Parse posted date (RemoteOK uses epoch timestamp)
            posted_date = None
            if 'date' in raw_job:
                try:
                    # RemoteOK uses epoch timestamp
                    timestamp = int(raw_job['date'])
                    posted_date = datetime.fromtimestamp(timestamp).isoformat()
                except (ValueError, TypeError):
                    posted_date = self.parse_date(raw_job['date'])
            elif 'created' in raw_job:
                posted_date = self.parse_date(raw_job['created'])
            
            # Extract salary (RemoteOK provides min/max in USD)
            salary_min = raw_job.get('salary_min')
            salary_max = raw_job.get('salary_max')
            
            # Convert string salary to int if needed
            if isinstance(salary_min, str):
                try:
                    salary_min = int(salary_min.replace(',', '').replace('$', ''))
                except ValueError:
                    salary_min = None
            
            if isinstance(salary_max, str):
                try:
                    salary_max = int(salary_max.replace(',', '').replace('$', ''))
                except ValueError:
                    salary_max = None
            
            # Extract description
            description = self.clean_text(raw_job.get('description'))
            
            # Extract skills from tags
            skills = [tag for tag in tags if isinstance(tag, str)]
            
            # Extract metadata
            metadata = {
                'remoteok_id': job_id,
                'slug': raw_job.get('slug'),
                'tags': tags,
                'company_logo': raw_job.get('company_logo'),
                'company_logo_url': raw_job.get('logo'),
                'epoch_date': raw_job.get('date')
            }
            
            job = Job(
                id=self.generate_job_id(str(job_id)),
                provider=self.provider_name,
                company=company,
                title=title,
                department=department,
                location=location,
                remote_policy=remote_policy,
                description=description,
                skills=skills,
                salary_min=salary_min,
                salary_max=salary_max,
                salary_currency='USD',  # RemoteOK typically uses USD
                url=job_url,
                posted=posted_date,
                metadata=metadata
            )
            
            return job
            
        except Exception as e:
            logger.error(
                f"Failed to normalize RemoteOK job: {str(e)}", 
                exc_info=True
            )
            return None