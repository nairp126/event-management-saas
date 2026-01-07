"""
Stacks module initialization.

This module contains all CDK stack definitions for the Attendance SaaS application.
"""
from .base_stack import BaseStack
from .network_stack import NetworkStack
from .identity_stack import IdentityStack
from .storage_stack import StorageStack
from .data_stack import DataStack
from .compute_stack import ComputeStack
from .messaging_stack import MessagingStack
from .monitoring_stack import MonitoringStack

__all__ = [
    "BaseStack",
    "NetworkStack",
    "IdentityStack", 
    "StorageStack",
    "DataStack",
    "ComputeStack",
    "MessagingStack",
    "MonitoringStack"
]