"""Public package exports for the GAIA agent."""

from dotenv import load_dotenv

load_dotenv()

from .orchestrator import GaiaAgent

__all__ = ["GaiaAgent"]
