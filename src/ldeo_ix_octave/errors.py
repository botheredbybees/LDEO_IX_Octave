class ConfigError(Exception):
    """The configuration or an input is wrong. Carries every problem found, not only the first."""

    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


class BuildError(Exception):
    """The image cannot be built as asked."""
