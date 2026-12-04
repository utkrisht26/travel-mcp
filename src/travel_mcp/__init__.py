"""
All-in-One Travel MCP Server.

A Model Context Protocol server for AI travel planning: POI discovery
(OpenTripMap), routing (OSRM), weather (Open-Meteo), currency (Frankfurter),
plus offline timezone and country information.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("travel-mcp")
except PackageNotFoundError:  # running from a source checkout without installing
    __version__ = "0.0.0+local"
