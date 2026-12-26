"""The six pages of the open panel."""

from .convert import ConvertPage
from .focus import FocusPage
from .media import MediaPage
from .overview import OverviewPage
from .send import SendPage
from .tasks import TasksPage

__all__ = ["OverviewPage", "MediaPage", "FocusPage", "SendPage", "ConvertPage", "TasksPage"]
