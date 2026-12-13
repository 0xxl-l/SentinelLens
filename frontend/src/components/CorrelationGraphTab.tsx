import React, { useMemo } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Database, Globe, Hash, Mail, User } from "lucide-react";
import type { CorrelationGraph, GraphNodeData, QueryType } from "../types/intel";

interface CorrelationGraphTabProps {
  graph: CorrelationGraph;
  graphKey?: string;
  onPivotSearch: (query: string, type?: QueryType) => void;
}

const ENTITY_META: Record<
  GraphNodeData["entity_type"],
  { title: string; border: string; badge: string }
> = {
  discord_id: {
    title: "Discord ID",
    border: "border-emerald-500/40",
    badge: "text-emerald-400",
  },
  username: {
    title: "Username",
    border: "border-zinc-500/50",
    badge: "text-zinc-300",
  },
  email: {
    title: "Email",
    border: "border-amber-500/40",
    badge: "text-amber-400",
  },
  ip: {
    title: "IP Address",
    border: "border-rose-500/40",
    badge: "text-rose-400",
  },
  source: {
    title: "Breach Source",
    border: "border-rose-500/50",
    badge: "text-rose-400",
  },
};

function EntityIcon({ type }: { type: GraphNodeData["entity_type"] }) {
  switch (type) {
    case "discord_id":
      return <Hash className="h-3.5 w-3.5 text-emerald-400" />;
    case "email":
      return <Mail className="h-3.5 w-3.5 text-amber-400" />;
    case "ip":
      return <Globe className="h-3.5 w-3.5 text-rose-400" />;
    case "source":
      return <Database className="h-3.5 w-3.5 text-rose-400" />;
    default:
      return <User className="h-3.5 w-3.5 text-zinc-300" />;
  }
}

const IntelNode: React.FC<NodeProps<Node<GraphNodeData>>> = ({ data }) => {
  const style = ENTITY_META[data.entity_type];
  const clickable = data.entity_type !== "source";
  return (
    <div
      className={`min-w-[215px] max-w-[250px] rounded-lg border bg-[#111114] px-3 py-2.5 shadow-lg transition hover:bg-[#18181B] ${style.border} ${
        clickable ? "cursor-pointer hover:border-zinc-400" : "cursor-default"
      }`}
    >
      <Handle type="target" position={Position.Left} className="!h-2 !w-2 !border-[#27272A] !bg-zinc-500" />
      <div className="flex items-center justify-between gap-2">
        <span className={`inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider ${style.badge}`}>
          <EntityIcon type={data.entity_type} />
          {style.title}
        </span>
        <span className="rounded bg-[#09090B] px-1.5 py-0.5 font-mono text-[9px] text-[#71717A]">
          {data.hop === 0 ? "ROOT" : `HOP ${data.hop}`}
        </span>
      </div>
      <div className="mt-1.5 truncate font-mono text-xs font-medium text-[#FAFAFA]" title={data.label}>
        {data.label}
      </div>
      {data.meta && (
        <div className="mt-0.5 truncate text-[10px] text-[#71717A]" title={data.meta}>
          {data.meta}
        </div>
      )}
      <Handle type="source" position={Position.Right} className="!h-2 !w-2 !border-[#27272A] !bg-zinc-500" />
    </div>
  );
};

const nodeTypes = { intelNode: IntelNode };

export const CorrelationGraphTab: React.FC<CorrelationGraphTabProps> = ({
  graph,
  graphKey,
  onPivotSearch,
}) => {
  const { rfNodes, rfEdges, flowId } = useMemo(() => {
    // Only allocate horizontal columns for entity types actually present in this graph
    const columnOrder: GraphNodeData["entity_type"][] = [
      "discord_id",
      "username",
      "email",
      "ip",
      "source",
    ];
    const presentTypes = columnOrder.filter((t) =>
      graph.nodes.some((n) => n.data.entity_type === t)
    );
    const colX: Record<string, number> = {};
    presentTypes.forEach((t, i) => {
      colX[t] = 40 + i * 310;
    });

    const colOffsets: Record<string, number> = {};
    const nodes: Node<GraphNodeData>[] = graph.nodes.map((n) => {
      const et = n.data.entity_type;
      const idx = colOffsets[et] ?? 0;
      colOffsets[et] = idx + 1;
      return {
        id: n.id,
        type: "intelNode",
        position: {
          x: colX[et] ?? 40,
          y: 40 + idx * 120,
        },
        data: n.data,
      };
    });

    const validNodeIds = new Set(nodes.map((n) => n.id));
    const edges: Edge[] = graph.edges
      .filter((e) => validNodeIds.has(e.source) && validNodeIds.has(e.target))
      .map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        animated: e.hop === 2,
        style: {
          stroke: e.hop === 2 ? "#F59E0B" : "#52525B",
          strokeWidth: 1.5,
        },
        labelStyle: {
          fill: "#A1A1AA",
          fontSize: 10,
          fontFamily: "JetBrains Mono, monospace",
        },
        labelBgStyle: {
          fill: "#09090B",
          fillOpacity: 0.9,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: e.hop === 2 ? "#F59E0B" : "#52525B",
        },
      }));

    return {
      rfNodes: nodes,
      rfEdges: edges,
      flowId: `${graphKey || "graph"}-${nodes.length}-${edges.length}`,
    };
  }, [graph, graphKey]);

  const handleNodeClick = (_: React.MouseEvent, node: Node<GraphNodeData>) => {
    const { entity_type, value } = node.data;
    if (entity_type === "source" || !value) return;
    onPivotSearch(value, entity_type);
  };

  if (rfNodes.length === 0) {
    return (
      <div className="flex h-80 items-center justify-center rounded-xl border border-[#27272A] bg-[#111114] text-xs text-[#71717A]">
        No correlation nodes available for this query.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#27272A] bg-[#111114] px-4 py-2.5 text-xs text-[#A1A1AA]">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-emerald-500" /> Discord ID
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-zinc-400" /> Username
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-amber-500" /> Email
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-rose-500" /> IP / Breach Source
          </span>
        </div>
        <span className="font-mono text-[11px] text-[#71717A]">
          Click any entity node to pivot search · Animated edges = Hop 2
        </span>
      </div>

      <div className="h-[540px] w-full overflow-hidden rounded-xl border border-[#27272A] bg-[#09090B]">
        <ReactFlow
          key={flowId}
          nodes={rfNodes}
          edges={rfEdges}
          nodeTypes={nodeTypes}
          onNodeClick={handleNodeClick}
          fitView
          fitViewOptions={{ padding: 0.22 }}
          minZoom={0.2}
          maxZoom={1.75}
          proOptions={{ hideAttribution: true }}
        >
          <Background color="#18181B" gap={20} size={1} />
          <Controls />
          <MiniMap
            nodeColor={(n) => {
              const et = (n.data as GraphNodeData)?.entity_type;
              if (et === "discord_id") return "#10B981";
              if (et === "email") return "#F59E0B";
              if (et === "ip" || et === "source") return "#EF4444";
              return "#71717A";
            }}
            maskColor="rgba(9, 9, 11, 0.75)"
          />
        </ReactFlow>
      </div>
    </div>
  );
};
