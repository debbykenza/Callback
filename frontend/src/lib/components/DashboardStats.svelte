<script>
	// Statistiques du tableau de bord, a partir d'un entretien termine.
	import { createEventDispatcher } from 'svelte';
	import { SETTINGS } from '$lib/settings.js';
	import ProgressChart from './ProgressChart.svelte';
	import ScoreBadge from './ScoreBadge.svelte';
	import Sparkline from './Sparkline.svelte';
	import WeeklyActivity from './WeeklyActivity.svelte';

	/** Reponse de /api/dashboard, avec au moins un entretien termine. @type {any} */
	export let data;
	export let retrying = false;

	const dispatch = createEventDispatcher();

	// Au-dela, les points de la courbe se touchent ; l'historique montre tout.
	const CHART_LIMIT = 20;
	const JOB_LIMIT = 5;
	const FOCUSES = SETTINGS.find((s) => s.key === 'focus')?.options ?? [];

	const dateFormatter = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long' });
	/** @param {string} date */
	const formatDate = (date) => dateFormatter.format(new Date(date));

	/** @param {number} n @param {string} word */
	const plural = (n, word) => `${n} ${word}${n > 1 ? 's' : ''}`;

	/** @param {number} seconds */
	function formatDuration(seconds) {
		const minutes = Math.round(seconds / 60);
		if (minutes < 1) return '< 1 min';
		if (minutes < 60) return `${minutes} min`;
		return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`;
	}

	/** @param {number} change */
	const formatChange = (change) => (change > 0 ? `▲ ${change}` : change < 0 ? `▼ ${-change}` : '=');

	/** @param {any[]} items */
	const average = (items) => Math.round(items.reduce((sum, r) => sum + r.score, 0) / items.length);

	/** Regroupe les resultats, du plus recent au plus ancien. @param {any[]} items @param {(r: any) => string} key */
	function groupBy(items, key) {
		/** @type {Map<string, any[]>} */
		const groups = new Map();
		for (const item of [...items].reverse()) groups.set(key(item), [item, ...(groups.get(key(item)) ?? [])]);
		return groups;
	}

	/** @type {any[]} */
	$: results = data.results;
	$: last = results[results.length - 1];
	$: previous = results[results.length - 2] ?? null;
	$: change = previous ? last.score - previous.score : null;
	$: best = results.reduce((a, b) => (b.score >= a.score ? b : a));
	$: charted = results.slice(-CHART_LIMIT).map((r) => ({ ...r, started_at: r.finished_at }));

	$: jobs = [...groupBy(results, (r) => `${r.job_title}|${r.company}`).values()];
	$: byFocus = groupBy(results, (r) => r.focus);

	$: tiles = [
		{
			label: 'Dernière note',
			value: last.score,
			unit: '/100',
			note:
				change === null
					? 'Ta première note'
					: change === 0
						? 'Comme la précédente'
						: `${formatChange(change)} ${Math.abs(change) > 1 ? 'points' : 'point'} depuis la précédente`
		},
		{ label: 'Moyenne', value: data.average_score, unit: '/100', note: `Sur ${plural(results.length, 'entretien')}` },
		{ label: 'Meilleure note', value: data.best_score, unit: '/100', note: `Le ${formatDate(best.finished_at)}` },
		{
			label: 'Entretiens terminés',
			value: data.finished_count,
			unit: '',
			note: data.in_progress_count ? `Et ${data.in_progress_count} en cours` : 'Aucun en cours'
		},
		{ label: "Temps d'entraînement", value: formatDuration(data.practice_seconds), unit: '', note: 'Estimé, pauses non comptées' },
		{
			label: 'Réponses données',
			value: data.answer_count,
			unit: '',
			note: data.in_progress_count ? 'Entretiens en cours compris' : `Pour ${plural(jobs.length, 'poste')}`
		}
	];
</script>

<dl class="mb-6 grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-[#dde9e7] bg-[#dde9e7] md:grid-cols-3">
	{#each tiles as { label, value, unit, note }}
		<div class="flex flex-col bg-white p-4 sm:p-5">
			<dt class="text-[13px] font-medium text-[#55716d]">{label}</dt>
			<dd class="mt-1 font-display text-[28px] font-bold leading-tight text-teal-900 sm:text-[32px]">
				{value}{#if unit}<span class="text-base font-medium text-[#5b7d78]">{unit}</span>{/if}
			</dd>
			<dd class="mt-1 text-[13px] text-[#55716d]">{note}</dd>
		</div>
	{/each}
</dl>

<div class="grid grid-cols-1 gap-6 lg:grid-cols-[1.6fr_1fr]">
	<section class="min-w-0 rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
		<div class="mb-3 flex flex-wrap items-baseline justify-between gap-2">
			<h2 class="font-display text-[17px] font-bold text-teal-900">Ta progression</h2>
			{#if charted.length > 1}
				<a href="/history" class="text-[13px] font-semibold text-teal-700">
					{results.length > CHART_LIMIT ? `${CHART_LIMIT} derniers · tout voir` : 'Voir par poste'}
				</a>
			{/if}
		</div>
		<ProgressChart items={charted} />
		{#if charted.length === 1}
			<p class="mt-3 text-[14px] leading-relaxed text-[#55716d]">
				C'est ton point de départ. Retente le même poste : la courbe se tracera dès ton deuxième entretien.
			</p>
		{/if}
	</section>

		<section class="flex min-w-0 flex-col rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
			<h2 class="font-display text-[17px] font-bold text-teal-900">Ton dernier entretien</h2>
			<div class="mt-3 flex items-start justify-between gap-3">
				<div class="min-w-0">
					<div class="text-[15px] font-semibold text-teal-900">{last.job_title}</div>
					<div class="mt-0.5 text-[13px] text-[#55716d]">{last.company} · {formatDate(last.finished_at)}</div>
				</div>
				<ScoreBadge score={last.score} />
			</div>
			<div class="mt-5 flex flex-1 flex-col justify-end gap-2.5 text-center text-[13.5px] font-semibold">
				<a href="/summary/{last.id}?tab=answers" class="rounded-xl bg-teal-900 px-4 py-2.5 text-white hover:bg-teal-800 hover:text-white">
					Voir mes réponses améliorées
				</a>
				<a href="/summary/{last.id}" class="rounded-xl border border-[#cfe0dc] px-4 py-2.5 text-[#3f5c57] hover:bg-teal-50">
					Ouvrir la fiche et le PDF
				</a>
				<button
					type="button"
					on:click={() => dispatch('retry')}
					disabled={retrying}
					class="rounded-xl border border-[#cfe0dc] px-4 py-2.5 text-[#3f5c57] hover:bg-teal-50 disabled:opacity-50"
				>
					{retrying ? 'Préparation…' : 'Retenter ce poste'}
				</button>
			</div>
		</section>

	<section class="min-w-0 rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
		<h2 class="font-display text-[17px] font-bold text-teal-900">Tes notes par critère</h2>
		<p class="mt-0.5 text-[13px] text-[#55716d]">
			{data.criteria_summaries > 1
				? `Moyenne et évolution sur tes ${data.criteria_summaries} derniers entretiens, du plus faible au plus fort.`
				: 'Sur ton dernier entretien, du plus faible au plus fort.'}
		</p>
		{#if data.criteria.length}
			<ul class="mt-5 flex flex-col gap-5">
				{#each data.criteria as c, i}
					<li>
						<div class="mb-1.5 flex flex-wrap items-end justify-between gap-x-3 gap-y-1 text-[14px]">
							<span class="text-[#334f4b]">
								{c.label}
								{#if i === 0 && data.criteria.length > 1}
									<span class="ml-1.5 whitespace-nowrap rounded-md bg-amber-100 px-2 py-0.5 text-[12px] font-semibold text-amber-900">À travailler en premier</span>
								{/if}
							</span>
							<span class="ml-auto flex shrink-0 items-center gap-3">
								{#if c.values.length > 1}
									<Sparkline values={c.values} />
									<span class="w-9 whitespace-nowrap text-right text-[13px] text-[#55716d]">
										{formatChange(Math.round(c.values[c.values.length - 1] - c.values[0]))}
									</span>
								{/if}
								<span class="font-semibold text-teal-900">{c.average}/100</span>
							</span>
						</div>
						<div class="h-2 rounded-full bg-[#e6f1ef]">
							<div class="h-full rounded-full bg-teal-600" style="width:{Math.min(100, Math.max(0, c.average))}%"></div>
						</div>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="mt-4 text-[14px] text-[#55716d]">Tes fiches ne contiennent pas encore de note par critère.</p>
		{/if}
	</section>

		<section class="min-w-0 rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
			<h2 class="font-display text-[17px] font-bold text-teal-900">À travailler maintenant</h2>
			<p class="mt-0.5 text-[13px] text-[#55716d]">Conseils tirés de ta dernière fiche.</p>
			{#if data.advice.length}
				<ul class="mt-4 list-disc space-y-3 pl-5 text-[14px] leading-relaxed text-[#334f4b] marker:text-teal-600">
					{#each data.advice as tip}
						<li>{tip}</li>
					{/each}
				</ul>
			{:else}
				<p class="mt-4 text-[14px] text-[#55716d]">Rien de particulier à corriger sur ta dernière fiche.</p>
			{/if}
		</section>

	<section class="min-w-0 rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
		<h2 class="font-display text-[17px] font-bold text-teal-900">Ton activité</h2>
		<p class="mb-4 mt-0.5 text-[13px] text-[#55716d]">Entretiens commencés chaque semaine, sur les huit dernières.</p>
		<WeeklyActivity dates={data.activity} />
	</section>

	<section class="flex min-w-0 flex-col rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
		<h2 class="font-display text-[17px] font-bold text-teal-900">Par type d'entretien</h2>
		<p class="mt-0.5 text-[13px] text-[#55716d]">Note moyenne pour chaque type.</p>
		<ul class="mt-3 divide-y divide-[#e6f1ef]">
			{#each FOCUSES as { value, label }}
				{@const group = byFocus.get(value)}
				<li class="flex items-center justify-between gap-3 py-2.5 text-[14px]">
					<span class="text-[#334f4b]">
						{label}
						{#if group}<span class="ml-1 text-[13px] text-[#5b7d78]">{plural(group.length, 'entretien')}</span>{/if}
					</span>
					{#if group}
						<span class="font-semibold text-teal-900">{average(group)}/100</span>
					{:else}
						<span class="text-[13px] text-[#5b7d78]">Pas encore essayé</span>
					{/if}
				</li>
			{/each}
		</ul>
		{#if byFocus.size < FOCUSES.length}
			<a href="/" class="mt-auto pt-3 text-[13.5px] font-semibold text-teal-700">Essayer un autre type d'entretien</a>
		{/if}
	</section>

	<section class="min-w-0 rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
		<h2 class="font-display text-[17px] font-bold text-teal-900">Par poste</h2>
		<p class="mt-0.5 text-[13px] text-[#55716d]">
			De la première à la dernière note{jobs.length > JOB_LIMIT ? `, pour tes ${JOB_LIMIT} postes les plus récents` : ''}.
		</p>
		<ul class="mt-3 divide-y divide-[#e6f1ef]">
			{#each jobs.slice(0, JOB_LIMIT) as group}
				{@const first = group[0]}
				{@const latest = group[group.length - 1]}
				<li class="flex items-center justify-between gap-4 py-3">
					<div class="min-w-0">
						<a href="/summary/{latest.id}" class="block truncate text-[14px] font-semibold text-teal-900">{latest.job_title}</a>
						<div class="mt-0.5 text-[13px] text-[#55716d]">{latest.company} · {plural(group.length, 'entretien')}</div>
					</div>
					<div class="flex shrink-0 items-center gap-2 text-[14px] text-[#55716d]">
						{#if group.length > 1}
							<span>{first.score}</span><span aria-label="puis">→</span>
						{/if}
						<ScoreBadge score={latest.score} />
					</div>
				</li>
			{/each}
		</ul>
	</section>

	<section class="min-w-0 rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
		<h2 class="font-display text-[17px] font-bold text-teal-900">Compétences déjà abordées</h2>
		{#if data.skills.length}
			<p class="mt-0.5 text-[13px] text-[#55716d]">Tirées des offres, avec le nombre d'entretiens où tu as répondu dessus.</p>
			<ul class="mt-4 flex flex-wrap gap-2">
				{#each data.skills as { label, count }}
					<li class="rounded-lg bg-teal-50 px-3 py-1.5 text-[13.5px] text-teal-900">
						{label} <span class="ml-1 font-semibold">{count}</span>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="mt-3 text-[14px] leading-relaxed text-[#55716d]">
				Aucune pour l'instant. Un entretien mixte ou technique t'interroge sur les compétences de l'offre.
			</p>
		{/if}
	</section>
</div>
