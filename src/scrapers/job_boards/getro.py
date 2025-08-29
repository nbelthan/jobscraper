"""
Getro job board scraper implementation.
"""
from typing import List, Dict, Any, Optional
import logging
import json

from ..base import BaseJobProvider
from ...models import Job, RawJobData

logger = logging.getLogger(__name__)


class GetroProvider(BaseJobProvider):
    """
    Getro job board provider.
    
    Getro is a job board focused on startup and tech positions.
    """

    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """
        Fetch jobs from Getro API.
        
        Args:
            companies: Optional list of companies to filter by
            
        Returns:
            List of raw job data
        """
        raw_jobs = []
        
        url = self.config.url_template
        
        # Build search query
        search_query = {
            "page": 1,
            "per_page": 100,
            "sort": "recent"
        }
        
        if companies:
            search_query["companies"] = companies
        
        logger.info("Fetching jobs from Getro")
        
        try:
            # Getro might require POST request with JSON body
            headers = self.config.headers or {}
            headers['Content-Type'] = 'application/json'
            
            # For now, using GET (adjust if Getro requires POST)
            response = await self.http_client.fetch_json(
                url=url,
                provider=self.provider_name,
                rate_limit=self.config.rate_limit_per_minute,
                headers=headers
            )
            
            if response:
                # Getro response structure may vary
                if isinstance(response, dict):
                    jobs_data = response.get('jobs', response.get('data', []))
                elif isinstance(response, list):
                    jobs_data = response
                else:
                    jobs_data = []
                
                for job_data in jobs_data:
                    company_name = job_data.get('company', {}).get('name') if isinstance(
                        job_data.get('company'), dict
                    ) else job_data.get('company', 'Unknown')
                    
                    raw_jobs.append(RawJobData(
                        provider=self.provider_name,
                        raw_data=job_data,
                        company=company_name
                    ))
                
                logger.info(f"Fetched {len(raw_jobs)} jobs from Getro")
            else:
                logger.warning("No jobs found on Getro")
                
        except Exception as e:
            logger.error(f"Failed to fetch jobs from Getro: {str(e)}")
        
        return raw_jobs

    def normalize_job(self, raw_job: Dict[str, Any], company: str) -> Optional[Job]:
        """
        Normalize Getro job data to standard format.
        
        Args:
            raw_job: Raw job data from Getro API
            company: Company name
            
        Returns:
            Normalized Job object or None if normalization fails
        """
        try:
            job_id = raw_job.get('id') or raw_job.get('job_id')
            if not job_id:
                return None
                
            title = self.clean_text(raw_job.get('title') or raw_job.get('position'))
            if not title:
                return None
            
            # Extract company details
            if isinstance(raw_job.get('company'), dict):
                company_obj = raw_job['company']
                company = company_obj.get('name', company)
                company_size = company_obj.get('size')
                company_industry = company_obj.get('industry')
            else:
                company = raw_job.get('company', company)
                company_size = None
                company_industry = None
            
            # Extract location
            location = None
            location_obj = raw_job.get('location')
            if location_obj:
                if isinstance(location_obj, dict):
                    location_parts = []
                    if location_obj.get('city'):
                        location_parts.append(location_obj['city'])
                    if location_obj.get('state'):
                        location_parts.append(location_obj['state'])
                    if location_obj.get('country'):
                        location_parts.append(location_obj['country'])
                    location = ', '.join(location_parts)
                else:
                    location = self.clean_text(str(location_obj))
            
            # Extract department
            department = self.clean_text(raw_job.get('department') or raw_job.get('team'))
            
            # Determine job type
            job_type = None
            employment_type = raw_job.get('employment_type', '').lower()
            if 'full' in employment_type:
                job_type = 'full_time'
            elif 'part' in employment_type:
                job_type = 'part_time'
            elif 'contract' in employment_type:
                job_type = 'contract'
            elif 'intern' in employment_type:
                job_type = 'internship'
            
            # Determine remote policy
            remote_allowed = raw_job.get('remote', False)
            work_type = raw_job.get('work_type', '').lower()
            
            if remote_allowed or 'remote' in work_type:
                remote_policy = 'remote'
            elif 'hybrid' in work_type:
                remote_policy = 'hybrid'
            else:
                remote_policy = self.determine_remote_policy(location, raw_job)
            
            # Build job URL
            job_url = raw_job.get('url') or raw_job.get('apply_url')
            if not job_url:
                slug = raw_job.get('slug')
                if slug:
                    job_url = f"https://getro.com/jobs/{slug}"
            
            # Parse posted date
            posted_date = self.parse_date(
                raw_job.get('posted_at') or raw_job.get('created_at') or raw_job.get('published_at')
            )
            
            # Extract salary
            salary_obj = raw_job.get('salary', {})
            if isinstance(salary_obj, dict):
                salary_min = salary_obj.get('min')
                salary_max = salary_obj.get('max')
                currency = salary_obj.get('currency', 'USD')
            else:
                salary_min = raw_job.get('salary_min')
                salary_max = raw_job.get('salary_max')
                currency = raw_job.get('salary_currency', 'USD')
            
            # Extract equity
            equity_offered = raw_job.get('equity', False) or raw_job.get('equity_offered', False)
            
            # Extract description and requirements
            description = self.clean_text(raw_job.get('description'))
            requirements = self.clean_text(raw_job.get('requirements'))
            benefits = self.clean_text(raw_job.get('benefits') or raw_job.get('perks'))
            
            # Extract skills
            skills = raw_job.get('skills', [])
            if isinstance(skills, str):
                skills = [s.strip() for s in skills.split(',')]
            
            # Extract experience level
            experience = raw_job.get('experience_level', '').lower()
            experience_level = None
            if 'junior' in experience or 'entry' in experience:
                experience_level = 'junior'
            elif 'senior' in experience:
                experience_level = 'senior'
            elif 'mid' in experience:
                experience_level = 'mid'
            elif 'lead' in experience or 'principal' in experience:
                experience_level = 'principal'
            
            # Extract metadata
            metadata = {
                'getro_id': job_id,
                'slug': raw_job.get('slug'),
                'company_size': company_size,
                'company_industry': company_industry,
                'work_type': raw_job.get('work_type')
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
                benefits=benefits,
                skills=skills,
                salary_min=salary_min,
                salary_max=salary_max,
                salary_currency=currency,
                equity_offered=equity_offered,
                url=job_url,
                posted=posted_date,
                metadata=metadata
            )
            
            return job
            
        except Exception as e:
            logger.error(
                f"Failed to normalize Getro job: {str(e)}", 
                exc_info=True
            )
            return None