#!/usr/bin/env python3
"""
Example of scraping jobs from multiple providers concurrently.
"""
import asyncio
import logging
from pathlib import Path
import sys
from typing import List
import json
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src import (
    AsyncHttpClient, ConfigManager,
    GreenhouseProvider, LeverProvider,
    Web3CareerProvider, RemoteOKProvider
)
from src.models import Job, ScrapingResult

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MultiProviderScraper:
    """Scraper that handles multiple job providers."""
    
    def __init__(self):
        self.config_manager = ConfigManager()
        self.http_client = AsyncHttpClient(
            timeout=30,
            max_concurrent=10,
            default_rate_limit=60
        )
        self.results = []
    
    async def scrape_provider(self, provider_name: str, companies: List[str] = None) -> ScrapingResult:
        """Scrape jobs from a single provider."""
        start_time = datetime.now()
        
        try:
            # Get provider configuration
            config = self.config_manager.get_provider_config(provider_name)
            if not config:
                logger.error(f"No configuration found for {provider_name}")
                return ScrapingResult(
                    provider=provider_name,
                    total_jobs=0,
                    duration_seconds=0,
                    errors=[f"No configuration found for {provider_name}"]
                )
            
            # Create provider instance
            provider_class = self._get_provider_class(provider_name)
            if not provider_class:
                logger.error(f"No provider class found for {provider_name}")
                return ScrapingResult(
                    provider=provider_name,
                    total_jobs=0,
                    duration_seconds=0,
                    errors=[f"No provider class found for {provider_name}"]
                )
            
            provider = provider_class(config, self.http_client)
            
            # Scrape jobs
            logger.info(f"Starting scrape for {provider_name}")
            
            if config.requires_company_list:
                if not companies:
                    logger.warning(f"{provider_name} requires company list but none provided")
                    jobs = []
                else:
                    jobs = await provider.scrape_jobs(companies)
            else:
                # Job boards don't need company list
                jobs = await provider.scrape_jobs()
            
            duration = (datetime.now() - start_time).total_seconds()
            
            logger.info(f"Completed {provider_name}: {len(jobs)} jobs in {duration:.2f}s")
            
            return ScrapingResult(
                provider=provider_name,
                total_jobs=len(jobs),
                duration_seconds=duration,
                errors=[]
            )
            
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            logger.error(f"Error scraping {provider_name}: {e}")
            return ScrapingResult(
                provider=provider_name,
                total_jobs=0,
                duration_seconds=duration,
                errors=[str(e)]
            )
    
    def _get_provider_class(self, provider_name: str):
        """Get provider class by name."""
        providers = {
            'greenhouse': GreenhouseProvider,
            'lever': LeverProvider,
            'web3career': Web3CareerProvider,
            'remoteok': RemoteOKProvider,
        }
        return providers.get(provider_name.lower())
    
    async def scrape_all(self, providers: List[str], companies: List[str] = None):
        """Scrape jobs from multiple providers concurrently."""
        logger.info(f"Starting multi-provider scrape for {len(providers)} providers")
        
        # Create tasks for all providers
        tasks = [
            self.scrape_provider(provider, companies)
            for provider in providers
        ]
        
        # Run all tasks concurrently
        self.results = await asyncio.gather(*tasks)
        
        # Print summary
        self._print_summary()
        
        return self.results
    
    def _print_summary(self):
        """Print scraping summary."""
        print("\n" + "="*80)
        print("SCRAPING SUMMARY")
        print("="*80)
        
        total_jobs = 0
        total_duration = 0
        successful_providers = 0
        
        for result in self.results:
            status = "✓" if not result.errors else "✗"
            print(f"{status} {result.provider:15} | Jobs: {result.total_jobs:5} | Time: {result.duration_seconds:.2f}s")
            
            if result.errors:
                for error in result.errors:
                    print(f"  └─ Error: {error}")
            
            total_jobs += result.total_jobs
            total_duration += result.duration_seconds
            if not result.errors:
                successful_providers += 1
        
        print("-"*80)
        print(f"Total: {total_jobs} jobs from {successful_providers}/{len(self.results)} providers")
        print(f"Total time: {total_duration:.2f}s")
        print("="*80)
    
    async def cleanup(self):
        """Cleanup resources."""
        await self.http_client.close()


async def main():
    """Main function to run the multi-provider scraper."""
    
    # Initialize scraper
    scraper = MultiProviderScraper()
    
    # Define providers to scrape
    providers = [
        'greenhouse',
        'lever',
        'web3career',
        'remoteok'
    ]
    
    # Define companies for ATS providers
    companies = [
        'coinbase',
        'paradigm',
        'opensea',
        'uniswap',
        'compound'
    ]
    
    try:
        # Run the scraper
        results = await scraper.scrape_all(providers, companies)
        
        # Save results to file
        output_file = f"scraping_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(
                [result.model_dump() for result in results],
                f,
                indent=2,
                default=str
            )
        print(f"\nResults saved to {output_file}")
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    
    finally:
        await scraper.cleanup()


if __name__ == "__main__":
    print("Multi-Provider Job Scraper")
    print("==========================\n")
    
    # Run the async scraper
    asyncio.run(main())