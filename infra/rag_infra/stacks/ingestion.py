"""rag-ingestion: upload API, malware scan handling, the ingestion state machine and its own steps.

The processing Lambdas (parser, ocr, chunking, embedder) are their own stacks; the state machine
calls them by ARN. The functions here run in the VPC because they reach DocumentDB, OpenSearch and
ms-guardrail's internal load balancer.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_guardduty as guardduty
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_stepfunctions as sfn
from constructs import Construct

from rag_infra.assets import REPO_ROOT, python_lambda_code
from rag_infra.components import PythonLambda, secrets_under
from rag_infra.config import DeployConfig
from rag_infra.stacks.platform import PlatformStack

SCAN_RESULT_DETAIL_TYPE = "GuardDuty Malware Protection Object Scan Result"


class IngestionStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        platform: PlatformStack,
        config: DeployConfig,
        parser: lambda_.IFunction,
        ocr: lambda_.IFunction,
        chunking: lambda_.IFunction,
        embedder: lambda_.IFunction,
        guardrail_scan_target: str,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self._config = config
        self._platform = platform
        stage = config.stage

        # ---------- Storage (raw and derived are in rag-platform) ----------
        landing = s3.Bucket(
            self,
            "Landing",
            bucket_name=f"rag-{stage}-landing-{self.account}",
            encryption=s3.BucketEncryption.KMS_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            lifecycle_rules=[s3.LifecycleRule(id="expire-landing", expiration=Duration.days(7))],
            # The browser POSTs the file as a form, to the presigned POST the API returned.
            cors=[
                s3.CorsRule(
                    allowed_methods=[s3.HttpMethods.POST],
                    allowed_origins=[config.admin_ui_origin],
                    allowed_headers=["*"],
                    max_age=3000,
                )
            ],
            removal_policy=RemovalPolicy.RETAIN,
        )
        quarantine = s3.Bucket(
            self,
            "Quarantine",
            bucket_name=f"rag-{stage}-quarantine-{self.account}",
            encryption=s3.BucketEncryption.KMS_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
            # TODO: bucket policy that denies GetObject to everyone except the security team role.
        )

        # ---------- Malware scan of the landing bucket ----------
        malware_role = iam.Role(
            self,
            "MalwareProtectionRole",
            assumed_by=iam.ServicePrincipal("malware-protection-plan.guardduty.amazonaws.com"),
            # TODO: the role policy from the GuardDuty Malware Protection for S3 docs (its EventBridge
            # managed rule, s3:GetObject and PutObjectTagging on the landing bucket, kms:Decrypt).
        )
        guardduty.CfnMalwareProtectionPlan(
            self,
            "MalwareProtectionPlan",
            role=malware_role.role_arn,
            protected_resource=guardduty.CfnMalwareProtectionPlan.CFNProtectedResourceProperty(
                s3_bucket=guardduty.CfnMalwareProtectionPlan.S3BucketProperty(bucket_name=landing.bucket_name)
            ),
            actions=guardduty.CfnMalwareProtectionPlan.CFNActionsProperty(
                tagging=guardduty.CfnMalwareProtectionPlan.CFNTaggingProperty(status="ENABLED")
            ),
        )

        # ---------- Functions: one package for every function of this service ----------
        bus = events.EventBus(self, "EventBus", event_bus_name=f"rag-{stage}")
        self._code = python_lambda_code(
            "ms-ingestion",
            files=["handler.py", "api_handler.py", "src"],
            protos=["rag/guardrail/v1/guardrail.proto"],  # client of ms-guardrail ScanContent
        )
        self._environment = {
            "LANDING_BUCKET": landing.bucket_name,
            "QUARANTINE_BUCKET": quarantine.bucket_name,
            "RAW_BUCKET": platform.raw_bucket.bucket_name,
            "DERIVED_BUCKET": platform.derived_bucket.bucket_name,
            "MONGO_URI_SECRET_ID": f"rag/{stage}/ingestion/docdb",
            "OPENSEARCH_HOST": config.opensearch_host,
            "OPENSEARCH_WRITE_ALIAS": "knowledge-write",
            # Lambda cannot resolve Service Connect names: the internal ALB forwards ScanContent.
            "GUARDRAIL_TARGET": guardrail_scan_target,
            "EVENT_BUS_NAME": bus.event_bus_name,
        }
        secrets = secrets_under(self, f"rag/{stage}/ingestion/")
        domain = f"{config.opensearch_domain_arn}/*"

        api = self._function("Api", "api", "api_handler.handler", UPLOAD_URL_TTL_SECONDS="900", MAX_UPLOAD_MB="100")
        landing.grant_put(api)
        bus.grant_put_events_to(api)
        api.add_to_role_policy(secrets)
        api.add_to_role_policy(
            iam.PolicyStatement(actions=["es:ESHttpPost", "es:ESHttpPut", "es:ESHttpGet"], resources=[domain])
        )

        register_version = self._function("RegisterVersion", "register-version", "handler.register_version")
        register_version.add_to_role_policy(secrets)

        normalize = self._function(
            "Normalize", "normalize", "handler.normalize", memory_mib=1024, timeout=Duration.seconds(300)
        )
        platform.derived_bucket.grant_read_write(normalize)

        # Pieces are scanned one by one, each with GUARDRAIL_TIMEOUT_SECONDS.
        check_content = self._function(
            "CheckContent", "check-content", "handler.check_content", timeout=Duration.seconds(300)
        )
        platform.derived_bucket.grant_read(check_content)

        index_chunks = self._function(
            "IndexChunks", "index-chunks", "handler.index_chunks", memory_mib=1024, timeout=Duration.seconds(300)
        )
        platform.derived_bucket.grant_read(index_chunks)
        index_chunks.add_to_role_policy(
            iam.PolicyStatement(actions=["es:ESHttpPost", "es:ESHttpPut"], resources=[domain])
        )

        mark_staging = self._function("MarkStaging", "mark-staging", "handler.mark_staging")
        mark_failed = self._function("MarkFailed", "mark-failed", "handler.mark_failed")
        for function in (mark_staging, mark_failed):
            function.add_to_role_policy(secrets)
            bus.grant_put_events_to(function)

        # ---------- State machine ----------
        steps = {
            "RegisterVersionFunctionArn": register_version,
            "ParserFunctionArn": parser,
            "OcrFunctionArn": ocr,
            "NormalizeFunctionArn": normalize,
            "CheckContentFunctionArn": check_content,
            "ChunkingFunctionArn": chunking,
            "EmbedderFunctionArn": embedder,
            "IndexChunksFunctionArn": index_chunks,
            "MarkStagingFunctionArn": mark_staging,
            "MarkFailedFunctionArn": mark_failed,
        }
        state_machine = sfn.StateMachine(
            self,
            "StateMachine",
            state_machine_name=f"rag-{stage}-ingestion",
            state_machine_type=sfn.StateMachineType.STANDARD,
            definition_body=sfn.DefinitionBody.from_file(
                str(REPO_ROOT / "ms-ingestion" / "statemachine" / "ingestion.asl.json")
            ),
            definition_substitutions={key: function.function_arn for key, function in steps.items()},
            tracing_enabled=True,
            logs=sfn.LogOptions(
                destination=logs.LogGroup(
                    self,
                    "StateMachineLogs",
                    log_group_name=f"/aws/vendedlogs/states/rag-{stage}-ingestion",
                    retention=logs.RetentionDays.THREE_MONTHS,
                    removal_policy=RemovalPolicy.RETAIN if config.is_prod else RemovalPolicy.DESTROY,
                ),
                level=sfn.LogLevel.ERROR,
                include_execution_data=False,
            ),
        )
        # The definition is a file, so CDK cannot see which functions it calls: grant each one.
        for function in steps.values():
            function.grant_invoke(state_machine)

        # ---------- Scan result: clean files go to raw and start the state machine ----------
        scan_result = self._function(
            "ScanResult",
            "scan-result",
            "handler.scan_result",
            memory_mib=1024,
            timeout=Duration.seconds(300),
            STATE_MACHINE_ARN=state_machine.state_machine_arn,
        )
        for bucket in (landing, quarantine, platform.raw_bucket):
            bucket.grant_read_write(scan_result)
            bucket.grant_delete(scan_result)
        scan_result.add_to_role_policy(secrets)
        state_machine.grant_start_execution(scan_result)
        events.Rule(
            self,
            "ScanResultRule",
            event_pattern=events.EventPattern(
                source=["aws.guardduty"],
                detail_type=[SCAN_RESULT_DETAIL_TYPE],
                detail={"s3ObjectDetails": {"bucketName": [landing.bucket_name]}},
            ),
            targets=[targets.LambdaFunction(scan_result, retry_attempts=4, max_event_age=Duration.hours(2))],
        )

        # ---------- Upload and review API ----------
        http_api = self._http_api(api)

        cloudwatch.Alarm(
            self,
            "WorkflowFailed",
            alarm_name=f"rag-{stage}-ingestion-failed",
            metric=state_machine.metric_failed(period=Duration.minutes(5), statistic="Sum"),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            # TODO: alarm action -> the operations SNS topic.
        )

        CfnOutput(self, "ApiUrl", value=http_api.api_endpoint)
        CfnOutput(self, "StateMachineArn", value=state_machine.state_machine_arn)
        CfnOutput(self, "EventBusName", value=bus.event_bus_name)

    def _function(
        self,
        construct_id: str,
        name: str,
        handler: str,
        *,
        memory_mib: int = 512,
        timeout: Duration = Duration.seconds(60),
        **environment: str,
    ) -> lambda_.Function:
        return PythonLambda(
            self,
            construct_id,
            config=self._config,
            function_name=f"ms-ingestion-{name}",
            code=self._code,
            handler=handler,
            memory_mib=memory_mib,
            timeout=timeout,
            environment={**self._environment, **environment},
            vpc=self._platform.vpc,
            security_groups=[self._platform.ingestion_security_group],
        ).function

    def _http_api(self, api: lambda_.IFunction) -> apigw.HttpApi:
        """REST for the admin web app, on the $default stage so /api/v1/... reaches FastAPI unchanged.

        The JWT authorizer verifies the token; the app checks the tenant and role claims it passes on.
        API Gateway answers preflight requests before the authorizer runs, so the app has no CORS
        middleware.
        """
        http_api = apigw.HttpApi(
            self,
            "HttpApi",
            api_name=f"rag-{self._config.stage}-ingestion",
            default_authorizer=authorizers.HttpJwtAuthorizer(
                "Jwt", self._config.jwt_issuer, jwt_audience=[self._config.jwt_audience]
            ),
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=[self._config.admin_ui_origin],
                allow_methods=[apigw.CorsHttpMethod.GET, apigw.CorsHttpMethod.POST, apigw.CorsHttpMethod.DELETE],
                allow_headers=["authorization", "content-type", "x-request-id"],
                expose_headers=["x-request-id"],
                max_age=Duration.minutes(10),
            ),
        )
        integration = integrations.HttpLambdaIntegration("Api", api)
        http_api.add_routes(
            path="/health",
            methods=[apigw.HttpMethod.GET],
            integration=integration,
            authorizer=apigw.HttpNoneAuthorizer(),
        )
        routes = {
            "/api/v1/uploads": apigw.HttpMethod.POST,
            "/api/v1/documents/{document_id}": apigw.HttpMethod.GET,
            "/api/v1/documents/{document_id}/versions/{version}/approve": apigw.HttpMethod.POST,
            "/api/v1/documents/{document_id}/versions/{version}/reject": apigw.HttpMethod.POST,
        }
        for path, method in routes.items():
            http_api.add_routes(path=path, methods=[method], integration=integration)
        http_api.add_routes(
            path="/api/v1/documents/{document_id}", methods=[apigw.HttpMethod.DELETE], integration=integration
        )
        return http_api
