"""Pydantic API schemas for Pineapple Harvest AI."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    x1: float = Field(..., ge=0.0, le=1.0, description="Normalized left coordinate [0..1]")
    y1: float = Field(..., ge=0.0, le=1.0, description="Normalized top coordinate [0..1]")
    x2: float = Field(..., ge=0.0, le=1.0, description="Normalized right coordinate [0..1]")
    y2: float = Field(..., ge=0.0, le=1.0, description="Normalized bottom coordinate [0..1]")


class BotanicalBreakdown(BaseModel):
    yellowing_pct: float
    green_shell_pct: float
    amber_brown_pct: float
    base_golden_pct: float
    mid_golden_pct: float
    top_golden_pct: float
    crown_freshness_pct: float
    eye_texture_score: float
    maturity_index: float


class DetectedPineapple(BaseModel):
    detection_id: int
    bbox: BoundingBox
    pineapple_confidence: float = Field(..., ge=0.0, le=1.0)
    stage_code: str
    stage_label: str
    harvest_decision: str
    is_harvestable: bool
    badge_tone: str
    ripeness_confidence: float = Field(..., ge=0.0, le=1.0)
    stage_probabilities: dict[str, float]
    harvest_window: str
    storage_guidance: str
    visual_indicators: str
    explanation: str
    botanical: BotanicalBreakdown


class AnalysisResponse(BaseModel):
    scan_id: int | None = None
    timestamp: str
    source_type: str
    image_width: int
    image_height: int
    inference_ms: float
    pineapple_detected: bool
    pineapple_count: int
    ready_count: int
    overall_stage_code: str
    overall_stage_label: str
    overall_harvest_decision: str
    overall_badge_tone: str
    overall_confidence: float
    summary: str
    detections: list[DetectedPineapple]
    model_info: dict[str, Any]


class CameraFrameRequest(BaseModel):
    image_base64: str = Field(..., min_length=32)
    source_type: str = Field(default="camera")
    save_history: bool = Field(default=True)


class FeedbackRequest(BaseModel):
    verified_stage: str
    notes: str = Field(default="", max_length=300)


class ScanRecord(BaseModel):
    id: int
    created_at: str
    source_type: str
    filename: str
    pineapple_detected: bool
    pineapple_count: int
    ready_count: int
    overall_stage_code: str
    overall_stage_label: str
    overall_confidence: float
    inference_ms: float
    summary: str
    verified_stage: str | None = None
    notes: str | None = None
    payload_json: dict[str, Any] | None = None


class AnalyticsSummary(BaseModel):
    total_scans: int
    pineapples_detected_total: int
    ready_to_harvest_total: int
    non_pineapple_rejections: int
    avg_inference_ms: float
    stage_breakdown: dict[str, int]
