class TaskFlowError(Exception):
    status = 400


class NotFound(TaskFlowError):
    status = 404


class Forbidden(TaskFlowError):
    status = 403


class Unauthorized(TaskFlowError):
    status = 401


class Conflict(TaskFlowError):
    status = 409
