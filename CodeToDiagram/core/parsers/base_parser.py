from abc import ABC, abstractmethod


class BaseParser(ABC):

    @abstractmethod
    def parse(self, source_code):
        pass

    def has_errors(self, tree):
        return tree.root_node.has_error