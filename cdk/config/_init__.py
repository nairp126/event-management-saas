"""Configuration module for CDK application."""

from .environments import get_environment_config, get_current_environment, ENVIRONMENTS
from .constants import *

__all__ = [
    'get_environment_config',
    'get_current_environment', 
    'ENVIRONMENTS'
]