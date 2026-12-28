<script>
	import { personaInitial, personaLook } from '$lib/personas.js';
	import SoundBars from './SoundBars.svelte';

	/** @type {import('$lib/personas.js').Persona} */
	export let persona;
	export let status = '';
	export let talking = false;
	/** Attire l'attention sur ce recruteur, meme s'il ne parle pas. */
	export let eager = false;
	/** Niveau de sa voix, de 0 a 1. */
	export let level = 0;

	$: look = personaLook(persona.id);
</script>

<div
	class="relative h-full min-w-0 overflow-hidden rounded-2xl border-4 bg-[#5b5f5e] transition-colors"
	style="border-color:{talking ? look.bright : 'transparent'}"
>
	{#if look.photo}
		<img src="/avatars/{persona.id}-visio.jpg" alt="{persona.name} à l'écran" class="h-full w-full object-cover object-top" />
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
		<div class="absolute right-2.5 top-2.5 rounded-[10px] px-2.5 py-2" style="background:{look.ink}">
			<SoundBars {level} />
		</div>
	{/if}
	<div class="absolute bottom-1.5 left-1.5 rounded-[10px] bg-[#0b1f1c] px-2.5 pb-1.5 pt-1 leading-tight text-white">
		<div class="text-[15px] font-semibold">{persona.name}</div>
		<div class="text-[13px] font-semibold" style="color:{talking || eager ? '#ffd9b0' : '#cfe3df'}">{status}</div>
	</div>
</div>
