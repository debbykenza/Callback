<script>
	// Courbe des notes, de la plus ancienne a la plus recente. Un point = un entretien, espacement
	// regulier : plusieurs entretiens passes le meme jour se superposeraient sur un axe de dates.

	/** @type {{id: string, score: number, started_at: string, job_title: string, company: string}[]} */
	export let items = [];

	const HEIGHT = 200;
	const PAD = { top: 22, right: 34, bottom: 26, left: 32 };
	const TICKS = [0, 25, 50, 75, 100];

	let width = 600;
	/** @type {number | null} */
	let active = null;

	const shortDate = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' });
	const longDate = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });

	/** @param {number} score */
	const y = (score) => PAD.top + (1 - score / 100) * (HEIGHT - PAD.top - PAD.bottom);

	$: innerWidth = Math.max(width - PAD.left - PAD.right, 1);
	$: step = items.length > 1 ? innerWidth / (items.length - 1) : 0;
	$: points = items.map((item, i) => ({ item, x: items.length > 1 ? PAD.left + i * step : PAD.left + innerWidth / 2, y: y(item.score) }));
	$: line = points.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join('');
	// Une date sur n, en partant de la derniere, pour qu'elles ne se chevauchent pas.
	$: labelEvery = Math.max(1, Math.ceil(58 / (step || 58)));
	$: last = points.length - 1;
	$: if (active !== null && active > last) active = null;
	$: current = active === null ? null : points[active];

	/** @param {PointerEvent} event */
	function onMove(event) {
		const box = /** @type {SVGElement} */ (event.currentTarget).getBoundingClientRect();
		const index = step ? Math.round((event.clientX - box.left - PAD.left) / step) : 0;
		active = Math.min(last, Math.max(0, index));
	}
</script>

<div class="relative" bind:clientWidth={width}>
	<svg
		{width}
		height={HEIGHT}
		role="group"
		aria-label="Courbe des notes, de {items[0]?.score} à {items[last]?.score} sur 100 en {items.length} entretien{items.length > 1 ? 's' : ''}"
		class="block"
		on:pointermove={onMove}
		on:pointerleave={() => (active = null)}
	>
		{#each TICKS as tick}
			<line x1={PAD.left} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} stroke="#e6f1ef" />
			<text x={PAD.left - 9} y={y(tick) + 4} text-anchor="end" font-size="11" fill="#5b7d78">{tick}</text>
		{/each}
		{#each points as p, i}
			{#if (last - i) % labelEvery === 0}
				<text x={p.x} y={HEIGHT - 6} text-anchor="middle" font-size="11" fill="#5b7d78">
					{shortDate.format(new Date(p.item.started_at))}
				</text>
			{/if}
		{/each}
		{#if current}
			<line x1={current.x} x2={current.x} y1={PAD.top} y2={HEIGHT - PAD.bottom} stroke="#b7d4cf" />
		{/if}
		<path d={line} fill="none" stroke="#0d9488" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />
		{#each points as p, i (p.item.id)}
			<a
				href="/summary/{p.item.id}"
				aria-label="{p.item.job_title}, {longDate.format(new Date(p.item.started_at))} : {p.item.score} sur 100, voir la fiche"
				on:focus={() => (active = i)}
				on:blur={() => (active = null)}
			>
				<circle cx={p.x} cy={p.y} r="14" fill="transparent" />
				<circle cx={p.x} cy={p.y} r={active === i ? 6 : 4.5} fill="#0d9488" stroke="white" stroke-width="2" />
			</a>
		{/each}
		{#if points.length && active === null}
			<text x={points[last].x} y={points[last].y - 12} text-anchor="middle" font-size="13" font-weight="600" fill="#0b3d3a">
				{points[last].item.score}
			</text>
		{/if}
	</svg>

	{#if current}
		<div
			class="pointer-events-none absolute z-10 w-44 rounded-lg border border-[#dde9e7] bg-white px-3 py-2 shadow-md"
			style="left:{Math.min(Math.max(current.x - 88, 0), Math.max(width - 176, 0))}px; {current.y > 100
				? `bottom:${HEIGHT - current.y + 14}px`
				: `top:${current.y + 14}px`}"
		>
			<div class="text-sm font-bold text-teal-900">{current.item.score}/100</div>
			<div class="truncate text-[12.5px] text-[#334f4b]">{current.item.job_title}</div>
			<div class="text-[12px] text-[#5b7d78]">{longDate.format(new Date(current.item.started_at))}</div>
		</div>
	{/if}
</div>
