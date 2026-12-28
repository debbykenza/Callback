<script>
	/** Niveau du son, de 0 a 1. */
	export let level = 0;
	export let count = 5;

	// Chaque barre reagit un peu differemment, sinon elles bougent toutes ensemble.
	$: heights = Array.from({ length: count }, (_, i) => 6 + Math.min(1, level * (1 + ((i * 7) % 5) * 0.35)) * 20);
</script>

<div aria-hidden="true" class="flex h-[26px] items-end gap-1">
	{#each heights as height}
		<span class="w-[5px] rounded-full bg-white transition-[height] duration-100" style="height:{height}px"></span>
	{/each}
</div>
