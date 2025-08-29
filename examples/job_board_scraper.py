#!/usr/bin/env python3
"""
Example of scraping jobs from job boards (no company list needed).
"""
import asyncio
import logging
from pathlib import Path
import sys
import json
from collections import defaultdict

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src import (
    AsyncHttpClient, ConfigManager,
    Web3CareerProvider, RemoteOKProvider
)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def scrape_job_boards():
    """Scrape jobs from job boards that don't require company lists."""
    
    # Initialize configuration and HTTP client
    config_manager = ConfigManager()
    http_client = AsyncHttpClient(
        timeout=30,
        max_concurrent=5,
        default_rate_limit=60
    )
    
    try:
        # Setup job board providers
        providers = []
        
        # Web3.career
        web3_config = config_manager.get_provider_config('web3career')
        if web3_config:
            providers.append(Web3CareerProvider(web3_config, http_client))
        
        # RemoteOK
        remoteok_config = config_manager.get_provider_config('remoteok')
        if remoteok_config:
            providers.append(RemoteOKProvider(remoteok_config, http_client))
        
        # Scrape from all job boards
        all_jobs = []
        job_stats = defaultdict(lambda: {'total': 0, 'by_company': defaultdict(int)})
        
        for provider in providers:
            logger.info(f"Scraping from {provider.provider_name}")
            
            try:
                jobs = await provider.scrape_jobs()
                all_jobs.extend(jobs)
                
                # Collect statistics
                job_stats[provider.provider_name]['total'] = len(jobs)
                for job in jobs:
                    job_stats[provider.provider_name]['by_company'][job.company] += 1
                
                logger.info(f"Scraped {len(jobs)} jobs from {provider.provider_name}")
                
            except Exception as e:
                logger.error(f"Error scraping {provider.provider_name}: {e}")
        
        # Print results
        print("\n" + "="*80)
        print(f"JOB BOARD SCRAPING RESULTS")
        print("="*80 + "\n")
        
        # Overall statistics
        print(f"Total jobs scraped: {len(all_jobs)}")
        print(f"Unique companies: {len(set(job.company for job in all_jobs))}\n")
        
        # Per-provider statistics
        for provider_name, stats in job_stats.items():
            print(f"\n{provider_name.upper()}")
            print("-" * 40)
            print(f"Total jobs: {stats['total']}")
            print(f"Top companies:")
            
            # Show top 5 companies
            top_companies = sorted(
                stats['by_company'].items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
            
            for company, count in top_companies:
                print(f"  • {company}: {count} jobs")
        
        # Show sample jobs
        print("\n" + "="*80)
        print("SAMPLE JOBS")
        print("="*80 + "\n")
        
        # Group jobs by remote policy
        remote_jobs = [j for j in all_jobs if j.remote_policy == 'remote']
        hybrid_jobs = [j for j in all_jobs if j.remote_policy == 'hybrid']
        onsite_jobs = [j for j in all_jobs if j.remote_policy == 'on_site']
        
        print(f"Remote jobs: {len(remote_jobs)}")
        print(f"Hybrid jobs: {len(hybrid_jobs)}")
        print(f"On-site jobs: {len(onsite_jobs)}\n")
        
        # Show some remote jobs
        print("Sample Remote Jobs:")
        print("-" * 40)
        for job in remote_jobs[:5]:
            print(f"• {job.title} at {job.company}")
            if job.salary_min or job.salary_max:
                salary_range = f"${job.salary_min or '?'}-${job.salary_max or '?'} {job.salary_currency or 'USD'}"
                print(f"  Salary: {salary_range}")
            print(f"  URL: {job.url}")
        
        # Save to JSON
        output_file = "job_board_results.json"
        with open(output_file, 'w') as f:
            json.dump(
                {
                    'total_jobs': len(all_jobs),
                    'jobs': [job.model_dump() for job in all_jobs],
                    'statistics': dict(job_stats)
                },
                f,
                indent=2,
                default=str
            )
        print(f"\n\nResults saved to {output_file}")
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    
    finally:
        await http_client.close()


if __name__ == "__main__":
    print("Job Board Scraper Example")
    print("=========================")
    print("This example scrapes from job boards that don't require company lists.\n")
    
    # Run the async scraper
    asyncio.run(scrape_job_boards())