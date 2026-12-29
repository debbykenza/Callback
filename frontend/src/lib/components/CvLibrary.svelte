<script>
	import { onMount, tick } from 'svelte';
	import { deleteCv, listCvs } from '$lib/api.js';
	import { shortDate, withCv } from '$lib/cvs.js';
	import CvUpload from '$lib/components/CvUpload.svelte';

	/** @type {import('$lib/api.js').SavedCv[]} */
	let cvs = [];
	let loading = true;
	/** CV dont la suppression attend une confirmation. @type {string | null} */
	let confirming = null;
	let deleting = false;
	/** @type {string | null} */
	let error = null;
	/** @type {HTMLElement} */
	let section;

	onMount(async () => {
		try {
			cvs = cvs.reduceRight(withCv, await listCvs());
		} catch (e) {
			error = e.message;
		} finally {
			loading = false;
		}
		await tick();
		if (location.hash === '#mes-cv') section?.scrollIntoView();
	});

	/** @param {string} id */
	async function remove(id) {
		if (deleting) return;
		deleting = true;
		error = null;
		try {
			await deleteCv(id);
			cvs = cvs.filter((cv) => cv.id !== id);
			confirming = null;
		} catch (e) {
			error = e.message ?? "Une erreur s'est produite.";
		} finally {
			deleting = false;
		}
	}
</script>

<section id="mes-cv" bind:this={section} class="mt-6 rounded-2xl border border-[#dde9e7] bg-white p-6">
	<h2 class="font-display text-lg font-bold text-teal-900">Mes CV</h2>
	<p class="mt-1 text-[13.5px] text-[#55716d]">Ceux que tu peux choisir quand tu prépares un nouvel entretien.</p>
	{#if error}
		<div role="alert" class="mt-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-[13px] text-red-800">{error}</div>
	{/if}

	{#if loading}
		<p class="mt-4 text-[13.5px] text-[#55716d]">Chargement de tes CV...</p>
	{:else if cvs.length}
		<ul class="mt-4 divide-y divide-[#e2ede9] border-y border-[#e2ede9]">
			{#each cvs as cv (cv.id)}
				<li class="py-3">
					<div class="flex items-center gap-4">
						<div class="min-w-0 flex-1">
							<p class="truncate text-sm font-medium text-teal-900" title={cv.filename}>{cv.filename}</p>
							<p class="text-xs text-[#55716d]">Ajouté le {shortDate(cv.created_at)}</p>
						</div>
						{#if confirming !== cv.id}
							<button
								type="button"
								on:click={() => (confirming = cv.id)}
								aria-label="Supprimer {cv.filename}"
								class="shrink-0 rounded-lg px-3 py-2 text-[13px] font-semibold text-red-800 hover:bg-red-50"
							>
								Supprimer
							</button>
						{/if}
					</div>
					{#if confirming === cv.id}
						<p class="mt-2 text-[13px] leading-relaxed text-[#45605c]">
							Son contenu sera effacé. Tes entretiens passés avec ce CV restent dans l'historique, mais tu ne pourras plus
							les retenter.
						</p>
						<div class="mt-3 flex flex-wrap gap-2.5">
							<button
								type="button"
								disabled={deleting}
								on:click={() => remove(cv.id)}
								class="rounded-xl bg-red-700 px-4 py-2 text-[13px] font-semibold text-white disabled:opacity-40"
							>
								{deleting ? 'Suppression...' : 'Supprimer ce CV'}
							</button>
							<button
								type="button"
								disabled={deleting}
								on:click={() => (confirming = null)}
								class="rounded-xl border border-[#dde9e7] px-4 py-2 text-[13px] font-semibold text-[#45605c]"
							>
								Annuler
							</button>
						</div>
					{/if}
				</li>
			{/each}
		</ul>
	{:else if !error}
		<p class="mt-4 text-[13.5px] text-[#55716d]">Aucun CV pour l'instant.</p>
	{/if}

	<div class="mt-4 flex flex-col gap-3">
		<CvUpload compact={cvs.length > 0} on:added={(e) => (cvs = withCv(cvs, e.detail))} />
	</div>
</section>
