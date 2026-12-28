<script>
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getDashboard, retrySession } from '$lib/api.js';
	import { auth } from '$lib/auth.js';
	import { personaColor, personaInitial } from '$lib/personas.js';
	import DashboardStats from '$lib/components/DashboardStats.svelte';
	import ExampleDashboard from '$lib/components/ExampleDashboard.svelte';

	/** @type {any} */
	let data = null;
	/** @type {string | null} */
	let error = null;
	let retrying = false;

	const dateFormatter = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long' });
	/** @param {string} date */
	const formatDate = (date) => dateFormatter.format(new Date(date));

	$: firstName = $auth.user?.name?.trim().split(/\s+/)[0] ?? '';
	$: last = data?.results.at(-1) ?? null;
	$: isNew = data && !last && !data.in_progress_count;

	async function load() {
		error = null;
		try {
			data = await getDashboard();
		} catch (e) {
			error = e.message;
		}
	}
	onMount(load);

	async function retry() {
		retrying = true;
		error = null;
		try {
			const session = await retrySession(last.id);
			goto(`/interview/${session.id}`);
		} catch (e) {
			error = e.message;
			retrying = false;
		}
	}

	const FIRST_STEPS = [
		['Ajoute ton CV et une offre', 'Les questions partent de ton parcours et du poste que tu vises.'],
		['Réponds au recruteur', "Par écrit ou à l'oral. Il te relance quand une réponse reste vague."],
		['Lis ta fiche', 'Une note, tes points forts, et des versions plus convaincantes de tes réponses.']
	];
</script>

<svelte:head>
	<title>Tableau de bord — Callback</title>
</svelte:head>

<div class="mx-auto max-w-6xl px-5 py-8 sm:px-10 sm:py-10">
	<div class="mb-6 flex flex-wrap items-end justify-between gap-4">
		<div>
			<h1 class="font-display text-3xl font-bold tracking-tight text-teal-900">Tableau de bord</h1>
			<p class="mt-1.5 text-[15px] text-[#55716d]">
				{firstName ? `Bonjour ${firstName}. ` : ''}{isNew
					? 'Tes notes et tes progrès apparaîtront ici après ton premier entretien.'
					: 'Voici où tu en es dans ta préparation.'}
			</p>
		</div>
		{#if data && !isNew}
			<a href="/" class="rounded-xl bg-teal-900 px-5 py-3 text-[14.5px] font-semibold text-white hover:bg-teal-800 hover:text-white">
				Nouvel entretien
			</a>
		{/if}
	</div>

	{#if error}
		<div role="alert" class="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
			{error}
			{#if !data}
				<button type="button" on:click={load} class="font-semibold underline">Réessayer</button>
			{/if}
		</div>
	{/if}

	{#if !data}
		{#if !error}<p class="py-16 text-center text-sm text-[#5b7d78]" role="status">Chargement…</p>{/if}
	{:else if isNew}
		<section class="rounded-2xl border border-[#dde9e7] bg-white p-6 sm:p-9">
			<h2 class="font-display text-xl font-bold text-teal-900">Passe ton premier entretien</h2>
			<ol class="mt-6 grid gap-6 md:grid-cols-3">
				{#each FIRST_STEPS as [title, text], i}
					<li class="flex gap-3.5">
						<span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal-100 font-display text-sm font-bold text-teal-900">{i + 1}</span>
						<div>
							<h3 class="pt-1 text-[15px] font-semibold text-teal-900">{title}</h3>
							<p class="mt-1 text-[14px] leading-relaxed text-[#55716d]">{text}</p>
						</div>
					</li>
				{/each}
			</ol>
			<div class="mt-8 flex flex-wrap items-center gap-x-6 gap-y-4">
				<a href="/" class="rounded-xl bg-teal-900 px-6 py-3 text-[14.5px] font-semibold text-white hover:bg-teal-800 hover:text-white">
					Commencer mon premier entretien
				</a>
				<a href="/demo" class="text-[14px] font-semibold text-teal-700">Essayer d'abord la démo, sans CV</a>
			</div>
		</section>
		<div class="mt-10"><ExampleDashboard /></div>
	{:else}
		{#if data.in_progress_count}
			<section class="mb-6 rounded-2xl border border-teal-600 bg-teal-50 p-5 sm:p-6">
				<div class="flex flex-wrap items-baseline justify-between gap-2">
					<h2 class="font-display text-[17px] font-bold text-teal-900">Reprendre un entretien en cours</h2>
					{#if data.in_progress_count > data.in_progress.length}
						<a href="/history" class="text-[13px] font-semibold text-teal-700">Voir les {data.in_progress_count} entretiens en cours</a>
					{/if}
				</div>
				<ul class="mt-2 divide-y divide-[#cfe6e1]">
					{#each data.in_progress as s (s.id)}
						<li class="flex flex-wrap items-center gap-3 py-3 last:pb-0">
							<div
								class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full font-display text-[13px] font-semibold text-white"
								style="background:{personaColor(s.persona)}"
								aria-hidden="true"
							>
								{personaInitial(s.persona)}
							</div>
							<div class="min-w-0 flex-1 basis-40">
								<div class="truncate text-sm font-semibold text-teal-900">{s.job_title}</div>
								<div class="mt-0.5 text-[13px] text-[#45605c]">
									{s.company} · {formatDate(s.started_at)} · {s.ready_to_end
										? 'toutes les réponses sont données'
										: `étape ${s.step} sur ${s.steps}`}
								</div>
							</div>
							<a
								href="/interview/{s.id}"
								aria-label="{s.ready_to_end ? 'Terminer' : 'Reprendre'} l'entretien : {s.job_title}"
								class="rounded-xl bg-teal-900 px-4 py-2.5 text-[13.5px] font-semibold text-white hover:bg-teal-800 hover:text-white"
							>
								{s.ready_to_end ? 'Terminer' : 'Reprendre'}
							</a>
						</li>
					{/each}
				</ul>
			</section>
		{/if}

		{#if last}
			<DashboardStats {data} {retrying} on:retry={retry} />
		{:else}
			<ExampleDashboard />
		{/if}
	{/if}
</div>
