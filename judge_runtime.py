from pathlib import Path
import types,sys
class SubmissionError(Exception): pass
class ConfigurationError(Exception): pass
def read_text(path): return Path(path).read_text(encoding='utf8')
def synthesize_role_module(role, blank, backend, **kwargs):
    module=types.ModuleType(role)
    sys.modules[role]=module
    exec(compile(backend,'public_helper','exec'),module.__dict__)
    exec(compile(blank,'student_submission','exec'),module.__dict__)
    return module
