<script>
	import { personaInitial, personaLook } from '$lib/personas.js';

	/** Un recruteur, ou les deux membres d'un jury (portraits superposes). @type {string[]} */
	export let ids;
	/** Diametre en pixels. */
	export let size = 36;
</script>

<!-- Decoratif : le prenom est toujours ecrit a cote. -->
<span class="flex shrink-0" aria-hidden="true">
	{#each ids as id, i (id)}
		{@const look = personaLook(id)}
		<span
			class="flex shrink-0 items-center justify-center overflow-hidden rounded-full font-display font-semibold text-white"
			class:ring-2={ids.length > 1}
			class:ring-white={ids.length > 1}
			style="width:{size}px; height:{size}px; font-size:{size * 0.4}px; background:{look.color}; margin-left:{i ? -size * 0.3 : 0}px"
		>
			{#if look.photo}
				<img src="/avatars/{id}.jpg" alt="" width={size} height={size} class="h-full w-full object-cover" />
			{:else}
				{personaInitial(id)}
			{/if}
		</span>
	{/each}
</span>
