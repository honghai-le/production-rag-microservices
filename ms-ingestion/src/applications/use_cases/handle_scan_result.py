"""After the malware scan: clean files move to the raw bucket and start the workflow; anything else is quarantined."""

from __future__ import annotations

from src.applications.dtos import ScanResultRequest, ScanResultResponse, WorkflowStart
from src.applications.errors import ApplicationError, IngestionError
from src.applications.ports import DocumentStorePort, ObjectStoragePort, WorkflowPort
from src.domains import ArtifactPaths, ObjectLocation

CLEAN = "NO_THREATS_FOUND"


class HandleScanResultUseCase:
    def __init__(
        self,
        storage: ObjectStoragePort,
        store: DocumentStorePort,
        workflow: WorkflowPort,
        *,
        raw_bucket: str,
        quarantine_bucket: str,
    ) -> None:
        self._storage = storage
        self._store = store
        self._workflow = workflow
        self._raw_bucket = raw_bucket
        self._quarantine_bucket = quarantine_bucket

    def execute(self, request: ScanResultRequest) -> ScanResultResponse:
        try:
            return self._handle(request)
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The scan result could not be handled.", cause=exc) from exc

    def _handle(self, request: ScanResultRequest) -> ScanResultResponse:
        landed = request.object
        if request.scan_status != CLEAN:
            # THREATS_FOUND, UNSUPPORTED (e.g. encrypted archives), ACCESS_DENIED and FAILED all fail closed.
            self._storage.move(landed, ObjectLocation(bucket=self._quarantine_bucket, key=landed.key))
            # TODO: record the rejection on the upload record; alert security on THREATS_FOUND.
            return ScanResultResponse(action="quarantined")

        upload_id, filename = landed.key.split("/", 1)
        upload = self._store.get_upload(upload_id)
        version = self._storage.sha256(landed)
        paths = ArtifactPaths.for_version(upload.document_id, version, filename)
        self._storage.copy(landed, ObjectLocation(bucket=self._raw_bucket, key=paths.raw))
        start = WorkflowStart(upload_id=upload_id, document_id=upload.document_id, version=version, filename=filename)
        execution_arn = self._workflow.start(
            # One name per version: the same version never runs twice at once.
            name=f"{upload.document_id}-{version[:16]}",
            payload={
                "upload_id": start.upload_id,
                "document_id": start.document_id,
                "version": start.version,
                "filename": start.filename,
            },
        )
        return ScanResultResponse(action="started", execution_arn=execution_arn)
