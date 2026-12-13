"""Application errors. Each class carries the CLI exit code it maps to."""


class NexusError(Exception):
    exit_code = 1


class ConfigurationError(NexusError):
    exit_code = 3
