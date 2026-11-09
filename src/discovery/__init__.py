"""Package init for discovery."""
from .inscode_finder import InsCodeFinder
from .registry import Instrument, InstrumentRegistry

__all__ = ["InsCodeFinder", "Instrument", "InstrumentRegistry"]
