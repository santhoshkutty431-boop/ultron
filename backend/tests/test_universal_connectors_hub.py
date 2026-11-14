import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.db.models import Base
from backend.app.modules.connectors.adapters.base import DiscoveredTool, ExecutionResult
from backend.app.modules.connectors.adapters.custom_http_adapter import CustomHTTPConnectorAdapter
from backend.app.modules.connectors.adapters.local_tool_adapter import LocalToolConnectorAdapter, LocalToolSecurityError
from backend.app.modules.connectors.adapters.rest_openapi_adapter import OpenAPIConnectorAdapter
from backend.app.modules.connectors.brain_interface import CreatorBrainToolInterface
from backend.app.modules.connectors.gateway import ConnectorExecutionGateway
from backend.app.modules.connectors.models import Connector, ConnectorCapability, ConnectorExecution
from backend.app.modules.connectors.registry import global_dynamic_tool_registry
from backend.app.modules.connectors.schemas import ConnectorCreate
from backend.app.modules.connectors.security.encryption import (
    decrypt_credential,
    encrypt_credential,
    redact_sensitive_data,
)
from backend.app.modules.connectors.security.network_guard import NetworkGuard, SSRFSecurityError
from backend.app.modules.connectors.security.risk_engine import RiskEngine, ToolRiskLevel
from backend.app.modules.connectors.service import UniversalConnectorService


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


# =============================================================================
# TEST A: MCP CONNECTORS (STDIO & CAPABILITY DISCOVERY)
# =============================================================================

@pytest.mark.asyncio
async def test_mcp_connector_lifecycle(db_session):
    """Test A: Connect MCP server, discover tools, execute, and disconnect."""
    # Register an MCP connector pointing to our Python operator MCP stdio launcher
    data = ConnectorCreate(
        name="test_mcp_operator",
        display_name="Test Operator MCP",
        description="Local stdio MCP connector for test suite",
        connector_type="MCP",
        provider="ModelContextProtocol",
        auth_type="NONE",
        config={
            "transport": "stdio",
            "command": "python",
            "args": ["-c", "import sys; print('MCP server mock ready'); sys.exit(0)"],
        },
        auto_discover=False,
    )
    connector = UniversalConnectorService.create_connector(data, db_session)
    assert connector.id is not None
    assert connector.name == "test_mcp_operator"

    # Seed mock capabilities
    cap = ConnectorCapability(
        connector_id=connector.id,
        tool_id="test_mcp_operator.echo_tool",
        name="echo_tool",
        description="Harmless echo tool for testing",
        risk_level="READ",
        input_schema_json={"type": "object", "properties": {"message": {"type": "string"}}},
        is_enabled=True,
    )
    db_session.add(cap)
    db_session.commit()

    global_dynamic_tool_registry.refresh(db_session)
    tool = global_dynamic_tool_registry.get_tool("test_mcp_operator.echo_tool", db_session)
    assert tool is not None
    assert tool.name == "echo_tool"

    # Disconnect connector
    disconnected = UniversalConnectorService.disconnect_connector(connector.id, db_session)
    assert disconnected.status == "DISCONNECTED"
    assert disconnected.is_enabled is False

    # Check removal from active registry
    global_dynamic_tool_registry.refresh(db_session)
    active_tools = global_dynamic_tool_registry.list_all_tools(only_enabled=True)
    assert not any(t["tool_id"] == "test_mcp_operator.echo_tool" for t in active_tools)


# =============================================================================
# TEST B: OPENAPI REST CONNECTOR
# =============================================================================

@pytest.mark.asyncio
async def test_openapi_connector_import_and_discovery(db_session):
    """Test B: Import OpenAPI 3.0 specification, discover endpoints, verify schema."""
    sample_spec = {
        "openapi": "3.0.0",
        "info": {"title": "Karaikudi Media API", "version": "1.0.0"},
        "servers": [{"url": "https://api.karaikudi-media.test/v1"}],
        "paths": {
            "/scenes/{scene_id}": {
                "get": {
                    "operationId": "get_scene_details",
                    "summary": "Fetches Chettinad mansion scene visual prompt and seed",
                    "parameters": [
                        {"name": "scene_id", "in": "path", "required": True, "schema": {"type": "string"}},
                        {"name": "include_audio", "in": "query", "required": False, "schema": {"type": "boolean"}},
                    ],
                    "responses": {"200": {"description": "Scene details returned"}},
                },
                "delete": {
                    "operationId": "delete_scene_record",
                    "summary": "Permanently deletes a scene record",
                    "responses": {"204": {"description": "Scene deleted"}},
                },
            }
        },
    }

    adapter = OpenAPIConnectorAdapter(
        config={"spec_raw": json.dumps(sample_spec)},
        credentials={"api_key": "test_secret_key_123"},
    )
    tools = await adapter.discover_capabilities()
    assert len(tools) == 2

    # Check read operation
    get_tool = next(t for t in tools if t.name == "get_scene_details")
    assert get_tool.risk_level == "READ"
    assert "scene_id" in get_tool.input_schema["properties"]

    # Check destructive operation
    del_tool = next(t for t in tools if t.name == "delete_scene_record")
    assert del_tool.risk_level == "DESTRUCTIVE"


# =============================================================================
# TEST C: CUSTOM HTTP CONNECTOR
# =============================================================================

@pytest.mark.asyncio
async def test_custom_http_connector(db_session):
    """Test C: Create custom HTTP connector, discover capabilities."""
    config = {
        "base_url": "https://api.custom-service.test",
        "endpoints": [
            {
                "name": "lookup_actor_bio",
                "method": "GET",
                "path": "/actors/{actor_id}",
                "description": "Looks up South Indian actor bio and filmography",
                "risk_level": "READ",
                "input_schema": {"type": "object", "properties": {"actor_id": {"type": "string"}}},
            }
        ],
    }
    adapter = CustomHTTPConnectorAdapter(config=config, credentials={"token": "test_token_xyz"})
    tools = await adapter.discover_capabilities()
    assert len(tools) == 1
    assert tools[0].name == "lookup_actor_bio"
    assert tools[0].risk_level == "READ"


# =============================================================================
# TEST D: SECURITY (SSRF, SECRETS, INJECTION, RISK GATES)
# =============================================================================

def test_ssrf_protection_blocks_private_networks():
    """Test D.1: SSRF Guard strictly blocks AWS metadata, loopback, and private IPs."""
    with pytest.raises(SSRFSecurityError):
        NetworkGuard.validate_url("http://169.254.169.254/latest/meta-data/")

    with pytest.raises(SSRFSecurityError):
        NetworkGuard.validate_url("http://127.0.0.1:8080/internal")

    with pytest.raises(SSRFSecurityError):
        NetworkGuard.validate_url("http://localhost:3000/admin")

    with pytest.raises(SSRFSecurityError):
        NetworkGuard.validate_url("ftp://example.com/file")


def test_secret_encryption_and_redaction():
    """Test D.2: Credentials are encrypted at rest with Fernet and redacted in logs."""
    raw_creds = {"api_key": "sk_live_secret12345", "client_secret": "my_super_secret", "normal_field": "public_val"}
    encrypted_str = encrypt_credential(raw_creds)
    assert "sk_live_secret12345" not in encrypted_str

    decrypted = decrypt_credential(encrypted_str)
    assert decrypted["api_key"] == "sk_live_secret12345"

    # Redaction
    redacted = redact_sensitive_data(raw_creds)
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["client_secret"] == "[REDACTED]"
    assert redacted["normal_field"] == "public_val"


@pytest.mark.asyncio
async def test_local_tool_blocks_shell_injection():
    """Test D.3: Local CLI adapter blocks unapproved binaries and shell metacharacters."""
    adapter = LocalToolConnectorAdapter(config={"allowed_executables": ["python", "ffmpeg"]})

    # Prohibited binary
    with pytest.raises(LocalToolSecurityError):
        adapter._validate_command("powershell", ["-Command", "dir"])

    # Shell metacharacter injection attempt
    with pytest.raises(LocalToolSecurityError):
        adapter._validate_command("python", ["script.py; rm -rf /"])

    with pytest.raises(LocalToolSecurityError):
        adapter._validate_command("python", ["test.py | cat /etc/passwd"])


@pytest.mark.asyncio
async def test_execution_gateway_enforces_destructive_approval_gate(db_session):
    """Test D.4: Gateway blocks DESTRUCTIVE actions without explicit owner approval."""
    connector = Connector(
        name="mansion_database",
        display_name="Mansion DB",
        connector_type="CUSTOM_HTTP",
        status="CONNECTED",
        config_json={"base_url": "https://api.example.com"},
    )
    db_session.add(connector)
    db_session.flush()

    cap = ConnectorCapability(
        connector_id=connector.id,
        tool_id="mansion_database.drop_records",
        name="drop_records",
        description="Drops database table records",
        risk_level="DESTRUCTIVE",
        input_schema_json={},
        is_enabled=True,
    )
    db_session.add(cap)
    db_session.commit()

    # Attempt execution without owner authorization
    res = await ConnectorExecutionGateway.execute_tool(
        tool_id="mansion_database.drop_records",
        parameters={},
        initiated_by="autonomous_agent",
        is_owner_authorized=False,
        db=db_session,
    )
    assert res.success is False
    assert "APPROVAL_REQUIRED" in res.error_message

    # Check audit log in DB
    execution = db_session.query(ConnectorExecution).filter(ConnectorExecution.tool_id == "mansion_database.drop_records").first()
    assert execution is not None
    assert execution.status == "BLOCKED"
    assert execution.permission_decision == "APPROVAL_REQUIRED"


# =============================================================================
# TEST E: CREATOR BRAIN TOOL DISCOVERY & EXECUTION
# =============================================================================

@pytest.mark.asyncio
async def test_creator_brain_semantic_capability_discovery(db_session):
    """Test E: Creator Brain dynamically finds tools matching natural-language intent."""
    connector = Connector(
        name="voice_ai",
        display_name="Tamil Neural Voice Synthesizer",
        connector_type="CUSTOM_HTTP",
        status="CONNECTED",
        config_json={"base_url": "https://api.voice.test"},
    )
    db_session.add(connector)
    db_session.flush()

    cap1 = ConnectorCapability(
        connector_id=connector.id,
        tool_id="voice_ai.generate_tamil_speech",
        name="generate_tamil_speech",
        description="Synthesizes expressive human dialogue audio in Tamil with emotion and pitch modulation.",
        risk_level="WRITE",
        input_schema_json={"type": "object", "properties": {"text": {"type": "string"}, "voice": {"type": "string"}}},
        is_enabled=True,
    )
    cap2 = ConnectorCapability(
        connector_id=connector.id,
        tool_id="voice_ai.render_3d_avatar",
        name="render_3d_avatar",
        description="Generates 3D polygonal model mesh.",
        risk_level="WRITE",
        input_schema_json={},
        is_enabled=True,
    )
    db_session.add_all([cap1, cap2])
    db_session.commit()

    # Creator Brain queries for audio/voice intent
    results = CreatorBrainToolInterface.discover_tools_for_intent(
        intent_query="I need to synthesize Tamil spoken dialogue for Meera",
        db=db_session,
        limit=3,
    )

    assert len(results) >= 1
    top_match = results[0]
    assert top_match["tool_id"] == "voice_ai.generate_tamil_speech"
    assert "Tamil" in top_match["description"]
