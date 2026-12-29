from abc import ABC, abstractmethod


class BaseTracer(ABC):

    @abstractmethod
    def trace(self, source_code):
        pass