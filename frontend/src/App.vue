<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from "vue";
import * as echarts from "echarts";
import {
  fetchBoards,
  fetchConcepts,
  fetchLimitUp,
  fetchSampleFixed,
  fetchSentiment,
  postAgentChat,
  uploadFixedCsv,
  type SectorRow,
} from "./api/client";

const loading = ref(false);
const errMsg = ref("");

const boards = ref<SectorRow[]>([]);
const concepts = ref<SectorRow[]>([]);
const limitUp = ref<{ limit_up_count: number; items: { code: string; name: string; change_pct: number }[] } | null>(
  null
);
const sentiment = ref<{
  summary: {
    positive_ratio: number;
    negative_ratio: number;
    neutral_ratio: number;
    topics: { word: string; weight: number }[];
  };
  news: { title: string; url: string }[];
} | null>(null);
const fixed = ref<Awaited<ReturnType<typeof fetchSampleFixed>> | null>(null);

const agentInput = ref("请结合板块轮动与涨停异动，概括今日盘面热点。");
const agentReply = ref("");
const agentTrace = ref<string[]>([]);

const chartBoard = ref<HTMLDivElement | null>(null);
const chartConcept = ref<HTMLDivElement | null>(null);
const chartSentiment = ref<HTMLDivElement | null>(null);
const chartFixed = ref<HTMLDivElement | null>(null);

let instBoard: echarts.ECharts | null = null;
let instConcept: echarts.ECharts | null = null;
let instSentiment: echarts.ECharts | null = null;
let instFixed: echarts.ECharts | null = null;

function disposeAll() {
  instBoard?.dispose();
  instConcept?.dispose();
  instSentiment?.dispose();
  instFixed?.dispose();
  instBoard = instConcept = instSentiment = instFixed = null;
}

function renderBoard() {
  if (!chartBoard.value) return;
  if (!instBoard) instBoard = echarts.init(chartBoard.value);
  const rows = boards.value.slice(0, 15);
  instBoard.setOption({
    title: { text: "板块热度（规则分 vs 涨跌幅）", left: "center", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "axis" },
    grid: { left: 48, right: 24, top: 40, bottom: 72 },
    xAxis: { type: "category", data: rows.map((r) => r.name), axisLabel: { rotate: 28 } },
    yAxis: [{ type: "value", name: "热度" }, { type: "value", name: "涨跌%", position: "right" }],
    series: [
      { name: "热度分", type: "bar", data: rows.map((r) => r.heat_score), itemStyle: { color: "#5470c6" } },
      { name: "涨跌幅", type: "line", yAxisIndex: 1, data: rows.map((r) => r.change_pct), smooth: true },
    ],
  });
}

function renderConcept() {
  if (!chartConcept.value) return;
  if (!instConcept) instConcept = echarts.init(chartConcept.value);
  const rows = concepts.value.slice(0, 15);
  instConcept.setOption({
    title: { text: "概念板块 涨跌幅 TOP", left: "center", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "axis" },
    grid: { left: 48, right: 24, top: 40, bottom: 72 },
    xAxis: { type: "category", data: rows.map((r) => r.name), axisLabel: { rotate: 28 } },
    yAxis: { type: "value", name: "%" },
    series: [{ type: "bar", data: rows.map((r) => r.change_pct), itemStyle: { color: "#91cc75" } }],
  });
}

function renderSentiment() {
  if (!chartSentiment.value || !sentiment.value) return;
  if (!instSentiment) instSentiment = echarts.init(chartSentiment.value);
  const s = sentiment.value.summary;
  instSentiment.setOption({
    title: { text: "情绪比例（词典规则）", left: "center", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "item" },
    series: [
      {
        type: "pie",
        radius: ["36%", "62%"],
        data: [
          { name: "偏多", value: s.positive_ratio },
          { name: "偏空", value: s.negative_ratio },
          { name: "中性", value: s.neutral_ratio },
        ],
      },
    ],
  });
}

function renderFixed() {
  if (!chartFixed.value || !fixed.value) return;
  if (!instFixed) instFixed = echarts.init(chartFixed.value);
  const dist = fixed.value.aggregate.sector_distribution;
  const entries = Object.entries(dist).slice(0, 12);
  instFixed.setOption({
    title: { text: "固定样本：板块分布", left: "center", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "axis" },
    grid: { left: 40, right: 16, top: 36, bottom: 56 },
    xAxis: { type: "category", data: entries.map(([k]) => k), axisLabel: { rotate: 24 } },
    yAxis: { type: "value" },
    series: [{ type: "bar", data: entries.map(([, v]) => v), itemStyle: { color: "#fac858" } }],
  });
}

async function loadAll() {
  loading.value = true;
  errMsg.value = "";
  try {
    const [b, c, z, se, fx] = await Promise.all([
      fetchBoards(),
      fetchConcepts(),
      fetchLimitUp(),
      fetchSentiment(),
      fetchSampleFixed(),
    ]);
    boards.value = b;
    concepts.value = c;
    limitUp.value = z;
    sentiment.value = se;
    fixed.value = fx;
    await nextTick();
    disposeAll();
    renderBoard();
    renderConcept();
    renderSentiment();
    renderFixed();
  } catch (e: unknown) {
    errMsg.value = e instanceof Error ? e.message : "加载失败";
  } finally {
    loading.value = false;
  }
}

async function onCsv(ev: Event) {
  const input = ev.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  loading.value = true;
  errMsg.value = "";
  try {
    const data = await uploadFixedCsv(file);
    fixed.value = data as Awaited<ReturnType<typeof fetchSampleFixed>>;
    await nextTick();
    disposeAll();
    instFixed = null;
    renderFixed();
    onResize();
  } catch (e: unknown) {
    errMsg.value = e instanceof Error ? e.message : "上传失败";
  } finally {
    loading.value = false;
    input.value = "";
  }
}

async function sendAgent() {
  loading.value = true;
  errMsg.value = "";
  try {
    const res = await postAgentChat(agentInput.value);
    agentReply.value = res.reply;
    agentTrace.value = res.tool_trace || [];
  } catch (e: unknown) {
    errMsg.value = e instanceof Error ? e.message : "Agent 调用失败";
  } finally {
    loading.value = false;
  }
}

function onResize() {
  instBoard?.resize();
  instConcept?.resize();
  instSentiment?.resize();
  instFixed?.resize();
}

onMounted(() => {
  loadAll();
  window.addEventListener("resize", onResize);
});

onUnmounted(() => {
  window.removeEventListener("resize", onResize);
  disposeAll();
});
</script>

<template>
  <div class="page">
    <header class="hero">
      <h1>A股热点分析</h1>
      <p class="sub">板块 / 概念 · 情绪与话题（NLP） · 异动 · 固定输入规则统计 · LangChain Agent</p>
      <div class="actions">
        <button type="button" class="btn" :disabled="loading" @click="loadAll">刷新数据</button>
      </div>
      <p v-if="errMsg" class="err">{{ errMsg }}</p>
    </header>

    <section class="grid">
      <div class="card">
        <h2>AkShare · 行业板块</h2>
        <div ref="chartBoard" class="chart" />
      </div>
      <div class="card">
        <h2>AkShare · 概念板块</h2>
        <div ref="chartConcept" class="chart" />
      </div>
    </section>

    <section class="grid">
      <div class="card">
        <h2>AkShare 要闻 + NLP · 话题与情绪</h2>
        <div ref="chartSentiment" class="chart" />
        <div v-if="sentiment" class="topics">
          <h3>TF-IDF 关键词</h3>
          <ul>
            <li v-for="t in sentiment.summary.topics.slice(0, 20)" :key="t.word">
              {{ t.word }} <span class="muted">({{ t.weight.toFixed(3) }})</span>
            </li>
          </ul>
          <h3>要闻（财新数据通 + 东财个股新闻）</h3>
          <ul class="news">
            <li v-for="(n, i) in sentiment.news.slice(0, 12)" :key="i">
              <a :href="n.url" target="_blank" rel="noreferrer">{{ n.title }}</a>
            </li>
          </ul>
        </div>
      </div>
      <div class="card">
        <h2>异动 · 涨停池（AkShare）</h2>
        <p class="stat">涨停家数：{{ limitUp?.limit_up_count ?? "-" }}</p>
        <table v-if="limitUp">
          <thead>
            <tr>
              <th>代码</th>
              <th>名称</th>
              <th>涨跌幅</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in limitUp.items.slice(0, 15)" :key="r.code">
              <td>{{ r.code }}</td>
              <td>{{ r.name }}</td>
              <td>{{ r.change_pct?.toFixed ? r.change_pct.toFixed(2) : r.change_pct }}%</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="grid">
      <div class="card">
        <h2>固定输入 · 规则统计</h2>
        <p class="hint">上传 CSV（列：symbol/代码、name、sector/板块、change_pct/涨跌幅），或使用示例数据。</p>
        <input type="file" accept=".csv" class="file" @change="onCsv" />
        <p v-if="fixed" class="stat">
          样本数 {{ fixed.aggregate.count }}，平均涨跌 {{ fixed.aggregate.avg_change_pct }}%
        </p>
        <div ref="chartFixed" class="chart small" />
      </div>
      <div class="card agent">
        <h2>股票分析 Agent（LangChain）</h2>
        <textarea v-model="agentInput" rows="4" class="ta" placeholder="输入你的问题…" />
        <button type="button" class="btn primary" :disabled="loading" @click="sendAgent">分析</button>
        <div v-if="agentTrace.length" class="trace">
          <span v-for="(t, i) in agentTrace" :key="i" class="tag">{{ t }}</span>
        </div>
        <pre class="reply">{{ agentReply || "（在此显示模型回复；未配置 QWEN_API_KEY / DASHSCOPE_API_KEY 或 OPENAI_API_KEY 时为离线工具汇总）" }}</pre>
      </div>
    </section>
  </div>
</template>

<style scoped>
.page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px 20px 48px;
  font-family: "Segoe UI", system-ui, sans-serif;
  color: #1f2937;
  background: #f8fafc;
  min-height: 100vh;
}
.hero h1 {
  margin: 0 0 8px;
  font-size: 1.75rem;
}
.sub {
  margin: 0 0 16px;
  color: #64748b;
  font-size: 0.95rem;
}
.actions {
  margin-bottom: 8px;
}
.err {
  color: #b91c1c;
  font-size: 0.9rem;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 16px;
  margin-top: 20px;
}
.card {
  background: #fff;
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 1px 3px rgb(15 23 42 / 8%);
}
.card h2 {
  margin: 0 0 12px;
  font-size: 1.05rem;
}
.chart {
  width: 100%;
  height: 320px;
}
.chart.small {
  height: 260px;
}
.topics h3 {
  font-size: 0.9rem;
  margin: 12px 0 6px;
}
.topics ul {
  padding-left: 18px;
  margin: 0;
  font-size: 0.88rem;
}
.news {
  list-style: none;
  padding-left: 0;
}
.news li {
  margin-bottom: 6px;
}
.news a {
  color: #2563eb;
  text-decoration: none;
}
.news a:hover {
  text-decoration: underline;
}
.muted {
  color: #94a3b8;
  font-size: 0.8rem;
}
.stat {
  margin: 0 0 8px;
  font-weight: 600;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}
th,
td {
  border-bottom: 1px solid #e2e8f0;
  padding: 6px 8px;
  text-align: left;
}
.agent .ta {
  width: 100%;
  box-sizing: border-box;
  padding: 10px;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  font: inherit;
  margin-bottom: 10px;
}
.reply {
  margin-top: 12px;
  padding: 12px;
  background: #0f172a;
  color: #e2e8f0;
  border-radius: 8px;
  white-space: pre-wrap;
  font-size: 0.88rem;
  min-height: 120px;
}
.trace {
  margin-top: 8px;
}
.tag {
  display: inline-block;
  margin-right: 6px;
  padding: 2px 8px;
  background: #e0e7ff;
  color: #3730a3;
  border-radius: 999px;
  font-size: 0.75rem;
}
.hint {
  font-size: 0.85rem;
  color: #64748b;
  margin: 0 0 8px;
}
.file {
  margin-bottom: 10px;
  font-size: 0.85rem;
}
.btn {
  padding: 8px 16px;
  border-radius: 8px;
  border: 1px solid #cbd5e1;
  background: #fff;
  cursor: pointer;
  font-size: 0.9rem;
}
.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.btn.primary {
  background: #2563eb;
  color: #fff;
  border-color: #2563eb;
}
</style>
