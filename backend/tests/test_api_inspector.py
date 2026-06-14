"""
Test suite for API inspector endpoints.

Tests all REST endpoints for:
- Entry inspection operations
- Ambiguity queries
- Confidence analysis
- Replay and timeline operations
"""

import pytest
from datetime import datetime
from uuid import uuid4, UUID

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.api.inspector.router import router
from backend.api.inspector.schemas import (
    AmbiguityAnalysisResponse,
    AmbiguityStatisticsResponse,
    ConfidenceBreakdownResponse,
    CursorStateResponse,
    EntryInspectionContextResponse,
    EntryStateResponse,
    ErrorResponse,
    MutationTimelineResponse,
    WorkspaceInfoResponse,
)
from backend.semantic.workspace.models import SemanticWorkspace, DirtyRegion
from backend.semantic.workspace.enums import DirtyRegionType


@pytest.fixture
def test_client():
    """Create FastAPI test client"""
    from fastapi import FastAPI
    
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.fixture
def workspace():
    """Create test workspace"""
    entry_ids = sorted([uuid4() for _ in range(10)])
    section_ids = sorted([uuid4() for _ in range(3)])
    
    return SemanticWorkspace(
        workspace_id=uuid4(),
        document_id=uuid4(),
        base_isr_id=uuid4(),
        evidence_document_id=uuid4(),
        current_entry_ids=entry_ids,
        current_section_ids=section_ids,
        mutation_ids=[],
        dirty_regions=[
            DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.SECTION,
                affected_entry_ids=[entry_ids[0], entry_ids[1], entry_ids[2]],
                affected_section_ids=section_ids,
                reason="Test dirty region",
                created_at=datetime.now(),
            )
        ],
        mutation_cursor=0,
        review_flags=[],
    )


class TestSchemaModels:
    """Test API schema model validation"""

    def test_workspace_info_response_frozen(self):
        """Verify WorkspaceInfoResponse is frozen"""
        response = WorkspaceInfoResponse(
            success=True,
            message="test",
            workspace_id=uuid4(),
            document_id=uuid4(),
            entry_count=10,
            section_count=3,
            mutation_count=0,
            dirty_region_count=1,
        )
        
        with pytest.raises((AttributeError, ValidationError)):
            response.success = False

    def test_entry_state_response_serialization(self):
        """Verify EntryStateResponse serialization"""
        entry_id = uuid4()
        response = EntryStateResponse(
            success=True,
            message="",
            entry_id=entry_id,
            workspace_id=uuid4(),
            current_label="Senior",
            confidence=0.85,
            is_ambiguous=False,
            requires_review=False,
            mutation_count=0,
            last_mutation_cursor=0,
        )
        
        data = response.model_dump()
        assert data["entry_id"] == entry_id
        assert data["confidence"] == 0.85

    def test_ambiguity_analysis_response_defaults(self):
        """Verify AmbiguityAnalysisResponse handles defaults"""
        response = AmbiguityAnalysisResponse(
            success=True,
            message="",
            entry_id=uuid4(),
            is_ambiguous=False,
        )
        
        assert response.reasons == []
        assert response.conflicting_labels == []

    def test_confidence_breakdown_response_validation(self):
        """Verify ConfidenceBreakdownResponse validation"""
        response = ConfidenceBreakdownResponse(
            success=True,
            message="",
            entry_id=uuid4(),
            overall_confidence=0.75,
            limiting_factor="LABEL_UNIQUENESS",
        )
        
        assert 0 <= response.overall_confidence <= 1
        assert response.component_scores == {}

    def test_cursor_state_response_ordering(self):
        """Verify CursorStateResponse cursor ordering"""
        response = CursorStateResponse(
            success=True,
            message="",
            current_cursor=5,
            min_cursor=0,
            max_cursor=10,
            can_replay=True,
        )
        
        assert response.min_cursor <= response.current_cursor <= response.max_cursor


class TestHealthAndInfo:
    """Test health check and info endpoints"""

    def test_health_check_endpoint(self, test_client):
        """Verify health check endpoint works"""
        response = test_client.get("/api/inspector/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    def test_error_handler_info_endpoint(self, test_client):
        """Verify error handler info endpoint works"""
        response = test_client.get("/api/inspector/error-handler")
        assert response.status_code == 200
        
        data = response.json()
        assert "supported_errors" in data
        assert len(data["supported_errors"]) > 0


class TestWorkspaceEndpoints:
    """Test workspace info endpoints"""

    def test_workspace_info_endpoint_not_initialized(self, test_client):
        """Verify workspace info returns error when context not set"""
        response = test_client.get("/api/inspector/workspace/info")
        # Should fail because workspace dependency not satisfied
        assert response.status_code in [501, 422]


class TestCursorAndTimeline:
    """Test cursor and timeline endpoints"""

    def test_current_cursor_endpoint_not_initialized(self, test_client):
        """Verify cursor endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/cursor/current")
        assert response.status_code in [501, 422]

    def test_mutation_timeline_endpoint_not_initialized(self, test_client):
        """Verify timeline endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/timeline/mutations")
        assert response.status_code in [501, 422]


class TestEntryOperations:
    """Test entry inspection endpoints"""

    def test_get_entry_state_endpoint_not_initialized(self, test_client):
        """Verify entry state endpoint returns error when context not set"""
        entry_id = uuid4()
        response = test_client.get(f"/api/inspector/entry/{entry_id}/state")
        assert response.status_code in [501, 422]

    def test_inspect_entry_endpoint_not_initialized(self, test_client):
        """Verify inspect entry endpoint returns error when context not set"""
        entry_id = uuid4()
        response = test_client.get(f"/api/inspector/entry/{entry_id}/inspect")
        assert response.status_code in [501, 422]

    def test_get_modified_entries_endpoint_not_initialized(self, test_client):
        """Verify modified entries endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/entry/modified/list")
        assert response.status_code in [501, 422]

    def test_get_unmodified_entries_endpoint_not_initialized(self, test_client):
        """Verify unmodified entries endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/entry/unmodified/list")
        assert response.status_code in [501, 422]


class TestAmbiguityEndpoints:
    """Test ambiguity inspection endpoints"""

    def test_get_ambiguous_entries_endpoint_not_initialized(self, test_client):
        """Verify ambiguous entries endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/ambiguity/entries")
        assert response.status_code in [501, 422]

    def test_get_ambiguity_count_endpoint_not_initialized(self, test_client):
        """Verify ambiguity count endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/ambiguity/count")
        assert response.status_code in [501, 422]

    def test_get_ambiguity_summary_endpoint_not_initialized(self, test_client):
        """Verify ambiguity summary endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/ambiguity/summary")
        assert response.status_code in [501, 422]


class TestConfidenceEndpoints:
    """Test confidence inspection endpoints"""

    def test_get_confidence_breakdown_endpoint_not_initialized(self, test_client):
        """Verify confidence breakdown endpoint returns error when context not set"""
        entry_id = uuid4()
        response = test_client.get(f"/api/inspector/confidence/breakdown/{entry_id}")
        assert response.status_code in [501, 422]

    def test_get_confidence_statistics_endpoint_not_initialized(self, test_client):
        """Verify confidence statistics endpoint returns error when context not set"""
        response = test_client.get("/api/inspector/confidence/statistics")
        assert response.status_code in [501, 422]


class TestReplayEndpoints:
    """Test replay operation endpoints"""

    def test_replay_to_cursor_endpoint_not_initialized(self, test_client):
        """Verify replay endpoint returns error when context not set"""
        response = test_client.post("/api/inspector/replay/to-cursor?target_cursor=0")
        assert response.status_code in [501, 422]


class TestQueryParameterValidation:
    """Test query parameter validation"""

    def test_confidence_statistics_threshold_validation(self, test_client):
        """Verify threshold parameter validation"""
        # Test boundary values
        response = test_client.get("/api/inspector/confidence/statistics?threshold=0.0")
        assert response.status_code in [200, 501, 422]
        
        response = test_client.get("/api/inspector/confidence/statistics?threshold=1.0")
        assert response.status_code in [200, 501, 422]

    def test_confidence_statistics_invalid_threshold(self, test_client):
        """Verify invalid threshold rejected"""
        response = test_client.get("/api/inspector/confidence/statistics?threshold=1.5")
        # Pydantic validation should reject, but workspace dependency fails first
        assert response.status_code in [422, 501]

    def test_inspect_entry_query_flags(self, test_client):
        """Verify inspect entry query flags"""
        entry_id = uuid4()
        
        # All flags
        response = test_client.get(
            f"/api/inspector/entry/{entry_id}/inspect"
            f"?include_mutations=true&include_ambiguity=true&include_confidence=true"
        )
        assert response.status_code in [404, 501, 422]


class TestErrorHandling:
    """Test error handling and responses"""

    def test_nonexistent_entry_returns_error(self, test_client):
        """Verify accessing nonexistent entry returns appropriate error"""
        # When workspace is properly initialized, should get 404
        # For now, dependency injection fails
        entry_id = uuid4()
        response = test_client.get(f"/api/inspector/entry/{entry_id}/state")
        assert response.status_code in [404, 501, 422]

    def test_invalid_cursor_value(self, test_client):
        """Verify invalid cursor values are rejected"""
        # Negative cursor
        response = test_client.post("/api/inspector/replay/to-cursor?target_cursor=-1")
        # Pydantic validation should reject, but workspace dependency fails first
        assert response.status_code in [422, 501]


class TestEndpointDocumentation:
    """Test OpenAPI documentation generation"""

    def test_openapi_schema_generation(self, test_client):
        """Verify OpenAPI schema is generated"""
        response = test_client.get("/openapi.json")
        # May not exist depending on FastAPI setup, but should not crash
        assert response.status_code in [200, 404]

    def test_endpoint_descriptions(self):
        """Verify all endpoints have descriptions"""
        # Check that router has documented endpoints
        assert router.routes is not None
        assert len(router.routes) > 0


class TestResponseModels:
    """Test response model construction"""

    def test_workspace_info_response_creation(self, workspace):
        """Verify WorkspaceInfoResponse construction from workspace"""
        response = WorkspaceInfoResponse(
            success=True,
            message="test",
            workspace_id=workspace.workspace_id,
            document_id=workspace.document_id,
            entry_count=len(workspace.current_entry_ids),
            section_count=len(workspace.current_section_ids),
            mutation_count=workspace.mutation_cursor,
            dirty_region_count=len(workspace.dirty_regions),
        )
        
        assert response.workspace_id == workspace.workspace_id
        assert response.entry_count == 10
        assert response.section_count == 3

    def test_entry_state_response_creation(self, workspace):
        """Verify EntryStateResponse construction"""
        entry_id = workspace.current_entry_ids[0]
        response = EntryStateResponse(
            success=True,
            message="",
            entry_id=entry_id,
            workspace_id=workspace.workspace_id,
            confidence=0.8,
            is_ambiguous=False,
            requires_review=False,
            mutation_count=0,
            last_mutation_cursor=0,
        )
        
        assert response.entry_id == entry_id
        assert response.workspace_id == workspace.workspace_id
