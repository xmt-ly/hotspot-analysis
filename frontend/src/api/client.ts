import axios from "axios";

export const api = axios.create({
  baseURL: "/api",
  timeout: 60000,
});

export type SectorRow = {
  code: string;
  name: string;
  change_pct: number;
  heat_score: number;
  turnover?: number | null;
  amount?: number | null;
};

export type LimitUpRow = {
  code: string;
  name: string;
  change_pct: number;
  first_limit_time?: string | null;
  reason?: string | null;
};

export async function fetchBoards() {
  const { data } = await api.get<SectorRow[]>("/sector/boards");
  return data;
}

export async function fetchConcepts() {
  const { data } = await api.get<SectorRow[]>("/sector/concepts");
  return data;
}

export async function fetchLimitUp() {
  const { data } = await api.get<{
    limit_up_count: number;
    avg_change_pct: number | null;
    items: LimitUpRow[];
  }>("/anomaly/limit-up");
  return data;
}

export async function fetchSentiment() {
  const { data } = await api.get<{
    summary: {
      positive_ratio: number;
      negative_ratio: number;
      neutral_ratio: number;
      topics: { word: string; weight: number }[];
    };
    news: { title: string; url: string; time?: string | null }[];
  }>("/sentiment/news");
  return data;
}

export async function uploadFixedCsv(file: File) {
  const fd = new FormData();
  fd.append("file", file);
  const { data } = await api.post<{
    rows: { symbol: string; name: string; sector: string; change_pct: number }[];
    aggregate: {
      count: number;
      avg_change_pct: number;
      sector_distribution: Record<string, number>;
      top_sectors: string[];
    };
  }>("/input/fixed/csv", fd);
  return data;
}

export async function fetchSampleFixed() {
  const { data } = await api.get<{
    rows: { symbol: string; name: string; sector: string; change_pct: number }[];
    aggregate: {
      count: number;
      avg_change_pct: number;
      sector_distribution: Record<string, number>;
      top_sectors: string[];
    };
  }>("/sample/fixed");
  return data;
}

export async function postAgentChat(message: string) {
  const { data } = await api.post<{ reply: string; tool_trace: string[] }>("/agent/chat", {
    message,
  });
  return data;
}
