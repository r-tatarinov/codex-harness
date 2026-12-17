export type PermissionCategory =
  | "sandbox_approval"
  | "rules"
  | "mcp_elicitations"
  | "request_permissions"
  | "skill_approval";
export interface PermissionValues {
  approval_policy?:
    | "on-request"
    | "never"
    | "untrusted"
    | { granular: Record<PermissionCategory, boolean> }
    | null;
  approvals_reviewer?: "user" | "auto_review" | null;
  default_permissions?: string | null;
}
export interface PermissionScope {
  workspace: string;
  thread?: string | null;
}
export type AccessMode = "inherit" | "read-only" | "auto" | "full-access";
export interface PermissionPreview {
  revision: string;
  configuration_revision: string;
  diff: string;
}
export interface PermissionView {
  mode: AccessMode | "custom";
  modes: { id: AccessMode; values: PermissionValues; allowed: boolean }[];
  values: PermissionValues;
  effective: PermissionValues;
  sources: Record<string, string>;
  profiles: { id: string; description?: string | null; allowed: boolean }[];
  requirements: {
    allowedApprovalPolicies?: PermissionValues["approval_policy"][] | null;
    allowedApprovalsReviewers?: string[] | null;
  };
  warnings: string[];
  revision: string;
  diff?: string;
  migration?: boolean;
}
