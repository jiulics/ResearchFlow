<script setup lang="ts">
import { samples } from '../../data/samples'
const series = samples.map((sample, index) => {
  const values = sample.csv
    .trim()
    .split('\n')
    .slice(1)
    .map((row) => Number(row.split(',')[1]))
  const points = values.map((value, i) => [
    (32 + 3.52 * i).toFixed(2),
    (206 - value * 217).toFixed(2),
  ])
  return {
    points: points.map((point) => point.join(',')).join(' '),
    color: index === 0 ? '#315cef' : '#048876',
    name: sample.name,
    final: values.at(-1)?.toFixed(4),
    y: points.at(-1)![1],
  }
})
</script>
<template>
  <figure aria-label="两次合成实验的最终轮指标">
    <figcaption>
      mAP50-95
      <span>100 轮训练</span>
    </figcaption>
    <svg viewBox="0 0 452 236" role="img" aria-label="合成曲线中，蓝线最终为 0.7264，绿线为 0.6098">
      <defs>
        <linearGradient id="case-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#4468ff" stop-opacity=".16" />
          <stop offset="100%" stop-color="#4468ff" stop-opacity=".01" />
        </linearGradient>
      </defs>
      <g v-for="n in 5" :key="n" :transform="'translate(0,' + (206 - (n - 1) * 43.4) + ')'">
        <path d="M32 0H382" stroke="currentColor" opacity=".24" stroke-dasharray="3 4" />
        <text x="0" y="4">{{ ((n - 1) * 0.2).toFixed(1) }}</text>
      </g>
      <path :d="'M32 206 L' + series[0].points + ' L380.48 206Z'" fill="url(#case-fill)" />
      <g v-for="s in series" :key="s.name">
        <polyline
          :points="s.points"
          fill="none"
          :stroke="s.color"
          stroke-width="2.4"
          stroke-linejoin="round"
        />
        <circle cx="380.48" :cy="s.y" r="4" :fill="s.color" />
        <text x="391" :y="Number(s.y) + 5" :fill="s.color" font-weight="700">{{ s.final }}</text>
      </g>
      <text
        v-for="x in [1, 25, 50, 75, 100]"
        :key="x"
        :x="32 + (x - 1) * 3.52"
        text-anchor="middle"
        y="228"
      >
        {{ x }}
      </text>
    </svg>
    <div class="legend">
      <span v-for="s in series" :key="s.name">
        <i :style="{ background: s.color }" />
        {{ s.name }}
      </span>
    </div>
  </figure>
</template>
<style scoped>
figure {
  margin: 0;
  background: var(--surface);
  padding: 18px 20px;
  border: 1px solid var(--edge);
  border-radius: 14px;
  color: var(--muted);
  box-shadow: 0 18px 45px rgb(19 55 124 / 8%);
}
figcaption,
.legend,
.legend span {
  display: flex;
  align-items: center;
}
figcaption {
  font-size: 14px;
  font-weight: 650;
  color: var(--ink);
  justify-content: space-between;
}
figcaption span {
  font-size: 12px;
  font-weight: 400;
  color: var(--muted);
}
svg {
  display: block;
  width: 100%;
  height: auto;
  font-size: 14px;
  fill: currentColor;
}
.legend {
  justify-content: center;
  gap: 20px;
  margin-top: 8px;
  font-size: 13px;
}
i {
  width: 12px;
  height: 3px;
  margin-right: 6px;
  border-radius: 2px;
}
</style>
