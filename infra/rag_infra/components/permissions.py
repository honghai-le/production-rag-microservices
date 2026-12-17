"""IAM statements shared by several stacks."""

from __future__ import annotations

from aws_cdk import ArnFormat, Stack
from aws_cdk import aws_iam as iam
from constructs import Construct


def claude_on_bedrock() -> iam.PolicyStatement:
    """Claude through the Bedrock Mantle endpoint (AnthropicBedrockMantle in the services)."""
    return iam.PolicyStatement(
        actions=["bedrock-mantle:CreateInference"],
        resources=["*"],  # TODO: scope to the model once its resource ARN format is confirmed
    )


def foundation_model(scope: Construct, model_id: str, *actions: str) -> iam.PolicyStatement:
    arn = Stack.of(scope).format_arn(
        service="bedrock", account="", resource="foundation-model", resource_name=model_id,
        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
    )
    return iam.PolicyStatement(actions=list(actions or ("bedrock:InvokeModel",)), resources=[arn])


def secrets_under(scope: Construct, prefix: str) -> iam.PolicyStatement:
    """Read the secrets whose name starts with prefix, for example rag/dev/chatbot/."""
    arn = Stack.of(scope).format_arn(
        service="secretsmanager",
        resource="secret",
        resource_name=f"{prefix}*",
        arn_format=ArnFormat.COLON_RESOURCE_NAME,
    )
    return iam.PolicyStatement(actions=["secretsmanager:GetSecretValue"], resources=[arn])
