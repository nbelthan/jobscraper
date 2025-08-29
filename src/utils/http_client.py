"""
Async HTTP client with rate limiting and retry logic.
"""
import asyncio
import time
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
import httpx
import logging
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)


@dataclass
class RateLimiter:
    """Simple rate limiter using token bucket algorithm"""
    requests_per_minute: int
    tokens: float = field(default=0)
    last_update: float = field(default_factory=time.time)
    
    def can_proceed(self) -> bool:
        """Check if request can proceed"""
        now = time.time()
        time_passed = now - self.last_update
        
        # Add tokens based on time passed
        self.tokens = min(
            self.requests_per_minute,
            self.tokens + (time_passed * self.requests_per_minute / 60)
        )
        self.last_update = now
        
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False
    
    async def wait_for_token(self):
        """Wait until a token is available"""
        while not self.can_proceed():
            await asyncio.sleep(0.1)


class AsyncHttpClient:
    """Async HTTP client with rate limiting and retries"""
    
    def __init__(
        self, 
        timeout: int = 30,
        max_concurrent: int = 10,
        default_rate_limit: int = 60
    ):
        self.timeout = timeout
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.default_rate_limit = default_rate_limit
        self.rate_limiters: Dict[str, RateLimiter] = {}
        
        # Create HTTP client with retry transport
        transport = httpx.AsyncHTTPTransport(retries=3)
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            transport=transport,
            headers={
                "User-Agent": "JobScraper/1.0 (https://github.com/nbelthan/jobscraper)"
            }
        )

    def get_rate_limiter(self, provider: str, rate_limit: Optional[int] = None) -> RateLimiter:
        """Get or create rate limiter for provider"""
        if provider not in self.rate_limiters:
            limit = rate_limit or self.default_rate_limit
            self.rate_limiters[provider] = RateLimiter(requests_per_minute=limit)
        return self.rate_limiters[provider]

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException))
    )
    async def fetch_json(
        self, 
        url: str, 
        provider: str,
        rate_limit: Optional[int] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Optional[Dict[str, Any]]:
        """Fetch JSON data with rate limiting and retries"""
        
        async with self.semaphore:
            # Apply rate limiting
            rate_limiter = self.get_rate_limiter(provider, rate_limit)
            await rate_limiter.wait_for_token()
            
            try:
                request_headers = headers or {}
                logger.debug(f"Fetching URL: {url} (provider: {provider})")
                
                response = await self.client.get(url, headers=request_headers)
                response.raise_for_status()
                
                data = response.json()
                logger.debug(f"Successfully fetched data from {url}")
                return data
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    logger.warning(f"Rate limit hit for {url} (provider: {provider})")
                    # Wait longer for rate limit
                    await asyncio.sleep(60)
                    raise
                elif e.response.status_code in (404, 403):
                    logger.warning(f"Resource not found or forbidden: {url} (status: {e.response.status_code})")
                    return None
                else:
                    logger.error(f"HTTP error for {url}: {e.response.status_code}")
                    raise
                    
            except httpx.TimeoutException:
                logger.warning(f"Request timeout for {url}")
                raise
                
            except Exception as e:
                logger.error(f"Unexpected error fetching {url}: {str(e)}")
                raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException))
    )
    async def fetch_html(
        self, 
        url: str, 
        provider: str,
        rate_limit: Optional[int] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Optional[str]:
        """Fetch HTML content with rate limiting and retries"""
        
        async with self.semaphore:
            # Apply rate limiting
            rate_limiter = self.get_rate_limiter(provider, rate_limit)
            await rate_limiter.wait_for_token()
            
            try:
                request_headers = headers or {}
                # Add HTML-specific headers
                request_headers.update({
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                })
                
                logger.debug(f"Fetching HTML from {url}")
                
                response = await self.client.get(url, headers=request_headers)
                response.raise_for_status()
                
                html_content = response.text
                logger.debug(f"Successfully fetched HTML from {url} (length: {len(html_content)})")
                return html_content
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    logger.warning(f"Rate limit hit for HTML fetch: {url}")
                    await asyncio.sleep(60)
                    raise
                elif e.response.status_code in (404, 403):
                    logger.warning(f"HTML resource not found or forbidden: {url}")
                    return None
                else:
                    logger.error(f"HTTP error fetching HTML from {url}: {e.response.status_code}")
                    raise
                    
            except httpx.TimeoutException:
                logger.warning(f"HTML request timeout: {url}")
                raise
                
            except Exception as e:
                logger.error(f"Unexpected error fetching HTML from {url}: {str(e)}")
                raise

    async def fetch_multiple(
        self, 
        requests: List[Dict[str, Any]]
    ) -> List[Optional[Dict[str, Any]]]:
        """Fetch multiple URLs concurrently"""
        
        tasks = [
            self.fetch_json(
                url=req["url"],
                provider=req["provider"],
                rate_limit=req.get("rate_limit"),
                headers=req.get("headers")
            )
            for req in requests
        ]
        
        logger.info(f"Starting concurrent fetch of {len(tasks)} requests")
        start_time = time.time()
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        duration = time.time() - start_time
        logger.info(f"Completed concurrent fetch in {duration:.2f}s")
        
        # Convert exceptions to None
        processed_results = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Request failed: {str(result)}")
                processed_results.append(None)
            else:
                processed_results.append(result)
                
        return processed_results

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()