/**
 * AdVisor — Modular Feature Flags (ADR-01)
 * Controls navigation exposure between v1.0 Core ML Strategy + Queue Exporter
 * and future v1.1 Interactive Studio & Calendar workflows.
 */

export interface FeatureFlags {
  ENABLE_V2_STUDIO_UI: boolean;
  ENABLE_V2_SCHEDULER_UI: boolean;
  ENABLE_HEADLESS_API_INDICATOR: boolean;
  ENABLE_AUTOMATION_QUEUE_PANEL: boolean;
}

export const FEATURE_FLAGS: FeatureFlags = {
  // v1.0 Core Release: Headless APIs active in backend, manual UI screens deferred to v1.1
  ENABLE_V2_STUDIO_UI: false,
  ENABLE_V2_SCHEDULER_UI: false,

  // v1.0 Automation & Headless Capabilities
  ENABLE_HEADLESS_API_INDICATOR: true,
  ENABLE_AUTOMATION_QUEUE_PANEL: true,
};

export default FEATURE_FLAGS;
