#!/usr/bin/env python3
"""
Simple example of scraping jobs from a single provider.
"""
import asyncio
import logging
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src import GreenhouseProvider, AsyncHttpClient, ProviderConfig

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def scrape_greenhouse_jobs():
    """Scrape jobs from Greenhouse for specific companies."""
    
    # Configure the Greenhouse provider
    config = ProviderConfig(
        name="Greenhouse",
        url_template="https://boards-api.greenhouse.io/v1/boards/{company}/jobs",
        rate_limit_per_minute=100,
        timeout_seconds=30,
        requires_company_list=True
    )
    
    # Create HTTP client
    http_client = AsyncHttpClient(
        timeout=30,
        max_concurrent=5,
        default_rate_limit=60
    )
    
    try:
        # Create Greenhouse scraper
        scraper = GreenhouseProvider(config, http_client)
        
        # List of companies to scrape
        companies = [
            "coinbase",
            "stripe",
            "datadog"
        ]
        
        logger.info(f"Starting to scrape {len(companies)} companies from Greenhouse")
        
        # Scrape jobs
        jobs = await scraper.scrape_jobs(
            companies=companies,
            fetch_descriptions=False  # Set to True to fetch full descriptions
        )
        
        logger.info(f"Successfully scraped {len(jobs)} jobs")
        
        # Print results
        print("\n" + "="*80)
        print(f"SCRAPED {len(jobs)} JOBS FROM GREENHOUSE")
        print("="*80 + "\n")
        
        for job in jobs[:10]:  # Show first 10 jobs
            print(f"Company: {job.company}")
            print(f"Title: {job.title}")
            print(f"Location: {job.location or 'Not specified'}")
            print(f"Department: {job.department or 'Not specified'}")
            print(f"Remote Policy: {job.remote_policy}")
            print(f"URL: {job.url}")
            print(f"Posted: {job.posted or 'Unknown'}")
            print("-" * 40)
        
        if len(jobs) > 10:
            print(f"\n... and {len(jobs) - 10} more jobs")
        
        # Save to JSON (optional)
        import json
        output_file = "greenhouse_jobs.json"
        with open(output_file, 'w') as f:
            json.dump(
                [job.model_dump() for job in jobs],
                f,
                indent=2,
                default=str
            )
        print(f"\nJobs saved to {output_file}")
        
    except Exception as e:
        logger.error(f"Error during scraping: {e}", exc_info=True)
    
    finally:
        # Cleanup
        await http_client.close()


if __name__ == "__main__":
    print("Greenhouse Job Scraper Example")
    print("==============================\n")
    
    # Run the async scraper
    asyncio.run(scrape_greenhouse_jobs())