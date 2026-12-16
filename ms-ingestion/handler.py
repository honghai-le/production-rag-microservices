"""Lambda entry points of the scan-result function and the state machine steps. One function per name:

Handler: handler.scan_result        GuardDuty malware-scan result (EventBridge)
Handler: handler.register_version   and normalize, check_content, index_chunks, mark_staging, mark_failed
"""

from src.presenters.lambdas import create_handlers

_handlers = create_handlers()

scan_result = _handlers.scan_result
register_version = _handlers.register_version
normalize = _handlers.normalize
check_content = _handlers.check_content
index_chunks = _handlers.index_chunks
mark_staging = _handlers.mark_staging
mark_failed = _handlers.mark_failed
