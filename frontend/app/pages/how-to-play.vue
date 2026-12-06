<script setup lang="ts">
import { CircleHelp, Crosshair, Lightbulb, Radio, Target, Trophy } from 'lucide-vue-next'
const { player } = useSession()
useSeoMeta({ title: 'How to play · TWENTY' })
const rules = [
  { icon: Radio, title: 'Meet the Informant', text: 'The computer chooses a secret and tells you its category.' },
  { icon: CircleHelp, title: 'Ask yes-or-no questions', text: 'The Informant replies Yes, No, Sometimes, or Unclear. Each valid question costs one move.' },
  { icon: Target, title: 'Make a guess', text: 'Guess whenever you’re ready. A correct guess wins immediately. A wrong guess costs one move.' },
  { icon: Lightbulb, title: 'Take your one hint', text: 'The hint unlocks after 10 moves. It can only be used once and costs one move.' },
  { icon: Trophy, title: 'Finish within 20 moves', text: 'A correct guess on move 20 still wins. Otherwise the game ends and the answer is revealed.' },
]
</script>

<template>
  <section class="page-shell how-shell">
    <PageHeading eyebrow="MISSION BRIEFING" title="How to play" subtitle="20 Questions. One Secret." />
    <div class="how-layout">
      <aside class="glass how-feature">
        <img src="/art/informant.svg" alt="" width="480" height="560">
        <div><p class="eyebrow cyan">YOUR HOST</p><h2>The Informant</h2><NuxtLink :to="player ? '/menu' : '/login'" class="btn btn-primary"><Crosshair :size="18" /> {{ player ? 'Game menu' : 'Sign in to play' }}</NuxtLink></div>
      </aside>
      <ol class="rule-list">
        <li v-for="rule in rules" :key="rule.title" class="glass"><component :is="rule.icon" :size="24" aria-hidden="true" /><div><h2>{{ rule.title }}</h2><p>{{ rule.text }}</p></div></li>
      </ol>
    </div>
    <section class="glass briefing-modes">
      <h2>Explore the campaign</h2>
      <p>Choose Campaign in the game menu. Walk with WASD or the arrow keys, or use the directional buttons on touch screens. Follow the minimap to the Informant, then press X or choose Talk when you are in range.</p>
      <p>Press Z or choose Leave conversation to return to the district. Talking again restores your mystery and moves. Press F for fullscreen. Escape pauses exploration.</p>
      <p>Win to unlock the next district. If you lose, return to the same district and try another mystery. Finish all ten districts to become Vice Legend. Quick Play starts a standalone mystery.</p>
      <p>Choose Low graphics or disable 3D in Settings to explore the same maps in Canvas.</p>
    </section>
    <section class="glass briefing-modes">
      <h2>Choose your host</h2>
      <p><strong>AI Host</strong> uses the configured live model to interpret your questions.</p>
      <p><strong>Practice Mode</strong> uses the built-in catalog offline. A question can be unclear if the catalog lacks evidence.</p>
      <details><summary>See an example</summary><p><strong>Your question</strong> Is it an animal?</p><p><strong>Informant</strong> Yes. One move used.</p></details>
    </section>
  </section>
</template>
