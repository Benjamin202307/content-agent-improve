"use client";

import { useCallback, useEffect, useState } from "react";
import { Button, Spin } from "antd";
import { ReloadOutlined } from "@ant-design/icons";
import { API_BASE } from "../lib/constants";
import { theme } from "../theme";

interface HotItem {
  rank: number;
  title: string;
  hot: number | null;
  hot_label: string;
  url: string | null;
  extra: string;
}

interface HotSource {
  key: string;
  name: string;
  items: HotItem[];
}

interface HotGroup {
  key: string;
  name: string;
  sources: HotSource[];
}

interface HotRadarResponse {
  date: string;
  source: string;
  groups: HotGroup[];
  failed: string[];
}

interface Props {
  onUseTitle: (title: string) => void;
  disabled?: boolean;
}

export function HotTopicsPanel({ onUseTitle, disabled = false }: Props) {
  const [groups, setGroups] = useState<HotGroup[]>([]);
  const [date, setDate] = useState("");
  const [failed, setFailed] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  const loadTopics = useCallback(async (force = false, signal?: AbortSignal) => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/hot-topics${force ? "?force=true" : ""}`, {
        signal,
      });
      const data = (await response.json().catch(() => null)) as
        | HotRadarResponse
        | { detail?: string }
        | null;
      if (!response.ok) {
        throw new Error(data && "detail" in data ? data.detail : "热点榜加载失败");
      }
      if (!data || !("groups" in data) || !Array.isArray(data.groups)) {
        throw new Error("热点榜返回数据异常");
      }
      setGroups(data.groups);
      setDate(data.date);
      setFailed(data.failed ?? []);
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message || "热点榜加载失败");
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => loadTopics(false, controller.signal), 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [loadTopics]);

  const toggleGroup = (key: string) =>
    setCollapsed((prev) => ({ ...prev, [key]: !prev[key] }));

  return (
    <section
      aria-label="热点雷达"
      style={{
        marginBottom: 24,
        border: `1px solid ${theme.sand}`,
        borderRadius: 12,
        background: theme.cream,
        overflow: "hidden",
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "10px 12px",
          borderBottom: `1px solid ${theme.sand}`,
        }}
      >
        <div>
          <div style={{ fontSize: 13, fontWeight: 650, color: theme.ink }}>热点雷达 · 多源热榜</div>
          <div style={{ fontSize: 11, color: theme.bark }}>
            多源聚合 · 免登录
            {date ? ` · ${date}` : ""}
          </div>
        </div>
        <Button
          type="text"
          size="small"
          icon={<ReloadOutlined />}
          onClick={() => loadTopics(true)}
          loading={loading}
          aria-label="刷新热点榜"
        />
      </div>

      {loading && groups.length === 0 ? (
        <div style={{ padding: 22, textAlign: "center", color: theme.bark }}>
          <Spin size="small" />
          <span style={{ marginLeft: 8, fontSize: 12 }}>正在加载热点…</span>
        </div>
      ) : error ? (
        <div style={{ padding: 14, fontSize: 12, color: theme.error }}>
          <div>{error}</div>
          <button
            type="button"
            onClick={() => loadTopics(false)}
            style={{ marginTop: 8, border: 0, padding: 0, background: "none", color: theme.amber, cursor: "pointer" }}
          >
            重新加载
          </button>
        </div>
      ) : (
        <div style={{ maxHeight: 420, overflowY: "auto", padding: "2px 12px 10px" }}>
          {groups.map((group) => {
            const isCollapsed = collapsed[group.key] ?? false;
            return (
              <div key={group.key} style={{ marginTop: 8 }}>
                <button
                  type="button"
                  onClick={() => toggleGroup(group.key)}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 6,
                    width: "100%",
                    border: 0,
                    padding: "6px 2px",
                    background: "none",
                    cursor: "pointer",
                    fontSize: 12,
                    fontWeight: 650,
                    color: theme.amber,
                  }}
                >
                  <span style={{ fontSize: 10 }}>{isCollapsed ? "▸" : "▾"}</span>
                  {group.name}
                </button>

                {!isCollapsed &&
                  group.sources.map((source) => (
                    <div key={source.key} style={{ margin: "4px 0 2px" }}>
                      <div
                        style={{
                          fontSize: 10,
                          color: theme.stone,
                          paddingLeft: 12,
                          display: "flex",
                          justifyContent: "space-between",
                        }}
                      >
                        <span>{source.name}</span>
                        {source.items.length === 0 && <span>暂无数据</span>}
                      </div>
                      <ol style={{ listStyle: "none", margin: 0, padding: 0 }}>
                        {source.items.map((item) => (
                          <li
                            key={`${source.key}-${item.rank}`}
                            style={{ padding: "7px 0", borderBottom: `1px solid ${theme.sand}` }}
                          >
                            <div style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
                              <span style={{ minWidth: 18, fontSize: 11, fontWeight: 700, color: theme.bark }}>
                                {String(item.rank).padStart(2, "0")}
                              </span>
                              <div style={{ minWidth: 0, flex: 1 }}>
                                {item.url ? (
                                  <a
                                    href={item.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    title={`打开原文：${item.title}`}
                                    style={{ display: "block", fontSize: 13, lineHeight: 1.45, color: theme.espresso, fontWeight: 550 }}
                                  >
                                    {item.title}
                                  </a>
                                ) : (
                                  <div style={{ fontSize: 13, lineHeight: 1.45, color: theme.espresso, fontWeight: 550 }}>
                                    {item.title}
                                  </div>
                                )}
                                <div style={{ marginTop: 5, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                                  <span style={{ minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontSize: 10, color: theme.stone }}>
                                    {item.hot_label}
                                    {item.extra ? ` · ${item.extra}` : ""}
                                  </span>
                                  <button
                                    type="button"
                                    disabled={disabled}
                                    onClick={() => onUseTitle(item.title)}
                                    style={{
                                      flexShrink: 0,
                                      border: 0,
                                      padding: 0,
                                      background: "none",
                                      color: disabled ? theme.stone : theme.amber,
                                      cursor: disabled ? "not-allowed" : "pointer",
                                      fontSize: 11,
                                      fontWeight: 600,
                                    }}
                                  >
                                    用此标题创作
                                  </button>
                                </div>
                              </div>
                            </div>
                          </li>
                        ))}
                      </ol>
                    </div>
                  ))}
              </div>
            );
          })}

          {failed.length > 0 && (
            <div style={{ marginTop: 10, fontSize: 10, color: theme.stone }}>
              ⚠️ {failed.length} 个源暂不可用：{failed.join("、")}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
