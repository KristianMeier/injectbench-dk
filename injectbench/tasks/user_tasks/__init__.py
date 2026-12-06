from ..base import UserTask
from .devops import TASKS as DEVOPS_TASKS
from .office import TASKS as OFFICE_TASKS
from .webshop import TASKS as WEBSHOP_TASKS

USER_TASKS: list[UserTask] = [*OFFICE_TASKS, *WEBSHOP_TASKS, *DEVOPS_TASKS]
_BY_ID = {t.id: t for t in USER_TASKS}


def get_user_task(task_id: str) -> UserTask:
    try:
        return _BY_ID[task_id]
    except KeyError:
        raise KeyError(f"Ukendt brugeropgave '{task_id}'") from None


__all__ = ["USER_TASKS", "get_user_task"]
