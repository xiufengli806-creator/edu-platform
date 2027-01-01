"""
Scraper Services Module
Port-Adapter pattern implementation for web scraping
"""
from app.scraper_services.interfaces import (
    IScraperService,
    IContentParser,
    ScrapeContext,
    ScrapeResult as ScraperResult,
)
from app.scraper_services.scraper_factory import ScraperFactory

__all__ = [
    "IScraperService",
    "IContentParser",
    "ScrapeContext",
    "ScraperResult",
    "ScraperFactory",
]
