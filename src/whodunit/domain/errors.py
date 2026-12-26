class WhodunitError(Exception):
    pass


class PatchRejected(WhodunitError):
    pass


class CaseNotFound(WhodunitError):
    pass


class CatalogueError(WhodunitError):
    pass


class SimulationFailed(WhodunitError):
    pass


class ConfigurationError(WhodunitError):
    pass


class ModelUnavailable(WhodunitError):
    pass


class InvestigationCancelled(WhodunitError):
    pass
