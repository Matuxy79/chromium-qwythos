# backend/qwythos/tools/web_search.py
from typing import Optional
from langchain.tools import BaseTool
from langchain.utilities import SerpAPIWrapper
from pydantic import Field


class WebSearchTool(BaseTool):
    """
    A tool for performing web searches using SerpAPI.
    This tool can be used by any model to fetch up-to-date information from the web.
    """
    name = "web_search"
    description = """
    A wrapper around SerpAPI for performing web searches.
    Useful for fetching up-to-date information, news, or details about entities.
    Input should be a search query.
    """

    def _run(self, query: str) -> str:
        """Use the tool to run the search query."""
        search = SerpAPIWrapper()
        return search.run(query)

    async def _arun(self, query: str) -> str:
        """Asynchronously run the search query."""
        search = SerpAPIWrapper()
        return await search.arun(query)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.serpapi_key = kwargs.get("serpapi_key", None)
        if self.serpapi_key:
            self.search = SerpAPIWrapper(serpapi_key=self.serpapi_key)
        else:
            self.search = SerpAPIWrapper()