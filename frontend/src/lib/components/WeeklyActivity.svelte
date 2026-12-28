<script>
	// Nombre d'entretiens par semaine (du lundi au dimanche), semaine en cours comprise.
	/** @type {string[]} */
	export let dates = [];

	const WEEKS = 8;
	const formatter = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' });

	/** @param {Date} date @param {number} [weeksBefore] */
	function monday(date, weeksBefore = 0) {
		return new Date(date.getFullYear(), date.getMonth(), date.getDate() - ((date.getDay() + 6) % 7) - 7 * weeksBefore);
	}

	$: starts = dates.map((d) => monday(new Date(d)).getTime());
	$: weeks = Array.from({ length: WEEKS }, (_, i) => {
		const start = monday(new Date(), WEEKS - 1 - i);
		return { start, count: starts.filter((s) => s === start.getTime()).length, current: i === WEEKS - 1 };
	});
	$: max = Math.max(1, ...weeks.map((w) => w.count));
</script>

<ol class="flex gap-1.5 sm:gap-3">
	{#each weeks as { start, count, current }, i}
		<li class="flex min-w-0 flex-1 flex-col items-center">
			<span class="sr-only">
				{current ? 'Cette semaine' : `Semaine du ${formatter.format(start)}`} : {count} entretien{count > 1 ? 's' : ''}
			</span>
			<div class="flex h-32 w-full flex-col items-center justify-end border-b border-[#b7d4cf]" aria-hidden="true">
				{#if count}
					<span class="mb-1 text-[13px] font-semibold text-teal-900">{count}</span>
					<div class="w-full max-w-[28px] rounded-t bg-teal-600" style="height:{(count / max) * 100}px"></div>
				{/if}
			</div>
			<!-- Une date sur deux sur telephone, en partant de la derniere. -->
			<span
				class="mt-1.5 whitespace-nowrap text-[11.5px] text-[#5b7d78] {(WEEKS - 1 - i) % 2 ? 'invisible sm:visible' : ''}"
				aria-hidden="true">{formatter.format(start)}</span
			>
		</li>
	{/each}
</ol>
