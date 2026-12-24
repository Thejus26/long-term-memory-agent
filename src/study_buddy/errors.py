"""Exception hierarchy for study_buddy."""


class StudyBuddyError(Exception):
    """Base exception for all study_buddy errors."""


class ToolError(StudyBuddyError):
    """Base exception for tool-related errors."""


class UnknownToolError(ToolError):
    """Raised when the model requests a tool that is not registered."""


class InvalidArgumentsError(ToolError):
    """Raised when tool arguments fail validation."""


class ToolExecutionError(ToolError):
    """Raised when a tool fails during execution."""


class LLMError(StudyBuddyError):
    """Base exception for LLM client errors."""


class APIError(LLMError):
    """Raised when the LLM API returns an error response."""


class RateLimitError(LLMError):
    """Raised when the LLM API rejects a request due to rate limiting."""


class LLMTimeoutError(LLMError):
    """Raised when a request to the LLM API times out."""


class EmbeddingError(StudyBuddyError):
    """Raised when generating text embeddings fails."""


class MemoryStoreError(StudyBuddyError):
    """Raised when reading from or writing to the memory store fails."""


class MaxIterationsError(StudyBuddyError):
    """Raised when the agent loop reaches its maximum iteration limit."""

    def __init__(self, iterations: int) -> None:
        self.iterations = iterations
        super().__init__(f"Agent loop stopped after {iterations} iterations.")


class ConfigError(StudyBuddyError):
    """Raised when configuration loading or validation fails."""
