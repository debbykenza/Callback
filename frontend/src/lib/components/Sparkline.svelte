<script>
	// Petite courbe sans axe, a cote d'un chiffre deja ecrit : elle ne porte que la tendance.
	/** Notes sur 100, de la plus ancienne a la plus recente. @type {number[]} */
	export let values;

	const WIDTH = 64;
	const HEIGHT = 22;
	const PAD = 4;

	$: points = values.map((value, i) => ({
		x: PAD + (i / Math.max(values.length - 1, 1)) * (WIDTH - 2 * PAD),
		y: PAD + (1 - value / 100) * (HEIGHT - 2 * PAD)
	}));
	$: end = points[points.length - 1];
</script>

<svg width={WIDTH} height={HEIGHT} role="img" aria-label="Notes successives : {values.join(', ')}">
	<title>{values.join(' → ')}</title>
	<polyline
		points={points.map((p) => `${p.x},${p.y}`).join(' ')}
		fill="none"
		stroke="#0d9488"
		stroke-width="2"
		stroke-linejoin="round"
		stroke-linecap="round"
	/>
	<circle cx={end.x} cy={end.y} r="3" fill="#0d9488" />
</svg>
