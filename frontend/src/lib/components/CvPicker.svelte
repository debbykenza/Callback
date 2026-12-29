<script>
	import { onMount } from 'svelte';
	import { listCvs } from '$lib/api.js';
	import { shortDate, withCv } from '$lib/cvs.js';
	import CvUpload from '$lib/components/CvUpload.svelte';

	/** @type {string | null} */
	export let selected = null;
	export let uploading = false;

	/** @type {import('$lib/api.js').SavedCv[]} */
	let cvs = [];
	let loading = true;
	let failed = false;

	onMount(async () => {
		try {
			const saved = await listCvs();
			// Un CV a pu etre ajoute pendant le chargement.
			cvs = cvs.reduceRight(withCv, saved);
			selected ??= cvs[0]?.id ?? null;
		} catch {
			failed = true;
		} finally {
			loading = false;
		}
	});

	/** @param {CustomEvent<import('$lib/api.js').SavedCv>} e */
	function onAdded(e) {
		cvs = withCv(cvs, e.detail);
		selected = e.detail.id;
	}
</script>

<div class="flex flex-col gap-3 rounded-2xl border border-[#dde9e7] bg-white p-5">
	<div class="flex items-center justify-between gap-2">
		<div class="flex items-center gap-2">
			<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0d9488" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
				<path d="M7 3h7l5 5v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z" /><path d="M14 3v5h5" />
			</svg>
			<h2 id="cv-title" class="text-sm font-semibold text-teal-900">{cvs.length ? 'Choisis ton CV' : 'Ton CV'}</h2>
		</div>
		{#if cvs.length}
			<a href="/account#mes-cv" class="text-[13px] font-semibold text-teal-700">Gérer mes CV</a>
		{/if}
	</div>

	{#if cvs.length}
		<div role="radiogroup" aria-labelledby="cv-title" class="flex max-h-[260px] flex-col gap-2 overflow-y-auto p-0.5">
			{#each cvs as cv (cv.id)}
				<label
					class="flex cursor-pointer items-center gap-3 rounded-xl border px-3.5 py-3 focus-within:outline focus-within:outline-2 focus-within:outline-teal-600 {selected ===
					cv.id
						? 'border-teal-600 bg-teal-50'
						: 'border-[#e2ede9] hover:bg-[#fafefe]'}"
				>
					<input type="radio" name="cv" value={cv.id} bind:group={selected} class="h-4 w-4 shrink-0 accent-teal-700" />
					<span class="min-w-0 flex-1">
						<span class="block truncate text-[13.5px] font-medium text-teal-900" title={cv.filename}>{cv.filename}</span>
						<span class="block text-xs text-[#55716d]">Ajouté le {shortDate(cv.created_at)}</span>
					</span>
				</label>
			{/each}
		</div>
	{:else if loading}
		<p class="text-[13px] text-[#55716d]">Chargement de tes CV...</p>
	{:else if failed}
		<p class="text-[13px] text-[#55716d]">Tes CV enregistrés n'ont pas pu être chargés. Tu peux en ajouter un.</p>
	{/if}

	<CvUpload bind:uploading compact={cvs.length > 0} on:added={onAdded} />
</div>
