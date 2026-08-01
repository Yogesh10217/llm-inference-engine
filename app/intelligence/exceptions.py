class IntelligenceException(Exception):
    """Base exception for all Intelligence module errors."""
    pass


class PolicyEvaluationError(IntelligenceException):
    """Raised when a policy fails to evaluate."""
    pass


class CostLimitExceededError(IntelligenceException):
    """Raised when a request exceeds budget or max cost constraints."""
    pass


class ExperimentResolutionError(IntelligenceException):
    """Raised when an A/B experiment cannot be resolved."""
    pass
