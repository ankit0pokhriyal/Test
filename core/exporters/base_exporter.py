from abc import ABC, abstractmethod


class BaseExporter(ABC):

    @abstractmethod
    def export(self, diagram, output_path):
        pass