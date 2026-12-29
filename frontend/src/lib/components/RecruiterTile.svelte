<script>
	import { personaInitial, personaLook } from '$lib/personas.js';
	import SoundBars from './SoundBars.svelte';

	/** @type {import('$lib/personas.js').Persona} */
	export let persona;
	export let status = '';
	export let talking = false;
	/** Attire l'attention sur ce recruteur, meme s'il ne parle pas. */
	export let eager = false;
	/** Nombre de recruteurs a l'ecran : plus ils sont nombreux, moins le nom doit couvrir les visages. */
	export let count = 1;
	/** Niveau de sa voix, de 0 a 1. */
	export let level = 0;

	$: look = personaLook(persona.id);

	const CARD = 'bottom-1.5 left-1.5 rounded-[10px] px-2.5 pb-1.5 pt-1';
	const BAND = 'inset-x-0 bottom-0 flex items-baseline gap-x-1.5 whitespace-nowrap px-1.5 pb-1 pt-0.5';
	/** @type {Record<number, string>} */
	const LABELS = {
		1: CARD,
		2: `${BAND} sm:inset-x-auto sm:bottom-1.5 sm:left-1.5 sm:block sm:rounded-[10px] sm:px-2.5 sm:pb-1.5 sm:pt-1`,
		3: `${BAND} sm:inset-x-auto sm:bottom-1.5 sm:left-1.5 sm:block sm:rounded-[10px] sm:px-2.5 sm:pb-1.5 sm:pt-1`,
		4: BAND
	};
</script>

<div
	class="relative h-full min-w-0 overflow-hidden rounded-2xl border-4 bg-[#5b5f5e] transition-colors"
	style="border-color:{talking ? look.bright : 'transparent'}"
>
	{#if look.photo}
		<img
			src="/avatars/{persona.id}-visio.jpg"
			alt="{persona.name} à l'écran"
			class="h-full w-full object-cover {count === 3 ? 'object-top sm:object-[50%_62%]' : 'object-top'}"
		/>
	{:else}
		<div
			class="flex h-full items-center justify-center font-display text-7xl font-bold text-white"
			style="background:{look.color}"
			aria-hidden="true"
		>
			{personaInitial(persona.name)}
		</div>
	{/if}
	{#if talking}
		<div class="absolute right-2.5 top-2.5 {count > 2 ? 'hidden sm:block' : ''} rounded-[10px] px-2.5 py-2" style="background:{look.ink}">
			<SoundBars {level} />
		</div>
	{/if}
	<div class="absolute bg-[#0b1f1c] leading-tight text-white {LABELS[count]}">
		<div class="text-[15px] font-semibold">{persona.name}</div>
		<div
			class="font-semibold {count === 1 ? 'text-[13px]' : count === 4 ? 'text-xs' : 'text-xs sm:text-[13px]'} {count === 3 && !talking
				? 'hidden sm:block'
				: ''}"
			style="color:{talking || eager ? '#ffd9b0' : '#cfe3df'}"
		>
			{status}
		</div>
	</div>
</div>
