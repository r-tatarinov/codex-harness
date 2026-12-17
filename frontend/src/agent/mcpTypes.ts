export interface McpTarget {
  kind: "server" | "plugin" | "app";
  name: string;
  owner?: string | null;
}
export interface McpOverride {
  target: McpTarget;
  values: McpServer["settings"];
}
export interface McpServer {
  target: McpTarget;
  name: string;
  local: boolean;
  settings: Record<string, unknown> & {
    command?: string;
    url?: string;
    args?: string[];
    enabled?: boolean;
    tools?: Record<string, { approval_mode?: string | null }>;
  };
  protected: Record<string, string[]>;
}
export interface McpView {
  approval_policy: unknown;
  servers: McpServer[];
  revision: string;
  runtime: Record<string, { status: string; error?: string | null }>;
}
export interface McpRuntime {
  name: string;
  pluginId: string | null;
  environmentId: string | null;
  httpOrigin: string | null;
  authStatus: string;
  runtimeStatus: unknown;
  toolsError: string | null;
  tools: Record<
    string,
    {
      name: string;
      description?: string;
      inputSchema?: unknown;
      connectorId?: string | null;
    }
  >;
}
export interface McpChange {
  target: McpTarget;
  action: "upsert" | "delete" | "inherit";
  values: McpServer["settings"];
}
