<script>
	// Apercu montre tant qu'aucun entretien n'est termine. Les chiffres sont inventes : la page le
	// dit en titre, et rien n'y est cliquable (inert).
	import DashboardStats from './DashboardStats.svelte';

	const DAY = 24 * 3600 * 1000;
	/** @param {number} days */
	const ago = (days) => new Date(Date.now() - days * DAY).toISOString();

	const JOBS = [
		{ job_title: 'Assistante marketing', company: 'Entreprise A' },
		{ job_title: 'Chargée de communication', company: 'Entreprise B' }
	];
	const results = [
		{ days: 38, score: 48, focus: 'mixed', job: 0 },
		{ days: 30, score: 55, focus: 'hr', job: 0 },
		{ days: 22, score: 53, focus: 'mixed', job: 1 },
		{ days: 11, score: 66, focus: 'mixed', job: 0 },
		{ days: 3, score: 72, focus: 'hr', job: 1 }
	].map(({ days, score, focus, job }, i) => ({ id: `exemple-${i}`, score, focus, finished_at: ago(days), ...JOBS[job] }));

	const data = {
		finished_count: 5,
		average_score: 59,
		best_score: 72,
		results,
		criteria: [
			{ label: 'Structure des réponses', average: 52, values: [40, 48, 50, 58, 64] },
			{ label: 'Gestion des relances', average: 60, values: [50, 55, 54, 68, 73] },
			{ label: 'Clarté des réponses', average: 65, values: [54, 62, 55, 72, 82] }
		],
		criteria_summaries: 5,
		advice: [
			'Annonce le résultat dès le début de ta réponse, puis raconte comment tu y es arrivé.',
			"Prépare un exemple chiffré pour chaque compétence de l'offre."
		],
		practice_seconds: 5100,
		answer_count: 31,
		activity: [38, 30, 22, 11, 3].map(ago),
		skills: [
			{ label: 'Réseaux sociaux', count: 4 },
			{ label: 'Rédaction', count: 3 },
			{ label: 'Gestion de projet', count: 2 }
		],
		in_progress_count: 0
	};
</script>

<section aria-labelledby="example-title">
	<div class="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1.5">
		<span class="rounded-md bg-amber-100 px-2.5 py-1 text-[13px] font-bold text-amber-900">Exemple</span>
		<h2 id="example-title" class="font-display text-[17px] font-bold text-teal-900">Ce que tu verras ici après ton premier entretien</h2>
		<p class="w-full text-[14px] text-[#55716d]">Ces chiffres sont inventés, ce ne sont pas les tiens.</p>
	</div>
	<div inert class="rounded-3xl border-2 border-dashed border-[#b7d4cf] p-3 opacity-80 sm:p-5">
		<DashboardStats {data} />
	</div>
</section>
