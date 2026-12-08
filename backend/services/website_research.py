"""Website research service for extracting business contact information."""

import asyncio
import logging
import re
import urllib.parse
import urllib.robotparser
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Set, Tuple
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from backend.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ResearchResult:
    """Result of website research."""
    url: str
    emails: List[str] = field(default_factory=list)
    phones: List[str] = field(default_factory=list)
    contact_pages: List[str] = field(default_factory=list)
    about_pages: List[str] = field(default_factory=list)
    social_media: Dict[str, str] = field(default_factory=dict)
    title: str = ""
    description: str = ""
    status_code: int = 0
    content_type: str = ""
    researched_at: datetime = field(default_factory=datetime.utcnow)
    error: Optional[str] = None


@dataclass
class BusinessContactInfo:
    """Aggregated contact information for a business."""
    website: str
    emails: List[str] = field(default_factory=list)
    phones: List[str] = field(default_factory=list)
    address: str = ""
    social_media: Dict[str, str] = field(default_factory=dict)
    sources: List[str] = field(default_factory=list)  # URLs where info was found
    verified_at: datetime = field(default_factory=datetime.utcnow)


class WebsiteResearchService:
    """Service for researching business websites to find contact information."""

    # Email regex pattern
    EMAIL_PATTERN = re.compile(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    )

    # Phone regex patterns (Indian and international)
    PHONE_PATTERNS = [
        re.compile(r'\+91[\s-]?\d{10}'),  # +91 XXXXXXXXXX
        re.compile(r'\+91[\s-]?\d{5}[\s-]?\d{5}'),  # +91 XXXXX XXXXX
        re.compile(r'\b\d{10}\b'),  # 10 digits
        re.compile(r'\b\d{5}[\s-]?\d{5}\b'),  # 5-5 format
        re.compile(r'\+?\d{1,3}[\s-]?\(?\d{3}\)?[\s-]?\d{3}[\s-]?\d{4}'),  # International
        re.compile(r'\(\d{3}\)\s*\d{3}[\s-]?\d{4}'),  # (XXX) XXX-XXXX
        re.compile(r'\d{3}[\s-]?\d{3}[\s-]?\d{4}'),  # XXX-XXX-XXXX
    ]

    # Social media patterns
    SOCIAL_PATTERNS = {
        "facebook": re.compile(r'(?:https?://)?(?:www\.)?facebook\.com/[\w.]+', re.I),
        "twitter": re.compile(r'(?:https?://)?(?:www\.)?(?:twitter\.com|x\.com)/[\w.]+', re.I),
        "linkedin": re.compile(r'(?:https?://)?(?:www\.)?linkedin\.com/(?:in|company)/[\w.-]+', re.I),
        "instagram": re.compile(r'(?:https?://)?(?:www\.)?instagram\.com/[\w.]+', re.I),
        "youtube": re.compile(r'(?:https?://)?(?:www\.)?youtube\.com/(?:c/|channel/|user/)?[\w.]+', re.I),
    }

    # Common contact page paths
    CONTACT_PATHS = [
        "/contact", "/contact-us", "/contactus", "/get-in-touch", "/getintouch",
        "/about", "/about-us", "/aboutus", "/company", "/our-story",
        "/reach-us", "/reachus", "/enquiry", "/inquiry", "/support",
    ]

    def __init__(
        self,
        timeout: int = None,
        max_retries: int = None,
        backoff_factor: float = None,
        respect_robots: bool = None,
    ):
        self.timeout = timeout or settings.REQUEST_TIMEOUT
        self.max_retries = max_retries or settings.MAX_RETRIES
        self.backoff_factor = backoff_factor or settings.BACKOFF_FACTOR
        self.respect_robots = respect_robots if respect_robots is not None else settings.RESPECT_ROBOTS_TXT
        self.user_agent = settings.USER_AGENT

        self.client: Optional[httpx.AsyncClient] = None
        self._robots_cache: Dict[str, urllib.robotparser.RobotFileParser] = {}

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self.client is None or self.client.is_closed:
            self.client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout),
                limits=httpx.Limits(max_connections=settings.DEFAULT_MAX_CONCURRENT_REQUESTS),
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            )
        return self.client

    async def close(self):
        """Close HTTP client."""
        if self.client and not self.client.is_closed:
            await self.client.aclose()

    async def _check_robots_txt(self, base_url: str, path: str) -> bool:
        """Check if path is allowed by robots.txt."""
        if not self.respect_robots:
            return True

        parsed = urlparse(base_url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

        if robots_url not in self._robots_cache:
            try:
                client = await self._get_client()
                response = await client.get(robots_url, timeout=10.0)
                if response.status_code == 200:
                    rp = urllib.robotparser.RobotFileParser()
                    rp.parse(response.text.splitlines())
                    self._robots_cache[robots_url] = rp
                else:
                    self._robots_cache[robots_url] = None
            except Exception:
                self._robots_cache[robots_url] = None

        rp = self._robots_cache.get(robots_url)
        if rp:
            return rp.can_fetch(self.user_agent, path)
        return True

    async def _fetch_with_retry(self, url: str) -> Optional[httpx.Response]:
        """Fetch URL with retry logic and exponential backoff."""
        client = await self._get_client()

        for attempt in range(self.max_retries + 1):
            try:
                if not await self._check_robots_txt(url, urlparse(url).path):
                    logger.warning(f"Robots.txt disallows: {url}")
                    return None

                response = await client.get(url)
                return response
            except httpx.TimeoutException:
                logger.warning(f"Timeout fetching {url} (attempt {attempt + 1})")
            except httpx.HTTPStatusError as e:
                if e.response.status_code >= 500:
                    logger.warning(f"Server error {e.response.status_code} for {url} (attempt {attempt + 1})")
                else:
                    logger.debug(f"HTTP {e.response.status_code} for {url}")
                    return e.response
            except Exception as e:
                logger.warning(f"Error fetching {url}: {e} (attempt {attempt + 1})")

            if attempt < self.max_retries:
                await asyncio.sleep(self.backoff_factor * (2 ** attempt))

        return None

    def _extract_emails(self, text: str) -> List[str]:
        """Extract email addresses from text."""
        emails = self.EMAIL_PATTERN.findall(text)
        # Filter out common false positives
        filtered = []
        for email in emails:
            email_lower = email.lower()
            if not any(skip in email_lower for skip in [
                'example.com', 'test.com', 'domain.com', 'email.com',
                'noreply', 'no-reply', 'donotreply', 'do-not-reply',
                'admin@', 'info@', 'support@', 'help@', 'sales@',
            ]):
                filtered.append(email)
        return list(set(filtered))

    def _extract_phones(self, text: str) -> List[str]:
        """Extract phone numbers from text."""
        phones = []
        for pattern in self.PHONE_PATTERNS:
            matches = pattern.findall(text)
            phones.extend(matches)

        # Clean and normalize
        cleaned = []
        for phone in phones:
            # Remove non-digit characters except + and spaces
            cleaned_phone = re.sub(r'[^\d+\s()-]', '', phone)
            cleaned_phone = re.sub(r'\s+', ' ', cleaned_phone).strip()
            if len(re.sub(r'\D', '', cleaned_phone)) >= 10:
                cleaned.append(cleaned_phone)

        return list(set(cleaned))

    def _extract_social_media(self, html: str, base_url: str) -> Dict[str, str]:
        """Extract social media links from HTML."""
        social = {}
        soup = BeautifulSoup(html, 'html.parser')

        # Check meta tags and links
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)

            for platform, pattern in self.SOCIAL_PATTERNS.items():
                if pattern.match(full_url) and platform not in social:
                    social[platform] = full_url

        return social

    def _find_contact_pages(self, html: str, base_url: str) -> List[str]:
        """Find potential contact page URLs."""
        soup = BeautifulSoup(html, 'html.parser')
        contact_urls = []

        for link in soup.find_all('a', href=True):
            href = link['href'].lower()
            full_url = urljoin(base_url, link['href'])

            for path in self.CONTACT_PATHS:
                if path in href or href.endswith(path):
                    if full_url not in contact_urls:
                        contact_urls.append(full_url)

        return contact_urls

    async def _research_single_page(self, url: str) -> ResearchResult:
        """Research a single page for contact information."""
        response = await self._fetch_with_retry(url)

        if response is None:
            return ResearchResult(url=url, error="Failed to fetch")

        if response.status_code != 200:
            return ResearchResult(
                url=url,
                status_code=response.status_code,
                error=f"HTTP {response.status_code}"
            )

        content_type = response.headers.get('content-type', '')
        if 'text/html' not in content_type.lower():
            return ResearchResult(
                url=url,
                status_code=response.status_code,
                content_type=content_type,
                error="Not HTML content"
            )

        html = response.text
        soup = BeautifulSoup(html, 'html.parser')

        # Get page text
        text = soup.get_text(separator=' ', strip=True)

        # Extract information
        emails = self._extract_emails(text)
        phones = self._extract_phones(text)
        social = self._extract_social_media(html, url)
        contact_pages = self._find_contact_pages(html, url)

        # Get title and description
        title = soup.title.string if soup.title else ""
        description = ""
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc:
            description = meta_desc.get('content', '')

        return ResearchResult(
            url=url,
            emails=emails,
            phones=phones,
            contact_pages=contact_pages,
            social_media=social,
            title=title,
            description=description,
            status_code=response.status_code,
            content_type=content_type,
        )

    async def research_website(
        self,
        website: str,
        max_pages: int = 10,
        extract_email: bool = True,
        extract_phone: bool = True,
    ) -> BusinessContactInfo:
        """
        Research a business website for contact information.

        Args:
            website: Business website URL
            max_pages: Maximum pages to crawl
            extract_email: Whether to extract emails
            extract_phone: Whether to extract phones

        Returns:
            BusinessContactInfo with aggregated results
        """
        # Normalize URL
        if not website.startswith(('http://', 'https://')):
            website = 'https://' + website

        parsed = urlparse(website)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        visited: Set[str] = set()
        to_visit: List[str] = [base_url]
        all_results: List[ResearchResult] = []

        # Start with homepage
        homepage_result = await self._research_single_page(base_url)
        all_results.append(homepage_result)
        visited.add(base_url)

        # Add contact pages to visit
        for contact_url in homepage_result.contact_pages:
            if contact_url not in visited and len(to_visit) < max_pages:
                to_visit.append(contact_url)

        # Visit other pages
        while to_visit and len(visited) < max_pages:
            url = to_visit.pop(0)
            if url in visited:
                continue

            visited.add(url)
            result = await self._research_single_page(url)
            all_results.append(result)

            # Add new contact pages found
            for contact_url in result.contact_pages:
                if contact_url not in visited and contact_url not in to_visit and len(to_visit) < max_pages:
                    to_visit.append(contact_url)

            # Rate limiting
            await asyncio.sleep(settings.DEFAULT_DELAY_BETWEEN_REQUESTS)

        # Aggregate results
        all_emails = []
        all_phones = []
        all_social = {}
        sources = []

        for result in all_results:
            if extract_email:
                all_emails.extend(result.emails)
            if extract_phone:
                all_phones.extend(result.phones)
            all_social.update(result.social_media)
            if result.emails or result.phones:
                sources.append(result.url)

        return BusinessContactInfo(
            website=website,
            emails=list(set(all_emails)),
            phones=list(set(all_phones)),
            social_media=all_social,
            sources=list(set(sources)),
        )

    async def research_multiple_websites(
        self,
        websites: List[str],
        max_concurrent: int = 3,
        max_pages_per_site: int = 10,
        extract_email: bool = True,
        extract_phone: bool = True,
    ) -> Dict[str, BusinessContactInfo]:
        """
        Research multiple websites concurrently.

        Args:
            websites: List of website URLs
            max_concurrent: Maximum concurrent research tasks
            max_pages_per_site: Max pages per website
            extract_email: Whether to extract emails
            extract_phone: Whether to extract phones

        Returns:
            Dict mapping website to BusinessContactInfo
        """
        semaphore = asyncio.Semaphore(max_concurrent)

        async def research_one(url: str) -> Tuple[str, BusinessContactInfo]:
            async with semaphore:
                result = await self.research_website(
                    url,
                    max_pages=max_pages_per_site,
                    extract_email=extract_email,
                    extract_phone=extract_phone,
                )
                return url, result

        tasks = [research_one(url) for url in websites]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        output = {}
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Research failed: {result}")
            elif isinstance(result, tuple):
                url, info = result
                output[url] = info

        return output