import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { api } from "../api/client";
import type { RecommendationHistoryResponse } from "../types";

/** 单个策略「推荐过的票」展开面板：实盘 + 回放逐笔，点策略卡里的按钮展开。
 * 短线走 /api/recommendations/history（含 evidence_class 区分实盘/回放）；
 * 中线/长线走 /api/horizons/{h}/trades（origin 区分 live/replay/late/legacy）。 */

type PickRow = {
  date: string;
  code: string;
  name: string;
  status: string;
  tone: "up" | "down" | "muted" | "plain";
  ret: number | null;
  source: string;
  sourceTone: "brand" | "warn" | "gray";
};

const pct = (v: number | null) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);

function shortStatus(o: RecommendationHistoryResponse["items"][number]): { status: string; tone: PickRow["tone"]; ret: number | null } {
  const ex = o.execution_state;
  const out = o.outcome;
  if (ex?.cancelled_before_entry || ex?.latest_decision_code === "cancel")
    return { status: "取消买入", tone: "muted", ret: out?.executed_return ?? null };
  if (ex?.latest_decision_code === "expired") return { status: "已过期", tone: "muted", ret: null };
  if (out?.entry_triggered) {
    if (out.exit_date) {
      const r = out.executed_return ?? null;
      return { status: "已平仓", tone: r == null ? "plain" : r > 0 ? "up" : "down", ret: r };
    }
    return { status: "持有中", tone: "plain", ret: out.executed_return ?? null };
  }
  if (out && !out.entry_triggered) return { status: "未触发", tone: "muted", ret: null };
  return { status: "待确认", tone: "plain", ret: null };
}

async function fetchShortRows(strategyId: string): Promise<PickRow[]> {
  const rows: PickRow[] = [];
  let offset = 0;
  let total = Infinity;
  // 单次上限 200；最多翻 5 页（1000 笔），超出部分对「曾经推荐过哪些票」不影响判断
  while (offset < total && offset < 1000) {
    const res = await api.recommendationHistory({ strategy_id: strategyId, limit: 200, offset });
    total = res.total ?? res.items.length;
    for (const it of res.items) {
      const s = shortStatus(it);
      rows.push({
        date: it.trade_date,
        code: it.code,
        name: it.name,
        status: s.status,
        tone: s.tone,
        ret: s.ret,
        source: it.evidence_class === "historical_reconstruction" ? "回放" : "实盘",
        sourceTone: it.evidence_class === "historical_reconstruction" ? "warn" : "brand",
      });
    }
    if (!res.items.length) break;
    offset += res.items.length;
  }
  return rows;
}

const ORIGIN_LABEL: Record<string, { text: string; tone: PickRow["sourceTone"] }> = {
  live: { text: "实盘", tone: "brand" },
  replay: { text: "回放", tone: "warn" },
  late: { text: "开盘后补跑", tone: "gray" },
  legacy: { text: "旧文件", tone: "gray" },
};

const HL_STATUS: Record<string, { text: string; tone: PickRow["tone"] }> = {
  closed: { text: "已平仓", tone: "plain" },
  holding: { text: "持有中", tone: "plain" },
  pending: { text: "待买入", tone: "plain" },
  skipped: { text: "开盘涨停取消", tone: "muted" },
};

export function StrategyPicksPanel({
  horizon,
  strategyId,
  strategyName,
}: {
  horizon: "short" | "mid" | "long";
  strategyId: string;
  strategyName?: string;
}) {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ["strategy-picks", horizon, strategyId],
    enabled: open,
    queryFn: async (): Promise<PickRow[]> => {
      if (horizon !== "short") {
        const res = await api.horizonTrades(horizon, strategyId);
        return res.trades.map((t) => {
          const st = HL_STATUS[t.status] ?? { text: t.status, tone: "plain" as const };
          const ret = t.ret ?? null;
          const eff = st.text === "已平仓" && ret != null ? (ret > 0 ? "up" : "down") : st.tone;
          const origin = ORIGIN_LABEL[t.origin] ?? { text: t.origin ?? "—", tone: "gray" as const };
          return {
            date: t.signal_date,
            code: t.code,
            name: t.name,
            status: st.text,
            tone: eff,
            ret,
            source: origin.text,
            sourceTone: origin.tone,
          };
        });
      }
      return fetchShortRows(strategyId);
    },
  });

  const rows = useMemo(() => {
    const xs = [...(q.data ?? [])];
    xs.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : a.code < b.code ? 1 : -1));
    return xs;
  }, [q.data]);

  const stats = useMemo(() => {
    const closed = rows.filter((r) => r.status === "已平仓" && r.ret != null);
    const wins = closed.filter((r) => (r.ret ?? 0) > 0).length;
    const live = rows.filter((r) => r.source === "实盘").length;
    return {
      n: rows.length,
      live,
      replay: rows.filter((r) => r.source === "回放").length,
      closedN: closed.length,
      winRate: closed.length ? (wins / closed.length) * 100 : null,
      avg: closed.length ? closed.reduce((a, r) => a + (r.ret ?? 0), 0) / closed.length : null,
    };
  }, [rows]);

  return (
    <div style={{ marginTop: "var(--space-3)", borderTop: "1px solid var(--border)", paddingTop: "var(--space-3)" }}>
      <button
        onClick={() => setOpen((o) => !o)}
        style={{
          display: "flex", alignItems: "center", gap: 4, background: "transparent", border: "none",
          color: "var(--accent)", cursor: "pointer", fontSize: "var(--text-sm)", padding: 0,
        }}
        aria-expanded={open}
      >
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        {open ? "收起推荐过的票" : "推荐过的票（实盘 + 回放）"}
      </button>

      {open && (
        <div style={{ marginTop: "var(--space-2)" }}>
          {q.isLoading && <div className="muted small">加载推荐记录…</div>}
          {q.error && <div className="small" style={{ color: "var(--warning)" }}>加载失败：{(q.error as Error).message}</div>}
          {!q.isLoading && !q.error && rows.length === 0 && (
            <div className="muted small">{strategyName ? `${strategyName} ` : ""}暂无推荐记录（实盘和回放都没有出过票）。</div>
          )}
          {rows.length > 0 && (
            <>
              <div className="muted small" style={{ marginBottom: 6 }}>
                共 {stats.n} 笔（实盘 {stats.live} · 回放 {stats.replay}）· 已平仓 {stats.closedN}
                {stats.winRate != null && ` · 胜率 ${stats.winRate.toFixed(0)}%`}
                {stats.avg != null && ` · 平均每笔 ${pct(stats.avg)}`}
              </div>
              <div style={{ maxHeight: 360, overflowY: "auto", overflowX: "auto", border: "1px solid var(--line)", borderRadius: 8 }}>
                <table className="tbl tbl--mini">
                  <thead>
                    <tr>
                      <th>信号日</th><th>股票</th><th>来源</th><th>状态</th><th className="n">收益（含成本）</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={`${r.date}-${r.code}-${i}`}>
                        <td className="num small">{r.date}</td>
                        <td><b style={{ fontWeight: 500 }}>{r.name}</b> <span className="mono small muted">{r.code}</span></td>
                        <td><span className={`tag tag--${r.sourceTone}`}>{r.source}</span></td>
                        <td className="small" style={r.tone === "muted" ? { color: "var(--muted)" } : undefined}>{r.status}</td>
                        <td className={`n num ${r.tone === "up" ? "up" : r.tone === "down" ? "down" : ""}`}>{pct(r.ret)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
