# Job Scraper Toolkit

A powerful, async Python library for scraping job postings from multiple Applicant Tracking Systems (ATS) and job boards. Built with modern Python practices, featuring rate limiting, retry logic, and a unified data model.

## 🚀 Features

- **Multiple Provider Support**: Scrape from 8+ different job platforms
- **Async/Await**: High-performance concurrent scraping
- **Rate Limiting**: Built-in rate limiting to respect API quotas
- **Retry Logic**: Automatic retries with exponential backoff
- **Unified Data Model**: Consistent job data structure across all providers
- **Extensible**: Easy to add new job providers
- **Type Hints**: Full type annotation support
- **Logging**: Comprehensive logging for debugging

## 📦 Supported Providers

### Applicant Tracking Systems (ATS)
- **Greenhouse** - Popular ATS used by many tech companies
- **Lever** - Modern recruiting platform
- **Ashby** - All-in-one recruiting software
- **Workable** - Collaborative hiring platform
- **Recruitee** - User-friendly ATS

### Job Boards
- **Web3.career** - Specialized Web3/blockchain job board
- **RemoteOK** - Remote work job board
- **Getro** - Startup and tech job platform

## 🔧 Installation

```bash
# Clone the repository
git clone https://github.com/nbelthan/jobscraper.git
cd jobscraper

# Install dependencies
pip install -r requirements.txt

# Or install as a package
pip install -e .
```

### Dependencies
- Python 3.8+
- httpx (async HTTP client)
- pydantic (data validation)
- tenacity (retry logic)
- pyyaml (configuration)

## 🎯 Quick Start

### Basic Usage

```python
import asyncio
from jobscraper import GreenhouseProvider, AsyncHttpClient, ProviderConfig

async def main():
    # Setup HTTP client
    http_client = AsyncHttpClient()
    
    # Configure provider
    config = ProviderConfig(
        name="Greenhouse",
        url_template="https://boards-api.greenhouse.io/v1/boards/{company}/jobs",
        rate_limit_per_minute=100
    )
    
    # Create scraper instance
    scraper = GreenhouseProvider(config, http_client)
    
    # Scrape jobs from specific companies
    companies = ["coinbase", "uniswap", "paradigm"]
    jobs = await scraper.scrape_jobs(companies)
    
    # Print results
    for job in jobs:
        print(f"{job.company} - {job.title} ({job.location})")
    
    # Cleanup
    await http_client.close()

# Run the scraper
asyncio.run(main())
```

### Using Configuration Manager

```python
import asyncio
from jobscraper import ConfigManager, AsyncHttpClient
from jobscraper.scrapers import GreenhouseProvider

async def main():
    # Load configuration
    config_manager = ConfigManager()
    greenhouse_config = config_manager.get_provider_config("greenhouse")
    
    # Load company list
    companies = config_manager.load_company_list("tech_companies")
    
    # Setup and run scraper
    async with AsyncHttpClient() as http_client:
        scraper = GreenhouseProvider(greenhouse_config, http_client)
        jobs = await scraper.scrape_jobs(companies, fetch_descriptions=True)
        
        print(f"Scraped {len(jobs)} jobs from Greenhouse")

asyncio.run(main())
```

## 📊 Data Models

### Job Model

The unified `Job` model includes:

```python
class Job:
    id: str                    # Unique identifier (provider:job_id)
    provider: str              # Source provider name
    company: str               # Company name
    title: str                 # Job title
    department: Optional[str]  # Department/team
    job_type: Optional[str]    # full_time, part_time, contract, etc.
    experience_level: Optional[str]  # junior, mid, senior, etc.
    location: Optional[str]    # Job location
    remote_policy: Optional[str]     # remote, hybrid, on_site
    salary_min: Optional[int]        # Minimum salary
    salary_max: Optional[int]        # Maximum salary
    salary_currency: Optional[str]   # Currency code
    description: Optional[str]       # Job description (plain text)
    description_html: Optional[str]  # Job description (HTML)
    url: str                         # Job posting URL
    posted: Optional[str]            # Posted date (ISO format)
    metadata: Dict[str, Any]         # Provider-specific data
```

## 🛠️ Advanced Usage

### Scraping Multiple Providers

```python
import asyncio
from jobscraper import (
    AsyncHttpClient, ConfigManager,
    GreenhouseProvider, LeverProvider, Web3CareerProvider
)

async def scrape_all_providers():
    config_manager = ConfigManager()
    
    async with AsyncHttpClient() as http_client:
        # Setup providers
        providers = [
            GreenhouseProvider(
                config_manager.get_provider_config("greenhouse"),
                http_client
            ),
            LeverProvider(
                config_manager.get_provider_config("lever"),
                http_client
            ),
            Web3CareerProvider(
                config_manager.get_provider_config("web3career"),
                http_client
            )
        ]
        
        # Company lists for ATS providers
        companies = ["coinbase", "paradigm", "opensea", "uniswap"]
        
        all_jobs = []
        
        # Scrape from each provider
        for provider in providers:
            try:
                if provider.config.requires_company_list:
                    jobs = await provider.scrape_jobs(companies)
                else:
                    # Job boards don't need company list
                    jobs = await provider.scrape_jobs()
                
                all_jobs.extend(jobs)
                print(f"{provider.provider_name}: {len(jobs)} jobs")
            except Exception as e:
                print(f"Error with {provider.provider_name}: {e}")
        
        return all_jobs

# Run the multi-provider scraper
jobs = asyncio.run(scrape_all_providers())
print(f"Total jobs scraped: {len(jobs)}")
```

### Custom Rate Limiting

```python
from jobscraper import AsyncHttpClient

# Create client with custom settings
http_client = AsyncHttpClient(
    timeout=60,              # Request timeout in seconds
    max_concurrent=5,        # Max concurrent requests
    default_rate_limit=30    # Default requests per minute
)
```

### Fetching Job Descriptions

```python
# Fetch full job descriptions (makes additional HTTP requests)
jobs = await scraper.scrape_jobs(
    companies=["coinbase"],
    fetch_descriptions=True  # Fetches full HTML descriptions
)

for job in jobs:
    if job.description_html:
        print(f"Full description available for: {job.title}")
```

### Error Handling

```python
import logging
from jobscraper import GreenhouseProvider

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def scrape_with_error_handling():
    try:
        scraper = GreenhouseProvider(config, http_client)
        jobs = await scraper.scrape_jobs(["invalid-company"])
    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        # Handle error appropriately
        return []
```

## 📁 Configuration

### Provider Configuration (config/providers.yaml)

```yaml
greenhouse:
  name: "Greenhouse"
  url_template: "https://boards-api.greenhouse.io/v1/boards/{company}/jobs"
  rate_limit_per_minute: 100
  timeout_seconds: 30
  requires_company_list: true

lever:
  name: "Lever"
  url_template: "https://api.lever.co/v0/postings/{company}"
  rate_limit_per_minute: 100
  timeout_seconds: 30
  requires_company_list: true

web3career:
  name: "Web3Career"
  url_template: "https://web3.career/api/v1/jobs"
  rate_limit_per_minute: 60
  timeout_seconds: 30
  requires_company_list: false
```

### Company Lists (config/companies.json)

```json
{
  "description": "Tech companies list",
  "companies": [
    "coinbase",
    "paradigm",
    "opensea",
    "uniswap",
    "compound",
    "aave"
  ]
}
```

## 🔌 Extending the Library

### Adding a New Provider

1. Create a new file in `src/scrapers/ats/` or `src/scrapers/job_boards/`
2. Inherit from `BaseJobProvider`
3. Implement required methods:

```python
from typing import List, Optional
from ..base import BaseJobProvider
from ...models import Job, RawJobData

class NewATSProvider(BaseJobProvider):
    """Your new ATS provider"""
    
    async def fetch_jobs(self, companies: Optional[List[str]] = None) -> List[RawJobData]:
        """Fetch raw job data from the API"""
        # Implement API fetching logic
        pass
    
    def normalize_job(self, raw_job: dict, company: str) -> Optional[Job]:
        """Convert raw data to Job model"""
        # Implement normalization logic
        pass
```

## 🧪 Testing

```bash
# Run tests
pytest tests/

# Run with coverage
pytest tests/ --cov=jobscraper

# Run specific test
pytest tests/test_greenhouse.py
```

## 📈 Performance Tips

1. **Use connection pooling**: The `AsyncHttpClient` reuses connections
2. **Batch requests**: Scrape multiple companies concurrently
3. **Cache results**: Implement caching to avoid redundant API calls
4. **Respect rate limits**: Configure appropriate rate limits per provider
5. **Use fetch_descriptions sparingly**: It makes additional HTTP requests

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## 📝 License

MIT License - see LICENSE file for details

## 🙏 Acknowledgments

- Built with [httpx](https://www.python-httpx.org/) for async HTTP
- Data validation by [pydantic](https://pydantic-docs.helpmanual.io/)
- Retry logic powered by [tenacity](https://github.com/jd/tenacity)

## 📧 Contact

For questions or support, please open an issue on GitHub.

---

**Note**: This library is for educational purposes. Always respect the terms of service of the websites you're scraping and implement appropriate rate limiting.