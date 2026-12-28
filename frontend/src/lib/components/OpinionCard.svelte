<script>
	import { personaLook, verdict, verdictLabel } from '$lib/personas.js';
	import PersonaAvatar from './PersonaAvatar.svelte';
	import ScoreBar from './ScoreBar.svelte';

	/** @type {{persona: string, score: number, quote: string, liked: string, missed: string, criteria: {label: string, value: number}[]}} */
	export let opinion;
	/** @type {import('$lib/personas.js').Persona | undefined} */
	export let persona;

	$: look = personaLook(opinion.persona);
	$: good = verdict(opinion.score) === 'yes';
</script>

<article class="flex min-w-0 flex-1 basis-80 flex-col overflow-hidden rounded-[20px] border border-[#dde9e7] bg-white">
	<div class="flex items-center gap-3.5 px-5 py-4" style="background:{look.bubble}">
		<PersonaAvatar ids={[opinion.persona]} size={80} />
		<div class="min-w-0 flex-1">
			<h2 class="font-display text-xl font-bold text-teal-900">{persona?.name ?? opinion.persona}</h2>
			<div class="text-sm text-[#45605c]">{persona?.title ?? ''}</div>
			<div class="text-sm font-semibold" style="color:{good ? '#0f766e' : '#8a4415'}">
				{verdictLabel(opinion.persona, opinion.score)}
			</div>
		</div>
		<div class="font-display text-[40px] font-bold text-teal-900" aria-label="{opinion.score} sur 100">{opinion.score}</div>
	</div>
	<div class="flex flex-col gap-3.5 px-5 pb-6 pt-5 text-[15px] leading-relaxed text-[#334f4b]">
		<p class="text-base text-ink">« {opinion.quote} »</p>
		{#if opinion.liked}
			<div>
				<h3 class="text-sm font-semibold text-teal-700">Ce qui a plu</h3>
				<p>{opinion.liked}</p>
			</div>
		{/if}
		{#if opinion.missed}
			<div>
				<h3 class="text-sm font-semibold text-amber-900">Ce qui a manqué</h3>
				<p>{opinion.missed}</p>
			</div>
		{/if}
		{#each opinion.criteria as c}
			<ScoreBar label={c.label} value={c.value} color={look.color} />
		{/each}
	</div>
</article>
