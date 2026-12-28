<script>
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { getAnswerReview, getSession, getSummary, getSummaryPdf, listHistory, listPersonas, retrySession } from '$lib/api.js';
	import { auth } from '$lib/auth.js';
	import { personaColor, personaInitial } from '$lib/personas.js';
	import { settingsLabel } from '$lib/settings.js';
	import ScoreBadge from '$lib/components/ScoreBadge.svelte';
	import ScoreBar from '$lib/components/ScoreBar.svelte';

	$: id = $page.params.id;

	/** @type {any} */
	let session = null;
	/** @type {any} */
	let summary = null;
	/** @type {any} */
	let historyItem = null;
	/** @type {{id: string, name: string, tag: string}[]} */
	let personas = [];
	/** @type {string | null} */
	let error = null;
	let tab = 'resume';
	let retrying = false;

	/** @type {any} */
	let review = null;
	/** @type {string | null} */
	let reviewError = null;
	/** @type {Promise<void> | null} */
	let reviewRequest = null;
	let exporting = false;
	/** @type {string | null} */
	let notice = null;

	/** Note du precedent entretien pour ce poste, pour situer celle-ci. @type {number | null} */
	let previousScore = null;

	$: userInitial = ($auth.user?.name?.trim()?.[0] || $auth.user?.email?.[0] || '?').toUpperCase();

	$: personaMeta = personas.find((p) => p.id === session?.persona);

	onMount(async () => {
		try {
			const [s, sum, history, p] = await Promise.all([getSession(id), getSummary(id), listHistory(), listPersonas()]);
			session = s;
			summary = sum;
			historyItem = history.find((h) => h.id === id) ?? null;
			personas = p;
			// L'historique va du plus recent au plus ancien.
			previousScore =
				history
					.slice(history.indexOf(historyItem) + 1)
					.find(
						(h) => h.score != null && h.job_title === historyItem?.job_title && h.company === historyItem?.company
					)?.score ?? null;
			if ($page.url.searchParams.get('tab') === 'answers') openAnswers();
		} catch (e) {
			error = e.message;
		}
	});

	/** Une seule demande a la fois, meme si l'on clique sur le PDF pendant la redaction. */
	function loadReview() {
		if (review) return Promise.resolve();
		reviewError = null;
		reviewRequest ??= getAnswerReview(id)
			.then((r) => {
				review = r;
			})
			.catch((e) => {
				reviewError = e.message;
			})
			.finally(() => {
				reviewRequest = null;
			});
		return reviewRequest;
	}

	function openAnswers() {
		tab = 'answers';
		loadReview();
	}

	async function downloadPdf() {
		exporting = true;
		error = null;
		notice = null;
		try {
			await loadReview();
			if (!review) {
				notice = `Le PDF ne contient pas les versions améliorées de tes réponses. ${reviewError ?? ''}`;
			}
			const url = URL.createObjectURL(await getSummaryPdf(id));
			const link = document.createElement('a');
			link.href = url;
			const job = (historyItem?.job_title ?? '')
				.normalize('NFD')
				.replace(/\p{M}/gu, '')
				.replace(/[^A-Za-z0-9]+/g, '-')
				.slice(0, 60)
				.replace(/^-|-$/g, '');
			link.download = `fiche-entretien${job ? `-${job}` : ''}.pdf`;
			link.click();
			setTimeout(() => URL.revokeObjectURL(url), 10000);
		} catch (e) {
			notice = null;
			error = e.message;
		} finally {
			exporting = false;
		}
	}

	/** Separe les passages entre crochets, a completer par le candidat. @param {string} text */
	const splitBlanks = (text) => text.split(/(\[[^\]]*\])/).filter(Boolean);

	async function retry() {
		retrying = true;
		error = null;
		try {
			const newSession = await retrySession(id);
			goto(`/interview/${newSession.id}`);
		} catch (e) {
			error = e.message;
			retrying = false;
		}
	}
</script>

<div class="mx-auto max-w-3xl px-6 py-10">
	{#if error}
		<div class="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
	{/if}
	{#if notice}
		<div class="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900" role="status">{notice}</div>
	{/if}

	{#if session && summary}
		<div class="mb-5 flex items-start gap-3.5">
			<a href="/history" class="mt-1 text-[#5b7d78]" aria-label="Retour a l'historique">
				<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
					<path d="M19 12H5M11 6l-6 6 6 6" />
				</svg>
			</a>
			<div class="min-w-0 flex-1">
				<h1 class="font-display text-2xl font-bold text-teal-900">Fiche recapitulative</h1>
				<div class="mt-1 text-[13.5px] text-[#6d8783]">
					{historyItem?.job_title ?? ''} · avec {personaMeta?.name ?? session.persona}{settingsLabel(session.settings) ? ` · ${settingsLabel(session.settings)}` : ''}
				</div>
				<div class="mt-2 flex flex-wrap items-center gap-2 text-[13px] text-[#5b7d78]">
					<ScoreBadge score={summary.score} />
					<span>
						sur 100{#if previousScore != null}, contre {previousScore} à ton entretien précédent pour ce poste{/if}
					</span>
				</div>
			</div>
			<button
				type="button"
				on:click={downloadPdf}
				disabled={exporting}
				class="flex shrink-0 items-center gap-2 rounded-xl border border-[#cfe0dc] bg-white px-4 py-2.5 text-[13.5px] font-semibold text-[#3f5c57] disabled:opacity-60"
			>
				<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
					<path d="M12 4v11" /><path d="m7.5 11 4.5 4.5 4.5-4.5" /><path d="M5 20h14" />
				</svg>
				{exporting ? 'Préparation...' : 'PDF'}
			</button>
		</div>

		<div class="mb-6 flex gap-5 overflow-x-auto border-b border-[#dde9e7] sm:gap-7">
			<button
				type="button"
				on:click={() => (tab = 'resume')}
				class="shrink-0 border-b-2 px-1 py-3 text-sm font-semibold"
				style="border-color:{tab === 'resume' ? '#0d9488' : 'transparent'}; color:{tab === 'resume' ? '#0b3d3a' : '#6d8783'}"
			>
				Resume
			</button>
			<button
				type="button"
				on:click={openAnswers}
				class="shrink-0 border-b-2 px-1 py-3 text-sm font-semibold"
				style="border-color:{tab === 'answers' ? '#0d9488' : 'transparent'}; color:{tab === 'answers' ? '#0b3d3a' : '#6d8783'}"
			>
				Réponses améliorées
			</button>
			<button
				type="button"
				on:click={() => (tab = 'transcript')}
				class="shrink-0 border-b-2 px-1 py-3 text-sm font-semibold"
				style="border-color:{tab === 'transcript' ? '#0d9488' : 'transparent'}; color:{tab === 'transcript' ? '#0b3d3a' : '#6d8783'}"
			>
				Transcript complet
			</button>
		</div>

		{#if tab === 'resume'}
			<div class="mb-5 rounded-2xl border border-[#dde9e7] bg-white p-6 text-sm leading-relaxed text-[#334f4b]">
				{summary.overall_comment}
			</div>

			<div class="mb-6 grid gap-5 md:grid-cols-2">
				<div class="rounded-2xl border border-[#dde9e7] bg-white p-5">
					<div class="mb-3.5 flex items-center gap-2">
						<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
							<circle cx="12" cy="12" r="9" /><path d="m8.5 12.5 2.5 2.5 4.5-5" />
						</svg>
						<span class="text-sm font-semibold text-teal-900">Points forts</span>
					</div>
					<div class="flex flex-col gap-3">
						{#each summary.strengths as s}
							<div class="text-[13.5px] leading-relaxed text-[#334f4b]">{s}</div>
						{/each}
					</div>
				</div>

				<div class="rounded-2xl border border-[#dde9e7] bg-white p-5">
					<div class="mb-3.5 flex items-center gap-2">
						<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#c2661f" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
							<path d="M12 9v4" /><path d="M12 17h.01" /><path d="M10.3 3.9 1.9 18a2 2 0 0 0 1.7 3h16.8a2 2 0 0 0 1.7-3L14.7 3.9a2 2 0 0 0-3.4 0Z" />
						</svg>
						<span class="text-sm font-semibold text-[#8a4415]">A travailler</span>
					</div>
					<div class="flex flex-col gap-3">
						{#each summary.improvements as s}
							<div class="text-[13.5px] leading-relaxed text-[#334f4b]">{s}</div>
						{/each}
					</div>
				</div>
			</div>

			<div class="mb-7 rounded-2xl border border-[#dde9e7] bg-white p-6">
				<div class="mb-4 text-sm font-semibold text-teal-900">Evaluation par critere</div>
				<div class="flex flex-col gap-4">
					{#each summary.criteria as c}
						<ScoreBar label={c.label} value={c.value} />
					{/each}
				</div>
			</div>
		{:else if tab === 'answers'}
			{#if review}
				<p class="mb-5 text-[13.5px] leading-relaxed text-[#5b7d78]">
					Ces versions s'appuient sur ton CV et tes réponses. Complète les passages entre crochets avec tes propres faits, et
					vérifie que tout est exact avant de t'en servir.
				</p>
				<div class="mb-7 flex flex-col gap-5">
					{#each review.items as item, i}
						<article class="rounded-2xl border border-[#dde9e7] bg-white p-5 sm:p-6">
							<h2 class="whitespace-pre-line text-[14.5px] font-semibold leading-relaxed text-teal-900">
								{i + 1}. {item.question}
							</h2>
							<h3 class="mt-4 text-[12.5px] font-semibold text-[#5b7d78]">Ta réponse</h3>
							<p class="mt-1 whitespace-pre-line text-[13.5px] leading-relaxed text-[#334f4b]">{item.answer}</p>
							{#each item.followups as followup}
								<div class="mt-3 border-l-2 border-[#dde9e7] pl-3.5">
									<p class="whitespace-pre-line text-[13px] leading-relaxed text-[#5b7d78]">Relance : {followup.question}</p>
									<p class="mt-1 whitespace-pre-line text-[13.5px] leading-relaxed text-[#334f4b]">{followup.answer}</p>
								</div>
							{/each}
							{#if item.improved}
								<div class="mt-4 rounded-xl bg-teal-50 p-4">
									<h3 class="text-[12.5px] font-semibold text-teal-700">Version plus convaincante</h3>
									<p class="mt-1 whitespace-pre-line text-[13.5px] leading-relaxed text-teal-900">
										{#each splitBlanks(item.improved) as part}{#if part.startsWith('[')}<mark
													class="rounded bg-amber-100 px-1 text-amber-900">{part}</mark
												>{:else}{part}{/if}{/each}
									</p>
								</div>
								{#if item.advice}
									<p class="mt-3 text-[13px] leading-relaxed text-[#5b7d78]">{item.advice}</p>
								{/if}
							{:else}
								<p class="mt-4 text-[13px] text-[#5b7d78]">L'IA n'a pas proposé de version améliorée pour cette question.</p>
							{/if}
						</article>
					{:else}
						<div class="rounded-2xl border border-[#dde9e7] bg-white p-6 text-sm text-[#5b7d78]">
							Aucune réponse n'a été enregistrée pendant cet entretien.
						</div>
					{/each}
				</div>
			{:else if reviewError}
				<div class="mb-7 rounded-2xl border border-[#dde9e7] bg-white p-6 text-sm text-[#334f4b]">
					<p>{reviewError}</p>
					<button type="button" on:click={loadReview} class="mt-3 font-semibold text-teal-600">Réessayer</button>
				</div>
			{:else}
				<div class="mb-7 rounded-2xl border border-[#dde9e7] bg-white p-6 text-sm text-[#5b7d78]" role="status">
					Relecture de tes réponses en cours, cela peut prendre une minute...
				</div>
			{/if}
		{:else}
			<div class="mb-7 flex flex-col gap-4 rounded-2xl border border-[#dde9e7] bg-white p-6">
				{#each session.messages as message}
					<div class="flex gap-2.5" class:flex-row-reverse={message.role === 'user'}>
						<div
							class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[11px] font-bold"
							style={message.role === 'assistant'
								? `background:${personaColor(session.persona)}; color:white`
								: 'background:#ccfbf1; color:#0b3d3a'}
						>
							{message.role === 'assistant' ? personaInitial(personaMeta?.name ?? session.persona) : userInitial}
						</div>
						<div class="max-w-[85%] text-[13.5px] leading-relaxed text-[#334f4b]">{message.content}</div>
					</div>
				{/each}
			</div>
		{/if}

		<div class="flex items-center justify-end gap-3 pt-1.5">
			<a
				href="/history"
				class="rounded-xl border border-[#cfe0dc] bg-white px-6 py-3 text-sm font-semibold text-[#3f5c57]"
			>
				Retour a l'historique
			</a>
			<button
				type="button"
				on:click={retry}
				disabled={retrying}
				class="flex items-center gap-2 rounded-xl bg-teal-900 px-6 py-3 text-sm font-semibold text-white disabled:opacity-50"
			>
				<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
					<path d="M4 4v5h5" /><path d="M20 20v-5h-5" /><path d="M5.5 9a7 7 0 0 1 12-3.5L20 8" /><path d="M18.5 15a7 7 0 0 1-12 3.5L4 16" />
				</svg>
				{retrying ? 'Preparation...' : "Retenter l'entretien"}
			</button>
		</div>
	{:else if !error}
		<div class="py-20 text-center text-sm text-[#6d8783]">Chargement de la fiche...</div>
	{/if}
</div>
