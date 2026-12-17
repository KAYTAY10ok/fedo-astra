"""Errors that end a command, with the exit codes of docs/CONTRACTS.md section 3."""


class NoctisError(Exception):
    code = 1

    def __init__(self, message, code=None, **data):
        super().__init__(message)
        self.message = message
        self.data = data
        if code is not None:
            self.code = code


class BusyError(NoctisError):
    """Another command holds a lock: worth another try later."""


class UsageError(NoctisError):
    code = 2


class AuthError(NoctisError):
    code = 3
