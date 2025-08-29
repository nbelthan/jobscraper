"""
Web3.career job board scraper implementation.
"""
from typing import List, Dict, Any, Optional
import logging

from ..base import BaseJobProvider
from ...models import Job, RawJobData

logger = logging.getLogger(__name__)


class Web3CareerProvider(BaseJobProvider):
    """
    Web3.career job board provider.
    
    Web3.career is a specialized job board for blockchain and Web3 positions.
    """

    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """
        Fetch jobs from Web3.career API.
        
        Args:
            companies: Not used for Web3.career (fetches all jobs)
            
        Returns:
            List of raw job data
        """
        raw_jobs = []
        
        # Web3.career doesn't require company list - it returns all jobs
        url = self.config.url_template
        
        logger.info("Fetching jobs from Web3.career")
        
        try:
            response = await self.http_client.fetch_json(
                url=url,
                provider=self.provider_name,
                rate_limit=self.config.rate_limit_per_minute,
                headers=self.config.headers
            )
            
            if response:
                # Web3.career returns jobs in different formats
                if isinstance(response, list):
                    jobs_data = response
                elif isinstance(response, dict):
                    jobs_data = response.get('data', response.get('jobs', []))
                else:
                    jobs_data = []
                
                for job_data in jobs_data:
                    # Extract company from job data
                    company_name = job_data.get('company', {}).get('name') if isinstance(
                        job_data.get('company'), dict
                    ) else job_data.get('company', 'Unknown')
                    
                    raw_jobs.append(RawJobData(
                        provider=self.provider_name,
                        raw_data=job_data,
                        company=company_name
                    ))
                
                logger.info(f"Fetched {len(jobs_data)} jobs from Web3.career")
            else:
                logger.warning("No jobs found on Web3.career")
                
        except Exception as e:
            logger.error(f"Failed to fetch jobs from Web3.career: {str(e)}")
        
        return raw_jobs

    def normalize_job(self, raw_job: Dict[str, Any], company: str) -> Optional[Job]:
        """
        Normalize Web3.career job data to standard format.
        
        Args:
            raw_job: Raw job data from Web3.career API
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
                company_logo = company_obj.get('logo')
            else:
                company = raw_job.get('company', company)
                company_logo = None
            
            # Extract location
            location = None
            if 'location' in raw_job:
                location = self.extract_location(raw_job['location'])
            elif 'city' in raw_job or 'country' in raw_job:
                location_parts = []
                if raw_job.get('city'):
                    location_parts.append(raw_job['city'])
                if raw_job.get('country'):
                    location_parts.append(raw_job['country'])
                location = ', '.join(location_parts)
            
            # Extract tags/categories
            tags = raw_job.get('tags', [])
            categories = raw_job.get('categories', [])
            
            # Determine department from tags/categories
            department = None
            for tag in tags + categories:
                tag_lower = tag.lower() if isinstance(tag, str) else str(tag).lower()
                if any(dept in tag_lower for dept in ['engineering', 'product', 'design', 'marketing', 'sales']):
                    department = tag
                    break
            
            # Determine job type
            job_type = None
            job_type_raw = raw_job.get('type', '').lower()
            if 'full' in job_type_raw:
                job_type = 'full_time'
            elif 'part' in job_type_raw:
                job_type = 'part_time'
            elif 'contract' in job_type_raw:
                job_type = 'contract'
            elif 'intern' in job_type_raw:
                job_type = 'internship'
            
            # Determine remote policy
            is_remote = raw_job.get('remote', False)
            remote_type = raw_job.get('remote_type', '').lower()
            
            if is_remote or 'remote' in remote_type or 'remote' in str(location).lower():
                remote_policy = 'remote'
            elif 'hybrid' in remote_type:
                remote_policy = 'hybrid'
            else:
                remote_policy = self.determine_remote_policy(location, raw_job)
            
            # Build job URL
            job_url = raw_job.get('url') or raw_job.get('apply_url')
            if not job_url and job_id:
                job_url = f"https://web3.career/job/{job_id}"
            
            # Parse posted date
            posted_date = self.parse_date(
                raw_job.get('posted_at') or raw_job.get('created_at') or raw_job.get('date')
            )
            
            # Extract salary
            salary = raw_job.get('salary', {}) if isinstance(raw_job.get('salary'), dict) else {}
            salary_min = salary.get('min') or raw_job.get('salary_min')
            salary_max = salary.get('max') or raw_job.get('salary_max')
            currency = salary.get('currency') or raw_job.get('salary_currency', 'USD')
            
            # If salary is a string, try to parse it
            if isinstance(raw_job.get('salary'), str):
                salary_min, salary_max, currency = self.extract_salary(raw_job['salary'])
            
            # Extract description
            description = self.clean_text(raw_job.get('description'))
            
            # Extract skills/technologies
            skills = raw_job.get('skills', [])
            if isinstance(skills, str):
                skills = [s.strip() for s in skills.split(',')]
            
            technologies = raw_job.get('technologies', [])
            if isinstance(technologies, str):
                technologies = [t.strip() for t in technologies.split(',')]
            
            # Extract metadata
            metadata = {
                'web3career_id': job_id,
                'tags': tags,
                'categories': categories,
                'company_logo': company_logo,
                'remote_type': raw_job.get('remote_type')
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
                skills=skills,
                technologies=technologies,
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
                f"Failed to normalize Web3.career job: {str(e)}", 
                exc_info=True
            )
            return None