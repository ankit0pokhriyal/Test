from abc import ABC, abstractmethod


class BaseRenderer(ABC):

    @abstractmethod
    def render(self, events, output_path):
        pass