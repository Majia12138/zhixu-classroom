<script setup lang="ts">
// Single instance of each symbol on the instructor's console.
defineProps<{ kind: "draw" | "race" | "quiz" | "poll" }>()
</script>
<template>
  <svg class="control-model" viewBox="0 0 48 48" aria-hidden="true">
    <g v-if="kind === 'draw'">
      <defs>
        <linearGradient id="boxFace" x2=".28" y2="1">
          <stop stop-color="#65d9ff" />
          <stop offset=".44" stop-color="#3693fe" />
          <stop offset="1" stop-color="#0754d9" />
        </linearGradient>
        <linearGradient id="boxSide" x2="1" y2=".6">
          <stop stop-color="#0e41bc" />
          <stop offset="1" stop-color="#177ff1" />
        </linearGradient>
        <linearGradient id="ticket" x2="0" y2="1">
          <stop stop-color="#fffdd5" />
          <stop offset="1" stop-color="#ffac2b" />
        </linearGradient>
      </defs>
      <path d="M4 20 24 11 44 19 24 31Z" fill="#7accff" />
      <path d="M9 20 24 14 39 19 24 27Z" fill="#113876" />
      <g transform="rotate(-16 24 20)">
        <rect x="14" y="6" width="15" height="22" rx="3" fill="url(#ticket)" stroke="#d88f1d" />
        <path d="M18 10H25M18 14H23" stroke="#dc8b16" stroke-width="2" stroke-linecap="round" />
      </g>
      <rect
        x="25"
        y="8"
        width="11"
        height="18"
        rx="3"
        transform="rotate(19 30 17)"
        fill="#f3fbff"
        stroke="#92bbec"
      />
      <path d="M4 19 24 27V46L7 39Q4 38 4 35Z" fill="url(#boxFace)" />
      <path d="M24 27 44 19V35Q44 38 41 39L24 46Z" fill="url(#boxSide)" />
      <path d="M5 20 24 28 43 20" fill="none" stroke="#bceaff" stroke-width="1.7" />
      <path d="M14 26 15.9 30.1 20 32 17 34 17.5 38 14 35 10.6 36 11 32 8.5 28 12.4 29Z" fill="white" />
    </g>
    <g v-else-if="kind === 'race'">
      <defs>
        <linearGradient id="spark" x1=".7" x2=".35" y2="1">
          <stop stop-color="#ffe776" />
          <stop offset=".46" stop-color="#ffbc0a" />
          <stop offset="1" stop-color="#ff7b00" />
        </linearGradient>
      </defs>
      <path
        d="M20 6 36 4Q39 5 38 9L29 21 41 20Q44 21 42 24L16 46Q13 47 12 44L18 29 7 31Q4 31 5 27Z"
        fill="#ca6300"
      />
      <path
        d="M19 5 35 3Q38 3 36 6L26 19 39 18Q41 18 40 20L13 44 19 26 6 28Q4 28 6 25Z"
        fill="url(#spark)"
        stroke="#ff9b00"
      />
      <path
        d="M8 24 20 6 34 4M26 20 37 19"
        fill="none"
        stroke="#fff4b1"
        stroke-width="2"
        stroke-linecap="round"
      />
    </g>
    <g v-else-if="kind === 'quiz'">
      <defs>
        <linearGradient id="quizCover" x2=".4" y2="1">
          <stop stop-color="#dccaff" />
          <stop offset=".42" stop-color="#9d7afb" />
          <stop offset="1" stop-color="#6641dc" />
        </linearGradient>
        <linearGradient id="clip" x2="0" y2="1">
          <stop stop-color="#fff" />
          <stop offset="1" stop-color="#ced4fb" />
        </linearGradient>
      </defs>
      <rect x="8" y="9" width="33" height="37" rx="7" fill="#4625ac" />
      <rect x="7" y="7" width="33" height="36" rx="6" fill="url(#quizCover)" stroke="#8363da" />
      <path d="M11 14Q11 11 14 11H34" stroke="#f8eeff" fill="none" />
      <rect x="15" y="4" width="17" height="10" rx="4" fill="url(#clip)" stroke="#7761cb" />
      <path
        d="M16 26 21 31 32 20"
        stroke="#fff"
        stroke-width="4"
        stroke-linecap="round"
        stroke-linejoin="round"
        fill="none"
      />
    </g>
    <g v-else>
      <defs>
        <linearGradient id="enamel" x2="1" y2="0">
          <stop stop-color="#19b798" />
          <stop offset=".32" stop-color="#42f0c3" />
          <stop offset="1" stop-color="#00b298" />
        </linearGradient>
      </defs>
      <g v-for="(h, i) in [17, 27, 38]" :transform="'translate(' + (5 + 13 * i) + ' ' + (41 - h) + ')'">
        <rect x="1" y="2" width="10" :height="h" rx="3.3" fill="#047061" />
        <rect width="10" :height="h" rx="3.3" fill="url(#enamel)" />
        <ellipse cx="5" cy="3" rx="4" ry="2" fill="#a2ffe4" />
      </g>
      <rect x="2" y="41" width="44" height="3" rx="1.5" fill="#088474" />
    </g>
  </svg>
</template>
