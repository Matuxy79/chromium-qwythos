# backend/qwythos/tools/web_search.py
from typing import Optional
from langchain_core.tools import BaseTool
from langchain_community.utilities import SerpAPIWrapper
from pydantic import Field


class WebSearchTool(BaseTool):
    """
    A tool for performing web searches using SerpAPI.
    This tool can be used by any model to fetch up-to-date information from the web.
    """
    name: str = "web_search"
    description: str = """
    A wrapper around SerpAPI for performing web searches.
    Useful for fetching up-to-date information, news, or details about entities.
    Input should be a search query.
    """

    serpapi_key: Optional[str] = None

    def _serpapi(self) -> SerpAPIWrapper:
        # Built lazily: SerpAPIWrapper raises at construction when no key is
        # configured (self.serpapi_key or SERPAPI_API_KEY), and the app must
        # still start up without one.
        if self.serpapi_key:
            return SerpAPIWrapper(serpapi_api_key=self.serpapi_key)
        return SerpAPIWrapper()

    def _run(self, query: str) -> str:
        """Use the tool to run the search query."""
        return self._serpapi().run(query)

    async def _arun(self, query: str) -> str:
        """Asynchronously run the search query."""
        return await self._serpapi().arun(query)